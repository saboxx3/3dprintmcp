"""Fusion 360 MCP Salt-Okunur FDM Mukavemet & Dayanıklı Tasarım Denetimi.

`fusion_mcp_execute` (featureType: "script", readOnly: true) ile çalıştırılır.
Hata yutan try/except içermez; mevcut tasarımı değiştirmez.
Kontroller:
1. Radyüssüz keskin iç köşeler (çentik gerilmesi K_t riski)
2. Vida/mil deliklerinin dış sınıra olan kenar yırtılma mesafesi (e < 2.0 * d_hole)
3. Z-ekseni narinlik oranı (H / min(X, Y) > 2.5 -> katman ayrılması riski)
4. İçi boş dikdörtgen kabuk eşdeğer atalet momenti (I_shell) özeti
"""

import adsk.core
import adsk.fusion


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
    """Analiz edilecek basılabilir katı gövdeleri toplar."""
    bodies = []
    for i in range(root_comp.bRepBodies.count):
        b = root_comp.bRepBodies.item(i)
        if b.isSolid:
            bodies.append((root_comp.name, b))
    for occ in root_comp.allOccurrences:
        if path_has_prefix(occ, EXCLUDED_PREFIXES):
            continue
        for j in range(occ.bRepBodies.count):
            b = occ.bRepBodies.item(j)
            if b.isSolid and b.isVisible:
                bodies.append((occ.name, b))
    return bodies


def detect_sharp_concave_edges(body: adsk.fusion.BRepBody) -> list:
    """Radyüssüz keskin iç bükey (concave) doğrusal köşeleri tespit eder."""
    sharp_corners = []
    for i in range(body.edges.count):
        edge = body.edges.item(i)
        if edge.faces.count != 2 or edge.geometry is None:
            continue
        if edge.geometry.curveType != adsk.core.Curve3DCurveTypes.Line3DCurveType:
            continue
        len_mm = edge.length * 10.0
        if len_mm < 3.0:
            continue

        f1 = edge.faces.item(0)
        f2 = edge.faces.item(1)
        g1 = f1.geometry
        g2 = f2.geometry
        if (
            g1.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType
            or g2.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType
        ):
            continue

        ok1, n1 = f1.evaluator.getNormalAtPoint(f1.pointOnFace)
        ok2, n2 = f2.evaluator.getNormalAtPoint(f2.pointOnFace)
        if not (ok1 and ok2):
            continue
        n1.normalize()
        n2.normalize()

        # Yaklasik dik veya dar acili birlesim (|dot| < 0.35 -> ~70-110 deg)
        if abs(n1.dotProduct(n2)) > 0.35:
            continue

        bb = edge.boundingBox
        mid = adsk.core.Point3D.create(
            0.5 * (bb.minPoint.x + bb.maxPoint.x),
            0.5 * (bb.minPoint.y + bb.maxPoint.y),
            0.5 * (bb.minPoint.z + bb.maxPoint.z),
        )
        v12 = mid.vectorTo(f2.pointOnFace)
        # Ic bukey kosede diger yuzeyin ic noktasi n1 yonunun pozitif tarafinda kalir
        if n1.dotProduct(v12) > 1e-4:
            sharp_corners.append((len_mm, mid.z * 10.0))
    return sharp_corners


