"""Fusion 360 MCP Salt-Okunur FDM Mukavemet & Dayanıklı Tasarım Denetimi.

`fusion_mcp_execute` (featureType: "script", readOnly: true) ile çalıştırılır.
Hata yutan try/except içermez; tasarımı değiştirmez (yalnızca geçici BRep kopyaları kullanır).

Kontroller (BASKI YÖNÜNE göre — montaj duruşuna göre değil):
1. Z narinlik: baskı yönündeki yükseklik / taban kısa kenarı > 2.5 -> katman ayrılması riski
2. Delik et kalınlığı (ligament): deliğin çevresinde gerçek malzeme `pointContainment` ile
   yoklanır; merkezden en yakın dış yüzeye/komşu deliğe mesafe e < 2.0 * d ise yırtılma riski
3. Radyüssüz keskin iç köşeler (çentik gerilmesi K_t) — konumlarıyla
Son satır: `STRUCT VERDICT: PASS | WARN | FAIL`
"""

import math

import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
# fusion_orient_and_export.py ile AYNI sozluk: {bilesen_adi: tablaya bakacak yuzey normali}
PART_DOWN_NORMALS = {
    "Enclosure_Base": (0.0, 0.0, -1.0),
    "Enclosure_Lid": (0.0, 0.0, 1.0),
}
EDGE_FACTOR = 2.0          # e >= 2.0 * d (yuksek yukte 2.5)
SLENDERNESS_LIMIT = 2.5
PROBE_DIRECTIONS = 16
PROBE_STEP_MM = 0.4
MAX_HOLES_PER_BODY = 60
MAX_CORNER_REPORT = 8

EXCLUDED_PREFIXES = (
    "Reference_BOM",
    "Original_Reference",
    "Print_Plate_Export",
    "Test_Coupons_Export",
    "Remix_Output_Export",
    "Maker_FDM_Fit_Gauge",
)


def path_has_prefix(occ: adsk.fusion.Occurrence, prefixes: tuple) -> bool:
    """Occurrence yolundaki herhangi bir segment oneke uyuyorsa True (ic ice bilesenler dahil)."""
    for seg in occ.fullPathName.split("+"):
        if seg.startswith(prefixes):
            return True
    return False


def collect_printable_bodies(root_comp: adsk.fusion.Component):
    """(bilesen_adi, gorunen_ad, govde) listesi; referans/export bilesenleri haric."""
    bodies = []
    for i in range(root_comp.bRepBodies.count):
        b = root_comp.bRepBodies.item(i)
        if b.isSolid and b.isVisible:
            bodies.append((root_comp.name, root_comp.name, b))
    for occ in root_comp.allOccurrences:
        if path_has_prefix(occ, EXCLUDED_PREFIXES):
            continue
        for j in range(occ.bRepBodies.count):
            b = occ.bRepBodies.item(j)
            if b.isSolid and b.isVisible:
                bodies.append((occ.component.name, occ.name, b))
    return bodies


def find_fallback_axis(from_vec: adsk.core.Vector3D) -> adsk.core.Vector3D:
    candidate = adsk.core.Vector3D.create(1.0, 0.0, 0.0)
    if abs(from_vec.dotProduct(candidate)) > 0.99:
        candidate = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
    axis = from_vec.crossProduct(candidate)
    axis.normalize()
    return axis


def print_rotation(comp_name: str) -> adsk.core.Matrix3D:
    """fusion_orient_and_export.py ile ayni: tabla yuzeyi normalini -Z'ye ceviren matris."""
    nx, ny, nz = PART_DOWN_NORMALS.get(comp_name, (0.0, 0.0, -1.0))
    from_vec = adsk.core.Vector3D.create(nx, ny, nz)
    from_vec.normalize()
    down = adsk.core.Vector3D.create(0.0, 0.0, -1.0)
    mat = adsk.core.Matrix3D.create()
    if abs(from_vec.dotProduct(down) - 1.0) > 1e-6:
        mat.setToRotateTo(from_vec, down, find_fallback_axis(from_vec))
    return mat


def print_extents_mm(body: adsk.fusion.BRepBody, rot: adsk.core.Matrix3D):
    """Baski yonune dondurulmus gecici kopyanin (X, Y, Z) boyutlari (mm)."""
    temp_brep = adsk.fusion.TemporaryBRepManager.get()
    clone = temp_brep.copy(body)
    temp_brep.transform(clone, rot)
    bb = clone.boundingBox
    return (
        (bb.maxPoint.x - bb.minPoint.x) * 10.0,
        (bb.maxPoint.y - bb.minPoint.y) * 10.0,
        (bb.maxPoint.z - bb.minPoint.z) * 10.0,
    )


