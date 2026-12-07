"""Fusion 360 MCP Parametrik BRep Remix Operasyonları (Pimli Bölme & Deliksiz Uzatma).

İki operasyon modu sunar (`OPERATION_MODE`):
1. `"SPLIT_WITH_DOWELS"`:
   - `Remix_Workspace` içindeki katı gövdeyi `SPLIT_AXIS` ("X"|"Y"|"Z") ve
     `SPLIT_POS_MM` düzleminden iki yarıya böler.
   - Kesim yüzeyinde 2 adet hizalama pimi yuvası açar ve ayrı basılacak
     yatay düz-tabanlı (yuvarlanmayan) 2 adet `Dowel_Pin` üretir.
2. `"STRETCH_MIDDLE"`:
   - Gövdeyi deliksiz `SPLIT_POS_MM` düzleminden ayırır, pozitif yarıyı
     `+STRETCH_DELTA_MM` öteler ve kesim düzlemindeki ince dilimi uzatarak
     iki uçtaki montaj deliklerini elipsleştirmeden tek katı halinde birleştirir.

Sonuçları `Remix_Output_Export` bileşeninde Z=0'a oturtur ve STL/3MF dışa aktarır.
Not: Hata yutan try/except içermez.
"""

import os
import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Remix Parametreleri ---
EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "3dprint_exports")
PROJECT_NAME = "Remixed_Part"
OPERATION_MODE = "SPLIT_WITH_DOWELS"  # "SPLIT_WITH_DOWELS" veya "STRETCH_MIDDLE"
TARGET_COMPONENT = "Remix_Workspace"

SPLIT_AXIS = "X"          # "X", "Y" veya "Z"
SPLIT_POS_MM = 0.0        # Kesim duzlemi koordinati (mm)
STRETCH_DELTA_MM = 15.0   # STRETCH_MIDDLE icin uzatma miktari (mm)

DOWEL_DIA_MM = 4.0        # Pim nominal capi (mm)
DOWEL_HALF_DEPTH_MM = 6.5 # Her yaridaki yuva derinligi (mm)
FIT_SLIP_MM = 0.25        # FDM tek tarafli gecme boslugu (mm)
PLATE_GAP_MM = 14.0


def mm(val: float) -> float:
    """Milimetreyi santimetreye (cm) cevirir."""
    return float(val) / 10.0


def axis_index(axis_name: str) -> int:
    return {"X": 0, "Y": 1, "Z": 2}[axis_name.upper()]


def find_target_solid(root_comp: adsk.fusion.Component, comp_name: str) -> adsk.fusion.BRepBody:
    """Hedef bilesendeki ilk kati BRepBody'yi bulur."""
    for occ in root_comp.allOccurrences:
        if occ.component.name == comp_name:
            for i in range(occ.bRepBodies.count):
                b = occ.bRepBodies.item(i)
                if b.isSolid:
                    return b
    for i in range(root_comp.bRepBodies.count):
        b = root_comp.bRepBodies.item(i)
        if b.isSolid:
            return b
    raise RuntimeError(f"'{comp_name}' altinda kati BRepBody bulunamadi.")


def make_half_space_box(
    temp_brep: adsk.fusion.TemporaryBRepManager,
    axis_i: int,
    split_cm: float,
    positive_side: bool,
) -> adsk.fusion.BRepBody:
    """Kesim duzleminin bir tarafini kaplayan genis kutu uretir."""
    span = 200.0  # 2000 mm yarim genislik
    mins = [-span, -span, -span]
    maxs = [span, span, span]
    if positive_side:
        mins[axis_i] = split_cm
    else:
        maxs[axis_i] = split_cm

    cx = 0.5 * (mins[0] + maxs[0])
    cy = 0.5 * (mins[1] + maxs[1])
    cz = 0.5 * (mins[2] + maxs[2])
    obb = adsk.core.OrientedBoundingBox3D.create(
        adsk.core.Point3D.create(cx, cy, cz),
        adsk.core.Vector3D.create(1.0, 0.0, 0.0),
        adsk.core.Vector3D.create(0.0, 1.0, 0.0),
        maxs[0] - mins[0],
        maxs[1] - mins[1],
        maxs[2] - mins[2],
    )
    return temp_brep.createBox(obb)


