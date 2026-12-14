"""Fusion 360 MCP Parametrik BRep Remix Operasyonları (Pimli Bölme & Deliksiz Uzatma).

İki operasyon modu sunar (`OPERATION_MODE`):
1. `"SPLIT_WITH_DOWELS"`: gövdeyi `SPLIT_AXIS` / `SPLIT_POS_MM` düzleminden ikiye böler,
   kesim yüzüne 2 hizalama pimi yuvası açar ve ayrı basılacak düz-tabanlı `Dowel_Pin`'ler üretir.
   - Pim konumları (boşsa) kesim yüzeyinde ızgara taranarak, pim çevresinde en az
     `MIN_DOWEL_WALL_MM` et kalan ve birbirinden EN UZAK iki noktaya otomatik yerleşir
     (içi boş kutu/muhafaza kesitlerinde de çalışır).
   - Yarılar kesim yüzü tablaya gelecek şekilde yatırılır ve `BED_SIZE_MM` ile denetlenir.
2. `"STRETCH_MIDDLE"`: kesim düzlemindeki sabit-profil dilimi çoğaltarak gövdeyi uzatır;
   iki uçtaki delikler elipsleşmez. Dilimin gerçekten sabit profil (yalnızca eksene paralel
   yüzeyler) olduğu ÖNCE doğrulanır; değilse script durur.

GÜVENLİK: Tüm kontroller geçici (TemporaryBRep) kopyalarda, belgeye dokunmadan önce yapılır.
Herhangi bir kontrol başarısızsa `RuntimeError` ile durur ve HİÇBİR şey export edilmez.
Export sonrası her STL'yi `stl_mesh_audit.py` ile denetleyin.
Not: Hata yutan try/except içermez.
"""

import math
import os

import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Remix Parametreleri ---
EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "3dprint_exports")
PROJECT_NAME = "Remixed_Part"
OPERATION_MODE = "SPLIT_WITH_DOWELS"  # "SPLIT_WITH_DOWELS" veya "STRETCH_MIDDLE"
TARGET_COMPONENT = "Remix_Workspace"
TARGET_BODY_NAME = ""     # Bos: bilesende TEK kati govde olmali; birden fazlaysa adini yazin

# printer_profile_memory.py export-bootstrap ciktisindan:
MATERIAL = "PETG"
BED_SIZE_MM = (220.0, 220.0, 250.0)

SPLIT_AXIS = "X"          # "X", "Y" veya "Z"
SPLIT_POS_MM = 0.0        # Kesim duzlemi koordinati (mm)
STRETCH_DELTA_MM = 15.0   # STRETCH_MIDDLE icin uzatma miktari (mm)

DOWEL_DIA_MM = 4.0        # Pim nominal capi (mm); ince kesitte 3.0 deneyin
DOWEL_HALF_DEPTH_MM = 6.5 # Her yaridaki yuva derinligi (mm)
DOWEL_HOLE_CLEARANCE_MM = None  # None: malzemeye gore otomatik (fit_press + 0.10 dikey delik payi)
MIN_DOWEL_WALL_MM = 1.2   # Pim yuvasi cevresinde kalmasi gereken min et
DOWEL_POSITIONS_MM = []   # Elle: kesim duzlemindeki diger iki eksen koordinati, orn. X kesiminde [(y, z), (y, z)]
DOWEL_GRID = 11           # Otomatik yerlesim tarama izgarasi (N x N)
PLATE_GAP_MM = 14.0
CUT_FACE_DOWN = True      # SPLIT: yarilari kesim yuzu tablaya gelecek sekilde yatir
STRETCH_SLICE_MM = 0.5    # Kesim duzleminden alinan sabit-profil dilim kalinligi

# fusion_parametric_bootstrap.py MATERIAL_FITS_MM fit_press sutunu (validate_skill_tree.py denetler)
MATERIAL_FIT_PRESS_MM = {
    "PLA": 0.06, "TOUGH_PLA": 0.06, "PETG": 0.08, "PETG-CF": 0.08,
    "ABS": 0.10, "ASA": 0.10, "TPU": 0.00,
}
MATERIAL_ALIASES = {"PLA+": "TOUGH_PLA", "PLA_PLUS": "TOUGH_PLA", "PETG_CF": "PETG-CF", "PETGCF": "PETG-CF"}


