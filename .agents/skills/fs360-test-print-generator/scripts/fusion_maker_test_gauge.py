"""Fusion 360 MCP Doğrudan Çalıştırılabilir FDM Geçme & M3 Donanım Test Mastarı.

Mevcut yazıcı ve filament için ~15 dakikalık kalibrasyon/doğrulama baskısı üretir:
1. Ana Plaka (78 x 46 x 5 mm):
   - Üst sıra: +0.10, +0.15, +0.20, +0.25, +0.30 mm geçme test delikleri (Ø10.20..10.60 mm)
   - Orta sıra: 1.20 mm, 1.60 mm, 2.40 mm dikey duvar esneme test kanatçıkları
   - Alt sıra: M3 serbest geçiş (Ø3.40), M3 plastik diş (Ø2.70),
               M3 heat-set insert kulesi (Ø8.00 dış / Ø4.00 x 7.5 mm kör delik;
               M3x5.7 std için insert_len + 1.5 = 7.2 mm kuralını karşılar),
               M3 altıgen somun tuzağı (5.75 mm anahtar ağzı, 2.6 mm cep + Ø3.40 geçiş)
   - Her geçme deliğinin üstünde 1..5 adet Ø1.2 mm sıra noktası
     (1 nokta = +0.10 mm ... 5 nokta = +0.30 mm) -> baskıdan sonra karışmaz
   - Tabanda 0.45 mm x 45 deg fil ayağı pahı
2. Ayrı Parça (`Test_Plug_10mm`):
   - Ø10.00 mm test pimi + Ø15.00 mm tutma tabanı (Z=0 basıma hazır)
3. Çıktı: `~/Desktop/3dprint_exports/Maker_FDM_Fit_Gauge.stl` ve `.3mf`

Not: Hata yutan try/except içermez; tüm API koordinatları mm() ile cm'ye çevrilir.
"""

import math
import os
import adsk.core
import adsk.fusion


EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "3dprint_exports")
PLATE_LEN_MM = 78.0
PLATE_WID_MM = 46.0
PLATE_THK_MM = 5.0
INSERT_BOSS_H_MM = 7.5   # M3x5.7 insert + 1.5 mm eriyik payi >= 7.2 mm
NUT_POCKET_MM = 2.6      # ISO 4032 M3 m=2.4 + 0.2 mm


def mm(val: float) -> float:
    """Milimetreyi Fusion dahili birimi santimetreye (cm) çevirir."""
    return float(val) / 10.0


def add_circle(circles: adsk.fusion.SketchCircles, x_mm: float, y_mm: float, dia_mm: float):
    """Verilen merkez ve capla (mm) cember cizer."""
    return circles.addByCenterRadius(
        adsk.core.Point3D.create(mm(x_mm), mm(y_mm), 0.0),
        mm(dia_mm * 0.5),
    )


def add_hex_polygon(lines: adsk.fusion.SketchLines, cx_mm: float, cy_mm: float, flat_mm: float):
    """Verilen anahtar agzina (flat-to-flat mm) gore duzgun altigen cizer."""
    r_mm = (flat_mm * 0.5) / math.cos(math.pi / 6.0)
    pts = []
    for k in range(6):
        ang = k * (math.pi / 3.0)
        pts.append(
            adsk.core.Point3D.create(
                mm(cx_mm + r_mm * math.cos(ang)),
                mm(cy_mm + r_mm * math.sin(ang)),
                0.0,
            )
        )
    for k in range(6):
        lines.addByTwoPoints(pts[k], pts[(k + 1) % 6])


