"""Fusion 360 MCP Parametrik 3D Baskı Bootstrap Şablonu.

Bu şablon doğrudan `fusion_mcp_execute` (featureType: "script") içine
uyarlanarak çalıştırılmak üzere tasarlanmıştır:
- İç birim dönüşümü: 1 cm = 10 mm -> mm(val)
- Hata yutan try/except içermez (MCP kuralı).
- Standart FDM User Parameters ve bileşen iskeletini kurar.
"""

import adsk.core
import adsk.fusion


def mm(val: float) -> float:
    """Milimetreyi Fusion dahili birimi santimetreye (cm) çevirir."""
    return float(val) / 10.0


def upsert_param(
    user_params: adsk.fusion.UserParameters,
    name: str,
    expr: str,
    unit: str,
    comment: str,
) -> adsk.fusion.UserParameter:
    """UserParameter varsa ifadesini günceller, yoksa yeni oluşturur."""
    existing = user_params.itemByName(name)
    if existing is not None:
        existing.expression = expr
        existing.comment = comment
        return existing
    val_input = adsk.core.ValueInput.createByString(expr)
    return user_params.add(name, val_input, unit, comment)


def ensure_component(
    root_comp: adsk.fusion.Component,
    comp_name: str,
) -> adsk.fusion.Occurrence:
    """Root altında verilen isimde bileşen yoksa oluşturur, varsa döndürür."""
    for i in range(root_comp.occurrences.count):
        occ = root_comp.occurrences.item(i)
        if occ.component.name == comp_name:
            return occ
    transform = adsk.core.Matrix3D.create()
    occ = root_comp.occurrences.addNewComponent(transform)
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

    # --- Temel FDM Yazici ve Tolerans Parametreleri (Projeye gore uyarla) ---
    base_params = [
        ("nozzle_dia", "0.4 mm", "mm", "FDM nozzle capi"),
        ("layer_h", "0.2 mm", "mm", "FDM katman yuksekligi"),
        ("wall_t", "4 * nozzle_dia", "mm", "Nozzle kati dikey duvar kalinligi"),
        ("floor_t", "6 * layer_h", "mm", "Katman kati taban/tavan kalinligi"),
        ("fit_slip", "0.25 mm", "mm", "Tek tarafli kayar/kapak gecme boslugu"),
        ("fit_press", "0.08 mm", "mm", "Tek tarafli siki gecme boslugu"),
        ("elephant_chamfer", "0.45 mm", "mm", "Tabla temas kenari fil ayagi pahi"),
        ("corner_r", "3.0 mm", "mm", "Dis dikey kose radyusu"),
        ("lip_h", "2.4 mm", "mm", "Kapak oturma dudagi yuksekligi"),
    ]

    for pname, expr, unit, comment in base_params:
        upsert_param(user_params, pname, expr, unit, comment)

    # --- Standart Bilesen Iskeleti ---
    ref_occ = ensure_component(root_comp, "Reference_BOM")
    base_occ = ensure_component(root_comp, "Enclosure_Base")
    lid_occ = ensure_component(root_comp, "Enclosure_Lid")

    issues = check_timeline_health(design)
    print(
        f"Bootstrap OK | Components: {ref_occ.component.name}, "
        f"{base_occ.component.name}, {lid_occ.component.name} | "
        f"Timeline issues: {len(issues)}"
    )
    for issue in issues:
        print("ISSUE:", issue)