def mm(val: float) -> float:
    """Milimetreyi santimetreye (cm) cevirir."""
    return float(val) / 10.0


def axis_index(axis_name: str) -> int:
    return {"X": 0, "Y": 1, "Z": 2}[axis_name.upper()]


def dowel_clearance_mm() -> float:
    if DOWEL_HOLE_CLEARANCE_MM is not None:
        return float(DOWEL_HOLE_CLEARANCE_MM)
    key = MATERIAL.strip().upper().replace(" ", "_")
    key = MATERIAL_ALIASES.get(key, key)
    if key not in MATERIAL_FIT_PRESS_MM:
        raise ValueError(f"Bilinmeyen MATERIAL '{MATERIAL}': DOWEL_HOLE_CLEARANCE_MM'yi elle verin.")
    # Hizalama pimi: siki ama takilabilir; dikey basilan yuva FDM'de ~0.1 mm daralir
    return MATERIAL_FIT_PRESS_MM[key] + 0.10


def find_target_solid(root_comp: adsk.fusion.Component, comp_name: str) -> adsk.fusion.BRepBody:
    """Hedef bilesendeki kati govdeyi ACIKCA secer; belirsizlikte durur (yanlis govde islenmesin)."""
    solids = []
    for occ in root_comp.allOccurrences:
        if occ.component.name == comp_name:
            for i in range(occ.bRepBodies.count):
                b = occ.bRepBodies.item(i)
                if b.isSolid:
                    solids.append(b)
    if TARGET_BODY_NAME:
        named = [b for b in solids if b.name == TARGET_BODY_NAME]
        if len(named) != 1:
            raise RuntimeError(
                f"'{comp_name}' icinde '{TARGET_BODY_NAME}' adli tek kati govde yok. Mevcut: {[b.name for b in solids]}"
            )
        return named[0]
    if not solids:
        raise RuntimeError(
            f"'{comp_name}' altinda kati BRepBody yok. Mesh ise once BRep'e cevirin "
            "(fusion_remix_import_and_prep.py; >20k ucgende MeshReduce)."
        )
    if len(solids) > 1:
        raise RuntimeError(
            f"'{comp_name}' icinde {len(solids)} kati govde var: {[b.name for b in solids]}. "
            "TARGET_BODY_NAME ile hangisinin islenecegini secin (veya once Combine ile birlestirin)."
        )
    return solids[0]


def make_half_space_box(temp_brep, axis_i: int, split_cm: float, positive_side: bool) -> adsk.fusion.BRepBody:
    """Kesim duzleminin bir tarafini kaplayan genis kutu uretir."""
    span = 200.0  # 2000 mm yarim genislik
    mins = [-span, -span, -span]
    maxs = [span, span, span]
    if positive_side:
        mins[axis_i] = split_cm
    else:
        maxs[axis_i] = split_cm
    obb = adsk.core.OrientedBoundingBox3D.create(
        adsk.core.Point3D.create(0.5 * (mins[0] + maxs[0]), 0.5 * (mins[1] + maxs[1]), 0.5 * (mins[2] + maxs[2])),
        adsk.core.Vector3D.create(1.0, 0.0, 0.0),
        adsk.core.Vector3D.create(0.0, 1.0, 0.0),
        maxs[0] - mins[0], maxs[1] - mins[1], maxs[2] - mins[2],
    )
    return temp_brep.createBox(obb)


def slab(temp_brep, body, axis_i: int, lo_cm: float, hi_cm: float) -> adsk.fusion.BRepBody:
    """Govdenin [lo, hi] eksen araligindaki dilimini dondurur."""
    s = temp_brep.copy(body)
    temp_brep.booleanOperation(s, make_half_space_box(temp_brep, axis_i, hi_cm, False),
                               adsk.fusion.BooleanTypes.IntersectionBooleanType)
    temp_brep.booleanOperation(s, make_half_space_box(temp_brep, axis_i, lo_cm, True),
                               adsk.fusion.BooleanTypes.IntersectionBooleanType)
    return s


def make_axis_cylinder(temp_brep, axis_i: int, center_cm: tuple, half_len_cm: float, radius_cm: float):
    """Secili eksen boyunca simetrik silindir uretir."""
    p0, p1 = list(center_cm), list(center_cm)
    p0[axis_i] -= half_len_cm
    p1[axis_i] += half_len_cm
    return temp_brep.createCylinderOrCone(
        adsk.core.Point3D.create(*p0), radius_cm, adsk.core.Point3D.create(*p1), radius_cm
    )


