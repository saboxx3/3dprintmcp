"""Fusion 360 MCP Parametrik 3D Baskı Bootstrap Şablonu.

Bu şablon doğrudan `fusion_mcp_execute` (featureType: "script") içine
uyarlanarak çalıştırılmak üzere tasarlanmıştır:
- İç birim dönüşümü: 1 cm = 10 mm -> mm(val)
- Hata yutan try/except içermez (MCP kuralı).
- `MATERIAL` ve `NOZZLE_MM` seçimine göre material-tolerance-matrix.md'deki
  FDM toleranslarını otomatik seçer.
- Var olan parametreleri varsayılan olarak EZMEZ (teşhis sonrası elle ayarlanan
  `fit_slip` vb. değerler yeniden çalıştırmada korunur).
"""

import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
MATERIAL = "PETG"         # "PLA" | "TOUGH_PLA" (PLA+) | "PETG" | "PETG-CF" | "ABS" | "ASA" | "TPU"
LAYER_MM = 0.2
# `printer_profile_memory.py export-bootstrap --material <FILAMENT>` ciktisini AYNEN yapistir.
# Doluysa asagidaki NOZZLE_MM / PRINTER_TIER / CALIBRATED_FIT_SLIP_MM yedeklerini ezer.
PRINTER_PROFILE = None
# Yalnizca profil yoksa kullanilan yedek degerler:
NOZZLE_MM = 0.4                      # 0.4 | 0.6 | 0.8
PRINTER_TIER = "modern_calibrated"   # "modern_calibrated" | "standard_classic"
CALIBRATED_FIT_SLIP_MM = None        # Maker_FDM_Fit_Gauge ile olculmus deger (malzemeyi ezer)
COMPONENTS = ["Reference_BOM", "Enclosure_Base", "Enclosure_Lid"]  # Tasarim Onay Ozeti'ndeki adlar
OVERWRITE_EXISTING = False  # True: mevcut parametre ifadelerini de bu degerlere sifirla
# False: acik belge bu sablonla kurulmamis baska bir tasarim iceriyorsa script DURUR (kullanicinin
# calismasini bozmamak icin). Yalnizca kullanici mevcut belgeye eklemeyi acikca istediyse True yap.
ALLOW_NON_EMPTY_DOCUMENT = False
# Projeye ozel BOM parametreleri: (isim, ifade, birim, aciklama)
EXTRA_PARAMS = [
    # ("pcb_len", "85.0 mm", "mm", "RPi 4B kart boyu - datasheets.raspberrypi.com"),
]

# material-tolerance-matrix.md ile birebir (tek tarafli, 0.4 mm nozzle).
# printer_profile_memory.py MATERIAL_BASE_FIT_SLIP_MM ile ayni; validate_skill_tree.py esitligi denetler.
MATERIAL_FITS_MM = {
    #        fit_press, fit_slip, fit_loose, fit_hinge, corner_r
    "PLA": (0.06, 0.20, 0.30, 0.35, 2.0),
    "TOUGH_PLA": (0.06, 0.20, 0.30, 0.35, 2.0),
    "PETG": (0.08, 0.25, 0.35, 0.40, 2.0),
    "PETG-CF": (0.08, 0.25, 0.35, 0.40, 2.0),
    "ABS": (0.10, 0.28, 0.38, 0.42, 3.0),
    "ASA": (0.10, 0.28, 0.38, 0.42, 3.0),
    "TPU": (0.00, 0.30, 0.40, 0.50, 1.0),
}
MATERIAL_ALIASES = {
    "PLA+": "TOUGH_PLA", "PLA_PLUS": "TOUGH_PLA", "TOUGH_PLA": "TOUGH_PLA", "TOUGHPLA": "TOUGH_PLA",
    "PETG_CF": "PETG-CF", "PETGCF": "PETG-CF", "TPU_95A": "TPU", "TPU95A": "TPU",
}


def normalize_material(name: str) -> str:
    key = name.strip().upper().replace(" ", "_")
    return MATERIAL_ALIASES.get(key, key)


def mm(val: float) -> float:
    """Milimetreyi Fusion dahili birimi santimetreye (cm) çevirir."""
    return float(val) / 10.0


