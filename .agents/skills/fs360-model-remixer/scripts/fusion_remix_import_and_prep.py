"""Fusion 360 MCP Hazır Model İçe Aktarma, Birim Kontrolü ve Hizalama Şablonu.

Desteklenen uzantılar: .step, .stp, .stl, .3mf, .obj
1. Dosyayı içe aktarır, mm cinsinden dış boyutunu ve olası inch/metre birim
   uyuşmazlıklarını raporlar.
2. Orijinal gövdeyi gizli `Original_Reference` bileşeninde yedekler.
3. Çalışma kopyasını `Remix_Workspace` bileşenine alır; TÜM gövdeleri birlikte
   (göreli konumları bozmadan) Z_min = 0 ve X/Y merkez = (0, 0) olacak şekilde
   hizalar; üçgen sayısı uygunsa Mesh -> BRep dönüşümü yapar.
4. `remix_orig_x`, `remix_orig_y`, `remix_orig_z` User Parameters oluşturur
   (tüm gövdelerin birleşik zarfı).

Not: Hata yutan try/except içermez. `MeshConvertFeatureInput` ve
`meshTransformFeatures` imzalarını şüphede `fusion_mcp_read`
(`apiDocumentation`) ile doğrulayın.
"""

import os
import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
SOURCE_FILE = os.path.join(os.path.expanduser("~"), "Desktop", "input_model.stl")
MESH_UNITS = "mm"  # "mm" | "cm" | "m" | "in" -> STL/OBJ birimi biliniyorsa
CENTER_XY = True
GROUND_TO_Z0 = True
AUTO_CONVERT_FACETED_BREP = True
MAX_FACET_TRIANGLES = 20000
ALLOW_REIMPORT = False  # True: Remix_Workspace doluyken yine de ekle (kopya olusur!)
# False: acik belge remix disi baska bir tasarim iceriyorsa script hicbir sey degistirmeden DURUR.
ALLOW_NON_EMPTY_DOCUMENT = False
REMIX_COMPONENTS = ("Original_Reference", "Remix_Workspace", "Remix_Output_Export",
                    "Print_Plate_Export", "Test_Coupons_Export")


def foreign_content(design: adsk.fusion.Design) -> list:
    """Remix bilesenleri disindaki mevcut tasarim icerigini listeler (bos belgede [] doner)."""
    root = design.rootComponent
    found = []
    for i in range(root.occurrences.count):
        name = root.occurrences.item(i).component.name
        if name not in REMIX_COMPONENTS:
            found.append(f"bilesen '{name}'")
    if root.bRepBodies.count:
        found.append(f"{root.bRepBodies.count} kok govde")
    if root.meshBodies.count:
        found.append(f"{root.meshBodies.count} mesh govde")
    if root.sketches.count:
        found.append(f"{root.sketches.count} kok sketch")
    return found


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


def mesh_unit_enum(unit: str):
    units = {
        "mm": adsk.fusion.MeshUnits.MillimeterMeshUnit,
        "cm": adsk.fusion.MeshUnits.CentimeterMeshUnit,
        "m": adsk.fusion.MeshUnits.MeterMeshUnit,
        "in": adsk.fusion.MeshUnits.InchMeshUnit,
    }
    return units[unit]


def union_bbox(bodies: list):
    """Govde listesinin birlesik zarfini (cm) (min_xyz, max_xyz) olarak dondurur."""
    mins = [1e9, 1e9, 1e9]
    maxs = [-1e9, -1e9, -1e9]
    for b in bodies:
        bb = b.boundingBox
        lo = (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z)
        hi = (bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)
        for k in range(3):
            mins[k] = min(mins[k], lo[k])
            maxs[k] = max(maxs[k], hi[k])
    return mins, maxs


def alignment_matrix(bodies: list) -> adsk.core.Matrix3D:
    """Tum govdeleri TEK BLOK halinde XY merkeze ve Z=0'a tasiyan matris."""
    mins, maxs = union_bbox(bodies)
    mat = adsk.core.Matrix3D.create()
    mat.translation = adsk.core.Vector3D.create(
        -0.5 * (mins[0] + maxs[0]) if CENTER_XY else 0.0,
        -0.5 * (mins[1] + maxs[1]) if CENTER_XY else 0.0,
        -mins[2] if GROUND_TO_Z0 else 0.0,
    )
    return mat


def move_bodies(comp: adsk.fusion.Component, bodies: list, mat: adsk.core.Matrix3D) -> None:
    """BRep veya Mesh govdeleri tek bir Move feature ile tasir."""
    col = adsk.core.ObjectCollection.create()
    for b in bodies:
        col.add(b)
    move_feats = comp.features.moveFeatures
    m_in = move_feats.createInput2(col)
    m_in.defineAsFreeMove(mat)
    move_feats.add(m_in)