def make_axis_cylinder(
    temp_brep: adsk.fusion.TemporaryBRepManager,
    axis_i: int,
    center_cm: tuple,
    half_len_cm: float,
    radius_cm: float,
) -> adsk.fusion.BRepBody:
    """Secili eksen boyunca simetrik silindir uretir."""
    p0 = list(center_cm)
    p1 = list(center_cm)
    p0[axis_i] -= half_len_cm
    p1[axis_i] += half_len_cm
    return temp_brep.createCylinderOrCone(
        adsk.core.Point3D.create(*p0),
        radius_cm,
        adsk.core.Point3D.create(*p1),
        radius_cm,
    )


def get_or_replace_export_comp(
    root_comp: adsk.fusion.Component,
    name: str = "Remix_Output_Export",
) -> adsk.fusion.Occurrence:
    """Onceki Remix_Output_Export varsa temizleyip yenisini acar."""
    for i in range(root_comp.occurrences.count - 1, -1, -1):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == name:
            occ.deleteMe()
    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    os.makedirs(EXPORT_DIR, exist_ok=True)
    root_comp = design.rootComponent
    temp_brep = adsk.fusion.TemporaryBRepManager.get()
    export_mgr = design.exportManager

    src_body = find_target_solid(root_comp, TARGET_COMPONENT)
    ax_i = axis_index(SPLIT_AXIS)
    split_cm = mm(SPLIT_POS_MM)

    out_occ = get_or_replace_export_comp(root_comp, "Remix_Output_Export")
    out_comp = out_occ.component
    base_feat = out_comp.features.baseFeatures.add()
    base_feat.startEdit()

    result_bodies = []

    if OPERATION_MODE == "SPLIT_WITH_DOWELS":
        neg_half = temp_brep.copy(src_body)
        pos_half = temp_brep.copy(src_body)
        box_neg = make_half_space_box(temp_brep, ax_i, split_cm, False)
        box_pos = make_half_space_box(temp_brep, ax_i, split_cm, True)
        temp_brep.booleanOperation(neg_half, box_neg, adsk.fusion.BooleanTypes.IntersectionBooleanType)
        temp_brep.booleanOperation(pos_half, box_pos, adsk.fusion.BooleanTypes.IntersectionBooleanType)

        # Kesim kesit merkezine gore 2 adet pim konumu belirle
        bb = src_body.boundingBox
        mid = [
            0.5 * (bb.minPoint.x + bb.maxPoint.x),
            0.5 * (bb.minPoint.y + bb.maxPoint.y),
            0.5 * (bb.minPoint.z + bb.maxPoint.z),
        ]
        mid[ax_i] = split_cm
        other_axes = [k for k in (0, 1, 2) if k != ax_i]
        coords_min = [bb.minPoint.x, bb.minPoint.y, bb.minPoint.z]
        coords_max = [bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z]
        orth = other_axes[0]
        offset = 0.25 * (coords_max[orth] - coords_min[orth])
        hole_r_cm = mm(DOWEL_DIA_MM * 0.5 + FIT_SLIP_MM)
        depth_cm = mm(DOWEL_HALF_DEPTH_MM)

        for sign in (-1.0, 1.0):
            c_pt = list(mid)
            c_pt[orth] += sign * offset
            hole_cyl_1 = make_axis_cylinder(temp_brep, ax_i, tuple(c_pt), depth_cm, hole_r_cm)
            hole_cyl_2 = make_axis_cylinder(temp_brep, ax_i, tuple(c_pt), depth_cm, hole_r_cm)
            temp_brep.booleanOperation(neg_half, hole_cyl_1, adsk.fusion.BooleanTypes.DifferenceBooleanType)
            temp_brep.booleanOperation(pos_half, hole_cyl_2, adsk.fusion.BooleanTypes.DifferenceBooleanType)

        # Yatay basim icin duz-tabanli 2 adet ayri pim olustur (Z=0 hizali)
        pin_len_cm = mm(DOWEL_HALF_DEPTH_MM * 2.0 - 1.5)
        pin_r_cm = mm(DOWEL_DIA_MM * 0.5)
        flat_cut_cm = mm(0.35)
        pins = []
        for idx_p in range(2):
            pin_b = temp_brep.createCylinderOrCone(
                adsk.core.Point3D.create(0.0, 0.0, pin_r_cm - flat_cut_cm),
                pin_r_cm,
                adsk.core.Point3D.create(pin_len_cm, 0.0, pin_r_cm - flat_cut_cm),
                pin_r_cm,
            )
            # Z < 0 kismini tiraslayarak yuvarlanmayan duz taban olustur
            clip_box = make_half_space_box(temp_brep, 2, 0.0, True)
            temp_brep.booleanOperation(pin_b, clip_box, adsk.fusion.BooleanTypes.IntersectionBooleanType)
            pins.append((f"Dowel_Pin_{idx_p+1}", pin_b))

        raw_parts = [("Split_Part_A", neg_half), ("Split_Part_B", pos_half)] + pins

    elif OPERATION_MODE == "STRETCH_MIDDLE":
        neg_half = temp_brep.copy(src_body)
        pos_half = temp_brep.copy(src_body)
        temp_brep.booleanOperation(
            neg_half,
            make_half_space_box(temp_brep, ax_i, split_cm, False),
            adsk.fusion.BooleanTypes.IntersectionBooleanType,
        )
        temp_brep.booleanOperation(
            pos_half,
            make_half_space_box(temp_brep, ax_i, split_cm, True),
            adsk.fusion.BooleanTypes.IntersectionBooleanType,
        )

        delta_cm = mm(STRETCH_DELTA_MM)
        if delta_cm <= 0.0:
            raise ValueError("STRETCH_DELTA_MM pozitif olmalidir.")

        shift_vec = [0.0, 0.0, 0.0]
        shift_vec[ax_i] = delta_cm
        shift_mat = adsk.core.Matrix3D.create()
        shift_mat.translation = adsk.core.Vector3D.create(*shift_vec)
        temp_brep.transform(pos_half, shift_mat)

        # Kesim duzleminden 0.5 mm dilim alip ara boslugu doldur
        slice_w_cm = mm(0.5)
        steps = max(1, int(round(delta_cm / slice_w_cm)) + 1)
        step_shift = delta_cm / float(steps)

        combined = temp_brep.copy(neg_half)
        for s in range(steps):
            slab = temp_brep.copy(src_body)
            b_neg = make_half_space_box(temp_brep, ax_i, split_cm + slice_w_cm, False)
            b_pos = make_half_space_box(temp_brep, ax_i, split_cm - 0.005, True)
            temp_brep.booleanOperation(slab, b_neg, adsk.fusion.BooleanTypes.IntersectionBooleanType)
            temp_brep.booleanOperation(slab, b_pos, adsk.fusion.BooleanTypes.IntersectionBooleanType)
            sv = [0.0, 0.0, 0.0]
            sv[ax_i] = s * step_shift
            sm = adsk.core.Matrix3D.create()
            sm.translation = adsk.core.Vector3D.create(*sv)
            temp_brep.transform(slab, sm)
            temp_brep.booleanOperation(combined, slab, adsk.fusion.BooleanTypes.UnionBooleanType)

        temp_brep.booleanOperation(combined, pos_half, adsk.fusion.BooleanTypes.UnionBooleanType)
        raw_parts = [("Stretched_Body", combined)]
    else:
        raise ValueError(f"Gecersiz OPERATION_MODE: {OPERATION_MODE}")

    # Tum parcalari Z=0 tabanina oturt ve X ekseninde diz
    cursor_x_cm = 0.0
    gap_cm = mm(PLATE_GAP_MM)
    for part_name, body_tmp in raw_parts:
        bb = body_tmp.boundingBox
        tmat = adsk.core.Matrix3D.create()
        tmat.translation = adsk.core.Vector3D.create(
            cursor_x_cm - bb.minPoint.x,
            -bb.minPoint.y,
            -bb.minPoint.z,
        )
        temp_brep.transform(body_tmp, tmat)
        new_bb = body_tmp.boundingBox
        cursor_x_cm += (new_bb.maxPoint.x - new_bb.minPoint.x) + gap_cm

        added = out_comp.bRepBodies.add(body_tmp, base_feat)
        added.name = part_name
        result_bodies.append((added, new_bb))

    base_feat.finishEdit()

    for b_obj, bb in result_bodies:
        dx = (bb.maxPoint.x - bb.minPoint.x) * 10.0
        dy = (bb.maxPoint.y - bb.minPoint.y) * 10.0
        dz = (bb.maxPoint.z - bb.minPoint.z) * 10.0
        stl_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{b_obj.name}.stl")
        stl_opts = export_mgr.createSTLExportOptions(b_obj, stl_path)
        stl_opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        stl_opts.isBinaryFormat = True
        export_mgr.execute(stl_opts)
        print(f"REMIX STL: {stl_path} | {dx:.2f} x {dy:.2f} x {dz:.2f} mm")

        if hasattr(export_mgr, "createC3MFExportOptions"):
            mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{b_obj.name}.3mf")
            mf_opts = export_mgr.createC3MFExportOptions(b_obj, mf_path)
            export_mgr.execute(mf_opts)
            print(f"REMIX 3MF: {mf_path}")