def dowel_site_ok(body, axis_i: int, c_pt: list, ring_r_cm: float, depth_cm: float) -> bool:
    """Pim yuvasi + MIN_DOWEL_WALL cevresi kesimin iki yaninda da tamamen malzeme icinde mi?"""
    inside = adsk.fusion.PointContainment.PointInsidePointContainment
    others = [k for k in (0, 1, 2) if k != axis_i]
    for frac in (-1.0, -0.5, -0.1, 0.1, 0.5, 1.0):
        base = list(c_pt)
        base[axis_i] += frac * depth_cm
        if body.pointContainment(adsk.core.Point3D.create(*base)) != inside:
            return False
        for k in range(12):
            ang = 2.0 * math.pi * k / 12.0
            p = list(base)
            p[others[0]] += ring_r_cm * math.cos(ang)
            p[others[1]] += ring_r_cm * math.sin(ang)
            if body.pointContainment(adsk.core.Point3D.create(*p)) != inside:
                return False
    return True


def auto_dowel_centers(body, axis_i: int, split_cm: float, hole_r_cm: float, depth_cm: float) -> list:
    """Kesim yuzeyinde izgara tarar; uygun noktalardan birbirine en uzak ikisini secer."""
    bb = body.boundingBox
    lo = [bb.minPoint.x, bb.minPoint.y, bb.minPoint.z]
    hi = [bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z]
    a, b = [k for k in (0, 1, 2) if k != axis_i]
    ring = hole_r_cm + mm(MIN_DOWEL_WALL_MM)
    valid = []
    for i in range(DOWEL_GRID):
        for j in range(DOWEL_GRID):
            c = [0.0, 0.0, 0.0]
            c[axis_i] = split_cm
            c[a] = lo[a] + (hi[a] - lo[a]) * (i + 0.5) / DOWEL_GRID
            c[b] = lo[b] + (hi[b] - lo[b]) * (j + 0.5) / DOWEL_GRID
            if dowel_site_ok(body, axis_i, c, ring, depth_cm):
                valid.append(c)
    print(f"DOWEL SCAN: {len(valid)}/{DOWEL_GRID * DOWEL_GRID} uygun nokta (et >= {MIN_DOWEL_WALL_MM} mm)")
    if len(valid) < 2:
        return valid
    best, best_d = None, -1.0
    for i in range(len(valid)):
        for j in range(i + 1, len(valid)):
            d = (valid[i][a] - valid[j][a]) ** 2 + (valid[i][b] - valid[j][b]) ** 2
            if d > best_d:
                best, best_d = (valid[i], valid[j]), d
    min_sep = 2.0 * ring
    if math.sqrt(best_d) < min_sep:
        return [best[0]]
    return list(best)


def cut_hole_checked(temp_brep, body, cyl, label: str) -> bool:
    """Silindiri govdeden cikarir; yuva govdeden disari tasiyorsa False dondurur."""
    probe = temp_brep.copy(body)
    temp_brep.booleanOperation(probe, temp_brep.copy(cyl), adsk.fusion.BooleanTypes.IntersectionBooleanType)
    inside_ratio = (probe.volume / (0.5 * cyl.volume)) if cyl.volume > 0 else 0.0
    temp_brep.booleanOperation(body, cyl, adsk.fusion.BooleanTypes.DifferenceBooleanType)
    if inside_ratio < 0.97:
        print(f"[KRITIK] {label}: pim yuvasinin yalnizca %{inside_ratio * 100:.0f}'i govde icinde.")
        return False
    return True


def find_fallback_axis(from_vec: adsk.core.Vector3D) -> adsk.core.Vector3D:
    candidate = adsk.core.Vector3D.create(1.0, 0.0, 0.0)
    if abs(from_vec.dotProduct(candidate)) > 0.99:
        candidate = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
    axis = from_vec.crossProduct(candidate)
    axis.normalize()
    return axis