def detect_sharp_concave_edges(body: adsk.fusion.BRepBody) -> list:
    """Radyussuz keskin ic bukey dogrusal koseler: [(uzunluk_mm, (x, y, z) mm), ...]."""
    sharp = []
    for i in range(body.edges.count):
        edge = body.edges.item(i)
        if edge.faces.count != 2 or edge.geometry is None:
            continue
        if edge.geometry.curveType != adsk.core.Curve3DCurveTypes.Line3DCurveType:
            continue
        len_mm = edge.length * 10.0
        if len_mm < 3.0:
            continue
        f1, f2 = edge.faces.item(0), edge.faces.item(1)
        if (
            f1.geometry.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType
            or f2.geometry.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType
        ):
            continue
        ok1, n1 = f1.evaluator.getNormalAtPoint(f1.pointOnFace)
        ok2, n2 = f2.evaluator.getNormalAtPoint(f2.pointOnFace)
        if not (ok1 and ok2):
            continue
        n1.normalize()
        n2.normalize()
        if abs(n1.dotProduct(n2)) > 0.35:  # yalnizca ~70-110 derece birlesimler
            continue
        bb = edge.boundingBox
        mid = adsk.core.Point3D.create(
            0.5 * (bb.minPoint.x + bb.maxPoint.x),
            0.5 * (bb.minPoint.y + bb.maxPoint.y),
            0.5 * (bb.minPoint.z + bb.maxPoint.z),
        )
        # Ic bukey kosede diger yuzeyin ic noktasi n1 yonunun pozitif tarafinda kalir
        if n1.dotProduct(mid.vectorTo(f2.pointOnFace)) > 1e-4:
            sharp.append((len_mm, (mid.x * 10.0, mid.y * 10.0, mid.z * 10.0)))
    sharp.sort(key=lambda s: -s[0])
    return sharp


def internal_holes(body: adsk.fusion.BRepBody) -> list:
    """Ic silindirik delikler: [(merkez Point3D cm, eksen Vector3D, yaricap cm), ...] (tekillestirilmis)."""
    holes, seen = [], set()
    for i in range(body.faces.count):
        face = body.faces.item(i)
        if face.geometry.surfaceType != adsk.core.SurfaceTypes.CylinderSurfaceType:
            continue
        cyl = adsk.core.Cylinder.cast(face.geometry)
        if cyl is None:
            continue
        pt = face.pointOnFace
        ok, normal = face.evaluator.getNormalAtPoint(pt)
        if not ok:
            continue
        axis = cyl.axis.copy()
        axis.normalize()
        v = cyl.origin.vectorTo(pt)
        proj = axis.copy()
        proj.scaleBy(v.dotProduct(axis))
        r_vec = v.copy()
        r_vec.subtract(proj)
        if r_vec.dotProduct(normal) >= 0.0:  # normal merkeze bakmiyorsa dis silindir (boss), delik degil
            continue
        d_mm = cyl.radius * 20.0
        if d_mm < 1.8 or d_mm > 25.0:
            continue
        # Delik derinliginin ortasi: yuz kutusunun merkezini eksen cizgisine izdusur
        fb = face.boundingBox
        fc = adsk.core.Point3D.create(
            0.5 * (fb.minPoint.x + fb.maxPoint.x),
            0.5 * (fb.minPoint.y + fb.maxPoint.y),
            0.5 * (fb.minPoint.z + fb.maxPoint.z),
        )
        t = cyl.origin.vectorTo(fc).dotProduct(axis)
        center = adsk.core.Point3D.create(
            cyl.origin.x + axis.x * t, cyl.origin.y + axis.y * t, cyl.origin.z + axis.z * t
        )
        key = (round(center.x * 10.0, 1), round(center.y * 10.0, 1), round(center.z * 10.0, 1), round(d_mm, 1))
        if key in seen:
            continue
        seen.add(key)
        holes.append((center, axis, cyl.radius))
    return holes[:MAX_HOLES_PER_BODY]


