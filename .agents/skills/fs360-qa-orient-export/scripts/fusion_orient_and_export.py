"""Fusion 360 MCP Baskı Yönüne Yatırma & STL/3MF/STEP Dışa Aktarım Şablonu.

Ana montajdaki bileşenleri BOZMADAN:
1. Eski Print_Plate_Export'u siler, ardından temiz ana montajın STEP çıktısını alır.
2. Basılacak katı gövdeleri TemporaryBRepManager ile kopyalar.
3. Her gövdeyi belirtilen tabla temas normaline (-Z) döndürür ve Z=0'a oturtur.
4. Print_Plate_Export bileşeni içinde yan yana dizer, tabla sınırını kontrol eder.
5. Parça bazlı .stl, .3mf ve tüm tabla .3mf dosyalarını üretir.
6. Print_Plate_Export bileşenini gizler ki ana montaj temiz kalsın.

Not: `EXPORT_DIR`, `PROJECT_NAME`, `BED_SIZE_MM` ve `PART_DOWN_NORMALS`
değişkenlerini projeye göre güncelleyip çalıştırın. Hata yutan try/except içermez.
"""

import os
import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "3dprint_exports")
PROJECT_NAME = "Project"
PLATE_GAP_MM = 15.0
BED_SIZE_MM = (220.0, 220.0, 250.0)  # Yazici tabla X, Y, Z sinirlari
SHRINK_SCALE = 1.0  # Nominal icin 1.0; yalnizca istenirse ABS/ASA icin orn. 1.006
SKIP_HIDDEN_BODIES = True  # Gizli yardimci/insaat govdelerini disa aktarma
EXPORT_STEP = True

# Bilesen adina gore tablaya oturacak yuzeyin MEVCUT dis normali (montaj koordinatinda):
# Ornek: Kapak ters basilacaksa ust yuzeyi +Z'ye bakiyordur -> (0, 0, 1) yazilir,
# script bu normali (0, 0, -1)'e cevirerek kapagi bas asagi tablaya yatirir!
PART_DOWN_NORMALS = {
    "Enclosure_Base": (0.0, 0.0, -1.0),
    "Enclosure_Lid": (0.0, 0.0, 1.0),
}

PLATE_COMP_NAME = "Print_Plate_Export"
# Bu onekle baslayan bilesenler (ve ALT bilesenleri) baski parcasi sayilmaz.
EXCLUDED_PREFIXES = (
    "Reference_BOM",
    "Original_Reference",
    "Print_Plate_Export",
    "Test_Coupons_Export",
    "Remix_Output_Export",
    "Maker_FDM_Fit_Gauge",
)


def path_has_prefix(occ: adsk.fusion.Occurrence, prefixes: tuple) -> bool:
    """Occurrence veya herhangi bir ust bileseni verilen onekle basliyorsa True.

    fullPathName bicimi: "Reference_BOM:1+RPi_4B:1" -> her segment kontrol edilir,
    boylece Reference_BOM altindaki ic ice parcalar da yakalanir.
    """
    for seg in occ.fullPathName.split("+"):
        if seg.startswith(prefixes):
            return True
    return False


def find_fallback_axis(from_vec: adsk.core.Vector3D) -> adsk.core.Vector3D:
    """180 derece donusler icin from_vec'e dik bir eksen secer."""
    candidate = adsk.core.Vector3D.create(1.0, 0.0, 0.0)
    if abs(from_vec.dotProduct(candidate)) > 0.99:
        candidate = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
    axis = from_vec.crossProduct(candidate)
    axis.normalize()
    return axis


def delete_components_named(root_comp: adsk.fusion.Component, name: str) -> None:
    """Root altindaki verilen isimli tum occurrence'lari siler."""
    for i in range(root_comp.occurrences.count - 1, -1, -1):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == name:
            occ.deleteMe()


def collect_printable_bodies(root_comp: adsk.fusion.Component):
    """Haric tutulan bilesenler disindaki kati govdeleri (root dahil) toplar."""
    items = []
    skipped_hidden = []

    def consider(owner: str, body: adsk.fusion.BRepBody):
        if not body.isSolid:
            return
        if SKIP_HIDDEN_BODIES and not body.isVisible:
            skipped_hidden.append(f"{owner}:{body.name}")
            return
        items.append((owner, body))

    for j in range(root_comp.bRepBodies.count):
        consider(root_comp.name, root_comp.bRepBodies.item(j))

    for occ in root_comp.allOccurrences:
        if path_has_prefix(occ, EXCLUDED_PREFIXES):
            continue
        for j in range(occ.bRepBodies.count):
            consider(occ.component.name, occ.bRepBodies.item(j))

    for s in skipped_hidden:
        print(f"SKIPPED HIDDEN BODY: {s}")
    return items