def rotate_axis_to_down(axis_i: int, positive: bool) -> adsk.core.Matrix3D:
    """Verilen eksen yonundeki (+/-) yuzey normalini -Z'ye ceviren matris."""
    v = [0.0, 0.0, 0.0]
    v[axis_i] = 1.0 if positive else -1.0
    from_vec = adsk.core.Vector3D.create(*v)
    to_vec = adsk.core.Vector3D.create(0.0, 0.0, -1.0)
    mat = adsk.core.Matrix3D.create()
    if abs(from_vec.dotProduct(to_vec) - 1.0) > 1e-9:
        mat.setToRotateTo(from_vec, to_vec, find_fallback_axis(from_vec))
    return mat


def fits_bed(body) -> tuple:
    bb = body.boundingBox
    dx, dy, dz = [(getattr(bb.maxPoint, c) - getattr(bb.minPoint, c)) * 10.0 for c in ("x", "y", "z")]
    bx, by, bz = BED_SIZE_MM
    ok = ((dx <= bx and dy <= by) or (dy <= bx and dx <= by)) and dz <= bz
    return ok, (dx, dy, dz)


def assert_constant_profile(slab_body, axis_i: int) -> None:
    """Dilimin her yan yuzu eksene paralel olmali (duzlem: normal dik; silindir: eksen paralel)."""
    ax = adsk.core.Vector3D.create(*[1.0 if k == axis_i else 0.0 for k in range(3)])
    bad = []
    for i in range(slab_body.faces.count):
        f = slab_body.faces.item(i)
        st = f.geometry.surfaceType
        if st == adsk.core.SurfaceTypes.PlaneSurfaceType:
            ok, n = f.evaluator.getNormalAtPoint(f.pointOnFace)
            n.normalize()
            if abs(abs(n.dotProduct(ax)) - 1.0) < 1e-6 or abs(n.dotProduct(ax)) < 1e-6:
                continue  # uc kapak veya eksene paralel yan duzlem
        elif st == adsk.core.SurfaceTypes.CylinderSurfaceType:
            cyl = adsk.core.Cylinder.cast(f.geometry)
            if cyl is not None and abs(abs(cyl.axis.dotProduct(ax)) - 1.0) < 1e-6:
                continue
        bad.append(st)
    if bad:
        raise RuntimeError(
            f"STRETCH DURDURULDU: SPLIT_POS_MM={SPLIT_POS_MM} cevresindeki {STRETCH_SLICE_MM} mm dilim sabit profilli degil "
            f"({len(bad)} egik/egri yuzey: delik, pah veya egri yuzey kesiliyor). Duz bir govde bolgesi secin."
        )


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    root_comp = design.rootComponent
    temp_brep = adsk.fusion.TemporaryBRepManager.get()
    src_body = find_target_solid(root_comp, TARGET_COMPONENT)
    ax_i = axis_index(SPLIT_AXIS)
    split_cm = mm(SPLIT_POS_MM)
    src_bb = src_body.boundingBox
    lo_ax = [src_bb.minPoint.x, src_bb.minPoint.y, src_bb.minPoint.z][ax_i]
    hi_ax = [src_bb.maxPoint.x, src_bb.maxPoint.y, src_bb.maxPoint.z][ax_i]
    if not (lo_ax < split_cm < hi_ax):
        raise RuntimeError(
            f"SPLIT_POS_MM={SPLIT_POS_MM} govdenin {SPLIT_AXIS} araliginin ({lo_ax * 10:.1f}..{hi_ax * 10:.1f} mm) disinda."
        )

    # ---------- 1) TUM GEOMETRI VE KONTROLLER GECICI KOPYALARDA ----------
    if OPERATION_MODE == "SPLIT_WITH_DOWELS":
        neg_half = slab(temp_brep, src_body, ax_i, -200.0, split_cm)
        pos_half = slab(temp_brep, src_body, ax_i, split_cm, 200.0)

        clearance = dowel_clearance_mm()
        hole_r_cm = mm(DOWEL_DIA_MM * 0.5 + clearance)
        depth_cm = mm(DOWEL_HALF_DEPTH_MM)
        other_axes = [k for k in (0, 1, 2) if k != ax_i]
        if DOWEL_POSITIONS_MM:
            dowel_centers = []
            for a_mm, b_mm in DOWEL_POSITIONS_MM:
                c_pt = [0.0, 0.0, 0.0]
                c_pt[ax_i] = split_cm
                c_pt[other_axes[0]], c_pt[other_axes[1]] = mm(a_mm), mm(b_mm)
                dowel_centers.append(c_pt)
        else:
            dowel_centers = auto_dowel_centers(src_body, ax_i, split_cm, hole_r_cm, depth_cm)
        if len(dowel_centers) < 2:
            raise RuntimeError(
                f"DOWEL CHECK FAILED: kesim yuzeyinde O{DOWEL_DIA_MM} mm pim + {MIN_DOWEL_WALL_MM} mm et icin "
                f"yeterli yer yok ({len(dowel_centers)} uygun konum). DOWEL_DIA_MM=3.0 / DOWEL_HALF_DEPTH_MM'i "
                "kucultun, SPLIT_POS_MM'i daha kalin bir bolgeye kaydirin veya DOWEL_POSITIONS_MM verin. Hicbir sey export edilmedi."
            )

        all_ok = True
        for d_idx, c_pt in enumerate(dowel_centers):
            for half_name, half in (("A", neg_half), ("B", pos_half)):
                cyl = make_axis_cylinder(temp_brep, ax_i, tuple(c_pt), depth_cm, hole_r_cm)
                all_ok = cut_hole_checked(temp_brep, half, cyl, f"Pim {d_idx + 1} / Parca {half_name}") and all_ok
        if not all_ok:
            raise RuntimeError("DOWEL CHECK FAILED: pim yuvasi govdeden tasiyor. Hicbir sey export edilmedi.")
        for c_pt in dowel_centers:
            print(f"DOWEL @ {[round(v * 10.0, 1) for v in c_pt]} mm | delik O{(hole_r_cm * 20):.2f} mm "
                  f"(pim O{DOWEL_DIA_MM}, tek taraf bosluk {clearance:.2f} mm)")

        # Yatay basim icin duz-tabanli pimler (yuvarlanmaz)
        pin_len_cm = mm(DOWEL_HALF_DEPTH_MM * 2.0 - 1.5)
        pin_r_cm = mm(DOWEL_DIA_MM * 0.5)
        flat_cut_cm = mm(0.35)
        pins = []
        for idx_p in range(len(dowel_centers)):
            pin_b = temp_brep.createCylinderOrCone(
                adsk.core.Point3D.create(0.0, 0.0, pin_r_cm - flat_cut_cm), pin_r_cm,
                adsk.core.Point3D.create(pin_len_cm, 0.0, pin_r_cm - flat_cut_cm), pin_r_cm,
            )
            temp_brep.booleanOperation(pin_b, make_half_space_box(temp_brep, 2, 0.0, True),
                                       adsk.fusion.BooleanTypes.IntersectionBooleanType)
            pins.append((f"Dowel_Pin_{idx_p + 1}", pin_b))

        if CUT_FACE_DOWN:
            temp_brep.transform(neg_half, rotate_axis_to_down(ax_i, True))
            temp_brep.transform(pos_half, rotate_axis_to_down(ax_i, False))
        raw_parts = [("Split_Part_A", neg_half), ("Split_Part_B", pos_half)] + pins

    elif OPERATION_MODE == "STRETCH_MIDDLE":
        delta_cm = mm(STRETCH_DELTA_MM)
        if delta_cm <= 0.0:
            raise ValueError("STRETCH_DELTA_MM pozitif olmalidir.")
        slice_w_cm = mm(STRETCH_SLICE_MM)
        eps_cm = 0.005  # 0.05 mm bindirme: es-duzlemsel boolean hatalarini onler

        prism = slab(temp_brep, src_body, ax_i, split_cm - eps_cm, split_cm + slice_w_cm)
        assert_constant_profile(prism, ax_i)
        section_area_cm2 = prism.volume / (slice_w_cm + eps_cm)

        neg_half = slab(temp_brep, src_body, ax_i, -200.0, split_cm)
        pos_half = slab(temp_brep, src_body, ax_i, split_cm, 200.0)
        shift_mat = adsk.core.Matrix3D.create()
        shift_vec = [0.0, 0.0, 0.0]
        shift_vec[ax_i] = delta_cm
        shift_mat.translation = adsk.core.Vector3D.create(*shift_vec)
        temp_brep.transform(pos_half, shift_mat)

        covered_cm = slice_w_cm
        bool_ops = 0
        while covered_cm < delta_cm + eps_cm:
            dup = temp_brep.copy(prism)
            sv = [0.0, 0.0, 0.0]
            sv[ax_i] = covered_cm
            sm = adsk.core.Matrix3D.create()
            sm.translation = adsk.core.Vector3D.create(*sv)
            temp_brep.transform(dup, sm)
            temp_brep.booleanOperation(prism, dup, adsk.fusion.BooleanTypes.UnionBooleanType)
            covered_cm *= 2.0
            bool_ops += 1
        temp_brep.booleanOperation(prism, make_half_space_box(temp_brep, ax_i, split_cm + delta_cm + eps_cm, False),
                                   adsk.fusion.BooleanTypes.IntersectionBooleanType)

        combined = temp_brep.copy(neg_half)
        temp_brep.booleanOperation(combined, prism, adsk.fusion.BooleanTypes.UnionBooleanType)
        temp_brep.booleanOperation(combined, pos_half, adsk.fusion.BooleanTypes.UnionBooleanType)

        expected = src_body.volume + section_area_cm2 * delta_cm
        err = abs(combined.volume - expected) / expected
        print(f"STRETCH: +{STRETCH_DELTA_MM:.2f} mm, {bool_ops} union | hacim {combined.volume:.3f} / "
              f"beklenen {expected:.3f} cm^3 (sapma %{err * 100:.2f})")
        if err > 0.02:
            raise RuntimeError("STRETCH DURDURULDU: hacim beklenenden >%2 sapiyor (boolean hatasi). Hicbir sey export edilmedi.")
        raw_parts = [("Stretched_Body", combined)]
    else:
        raise ValueError(f"Gecersiz OPERATION_MODE: {OPERATION_MODE}")

    # Tabla denetimi (yatirilmis halde)
    too_big = []
    for part_name, body_tmp in raw_parts:
        ok, dims = fits_bed(body_tmp)
        print(f"BED CHECK {part_name}: {dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} mm -> {'OK' if ok else 'SIGMIYOR'}")
        if not ok:
            too_big.append(part_name)
    if too_big:
        raise RuntimeError(
            f"BED CHECK FAILED: {too_big} tablaya ({BED_SIZE_MM}) sigmiyor. SPLIT_POS_MM'i degistirin veya "
            "parcayi ikinci kez bolun. Hicbir sey export edilmedi."
        )

    # ---------- 2) KONTROLLER GECTI: BELGEYE YAZ VE EXPORT ET ----------
    os.makedirs(EXPORT_DIR, exist_ok=True)
    export_mgr = design.exportManager
    for i in range(root_comp.occurrences.count - 1, -1, -1):
        if root_comp.occurrences.item(i).component.name == "Remix_Output_Export":
            root_comp.occurrences.item(i).deleteMe()
    out_occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    out_comp = out_occ.component
    out_comp.name = "Remix_Output_Export"
    base_feat = out_comp.features.baseFeatures.add()
    base_feat.startEdit()

    cursor_x_cm = 0.0
    gap_cm = mm(PLATE_GAP_MM)
    result_bodies = []
    for part_name, body_tmp in raw_parts:
        bb = body_tmp.boundingBox
        tmat = adsk.core.Matrix3D.create()
        tmat.translation = adsk.core.Vector3D.create(cursor_x_cm - bb.minPoint.x, -bb.minPoint.y, -bb.minPoint.z)
        temp_brep.transform(body_tmp, tmat)
        new_bb = body_tmp.boundingBox
        cursor_x_cm += (new_bb.maxPoint.x - new_bb.minPoint.x) + gap_cm
        added = out_comp.bRepBodies.add(body_tmp, base_feat)
        added.name = part_name
        result_bodies.append(added)
    base_feat.finishEdit()

    for b_obj in result_bodies:
        stl_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{b_obj.name}.stl")
        stl_opts = export_mgr.createSTLExportOptions(b_obj, stl_path)
        stl_opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        stl_opts.isBinaryFormat = True
        export_mgr.execute(stl_opts)
        print(f"REMIX STL: {stl_path}")
        if hasattr(export_mgr, "createC3MFExportOptions"):
            mf_path = os.path.join(EXPORT_DIR, f"{PROJECT_NAME}_{b_obj.name}.3mf")
            export_mgr.execute(export_mgr.createC3MFExportOptions(b_obj, mf_path))
            print(f"REMIX 3MF: {mf_path}")
    print("REMIX VERDICT: PASS -> simdi her STL'yi stl_mesh_audit.py --json ile denetleyin.")