def upsert_param(
    user_params: adsk.fusion.UserParameters,
    name: str,
    expr: str,
    unit: str,
    comment: str,
) -> str:
    """UserParameter yoksa olusturur; varsa OVERWRITE_EXISTING'e gore gunceller.

    Donus: "created" | "updated" | "kept"
    """
    existing = user_params.itemByName(name)
    if existing is not None:
        if not OVERWRITE_EXISTING:
            return "kept"
        existing.expression = expr
        existing.comment = comment
        return "updated"
    user_params.add(name, adsk.core.ValueInput.createByString(expr), unit, comment)
    return "created"


def ensure_component(
    root_comp: adsk.fusion.Component,
    comp_name: str,
) -> adsk.fusion.Occurrence:
    """Root altında verilen isimde bileşen yoksa oluşturur, varsa döndürür."""
    for i in range(root_comp.occurrences.count):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == comp_name:
            return occ
    occ = root_comp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = comp_name
    return occ


def check_timeline_health(design: adsk.fusion.Design) -> list:
    """Sağlıksız (hata/uyarı veren) timeline öğelerini listeler."""
    issues = []
    for i in range(design.timeline.count):
        item = design.timeline.item(i)
        if item.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            issues.append(f"{item.name}: {item.errorOrWarningMessage}")
    return issues


def resolve_printer() -> dict:
    """PRINTER_PROFILE (tercih edilen) veya yedek sabitlerden yazici ayarlarini cozer."""
    if PRINTER_PROFILE is not None:
        prof = PRINTER_PROFILE
        return {
            "source": f"profil: {prof.get('model', '?')}",
            "nozzle": float(prof["nozzle_dia_mm"]),
            "tier": prof["tier"],
            "calibrated_slip": float(prof["fit_slip_mm"]) if prof.get("fit_slip_calibrated") else None,
            "bed": [float(v) for v in prof["bed_xyz_mm"]] if prof.get("bed_xyz_mm") else None,
        }
    return {
        "source": "yedek sabitler (PRINTER_PROFILE bos!)",
        "nozzle": float(NOZZLE_MM),
        "tier": PRINTER_TIER,
        "calibrated_slip": float(CALIBRATED_FIT_SLIP_MM) if CALIBRATED_FIT_SLIP_MM is not None else None,
        "bed": None,
    }


def foreign_content(design: adsk.fusion.Design) -> list:
    """Bu sablonla kurulmamis mevcut tasarim icerigini listeler (bos belgede [] doner)."""
    root = design.rootComponent
    known = set(COMPONENTS)
    found = []
    for i in range(root.occurrences.count):
        name = root.occurrences.item(i).component.name
        if name not in known:
            found.append(f"bilesen '{name}'")
    if root.bRepBodies.count:
        found.append(f"{root.bRepBodies.count} kok govde")
    if root.meshBodies.count:
        found.append(f"{root.meshBodies.count} mesh govde")
    if root.sketches.count:
        found.append(f"{root.sketches.count} kok sketch")
    return found


