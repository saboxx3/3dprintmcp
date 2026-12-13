"""Fusion 360 MCP Modele Özel Kesit Test Kuponu (Fit Coupon) Üretici Şablonu.

Ana montajdaki bileşenlere DOKUNMADAN, belirlenen 3B kutu bölgesini (mm)
`TemporaryBRepManager` Intersection ile kesip çıkarır, Z=0 baskı yönüne
yatırır ve STL/3MF test baskısı olarak dışa aktarır.
- Hata yutan try/except içermez.
- Kişisel sabit kullanıcı yolu içermez.
"""

import os
import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Kupon Ayarlari ---
EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "3dprint_exports")
PROJECT_NAME = "Project"
PLATE_GAP_MM = 12.0

# Her kupon tanimi:
#   name: Cikti dosya eki
#   component: Kesilecek ana bilesen adi (veya "*" ile tum yazdirilabilir govdeler)
#   box_min_mm / box_max_mm: Montaj koordinatinda (mm) kesilecek 3B hacim
#   down_normal: Tablaya oturacak yuzeyin mevcut montajdaki dis normali
COUPONS = [
    {
        "name": "Corner_Fit_Base",
        "component": "Enclosure_Base",
        "box_min_mm": (-5.0, -5.0, -2.0),
        "box_max_mm": (30.0, 30.0, 20.0),
        "down_normal": (0.0, 0.0, -1.0),
    },
    # LID_CORNER_FIT icin ayni kose kutusunu kapak icin de ekleyin (kapak ters basilir):
    # {
    #     "name": "Corner_Fit_Lid",
    #     "component": "Enclosure_Lid",
    #     "box_min_mm": (-5.0, -5.0, 12.0),
    #     "box_max_mm": (30.0, 30.0, 40.0),
    #     "down_normal": (0.0, 0.0, 1.0),
    # },
]


def find_fallback_axis(from_vec: adsk.core.Vector3D) -> adsk.core.Vector3D:
    """180 derece donusler icin from_vec'e dik birim eksen bulur."""
    candidate = adsk.core.Vector3D.create(1.0, 0.0, 0.0)
    if abs(from_vec.dotProduct(candidate)) > 0.99:
        candidate = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
    axis = from_vec.crossProduct(candidate)
    axis.normalize()
    return axis


def make_box_brep_mm(
    temp_brep: adsk.fusion.TemporaryBRepManager,
    bmin: tuple,
    bmax: tuple,
) -> adsk.fusion.BRepBody:
    """Verilen mm sinirlarina gore gecici dikdortgen prizma BRepBody uretir."""
    lx_cm = (bmax[0] - bmin[0]) / 10.0
    wy_cm = (bmax[1] - bmin[1]) / 10.0
    hz_cm = (bmax[2] - bmin[2]) / 10.0
    cx_cm = ((bmin[0] + bmax[0]) * 0.5) / 10.0
    cy_cm = ((bmin[1] + bmax[1]) * 0.5) / 10.0
    cz_cm = ((bmin[2] + bmax[2]) * 0.5) / 10.0

    obb = adsk.core.OrientedBoundingBox3D.create(
        adsk.core.Point3D.create(cx_cm, cy_cm, cz_cm),
        adsk.core.Vector3D.create(1.0, 0.0, 0.0),
        adsk.core.Vector3D.create(0.0, 1.0, 0.0),
        lx_cm,
        wy_cm,
        hz_cm,
    )
    return temp_brep.createBox(obb)


def get_or_replace_coupon_component(
    root_comp: adsk.fusion.Component,
    name: str = "Test_Coupons_Export",
) -> adsk.fusion.Occurrence:
    """Onceki Test_Coupons_Export varsa temizleyip yeniden olusturur."""
    for i in range(root_comp.occurrences.count - 1, -1, -1):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == name:
            occ.deleteMe()
    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ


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


def find_component_bodies(root_comp: adsk.fusion.Component, comp_filter: str):
    """Hedef bilesen adina gore yazdirilabilir kati govdeleri toplar."""
    found = []
    for occ in root_comp.allOccurrences:
        if path_has_prefix(occ, EXCLUDED_PREFIXES):
            continue
        cname = occ.component.name
        if comp_filter != "*" and cname != comp_filter:
            continue
        for j in range(occ.bRepBodies.count):
            b = occ.bRepBodies.item(j)
            if b.isSolid and b.isVisible:
                found.append((cname, b))
    return found


