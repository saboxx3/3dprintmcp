"""Fusion 360 MCP Baskı Yönüne Yatırma & STL/3MF/STEP Dışa Aktarım Şablonu.

Ana montajdaki bileşenleri BOZMADAN:
1. Basılacak katı gövdeleri TemporaryBRepManager ile kopyalar.
2. Her gövdeyi belirtilen tabla temas normaline (-Z) döndürür ve Z=0'a oturtur.
3. Print_Plate_Export bileşeni içinde yan yana dizer.
4. Parça bazlı .stl, .3mf, tüm tabla .3mf ve ana montaj .step dosyalarını üretir.
5. Print_Plate_Export bileşenini gizler ki ana montaj temiz kalsın.

Not: `EXPORT_DIR`, `PROJECT_NAME` ve `PART_DOWN_NORMALS` değişkenlerini
projeye göre güncelleyip çalıştırın. Hata yutan try/except içermez.
"""

import os
import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "3dprint_exports")
PROJECT_NAME = "Project"
PLATE_GAP_MM = 15.0
SHRINK_SCALE = 1.0  # Nominal icin 1.0; yalnizca istenirse ABS/ASA icin orn. 1.006

# Bilesen adina gore tablaya oturacak yuzeyin MEVCUT dis normali (montaj koordinatinda):
# Ornek: Kapak ters basilicaksa ust yuzeyi +Z'ye bakiyordur -> (0, 0, 1) yazilir,
# script bu normali (0, 0, -1)'e cevirerek kapagi bas asagi tablaya yatirir!
PART_DOWN_NORMALS = {
    "Enclosure_Base": (0.0, 0.0, -1.0),
    "Enclosure_Lid": (0.0, 0.0, 1.0),
}


def find_fallback_axis(from_vec: adsk.core.Vector3D) -> adsk.core.Vector3D:
    """180 derece donusler icin from_vec'e dik bir eksen secer."""
    candidate = adsk.core.Vector3D.create(1.0, 0.0, 0.0)
    if abs(from_vec.dotProduct(candidate)) > 0.99:
        candidate = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
    axis = from_vec.crossProduct(candidate)
    axis.normalize()
    return axis


def get_or_replace_plate_component(
    root_comp: adsk.fusion.Component,
    name: str = "Print_Plate_Export",
) -> adsk.fusion.Occurrence:
    """Eski Print_Plate_Export varsa siler ve temiz yeni bilesen olusturur."""
    for i in range(root_comp.occurrences.count - 1, -1, -1):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == name:
            occ.deleteMe()
    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ


def collect_printable_bodies(root_comp: adsk.fusion.Component):
    """Reference_BOM ve Print_Plate_Export haric katı govdeleri toplar."""
    items = []
    for occ in root_comp.allOccurrences:
        cname = occ.component.name
        if cname.startswith("Reference_BOM") or cname.startswith("Print_Plate_Export"):
            continue
        for j in range(occ.bRepBodies.count):
            body = occ.bRepBodies.item(j)
            if body.isSolid:
                items.append((cname, body))
    return items


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    os.makedirs(EXPORT_DIR, exist_ok=True)
    root_comp = design.rootComponent
    export_mgr = design.exportManager
    temp_brep = adsk.fusion.TemporaryBRepManager.get()

    # 1) Ana montajin STEP ciktisi (Reference_BOM gizliyse/dahil durumuna gore root)
    step_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_Assembly.step")
    step_opts = export_mgr.createSTEPExportOptions(step_path, root_comp)
    export_mgr.execute(step_opts)
    print(f"EXPORTED STEP: {step_path}")

    # 2) Baskı yonu icin Print_Plate_Export bilesenini hazirla
    printable = collect_printable_bodies(root_comp)
    if not printable:
        raise RuntimeError("Yazdirilabilir kati govde bulunamadi.")

    plate_occ = get_or_replace_plate_component(root_comp, "Print_Plate_Export")
    plate_comp = plate_occ.component
    base_feat = plate_comp.features.baseFeatures.add()
    base_feat.startEdit()

    target_down = adsk.core.Vector3D.create(0.0, 0.0, -1.0)
    cursor_x_cm = 0.0
    gap_cm = PLATE_GAP_MM / 10.0

    created_bodies = []
    for cname, src_body in printable:
        cloned = temp_brep.copy(src_body)
        nx, ny, nz = PART_DOWN_NORMALS.get(cname, (0.0, 0.0, -1.0))
        from_vec = adsk.core.Vector3D.create(nx, ny, nz)
        from_vec.normalize()

        rot_mat = adsk.core.Matrix3D.create()
        if abs(from_vec.dotProduct(target_down) - 1.0) > 1e-6:
            axis = find_fallback_axis(from_vec)
            rot_mat.setToRotateTo(from_vec, target_down, axis)
        temp_brep.transform(cloned, rot_mat)

        if abs(SHRINK_SCALE - 1.0) > 1e-6:
            scale_mat = adsk.core.Matrix3D.create()
            scale_mat.setCell(0, 0, SHRINK_SCALE)
            scale_mat.setCell(1, 1, SHRINK_SCALE)
            scale_mat.setCell(2, 2, SHRINK_SCALE)
            temp_brep.transform(cloned, scale_mat)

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

        added_body = plate_comp.bRepBodies.add(cloned, base_feat)
        safe_name = f"{cname}_{src_body.name}".replace(" ", "_")
        added_body.name = f"{safe_name}_PRINT"
        created_bodies.append((added_body, dx_cm * 10.0, dy_cm * 10.0, dz_cm * 10.0))

    base_feat.finishEdit()

    # 3) Parca bazli STL ve 3MF + Toplu 3MF dis aktarimi
    for body_obj, dx_mm, dy_mm, dz_mm in created_bodies:
        stl_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{body_obj.name}.stl")
        stl_opts = export_mgr.createSTLExportOptions(body_obj, stl_path)
        stl_opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        stl_opts.isBinaryFormat = True
        export_mgr.execute(stl_opts)
        print(
            f"EXPORTED STL: {stl_path} | Print Size: {dx_mm:.2f} x {dy_mm:.2f} x {dz_mm:.2f} mm"
        )

        if hasattr(export_mgr, "createC3MFExportOptions"):
            mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{body_obj.name}.3mf")
            mf_opts = export_mgr.createC3MFExportOptions(body_obj, mf_path)
            export_mgr.execute(mf_opts)
            print(f"EXPORTED 3MF: {mf_path}")

    if hasattr(export_mgr, "createC3MFExportOptions"):
        all_3mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_All_Plates_PRINT.3mf")
        all_opts = export_mgr.createC3MFExportOptions(plate_comp, all_3mf_path)
        export_mgr.execute(all_opts)
        print(f"EXPORTED ALL-PLATE 3MF: {all_3mf_path}")

    # 4) Ana montaj gorunumunu korumak icin Print_Plate_Export'u gizle
    plate_occ.isLightBulbOn = False
    print("Print_Plate_Export hidden to preserve master assembly view.")