def report_and_store_size(design: adsk.fusion.Design, bodies: list, label: str) -> float:
    mins, maxs = union_bbox(bodies)
    sx, sy, sz = [(maxs[k] - mins[k]) * 10.0 for k in range(3)]
    print(f"{label} TOPLAM ZARF: {sx:.2f} x {sy:.2f} x {sz:.2f} mm ({len(bodies)} govde)")
    up = design.userParameters
    upsert_param(up, "remix_orig_x", sx, "Orijinal X boyutu (birlesik zarf)")
    upsert_param(up, "remix_orig_y", sy, "Orijinal Y boyutu (birlesik zarf)")
    upsert_param(up, "remix_orig_z", sz, "Orijinal Z boyutu (birlesik zarf)")
    largest = max(sx, sy, sz)
    if largest < 5.0:
        print(
            "  [UYARI - BIRIM] Boyut 5 mm altinda! Dosya inch (x25.4) veya metre (x1000) "
            "kaydedilmis olabilir. MESH_UNITS ayarini kullanicıyla teyit edip yeniden ice aktarin."
        )
    elif largest > 1000.0:
        print("  [UYARI - BIRIM] Boyut 1000 mm ustunde! Birim carpanini (cm/m) kontrol edin.")
    return largest


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    if not os.path.isfile(SOURCE_FILE):
        raise FileNotFoundError(f"Kaynak dosya bulunamadi: {SOURCE_FILE}")

    foreign = foreign_content(design)
    if foreign and not ALLOW_NON_EMPTY_DOCUMENT:
        raise RuntimeError(
            "DURDURULDU: Acik belge baska bir tasarim iceriyor (" + ", ".join(foreign) + "). "
            "Kullanicidan yeni bos bir Fusion belgesi acmasini isteyin; mevcut belgeye eklemeyi "
            "acikca isterse ALLOW_NON_EMPTY_DOCUMENT = True yapin."
        )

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

    already = work_comp.bRepBodies.count + work_comp.meshBodies.count
    if already > 0 and not ALLOW_REIMPORT:
        raise RuntimeError(
            f"Remix_Workspace zaten {already} govde iceriyor. Ayni dosyayi ikinci kez "
            "ice aktarmamak icin durduruldu; once temizleyin veya ALLOW_REIMPORT = True yapin."
        )

    ext = os.path.splitext(SOURCE_FILE)[1].lower()
    import_mgr = app.importManager
    temp_brep = adsk.fusion.TemporaryBRepManager.get()

    if ext in (".step", ".stp"):
        stp_opts = import_mgr.createSTEPImportOptions(SOURCE_FILE)
        import_mgr.importToTarget(stp_opts, work_comp)

        work_bodies = [work_comp.bRepBodies.item(i) for i in range(work_comp.bRepBodies.count)]
        if not work_bodies:
            raise RuntimeError("STEP icinden Remix_Workspace'e BRep govde gelmedi (alt bilesenlere gitmis olabilir).")
        move_bodies(work_comp, work_bodies, alignment_matrix(work_bodies))

        # Hizalanmis halin yedegi (karsilastirma icin ayni koordinatta)
        base_feat = ref_comp.features.baseFeatures.add()
        base_feat.startEdit()
        for b in work_bodies:
            ref_comp.bRepBodies.add(temp_brep.copy(b), base_feat)
        base_feat.finishEdit()
        ref_occ.isLightBulbOn = False

        for b in work_bodies:
            bb = b.boundingBox
            print(
                f"IMPORTED BREP '{b.name}': "
                f"{(bb.maxPoint.x - bb.minPoint.x) * 10.0:.2f} x "
                f"{(bb.maxPoint.y - bb.minPoint.y) * 10.0:.2f} x "
                f"{(bb.maxPoint.z - bb.minPoint.z) * 10.0:.2f} mm"
            )
        report_and_store_size(design, work_bodies, "STEP")
        return

    if ext in (".stl", ".3mf", ".obj"):
        units = mesh_unit_enum(MESH_UNITS)

        # Parametrik tasarimda mesh govdeleri bir BaseFeature icine eklenmelidir
        ref_base = ref_comp.features.baseFeatures.add()
        ref_base.startEdit()
        ref_comp.meshBodies.add(SOURCE_FILE, units, ref_base)
        ref_base.finishEdit()
        ref_occ.isLightBulbOn = False

        work_base = work_comp.features.baseFeatures.add()
        work_base.startEdit()
        work_meshes = work_comp.meshBodies.add(SOURCE_FILE, units, work_base)
        work_base.finishEdit()
        print(f"IMPORTED MESH COUNT: {work_meshes.count}")

        meshes = [work_meshes.item(i) for i in range(work_meshes.count)]
        if not meshes:
            raise RuntimeError("Mesh ice aktarilamadi.")

        # Referans yedegi de ayni matrisle hizala ki karsilastirma birebir olsun
        mat = alignment_matrix(meshes)
        move_bodies(work_comp, meshes, mat)
        ref_meshes = [ref_comp.meshBodies.item(i) for i in range(ref_comp.meshBodies.count)]
        move_bodies(ref_comp, ref_meshes, mat)

        report_and_store_size(design, meshes, "MESH")

        for idx, mb in enumerate(meshes):
            tri_count = mb.displayMesh.triangleCount if mb.displayMesh is not None else -1
            print(f"  MESH #{idx+1} '{mb.name}': Ucgen: {tri_count}")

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