def validate_coupons() -> None:
    """Kupon tanimlarini modele dokunmadan once dogrular (hizli hata)."""
    seen = set()
    for spec in COUPONS:
        for key in ("name", "component", "box_min_mm", "box_max_mm"):
            if key not in spec:
                raise ValueError(f"Kupon tanimında '{key}' eksik: {spec}")
        if spec["name"] in seen:
            raise ValueError(f"Kupon adi tekrarli: {spec['name']}")
        seen.add(spec["name"])
        lo, hi = spec["box_min_mm"], spec["box_max_mm"]
        if any(h - l <= 0.0 for l, h in zip(lo, hi)):
            raise ValueError(f"{spec['name']}: box_max_mm her eksende box_min_mm'den buyuk olmali.")
        if max(h - l for l, h in zip(lo, hi)) > 80.0:
            print(
                f"[UYARI] {spec['name']} kesim kutusu 80 mm'den buyuk; "
                "10-15 dk hedefini asabilir. Kutuyu daraltin."
            )


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    validate_coupons()
    os.makedirs(EXPORT_DIR, exist_ok=True)
    root_comp = design.rootComponent
    temp_brep = adsk.fusion.TemporaryBRepManager.get()
    export_mgr = design.exportManager

    coupon_occ = get_or_replace_coupon_component(root_comp, "Test_Coupons_Export")
    coupon_comp = coupon_occ.component
    base_feat = coupon_comp.features.baseFeatures.add()
    base_feat.startEdit()

    target_down = adsk.core.Vector3D.create(0.0, 0.0, -1.0)
    cursor_x_cm = 0.0
    gap_cm = PLATE_GAP_MM / 10.0
    exported_bodies = []

    for spec in COUPONS:
        src_list = find_component_bodies(root_comp, spec["component"])
        if not src_list:
            print(f"[ATLANDI] '{spec['component']}' altinda kati govde bulunamadi.")
            continue

        for idx, (cname, src_body) in enumerate(src_list):
            cloned = temp_brep.copy(src_body)
            cutter = make_box_brep_mm(temp_brep, spec["box_min_mm"], spec["box_max_mm"])
            ok = temp_brep.booleanOperation(
                cloned, cutter, adsk.fusion.BooleanTypes.IntersectionBooleanType
            )
            if not ok or cloned.faces.count == 0 or cloned.volume < 1e-5:
                print(f"[BOS KESIT] {spec['name']} ({cname}) kutu ile kesismedi.")
                continue

            nx, ny, nz = spec.get("down_normal", (0.0, 0.0, -1.0))
            from_vec = adsk.core.Vector3D.create(nx, ny, nz)
            from_vec.normalize()
            rot_mat = adsk.core.Matrix3D.create()
            if abs(from_vec.dotProduct(target_down) - 1.0) > 1e-6:
                rot_mat.setToRotateTo(from_vec, target_down, find_fallback_axis(from_vec))
            temp_brep.transform(cloned, rot_mat)

            bb = cloned.boundingBox
            trans_mat = adsk.core.Matrix3D.create()
            trans_mat.translation = adsk.core.Vector3D.create(
                cursor_x_cm - bb.minPoint.x,
                -bb.minPoint.y,
                -bb.minPoint.z,
            )
            temp_brep.transform(cloned, trans_mat)

            new_bb = cloned.boundingBox
            dx_cm = new_bb.maxPoint.x - new_bb.minPoint.x
            dy_cm = new_bb.maxPoint.y - new_bb.minPoint.y
            dz_cm = new_bb.maxPoint.z - new_bb.minPoint.z
            cursor_x_cm += dx_cm + gap_cm

            added = coupon_comp.bRepBodies.add(cloned, base_feat)
            suffix = "" if len(src_list) == 1 else f"_{idx+1}"
            added.name = f"{spec['name']}{suffix}_TEST"
            exported_bodies.append((added, dx_cm * 10.0, dy_cm * 10.0, dz_cm * 10.0))

    base_feat.finishEdit()

    for body_obj, dx_mm, dy_mm, dz_mm in exported_bodies:
        stl_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{body_obj.name}.stl")
        stl_opts = export_mgr.createSTLExportOptions(body_obj, stl_path)
        stl_opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        stl_opts.isBinaryFormat = True
        export_mgr.execute(stl_opts)
        print(
            f"TEST COUPON STL: {stl_path} | Boyut: {dx_mm:.1f} x {dy_mm:.1f} x {dz_mm:.1f} mm"
        )

        if hasattr(export_mgr, "createC3MFExportOptions"):
            mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{body_obj.name}.3mf")
            mf_opts = export_mgr.createC3MFExportOptions(body_obj, mf_path)
            export_mgr.execute(mf_opts)
            print(f"TEST COUPON 3MF: {mf_path}")

    if not exported_bodies:
        print("[UYARI] Hic kupon uretilmedi; component adlarini ve kutu koordinatlarini kontrol edin.")
    coupon_occ.isLightBulbOn = False
    print("Test_Coupons_Export hidden to preserve master assembly view.")