def min_edge_distance_mm(body: adsk.fusion.BRepBody, center, axis, radius_cm: float, limit_mm: float) -> float:
    """Delik merkezinden en yakin malzeme disi noktaya (dis yuzey/komsu delik) radyal mesafe (mm).

    Delik ekseni dik duzleminde PROBE_DIRECTIONS yonde, delik duvarindan disari
    PROBE_STEP_MM adimlarla `pointContainment` yoklanir. limit_mm'e kadar hep
    malzeme varsa limit_mm doner (yeterli).
    """
    helper = adsk.core.Vector3D.create(1.0, 0.0, 0.0)
    if abs(axis.dotProduct(helper)) > 0.9:
        helper = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
    u = axis.crossProduct(helper)
    u.normalize()
    w = axis.crossProduct(u)
    w.normalize()
    outside = adsk.fusion.PointContainment.PointOutsidePointContainment
    r_mm = radius_cm * 10.0
    best = limit_mm
    for k in range(PROBE_DIRECTIONS):
        ang = 2.0 * math.pi * k / PROBE_DIRECTIONS
        dx = u.x * math.cos(ang) + w.x * math.sin(ang)
        dy = u.y * math.cos(ang) + w.y * math.sin(ang)
        dz = u.z * math.cos(ang) + w.z * math.sin(ang)
        s_mm = r_mm + PROBE_STEP_MM
        while s_mm < best:
            s_cm = s_mm / 10.0
            p = adsk.core.Point3D.create(center.x + dx * s_cm, center.y + dy * s_cm, center.z + dz * s_cm)
            if body.pointContainment(p) == outside:
                best = s_mm
                break
            s_mm += PROBE_STEP_MM
    return best


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    bodies = collect_printable_bodies(design.rootComponent)
    print(f"=== MUKAVEMET & DAYANIKLI TASARIM DENETIMI ({len(bodies)} govde, baski yonune gore) ===")
    n_fail, n_warn = 0, 0
    for comp_name, owner, body in bodies:
        if comp_name not in PART_DOWN_NORMALS:
            print(f"\n[BILGI] '{comp_name}' PART_DOWN_NORMALS'ta yok -> varsayilan (0,0,-1) kabul edildi.")
        rot = print_rotation(comp_name)
        px, py, pz = print_extents_mm(body, rot)
        print(f"\n--- {owner}:{body.name} | baski yonunde {px:.1f} x {py:.1f} x {pz:.1f} mm ---")

        slender = pz / max(0.1, min(px, py))
        if slender > SLENDERNESS_LIMIT:
            n_warn += 1
            print(
                f"  [UYARI - Z NARINLIK] H/min(X,Y) = {slender:.2f} > {SLENDERNESS_LIMIT}: katman ayrilmasi riski. "
                "Parcayi yatirin (PART_DOWN_NORMALS) veya boydan M3/M4 civata omurgasi ekleyin."
            )
        else:
            print(f"  [OK] Z narinlik {slender:.2f} <= {SLENDERNESS_LIMIT}")

        build_up = rot.copy()
        build_up.invert()  # baski Z'sini model koordinatina geri cevir
        up = adsk.core.Vector3D.create(0.0, 0.0, 1.0)
        up.transformBy(build_up)

        weak = 0
        for center, axis, radius_cm in internal_holes(body):
            d_mm = radius_cm * 20.0
            req_mm = EDGE_FACTOR * d_mm
            e_mm = min_edge_distance_mm(body, center, axis, radius_cm, req_mm + PROBE_STEP_MM)
            orient = "DIKEY" if abs(axis.dotProduct(up)) > 0.9 else "YATAY"
            if e_mm < req_mm:
                weak += 1
                print(
                    f"  [KRITIK - DELIK YIRTILMA] {orient} O{d_mm:.2f} mm @ "
                    f"({center.x * 10:.1f}, {center.y * 10:.1f}, {center.z * 10:.1f}) mm: "
                    f"merkez-kenar e={e_mm:.1f} mm < {EDGE_FACTOR}*d={req_mm:.1f} mm. "
                    "Kulak etini buyutun, deligi iceri alin veya ISO 7093 genis pul + metal burc kullanin."
                )
            if orient == "YATAY" and d_mm >= 6.0:
                print(f"  [BILGI] YATAY O{d_mm:.1f} mm delik: tepeye 45 derece damla (teardrop) profili verin.")
        if weak:
            n_fail += 1
        else:
            print(f"  [OK] Tum delik kenar mesafeleri >= {EDGE_FACTOR}*d")

        sharp = detect_sharp_concave_edges(body)
        if sharp:
            n_warn += 1
            print(f"  [UYARI - CENTIK] {len(sharp)} radyussuz keskin ic kose (yuk altindakilere R1.5-R3.0 fillet):")
            for len_mm, (x, y, z) in sharp[:MAX_CORNER_REPORT]:
                print(f"     - {len_mm:.1f} mm kenar, orta nokta ({x:.1f}, {y:.1f}, {z:.1f}) mm")
            if len(sharp) > MAX_CORNER_REPORT:
                print(f"     ... ve {len(sharp) - MAX_CORNER_REPORT} kose daha")
        else:
            print("  [OK] Keskin ic kose bulunmadi.")

    verdict = "FAIL" if n_fail else ("WARN" if n_warn else "PASS")
    print(f"\nSTRUCT VERDICT: {verdict} (kritik govde={n_fail}, uyari={n_warn})")