def add_center_rect(lines: adsk.fusion.SketchLines, cx_mm: float, cy_mm: float, w_mm: float, h_mm: float):
    """Merkezli dikdortgen cizer."""
    p1 = adsk.core.Point3D.create(mm(cx_mm - w_mm * 0.5), mm(cy_mm - h_mm * 0.5), 0.0)
    p2 = adsk.core.Point3D.create(mm(cx_mm + w_mm * 0.5), mm(cy_mm + h_mm * 0.5), 0.0)
    return lines.addTwoPointRectangle(p1, p2)


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    if design.designType != adsk.fusion.DesignTypes.ParametricDesignType:
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.fusionUnitsManager.distanceDisplayUnits = (
        adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    )

    os.makedirs(EXPORT_DIR, exist_ok=True)
    root_comp = design.rootComponent

    # Varsa onceki ayni isimli test bilesenini temizle
    for i in range(root_comp.occurrences.count - 1, -1, -1):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == "Maker_FDM_Fit_Gauge":
            occ.deleteMe()

    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = "Maker_FDM_Fit_Gauge"

    extrudes = comp.features.extrudeFeatures
    xy_plane = comp.xYConstructionPlane

    # 1) Ana Test Plakasi (78 x 46 x 5 mm)
    sk_base = comp.sketches.add(xy_plane)
    sk_base.sketchCurves.sketchLines.addTwoPointRectangle(
        adsk.core.Point3D.create(0.0, 0.0, 0.0),
        adsk.core.Point3D.create(mm(PLATE_LEN_MM), mm(PLATE_WID_MM), 0.0),
    )
    ext_base = extrudes.addSimple(
        sk_base.profiles.item(0),
        adsk.core.ValueInput.createByReal(mm(PLATE_THK_MM)),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    plate_body = ext_base.bodies.item(0)
    plate_body.name = "Fit_Gauge_Plate"

    # 2) Tum Boydan Delikler: 5 adet gecme soketi + M3 gecis + M3 self-tap + M3 somun merkezi
    sk_holes = comp.sketches.add(xy_plane)
    circles_h = sk_holes.sketchCurves.sketchCircles

    # Ust sira (Y = 35 mm): +0.10, +0.15, +0.20, +0.25, +0.30 mm tek tarafli bosluk
    fit_x = (10.0, 24.0, 38.0, 52.0, 66.0)
    fit_dias = (10.20, 10.30, 10.40, 10.50, 10.60)
    for x_mm, d_mm in zip(fit_x, fit_dias):
        add_circle(circles_h, x_mm, 35.0, d_mm)

    # Alt sira (Y = 12 mm): M3 serbest gecis (3.40), M3 self-tap (2.70), somun ic delik (3.40)
    add_circle(circles_h, 12.0, 12.0, 3.40)
    add_circle(circles_h, 27.0, 12.0, 2.70)
    add_circle(circles_h, 64.0, 12.0, 3.40)

    cut_profs = adsk.core.ObjectCollection.create()
    for p_idx in range(sk_holes.profiles.count):
        cut_profs.add(sk_holes.profiles.item(p_idx))

    cut_in = extrudes.createInput(cut_profs, adsk.fusion.FeatureOperations.CutFeatureOperation)
    cut_in.setAllExtent(adsk.fusion.ExtentDirections.PositiveExtentDirection)
    cut_in.participantBodies = [plate_body]
    extrudes.add(cut_in)

    # 3) Ust Yuzey Ozellikleri (Z = 5 mm duzlemi): M3 insert kulesi + 3 duvar kanatcigi
    planes = comp.constructionPlanes
    pl_in = planes.createInput()
    pl_in.setByOffset(xy_plane, adsk.core.ValueInput.createByReal(mm(PLATE_THK_MM)))
    top_plane = planes.add(pl_in)

    sk_boss = comp.sketches.add(top_plane)
    # M3 insert kulesi (X=45, Y=12, Ø8.00 mm dis, Ø4.00 mm ic delik halka profili)
    add_circle(sk_boss.sketchCurves.sketchCircles, 45.0, 12.0, 8.00)
    add_circle(sk_boss.sketchCurves.sketchCircles, 45.0, 12.0, 4.00)

    boss_profs = adsk.core.ObjectCollection.create()
    for p_idx in range(sk_boss.profiles.count):
        prof = sk_boss.profiles.item(p_idx)
        if prof.profileLoops.count == 2:
            boss_profs.add(prof)

    extrudes.addSimple(
        boss_profs,
        adsk.core.ValueInput.createByReal(mm(INSERT_BOSS_H_MM)),
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )

    # Orta sira (Y=24): 1.20 / 1.60 / 2.40 mm duvar esneme kanatciklari (9 mm genislik)
    sk_fins = comp.sketches.add(top_plane)
    for fx_mm, fthk_mm in ((12.5, 1.20), (27.5, 1.60), (42.5, 2.40)):
        add_center_rect(sk_fins.sketchCurves.sketchLines, fx_mm, 24.0, 9.0, fthk_mm)

    fin_profs = adsk.core.ObjectCollection.create()
    for p_idx in range(sk_fins.profiles.count):
        fin_profs.add(sk_fins.profiles.item(p_idx))

    extrudes.addSimple(
        fin_profs,
        adsk.core.ValueInput.createByReal(mm(7.0)),
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )

    # 4) Altigen M3 Somun Tuzagi (Z=5'ten asagi 2.6 mm cep) ve Ø4.00 insert kor delik taban temizligi
    sk_nut = comp.sketches.add(top_plane)
    add_hex_polygon(sk_nut.sketchCurves.sketchLines, 64.0, 12.0, 5.75)
    nut_in = extrudes.createInput(
        sk_nut.profiles.item(0), adsk.fusion.FeatureOperations.CutFeatureOperation
    )
    nut_in.setOneSideExtent(
        adsk.fusion.DistanceExtentDefinition.create(
            adsk.core.ValueInput.createByReal(mm(NUT_POCKET_MM))
        ),
        adsk.fusion.ExtentDirections.NegativeExtentDirection,
    )
    nut_in.participantBodies = [plate_body]
    extrudes.add(nut_in)

    # 4b) Gecme deligi sira noktalari (1..5 nokta, Ø1.2 mm x 0.6 mm oyma)
    sk_dots = comp.sketches.add(top_plane)
    for idx, x_mm in enumerate(fit_x):
        n_dots = idx + 1
        for d in range(n_dots):
            dot_x = x_mm + (d - (n_dots - 1) * 0.5) * 2.0
            add_circle(sk_dots.sketchCurves.sketchCircles, dot_x, 43.0, 1.2)
    dot_profs = adsk.core.ObjectCollection.create()
    for p_idx in range(sk_dots.profiles.count):
        dot_profs.add(sk_dots.profiles.item(p_idx))
    dot_in = extrudes.createInput(dot_profs, adsk.fusion.FeatureOperations.CutFeatureOperation)
    dot_in.setOneSideExtent(
        adsk.fusion.DistanceExtentDefinition.create(adsk.core.ValueInput.createByReal(mm(0.6))),
        adsk.fusion.ExtentDirections.NegativeExtentDirection,
    )
    dot_in.participantBodies = [plate_body]
    extrudes.add(dot_in)

    # 5) Ayri Test Pimi Govdesi (Ø10.00 mm mil + Ø15.00 mm tutma tabani)
    sk_plug = comp.sketches.add(xy_plane)
    add_circle(sk_plug.sketchCurves.sketchCircles, 92.0, 23.0, 15.00)
    plug_ext = extrudes.addSimple(
        sk_plug.profiles.item(0),
        adsk.core.ValueInput.createByReal(mm(4.0)),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    plug_body = plug_ext.bodies.item(0)
    plug_body.name = "Test_Plug_10mm"

    pl_plug_in = planes.createInput()
    pl_plug_in.setByOffset(xy_plane, adsk.core.ValueInput.createByReal(mm(4.0)))
    plug_plane = planes.add(pl_plug_in)
    sk_shaft = comp.sketches.add(plug_plane)
    add_circle(sk_shaft.sketchCurves.sketchCircles, 92.0, 23.0, 10.00)
    extrudes.addSimple(
        sk_shaft.profiles.item(0),
        adsk.core.ValueInput.createByReal(mm(10.0)),
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )

    # 6) Alt kenarlara 0.45 mm x 45 deg fil ayagi pahi
    bottom_edges = adsk.core.ObjectCollection.create()
    for b in (plate_body, plug_body):
        for e_idx in range(b.edges.count):
            edge = b.edges.item(e_idx)
            bb_e = edge.boundingBox
            if abs(bb_e.minPoint.z) < 1e-4 and abs(bb_e.maxPoint.z) < 1e-4:
                bottom_edges.add(edge)

    if bottom_edges.count > 0:
        chamfers = comp.features.chamferFeatures
        ch_in = chamfers.createInput2()
        ch_in.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
            bottom_edges, adsk.core.ValueInput.createByReal(mm(0.45)), False
        )
        chamfers.add(ch_in)

    # 7) STL ve 3MF Disa Aktarim
    export_mgr = design.exportManager
    stl_path = os.path.join(EXPORT_DIR, "Maker_FDM_Fit_Gauge.stl")
    stl_opts = export_mgr.createSTLExportOptions(comp, stl_path)
    stl_opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
    stl_opts.isBinaryFormat = True
    export_mgr.execute(stl_opts)
    print(f"EXPORTED TEST GAUGE STL: {stl_path}")

    if hasattr(export_mgr, "createC3MFExportOptions"):
        mf_path = os.path.join(EXPORT_DIR, "Maker_FDM_Fit_Gauge.3mf")
        mf_opts = export_mgr.createC3MFExportOptions(comp, mf_path)
        export_mgr.execute(mf_opts)
        print(f"EXPORTED TEST GAUGE 3MF: {mf_path}")
