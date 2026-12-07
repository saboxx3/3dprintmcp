"""Fusion 360 MCP Hazır Model İçe Aktarma, Birim Kontrolü ve Hizalama Şablonu.

Desteklenen uzantılar: .step, .stp, .stl, .3mf, .obj
1. Dosyayı içe aktarır, mm cinsinden dış boyutunu ve olası inch/metre birim
   uyuşmazlıklarını raporlar.
2. Orijinal gövdeyi gizli `Original_Reference` bileşeninde yedekler.
3. Çalışma kopyasını `Remix_Workspace` bileşenine alır, Z_min = 0 ve
   X/Y merkez = (0, 0) olacak şekilde hizalar; üçgen sayısı uygunsa
   Mesh -> BRep dönüşüm durumunu raporlar.
4. `remix_orig_x`, `remix_orig_y`, `remix_orig_z` User Parameters oluşturur.

Not: Hata yutan try/except içermez.
"""

import os
import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
SOURCE_FILE = os.path.join(os.path.expanduser("~"), "Desktop", "input_model.stl")
CENTER_XY = True
GROUND_TO_Z0 = True
AUTO_CONVERT_FACETED_BREP = True
MAX_FACET_TRIANGLES = 20000


def ensure_component(root_comp: adsk.fusion.Component, name: str) -> adsk.fusion.Occurrence:
    """Verilen isimde alt bilesen yoksa olusturur, varsa dondurur."""
    for i in range(root_comp.occurrences.count):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == name:
            return occ
    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ


def upsert_param(
    user_params: adsk.fusion.UserParameters,
    name: str,
    val_mm: float,
    comment: str,
):
    """UserParameter gunceller veya olusturur."""
    expr = f"{val_mm:.3f} mm"
    existing = user_params.itemByName(name)
    if existing is not None:
        existing.expression = expr
        existing.comment = comment
        return existing
    return user_params.add(name, adsk.core.ValueInput.createByString(expr), "mm", comment)


def align_mesh_to_origin_z0(mesh_body: adsk.fusion.MeshBody):
    """MeshBody'yi XY merkezine ve Z=0 tabanina tasir."""
    bb = mesh_body.boundingBox
    dx = -0.5 * (bb.minPoint.x + bb.maxPoint.x) if CENTER_XY else 0.0
    dy = -0.5 * (bb.minPoint.y + bb.maxPoint.y) if CENTER_XY else 0.0
    dz = -bb.minPoint.z if GROUND_TO_Z0 else 0.0

    mat = adsk.core.Matrix3D.create()
    mat.translation = adsk.core.Vector3D.create(dx, dy, dz)
    mesh_feats = mesh_body.parentComponent.features.meshTransformFeatures
    if mesh_feats is not None:
        bodies_col = adsk.core.ObjectCollection.create()
        bodies_col.add(mesh_body)
        t_in = mesh_feats.createInput(bodies_col, mat)
        mesh_feats.add(t_in)


