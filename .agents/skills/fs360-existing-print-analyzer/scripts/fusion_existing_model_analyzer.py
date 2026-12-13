"""Fusion 360 MCP Mevcut Model / Baskı Öncesi FDM Denetim Scripti.

`fusion_mcp_execute` (featureType: "script", readOnly: true) ile çalıştırılır.
Hiçbir değişiklik yapmaz; hata yutan try/except içermez.
Kontroller:
- Katı/yüzey/mesh durumu
- Dış boyut (mm), hacim (cm^3) ve tahmini PLA/PETG gramajı
- Z_min tabla temas alanı (mm^2) ve alt 45 derece fil ayağı pahı kontrolü
- >45 derece çıkıntı (overhang) ve yatay köprü yüzey alanı analizi
- İç silindirik deliklerin dikey/yatay ekseni, telafisiz metrik çap ve >6 mm yatay delik uyarısı
- Çoklu gövdelerde gerçek çakışma ve 0.00 mm sıfır-boşluk temas tespiti
"""

import adsk.core
import adsk.fusion


REFERENCE_PREFIXES = ("Reference_BOM",)
IGNORED_PREFIXES = (
    "Original_Reference",
    "Print_Plate_Export",
    "Test_Coupons_Export",
    "Remix_Output_Export",
    "Maker_FDM_Fit_Gauge",
)
NOMINAL_METRIC_HOLES_MM = (2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)
CURVED_FACE_SAMPLES = 6  # Egri yuzeylerde u x v ornek grid boyutu (cikinti orani icin)
OVERHANG_NZ = -0.7071    # cos(135 deg): 45 dereceden yatik asagi bakan yuzey


def path_has_prefix(occ: adsk.fusion.Occurrence, prefixes: tuple) -> bool:
    """Occurrence yolundaki herhangi bir segment oneke uyuyorsa True (ic ice bilesenler dahil)."""
    for seg in occ.fullPathName.split("+"):
        if seg.startswith(prefixes):
            return True
    return False


def collect_target_bodies(root_comp: adsk.fusion.Component):
    """Analiz edilecek gövdeleri ve varsa Reference_BOM gövdelerini toplar."""
    bodies = []
    ref_bodies = []

    for i in range(root_comp.bRepBodies.count):
        bodies.append((root_comp.name, root_comp.bRepBodies.item(i)))

    for occ in root_comp.allOccurrences:
        if path_has_prefix(occ, IGNORED_PREFIXES):
            continue
        target = ref_bodies if path_has_prefix(occ, REFERENCE_PREFIXES) else bodies
        for j in range(occ.bRepBodies.count):
            target.append((occ.name, occ.bRepBodies.item(j)))

    return bodies, ref_bodies


def curved_overhang_fraction(face: adsk.fusion.BRepFace) -> float:
    """Egri yuzeyin >45 derece asagi bakan kisminin yaklasik oranini (0..1) dondurur.

    Tek nokta (pointOnFace) normali yatay bir silindir delik icin rastgele sonuc verir;
    bu yuzden parametrik grid uzerinde ornekleme yapilir.
    """
    ev = face.evaluator
    ok_r, prange = ev.parametricRange()
    if not ok_r:
        return 0.0
    n = CURVED_FACE_SAMPLES
    params = []
    for iu in range(n):
        for iv in range(n):
            u = prange.minPoint.x + (iu + 0.5) / n * (prange.maxPoint.x - prange.minPoint.x)
            v = prange.minPoint.y + (iv + 0.5) / n * (prange.maxPoint.y - prange.minPoint.y)
            p2 = adsk.core.Point2D.create(u, v)
            if ev.isParameterOnFace(p2):
                params.append(p2)
    if not params:
        return 0.0
    ok_n, normals = ev.getNormalsAtParameters(params)
    if not ok_n:
        return 0.0
    down = 0
    for nv in normals:
        nv.normalize()
        if nv.z < OVERHANG_NZ:
            down += 1
    return down / float(len(normals))


