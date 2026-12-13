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
MATERIAL = "PETG"         # "PLA" | "PETG" | "ABS" | "ASA"
NOZZLE_MM = 0.4           # 0.4 | 0.6 | 0.8
LAYER_MM = 0.2
# printer_profile_memory.py get ciktisindan doldur:
PRINTER_TIER = "modern_calibrated"   # "modern_calibrated" | "standard_classic"
CALIBRATED_FIT_SLIP_MM = None        # Profilde fit_slip_calibrated=true ise o deger (malzemeyi ezer)
COMPONENTS = ["Reference_BOM", "Enclosure_Base", "Enclosure_Lid"]
OVERWRITE_EXISTING = False  # True: mevcut parametre ifadelerini de bu degerlere sifirla
# Projeye ozel BOM parametreleri: (isim, ifade, birim, aciklama)
EXTRA_PARAMS = [
    # ("pcb_len", "85.0 mm", "mm", "RPi 4B kart boyu - datasheets.raspberrypi.com"),
]

# material-tolerance-matrix.md ile birebir (tek tarafli, 0.4 mm nozzle)
MATERIAL_FITS_MM = {
    #        fit_press, fit_slip, fit_loose, fit_hinge, corner_r
    "PLA": (0.06, 0.20, 0.30, 0.35, 2.0),
    "PETG": (0.08, 0.25, 0.35, 0.40, 2.0),
    "ABS": (0.10, 0.28, 0.38, 0.42, 3.0),
    "ASA": (0.10, 0.28, 0.38, 0.42, 3.0),
}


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


def build_base_params() -> list:
    mat = MATERIAL.upper()
    if mat not in MATERIAL_FITS_MM:
        raise ValueError(f"Desteklenmeyen FDM malzemesi: {MATERIAL} (yalnizca PLA/PETG/ABS/ASA)")
    f_press, f_slip, f_loose, f_hinge, corner = MATERIAL_FITS_MM[mat]
    # 0.6 / 0.8 mm nozzle duzeltmesi (material-tolerance-matrix.md Bolum 4)
    big_nozzle_add = 0.05 if NOZZLE_MM > 0.45 else 0.0
    if PRINTER_TIER not in ("modern_calibrated", "standard_classic"):
        raise ValueError(f"Gecersiz PRINTER_TIER: {PRINTER_TIER}")
    tier_add = 0.05 if PRINTER_TIER == "standard_classic" else 0.0
    slip = (
        float(CALIBRATED_FIT_SLIP_MM)
        if CALIBRATED_FIT_SLIP_MM is not None
        else f_slip + big_nozzle_add + tier_add
    )
    # Kalibre slip varsa diger gecmeler ayni farkla kaydirilir
    shift = slip - f_slip
    elephant = 0.55 if PRINTER_TIER == "standard_classic" else 0.40
    wall_mult = 4 if NOZZLE_MM <= 0.45 else 3

    return [
        ("nozzle_dia", f"{NOZZLE_MM:.2f} mm", "mm", "FDM nozzle capi"),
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

    if design.designType != adsk.fusion.DesignTypes.ParametricDesignType:
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType

    design.fusionUnitsManager.distanceDisplayUnits = (
        adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    )

    root_comp = design.rootComponent
    user_params = design.userParameters

    status = {"created": [], "updated": [], "kept": []}
    for pname, expr, unit, comment in build_base_params() + list(EXTRA_PARAMS):
        status[upsert_param(user_params, pname, expr, unit, comment)].append(pname)

    occs = [ensure_component(root_comp, name) for name in COMPONENTS]

    issues = check_timeline_health(design)
    print(f"Bootstrap OK | Material: {MATERIAL} | Nozzle: {NOZZLE_MM} mm | Layer: {LAYER_MM} mm")
    print(f"Params created: {status['created']}")
    print(f"Params updated: {status['updated']}")
    if status["kept"]:
        print(f"Params KEPT (mevcut degerler korundu): {status['kept']}")
    print(f"Components: {[o.component.name for o in occs]} | Timeline issues: {len(issues)}")
    for issue in issues:
        print("ISSUE:", issue)