def safe_file_token(text: str) -> str:
    keep = []
    for ch in text:
        keep.append(ch if (ch.isalnum() or ch in "-_") else "_")
    return "".join(keep)


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    os.makedirs(EXPORT_DIR, exist_ok=True)
    root_comp = design.rootComponent
    export_mgr = design.exportManager
    temp_brep = adsk.fusion.TemporaryBRepManager.get()

    # 0) Eski tabla bilesenini STEP'ten ONCE sil (aksi halde STEP'e eski kopyalar girer)
    delete_components_named(root_comp, PLATE_COMP_NAME)

    # 1) Ana montajin STEP ciktisi (Reference_BOM montaj referansi olarak dahil)
    if EXPORT_STEP:
        step_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_Assembly.step")
        step_opts = export_mgr.createSTEPExportOptions(step_path, root_comp)
        export_mgr.execute(step_opts)
        print(f"EXPORTED STEP: {step_path}")

    # 2) Baski yonu icin Print_Plate_Export bilesenini hazirla
    printable = collect_printable_bodies(root_comp)
    if not printable:
        raise RuntimeError("Yazdirilabilir kati govde bulunamadi.")

    plate_occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    plate_comp = plate_occ.component
    plate_comp.name = PLATE_COMP_NAME
    base_feat = plate_comp.features.baseFeatures.add()
    base_feat.startEdit()

    target_down = adsk.core.Vector3D.create(0.0, 0.0, -1.0)
    cursor_x_cm = 0.0
    gap_cm = PLATE_GAP_MM / 10.0

    used_names = {}
    created_bodies = []
    for cname, src_body in printable:
        cloned = temp_brep.copy(src_body)
        nx, ny, nz = PART_DOWN_NORMALS.get(cname, (0.0, 0.0, -1.0))
        from_vec = adsk.core.Vector3D.create(nx, ny, nz)
        from_vec.normalize()

        if abs(from_vec.dotProduct(target_down) - 1.0) > 1e-6:
            rot_mat = adsk.core.Matrix3D.create()
            rot_mat.setToRotateTo(from_vec, target_down, find_fallback_axis(from_vec))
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
        dx_mm = (new_bb.maxPoint.x - new_bb.minPoint.x) * 10.0
        dy_mm = (new_bb.maxPoint.y - new_bb.minPoint.y) * 10.0
        dz_mm = (new_bb.maxPoint.z - new_bb.minPoint.z) * 10.0
        cursor_x_cm += dx_mm / 10.0 + gap_cm

        # Ayni bilesenin birden fazla occurrence'i dosya adini ezmesin
        base_name = safe_file_token(f"{cname}_{src_body.name}")
        used_names[base_name] = used_names.get(base_name, 0) + 1
        if used_names[base_name] > 1:
            base_name = f"{base_name}_{used_names[base_name]}"

        added_body = plate_comp.bRepBodies.add(cloned, base_feat)
        added_body.name = f"{base_name}_PRINT"
        created_bodies.append((added_body, dx_mm, dy_mm, dz_mm))

    base_feat.finishEdit()

    # 3) Tabla siniri kontrolu (baski yonune yatirilmis gercek olculerle)
    bed_x, bed_y, bed_z = BED_SIZE_MM
    for body_obj, dx_mm, dy_mm, dz_mm in created_bodies:
        fits_xy = (dx_mm <= bed_x and dy_mm <= bed_y) or (dx_mm <= bed_y and dy_mm <= bed_x)
        if not fits_xy or dz_mm > bed_z:
            print(
                f"[KRITIK] {body_obj.name} tablaya sigmiyor: {dx_mm:.1f} x {dy_mm:.1f} x {dz_mm:.1f} mm "
                f"> {bed_x:.0f} x {bed_y:.0f} x {bed_z:.0f} mm. fs360-model-remixer "
                "SPLIT_WITH_DOWELS ile bolun veya baski yonunu degistirin."
            )

    # 4) Parca bazli STL ve 3MF + Toplu 3MF dis aktarimi
    has_3mf = hasattr(export_mgr, "createC3MFExportOptions")
    for body_obj, dx_mm, dy_mm, dz_mm in created_bodies:
        stl_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{body_obj.name}.stl")
        stl_opts = export_mgr.createSTLExportOptions(body_obj, stl_path)
        stl_opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        stl_opts.isBinaryFormat = True
        export_mgr.execute(stl_opts)
        print(
            f"EXPORTED STL: {stl_path} | Print Size: {dx_mm:.2f} x {dy_mm:.2f} x {dz_mm:.2f} mm"
        )

        if has_3mf:
            mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{body_obj.name}.3mf")
            mf_opts = export_mgr.createC3MFExportOptions(body_obj, mf_path)
            export_mgr.execute(mf_opts)
            print(f"EXPORTED 3MF: {mf_path}")

    if has_3mf:
        all_3mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_All_Plates_PRINT.3mf")
        all_opts = export_mgr.createC3MFExportOptions(plate_comp, all_3mf_path)
        export_mgr.execute(all_opts)
        print(f"EXPORTED ALL-PLATE 3MF: {all_3mf_path}")
    else:
        print("[BILGI] Bu Fusion surumunde 3MF export API'si yok; yalnizca STL uretildi.")

    if abs(SHRINK_SCALE - 1.0) > 1e-6:
        print(
            f"[UYARI] Ciktilara x{SHRINK_SCALE:.4f} cekme payi gomuldu: "
            "Slicer'da TEKRAR olceklemeyin / Shrinkage Compensation acmayin!"
        )

    # 5) Ana montaj gorunumunu korumak icin Print_Plate_Export'u gizle
    plate_occ.isLightBulbOn = False
    print(f"{PLATE_COMP_NAME} hidden to preserve master assembly view.")
