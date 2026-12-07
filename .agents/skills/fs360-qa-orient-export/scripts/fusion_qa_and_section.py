"""Fusion 360 MCP Kalite Kontrol (Interference + BoundingBox + Section Analysis) Şablonu.

`fusion_mcp_execute` (featureType: "script") ile çalıştırılır.
- Hata yutan try/except içermez.
- Reference_BOM ile basılacak gövdeler arasındaki çakışmaları kontrol eder.
- Kritik merkez düzleminden isimli bir SectionAnalysis oluşturur (veya günceller).
"""

import adsk.core
import adsk.fusion


EXCLUDED_PREFIXES = ("Reference_BOM", "Print_Plate_Export")


def collect_bodies(root_comp: adsk.fusion.Component):
    """Basılacak gövdeler ile Reference_BOM gövdelerini ayırır."""
    printable = adsk.core.ObjectCollection.create()
    reference = adsk.core.ObjectCollection.create()

    for i in range(root_comp.bRepBodies.count):
        body = root_comp.bRepBodies.item(i)
        if body.isSolid:
            printable.add(body)

    for occ in root_comp.allOccurrences:
        cname = occ.component.name
        if cname.startswith("Print_Plate_Export"):
            continue
        target = reference if cname.startswith("Reference_BOM") else printable
        for j in range(occ.bRepBodies.count):
            body = occ.bRepBodies.item(j)
            if body.isSolid:
                target.add(body)

    return printable, reference


def create_or_reset_section(
    root_comp: adsk.fusion.Component,
    name: str,
    plane: adsk.fusion.ConstructionPlane,
    offset_cm: float,
    visible: bool = True,
) -> adsk.fusion.SectionAnalysis:
    """Aynı isimde kesit analizi varsa kaldırıp güncel kesiti oluşturur."""
    sections = root_comp.analyses.sectionAnalyses
    for i in range(sections.count - 1, -1, -1):
        sec = sections.item(i)
        if sec.name == name:
            sec.deleteMe()

    sec_input = sections.createInput(plane, offset_cm)
    sec = sections.add(sec_input)
    sec.name = name
    sec.isLightBulbOn = visible
    return sec


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    root_comp = design.rootComponent
    printable, reference = collect_bodies(root_comp)

    print(f"Printable solid count: {printable.count} | Reference_BOM count: {reference.count}")

    # 1) Boyut (mm) ve Timeline Kontrolu
    for i in range(printable.count):
        b = printable.item(i)
        bb = b.boundingBox
        dx = (bb.maxPoint.x - bb.minPoint.x) * 10.0
        dy = (bb.maxPoint.y - bb.minPoint.y) * 10.0
        dz = (bb.maxPoint.z - bb.minPoint.z) * 10.0
        print(f"BODY '{b.parentComponent.name}:{b.name}' -> {dx:.2f} x {dy:.2f} x {dz:.2f} mm")

    # 2) Cakisma Testi (Tum yazdirilabilir govdeler + Reference_BOM birlikte)
    all_check = adsk.core.ObjectCollection.create()
    for i in range(printable.count):
        all_check.add(printable.item(i))
    for i in range(reference.count):
        all_check.add(reference.item(i))

    if all_check.count >= 2:
        int_input = design.createInterferenceInput(all_check)
        int_input.areCoincidentFacesIncluded = False
        results = design.analyzeInterference(int_input)
        print(f"INTERFERENCE COUNT: {results.count}")
        for k in range(results.count):
            res = results.item(k)
            vol_mm3 = res.interferenceBody.volume * 1000.0
            print(
                f"  COLLISION #{k+1}: {res.entityOne.parentComponent.name}:{res.entityOne.name}"
                f" <-> {res.entityTwo.parentComponent.name}:{res.entityTwo.name}"
                f" | Vol = {vol_mm3:.2f} mm^3"
            )
    else:
        print("INTERFERENCE COUNT: 0 (yeterli govde cifti yok)")

    # 3) Kesit Analizi (Varsayilan XZ merkez duzlemi; projeye gore ofset verilebilir)
    sec = create_or_reset_section(
        root_comp,
        name="QA_Section_Center_XZ",
        plane=root_comp.xZConstructionPlane,
        offset_cm=0.0,
        visible=True,
    )
    print(f"SECTION CREATED: {sec.name} | visible={sec.isLightBulbOn}")

    # 4) Timeline Saglik Ozeti
    unhealthy = []
    for i in range(design.timeline.count):
        item = design.timeline.item(i)
        if item.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            unhealthy.append(f"{item.name}: {item.errorOrWarningMessage}")
    print(f"UNHEALTHY TIMELINE ITEMS: {len(unhealthy)}")
    for u in unhealthy:
        print(" ", u)