def analyze_body_fdm(owner_name: str, body: adsk.fusion.BRepBody):
    """Tek bir BRepBody için FDM üretilebilirlik metriklerini çıkarır."""
    print(f"\n=== BODY: {owner_name}:{body.name} ===")
    if not body.isSolid:
        print("  [KRITIK] Govde kapali kati (Solid) degil, acik yuzey! STL duzgun dilimlenmez.")
        return

    bb = body.boundingBox
    dx_mm = (bb.maxPoint.x - bb.minPoint.x) * 10.0
    dy_mm = (bb.maxPoint.y - bb.minPoint.y) * 10.0
    dz_mm = (bb.maxPoint.z - bb.minPoint.z) * 10.0
    vol_cm3 = body.volume
    # %20 dolgu + 3-4 duvar kabuk icin yaklasik ampirik oran (~%45 dolu eşdeğeri)
    est_g_20 = vol_cm3 * 0.45 * 1.24
    est_g_100 = vol_cm3 * 1.24
    print(f"  Boyut (X x Y x Z): {dx_mm:.2f} x {dy_mm:.2f} x {dz_mm:.2f} mm")
    print(
        f"  Hacim: {vol_cm3:.2f} cm^3 | Tahmini PLA Kutle: "
        f"~{est_g_20:.1f} g (%20 dolgu) - {est_g_100:.1f} g (%100)"
    )

    min_z_cm = bb.minPoint.z
    bed_area_mm2 = 0.0
    bottom_chamfer_count = 0
    overhang_area_mm2 = 0.0
    bridge_area_mm2 = 0.0
    warnings = []
    criticals = []

    for i in range(body.faces.count):
        face = body.faces.item(i)
        area_mm2 = face.area * 100.0
        pt = face.pointOnFace
        ok, normal = face.evaluator.getNormalAtPoint(pt)
        if not ok:
            continue
        normal.normalize()
        geom = face.geometry

        # Z_min tabla temasi ve alt 45 derece fil ayagi pahi kontrolu
        if geom.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType:
            f_bb = face.boundingBox
            if normal.z < -0.98 and abs(f_bb.minPoint.z - min_z_cm) < 0.015:
                bed_area_mm2 += area_mm2
            elif -0.80 < normal.z < -0.60 and abs(f_bb.minPoint.z - min_z_cm) < 0.15:
                bottom_chamfer_count += 1
            elif normal.z < -0.96 and abs(f_bb.minPoint.z - min_z_cm) >= 0.015:
                bridge_area_mm2 += area_mm2
                overhang_area_mm2 += area_mm2
            elif normal.z < OVERHANG_NZ and abs(f_bb.minPoint.z - min_z_cm) >= 0.015:
                overhang_area_mm2 += area_mm2
        elif face.boundingBox.minPoint.z > min_z_cm + 0.02:
            overhang_area_mm2 += area_mm2 * curved_overhang_fraction(face)

        # Ic silindirik delik kontrolu
        if geom.surfaceType == adsk.core.SurfaceTypes.CylinderSurfaceType:
            cyl = adsk.core.Cylinder.cast(geom)
            if cyl is not None:
                v = cyl.origin.vectorTo(pt)
                proj = cyl.axis.copy()
                proj.scaleBy(v.dotProduct(cyl.axis))
                r_vec = v.copy()
                r_vec.subtract(proj)
                is_inner_hole = r_vec.dotProduct(normal) < 0.0
                if is_inner_hole:
                    dia_mm = cyl.radius * 2.0 * 10.0
                    is_vertical = abs(cyl.axis.z) > 0.95
                    is_horizontal = abs(cyl.axis.z) < 0.15
                    orient = "DIKEY(Z)" if is_vertical else ("YATAY(XY)" if is_horizontal else "EGIK")

                    for nom in NOMINAL_METRIC_HOLES_MM:
                        if abs(dia_mm - nom) <= 0.03:
                            warnings.append(
                                f"{orient} delik Ø{dia_mm:.2f} mm tam nominal M{nom:g} capinda; "
                                "FDM daralmasi icin serbest gecis (+0.30..0.50 mm) veya insert/dis payi eklenmemis olabilir."
                            )
                    if is_horizontal and dia_mm > 6.0:
                        warnings.append(
                            f"YATAY delik Ø{dia_mm:.2f} mm > 6.0 mm: dairesel tepe sarkmasini onlemek icin "
                            "45 derece damla (teardrop) profili onerilir."
                        )

    print(f"  Tabla Temas Alani (Z_min={min_z_cm * 10.0:.2f} mm): {bed_area_mm2:.1f} mm^2")
    if bed_area_mm2 < 25.0:
        criticals.append(
            f"Tabla temas alani cok kucuk ({bed_area_mm2:.1f} mm^2)! Parca baskida kalkabilir; "
            "baski yonunu degistirin veya Brim ekleyin."
        )
    if bottom_chamfer_count == 0 and bed_area_mm2 >= 25.0:
        warnings.append("Z_min taban kenarlarinda 45 derece fil ayagi (elephant-foot) pahi gorunmedi.")

    print(
        f"  >45 deg Cikinti Alani: {overhang_area_mm2:.1f} mm^2 | "
        f"Yatay Kopru/Tavan Alani: {bridge_area_mm2:.1f} mm^2"
    )
    if overhang_area_mm2 > 150.0:
        warnings.append(
            f"Yuksek >45 derece cikinti alani ({overhang_area_mm2:.1f} mm^2): destek gerekebilir "
            "veya parca baski yonu/pahlarla iyilestirilebilir."
        )

    for c in criticals:
        print("  [KRITIK]", c)
    # Bir delik genelde 2 yarim silindir yuzden olusur; ayni uyariyi tekrar basma
    for w in dict.fromkeys(warnings):
        print("  [UYARI]", w)
    if not criticals and not warnings:
        print("  [OK] Temel FDM geometri taramasi temiz.")


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    root_comp = design.rootComponent
    bodies, ref_bodies = collect_target_bodies(root_comp)

    # Mesh gövde kontrolü
    mesh_count = root_comp.meshBodies.count
    for occ in root_comp.allOccurrences:
        mesh_count += occ.component.meshBodies.count

    print(
        f"Analiz Basladi | BRep Govde: {len(bodies)} | "
        f"Reference_BOM: {len(ref_bodies)} | Mesh Govde: {mesh_count}"
    )
    if mesh_count > 0:
        print(
            "  [BILGI] Tasarimda Mesh (STL/OBJ) govdeler var; detayli delik/cikinti analizi icin "
            "Mesh -> Convert Mesh (BRep) veya yerel `tests/sample_stl_audit.py` kullanilabilir."
        )

    for owner_name, body in bodies:
        analyze_body_fdm(owner_name, body)

    # Coklu govde cakisma + sifir-bosluklu temas (0.00 mm clearance) kontrolu
    all_solid = adsk.core.ObjectCollection.create()
    for _, b in bodies:
        if b.isSolid:
            all_solid.add(b)
    for _, rb in ref_bodies:
        if rb.isSolid:
            all_solid.add(rb)

    if all_solid.count >= 2:
        in_strict = design.createInterferenceInput(all_solid)
        in_strict.areCoincidentFacesIncluded = False
        res_strict = design.analyzeInterference(in_strict)

        in_touch = design.createInterferenceInput(all_solid)
        in_touch.areCoincidentFacesIncluded = True
        res_touch = design.analyzeInterference(in_touch)

        print(
            f"\n=== MONTAJ CAKISMA & TOLERANS TARAMASI ===\n"
            f"  Hacimsel Cakisma: {res_strict.count} | "
            f"Sifir-Bosluklu Temas Dahil Toplam: {res_touch.count}"
        )
        for k in range(res_strict.count):
            r = res_strict.item(k)
            print(
                f"  [KRITIK CAKISMA] {r.entityOne.parentComponent.name}:{r.entityOne.name}"
                f" <-> {r.entityTwo.parentComponent.name}:{r.entityTwo.name}"
                f" ({r.interferenceBody.volume * 1000.0:.2f} mm^3)"
            )
        if res_touch.count > res_strict.count:
            print(
                "  [UYARI] 0.00 mm sifir-bosluklu temas yuzeyleri tespit edildi! "
                "Gecme parcalarda FDM icin en az 0.20-0.25 mm fit_slip birakildigindan emin olun."
            )