def detect_weak_hole_margins(body: adsk.fusion.BRepBody) -> list:
    """Silindirik iç deliklerin gövde sınırlarına göre kenar mesafesini denetler."""
    bb = body.boundingBox
    min_x, max_x = bb.minPoint.x * 10.0, bb.maxPoint.x * 10.0
    min_y, max_y = bb.minPoint.y * 10.0, bb.maxPoint.y * 10.0
    min_z, max_z = bb.minPoint.z * 10.0, bb.maxPoint.z * 10.0

    weak = []
    seen = set()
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
        v = cyl.origin.vectorTo(pt)
        proj = cyl.axis.copy()
        proj.scaleBy(v.dotProduct(cyl.axis))
        r_vec = v.copy()
        r_vec.subtract(proj)
        if r_vec.dotProduct(normal) >= 0.0:
            continue

        d_mm = cyl.radius * 2.0 * 10.0
        if d_mm < 1.8 or d_mm > 25.0:
            continue

        ox = cyl.origin.x * 10.0
        oy = cyl.origin.y * 10.0
        oz = cyl.origin.z * 10.0
        key = (round(ox, 1), round(oy, 1), round(d_mm, 1))
        if key in seen:
            continue
        seen.add(key)

        if abs(cyl.axis.z) > 0.90:
            edge_dist = min(ox - min_x, max_x - ox, oy - min_y, max_y - oy)
            axis_lbl = "DIKEY(Z)"
        elif abs(cyl.axis.x) > 0.90:
            edge_dist = min(oy - min_y, max_y - oy, oz - min_z, max_z - oz)
            axis_lbl = "YATAY(X)"
        else:
            edge_dist = min(ox - min_x, max_x - ox, oz - min_z, max_z - oz)
            axis_lbl = "YATAY(Y)"

        # e < 2.0 * d ise yirtilma riski (center-to-edge = edge_dist)
        if edge_dist < 2.0 * d_mm:
            weak.append((axis_lbl, d_mm, edge_dist, 2.0 * d_mm))
    return weak


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    root_comp = design.rootComponent
    bodies = collect_printable_bodies(root_comp)
    wall_p = design.userParameters.itemByName("wall_t")
    wall_mm = wall_p.value * 10.0 if wall_p is not None else 1.6

    print(f"=== MUKAVEMET & DAYANIKLI TASARIM DENETIMI ({len(bodies)} govde, wall_t={wall_mm:.2f} mm) ===")
    for owner, body in bodies:
        bb = body.boundingBox
        dx = (bb.maxPoint.x - bb.minPoint.x) * 10.0
        dy = (bb.maxPoint.y - bb.minPoint.y) * 10.0
        dz = (bb.maxPoint.z - bb.minPoint.z) * 10.0
        min_xy = max(0.1, min(dx, dy))
        slenderness = dz / min_xy

        # Yaklasik ici bos kabuk atalet momenti (dy genislik, dz yukseklik)
        if dy > 2.0 * wall_mm and dz > 2.0 * wall_mm:
            i_shell = (dy * (dz ** 3) - (dy - 2.0 * wall_mm) * ((dz - 2.0 * wall_mm) ** 3)) / 12.0
        else:
            i_shell = (dy * (dz ** 3)) / 12.0

        print(f"\n--- {owner}:{body.name} ({dx:.1f} x {dy:.1f} x {dz:.1f} mm) | I_shell~={i_shell:.0f} mm^4 ---")

        if slenderness > 2.5:
            print(
                f"  [UYARI - Z NARINLIK] H/min(X,Y) = {slenderness:.2f} > 2.5: "
                "Z katman ayrilmasi riski yuksek! Mumkunse yatay (XY) basin veya boydan M3/M4 metal saplama ekleyin."
            )

        sharp = detect_sharp_concave_edges(body)
        if sharp:
            print(
                f"  [UYARI - CENTIK GERILMESI] {len(sharp)} adet radyussuz keskin ic kose tespit edildi "
                "(K_t gerilme yigilmasi). Yuk altindaki ic koselere R1.5-R3.0 mm Fillet ekleyin."
            )
        else:
            print("  [OK] Keskin ic kose bulunmadi.")

        weak_holes = detect_weak_hole_margins(body)
        for axis_lbl, d_mm, e_mm, req_mm in weak_holes:
            print(
                f"  [KRITIK - DELIK YIRTILMA] {axis_lbl} Ø{d_mm:.2f} mm delik kenar mesafesi "
                f"e={e_mm:.2f} mm < 2.0*d ({req_mm:.2f} mm)! Kulak etini genisletin veya ISO 7093 pul kullanin."
            )
        if not weak_holes:
            print("  [OK] Delik kenar yirtilma mesafeleri >= 2.0*d.")