def build_base_params(printer: dict) -> list:
    mat = normalize_material(MATERIAL)
    if mat not in MATERIAL_FITS_MM:
        raise ValueError(f"Desteklenmeyen FDM malzemesi: {MATERIAL} (secenekler: {sorted(MATERIAL_FITS_MM)})")
    f_press, f_slip, f_loose, f_hinge, corner = MATERIAL_FITS_MM[mat]
    nozzle, tier = printer["nozzle"], printer["tier"]
    # 0.4 mm'den buyuk nozzle duzeltmesi (material-tolerance-matrix.md Bolum 4)
    big_nozzle_add = 0.05 if nozzle > 0.45 else 0.0
    if tier not in ("modern_calibrated", "standard_classic"):
        raise ValueError(f"Gecersiz yazici sinifi (tier): {tier}")
    tier_add = 0.05 if tier == "standard_classic" else 0.0
    slip = (
        printer["calibrated_slip"]
        if printer["calibrated_slip"] is not None
        else f_slip + big_nozzle_add + tier_add
    )
    # Kalibre slip varsa diger gecmeler ayni farkla kaydirilir
    shift = slip - f_slip
    elephant = 0.55 if tier == "standard_classic" else 0.40
    wall_mult = 4 if nozzle <= 0.45 else 3
    if mat == "TPU":
        wall_mult += 1  # esnek malzemede ince duvar burkulur/yirtilir

    bed_params = []
    if printer["bed"]:
        for axis, val in zip(("x", "y", "z"), printer["bed"]):
            bed_params.append((f"bed_{axis}", f"{val:.1f} mm", "mm", f"Yazici tabla {axis.upper()} siniri"))

    return bed_params + [
        ("nozzle_dia", f"{nozzle:.2f} mm", "mm", "FDM nozzle capi"),
        ("layer_h", f"{LAYER_MM:.2f} mm", "mm", "FDM katman yuksekligi"),
        ("wall_t", f"{wall_mult} * nozzle_dia", "mm", "Nozzle kati dikey duvar kalinligi"),
        ("floor_t", "6 * layer_h", "mm", "Katman kati taban/tavan kalinligi"),
        ("fit_press", f"{f_press:.2f} mm", "mm", f"{mat} tek tarafli siki gecme"),
        ("fit_slip", f"{slip:.2f} mm", "mm", f"{mat} tek tarafli kayar/kapak gecme"),
        ("fit_loose", f"{f_loose + shift:.2f} mm", "mm", f"{mat} tek tarafli rahat gecme"),
        ("fit_hinge", f"{f_hinge + shift:.2f} mm", "mm", f"{mat} hareketli/mentese boslugu"),
        ("hole_comp", "0.2 mm", "mm", "Dikey delik cap telafisi (kumpas teshisiyle guncellenir)"),
        ("elephant_chamfer", f"{elephant:.2f} mm", "mm", "Tabla temas kenari fil ayagi pahi"),
        ("corner_r", f"{corner:.1f} mm", "mm", "Dis dikey kose radyusu (ABS/ASA warping icin >= 3)"),
        ("lip_h", "2.4 mm", "mm", "Kapak oturma dudagi yuksekligi"),
        ("lip_t", "1.2 mm", "mm", "Kapak dudagi kalinligi (min 1.0-1.2 mm / ~0.5 * wall_t)"),
    ]


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif bir Fusion 360 Design belgesi bulunamadi.")

    # Belge korumasi: hicbir sey degistirmeden ONCE kontrol et
    already_bootstrapped = design.userParameters.itemByName("fit_slip") is not None
    foreign = foreign_content(design)
    if foreign and not already_bootstrapped and not ALLOW_NON_EMPTY_DOCUMENT:
        raise RuntimeError(
            "DURDURULDU: Acik belge baska bir tasarim iceriyor ("
            + ", ".join(foreign)
            + "). Kullanicidan yeni bos bir Fusion belgesi acmasini isteyin; "
            "mevcut belgeye eklemeyi acikca isterse ALLOW_NON_EMPTY_DOCUMENT = True yapin."
        )

    printer = resolve_printer()

    if design.designType != adsk.fusion.DesignTypes.ParametricDesignType:
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType

    design.fusionUnitsManager.distanceDisplayUnits = (
        adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    )

    root_comp = design.rootComponent
    user_params = design.userParameters

    status = {"created": [], "updated": [], "kept": []}
    for pname, expr, unit, comment in build_base_params(printer) + list(EXTRA_PARAMS):
        status[upsert_param(user_params, pname, expr, unit, comment)].append(pname)

    occs = [ensure_component(root_comp, name) for name in COMPONENTS]

    issues = check_timeline_health(design)
    print(
        f"Bootstrap OK | Material: {normalize_material(MATERIAL)} | Nozzle: {printer['nozzle']} mm | "
        f"Layer: {LAYER_MM} mm | Yazici: {printer['source']}"
    )
    if printer["bed"] is None:
        print("UYARI: PRINTER_PROFILE bos -> bed_x/y/z yazilmadi; export-bootstrap ciktisini yapistirin.")
    if foreign:
        print(f"Not: belgede onceden var olan icerik: {foreign}")
    print(f"Params created: {status['created']}")
    print(f"Params updated: {status['updated']}")
    if status["kept"]:
        print(f"Params KEPT (mevcut degerler korundu): {status['kept']}")
    print(f"Components: {[o.component.name for o in occs]} | Timeline issues: {len(issues)}")
    for issue in issues:
        print("ISSUE:", issue)