def align_brep_to_origin_z0(comp: adsk.fusion.Component, body: adsk.fusion.BRepBody):
    """BRepBody'yi XY merkezine ve Z=0 tabanina tasir."""
    bb = body.boundingBox
    dx = -0.5 * (bb.minPoint.x + bb.maxPoint.x) if CENTER_XY else 0.0
    dy = -0.5 * (bb.minPoint.y + bb.maxPoint.y) if CENTER_XY else 0.0
    dz = -bb.minPoint.z if GROUND_TO_Z0 else 0.0

    mat = adsk.core.Matrix3D.create()
    mat.translation = adsk.core.Vector3D.create(dx, dy, dz)
    bodies_col = adsk.core.ObjectCollection.create()
    bodies_col.add(body)
    move_feats = comp.features.moveFeatures
    m_in = move_feats.createInput2(bodies_col)
    m_in.defineAsFreeMove(mat)
    move_feats.add(m_in)


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    if not os.path.isfile(SOURCE_FILE):
        raise FileNotFoundError(f"Kaynak dosya bulunamadi: {SOURCE_FILE}")

    if design.designType != adsk.fusion.DesignTypes.ParametricDesignType:
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.fusionUnitsManager.distanceDisplayUnits = (
        adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    )

    root_comp = design.rootComponent
    ref_occ = ensure_component(root_comp, "Original_Reference")
    work_occ = ensure_component(root_comp, "Remix_Workspace")
    ref_comp = ref_occ.component
    work_comp = work_occ.component

    ext = os.path.splitext(SOURCE_FILE)[1].lower()
    import_mgr = app.importManager

    if ext in (".step", ".stp"):
        stp_opts = import_mgr.createSTEPImportOptions(SOURCE_FILE)
        import_mgr.importToTarget(stp_opts, work_comp)
        temp_brep = adsk.fusion.TemporaryBRepManager.get()
        base_feat = ref_comp.features.baseFeatures.add()
        base_feat.startEdit()
        for i in range(work_comp.bRepBodies.count):
            src_b = work_comp.bRepBodies.item(i)
            align_brep_to_origin_z0(work_comp, src_b)
            cloned = temp_brep.copy(src_b)
            ref_comp.bRepBodies.add(cloned, base_feat)
        base_feat.finishEdit()
        ref_occ.isLightBulbOn = False

        for i in range(work_comp.bRepBodies.count):
            b = work_comp.bRepBodies.item(i)
            bb = b.boundingBox
            sx = (bb.maxPoint.x - bb.minPoint.x) * 10.0
            sy = (bb.maxPoint.y - bb.minPoint.y) * 10.0
            sz = (bb.maxPoint.z - bb.minPoint.z) * 10.0
            print(f"IMPORTED BREP '{b.name}': {sx:.2f} x {sy:.2f} x {sz:.2f} mm")
            if i == 0:
                upsert_param(design.userParameters, "remix_orig_x", sx, "Orijinal X boyutu")
                upsert_param(design.userParameters, "remix_orig_y", sy, "Orijinal Y boyutu")
                upsert_param(design.userParameters, "remix_orig_z", sz, "Orijinal Z boyutu")
        return

    if ext in (".stl", ".3mf", ".obj"):
        # Once referans yedek, sonra calisma kopyasi ekle
        ref_meshes = ref_comp.meshBodies.add(
            SOURCE_FILE, adsk.fusion.MeshUnits.MillimeterMeshUnit
        )
        _ = ref_meshes
        ref_occ.isLightBulbOn = False

        work_meshes = work_comp.meshBodies.add(
            SOURCE_FILE, adsk.fusion.MeshUnits.MillimeterMeshUnit
        )
        print(f"IMPORTED MESH COUNT: {work_meshes.count}")

        for idx in range(work_meshes.count):
            mb = work_meshes.item(idx)
            align_mesh_to_origin_z0(mb)
            bb = mb.boundingBox
            sx = (bb.maxPoint.x - bb.minPoint.x) * 10.0
            sy = (bb.maxPoint.y - bb.minPoint.y) * 10.0
            sz = (bb.maxPoint.z - bb.minPoint.z) * 10.0
            tri_count = mb.displayMesh.triangleCount if mb.displayMesh is not None else -1
            print(
                f"  MESH #{idx+1} '{mb.name}': {sx:.2f} x {sy:.2f} x {sz:.2f} mm | "
                f"Ucgen: {tri_count}"
            )
            if max(sx, sy, sz) < 5.0:
                print(
                    "  [UYARI - BIRIM] Boyut 5 mm altinda! Dosya inch/metre kaydedilmis "
                    "olabilir (25.4x olcek kontrolu yapin)."
                )
            elif max(sx, sy, sz) > 1000.0:
                print("  [UYARI - BIRIM] Boyut 1000 mm ustunde! Birim carpanini kontrol edin.")

            if idx == 0:
                upsert_param(design.userParameters, "remix_orig_x", sx, "Orijinal X boyutu")
                upsert_param(design.userParameters, "remix_orig_y", sy, "Orijinal Y boyutu")
                upsert_param(design.userParameters, "remix_orig_z", sz, "Orijinal Z boyutu")

            if AUTO_CONVERT_FACETED_BREP and 0 < tri_count <= MAX_FACET_TRIANGLES:
                conv_feats = work_comp.features.meshConvertFeatures
                m_col = adsk.core.ObjectCollection.create()
                m_col.add(mb)
                c_in = conv_feats.createInput(m_col)
                c_in.meshConvertMethodType = (
                    adsk.fusion.MeshConvertMethodTypes.FacetedMeshConvertMethodType
                )
                conv_feats.add(c_in)
                print(f"  CONVERTED TO FACETED BREP: '{mb.name}'")
            elif tri_count > MAX_FACET_TRIANGLES:
                print(
                    f"  [BILGI] Ucgen sayisi > {MAX_FACET_TRIANGLES}: MeshReduce uygulayin "
                    "veya eklenti BRep govdesini ayri cizip cok govdeli 3MF birlestirin."
                )
        return

    raise ValueError(f"Desteklenmeyen dosya uzantisi: {ext}")
