"""Fusion 360 MCP Kalite Kontrol (Interference + BoundingBox + Section Analysis) Şablonu.

`fusion_mcp_execute` (featureType: "script") ile çalıştırılır.
- Hata yutan try/except içermez.
- Reference_BOM (ve TÜM alt bileşenleri) ile basılacak gövdeler arasındaki
  çakışmaları kontrol eder; remix yedeği / export / test bileşenlerini hariç tutar.
- Gövde boyutlarını yazıcı tabla sınırıyla karşılaştırır.
- `SECTION_PLANES` listesindeki her düzlemden isimli SectionAnalysis oluşturur
  (veya günceller). Ekran görüntüsü alındıktan sonra kesitleri gizlemek için
  bu scripti tekrar çalıştırma (çakışma analizi pahalıdır); SKILL.md Aşama 5.2'deki
  kısa gizleme snippet'ini kullan.
- Son satırda tek bakışta okunabilir `QA VERDICT: PASS|FAIL` özeti basar.
"""

import adsk.core
import adsk.fusion


# --- Projeye Gore Uyarlanacak Ayarlar ---
BED_SIZE_MM = (220.0, 220.0, 250.0)  # Yazici tabla X, Y, Z sinirlari
SHOW_SECTIONS = True
# (isim, "XY" | "XZ" | "YZ", ofset_mm) -> kritik montaj eksenlerinden gecirin
SECTION_PLANES = [
    ("QA_Section_XZ", "XZ", 0.0),
    ("QA_Section_YZ", "YZ", 0.0),
]

REFERENCE_PREFIXES = ("Reference_BOM",)
# Ne baski parcasi ne referans: tamamen yok sayilir
IGNORED_PREFIXES = (
    "Original_Reference",
    "Print_Plate_Export",
    "Test_Coupons_Export",
    "Remix_Output_Export",
    "Maker_FDM_Fit_Gauge",
)


def path_has_prefix(occ: adsk.fusion.Occurrence, prefixes: tuple) -> bool:
    """Occurrence yolundaki herhangi bir segment oneke uyuyorsa True (ic ice bilesenler dahil)."""
    for seg in occ.fullPathName.split("+"):
        if seg.startswith(prefixes):
            return True
    return False


def collect_bodies(root_comp: adsk.fusion.Component):
    """Basılacak gövdeler ile Reference_BOM gövdelerini ayırır."""
    printable = adsk.core.ObjectCollection.create()
    reference = adsk.core.ObjectCollection.create()

    for i in range(root_comp.bRepBodies.count):
        body = root_comp.bRepBodies.item(i)
        if body.isSolid:
            printable.add(body)

    for occ in root_comp.allOccurrences:
        if path_has_prefix(occ, IGNORED_PREFIXES):
            continue
        target = reference if path_has_prefix(occ, REFERENCE_PREFIXES) else printable
        for j in range(occ.bRepBodies.count):
            body = occ.bRepBodies.item(j)
            if body.isSolid:
                target.add(body)

    return printable, reference


def plane_for(root_comp: adsk.fusion.Component, key: str) -> adsk.fusion.ConstructionPlane:
    planes = {
        "XY": root_comp.xYConstructionPlane,
        "XZ": root_comp.xZConstructionPlane,
        "YZ": root_comp.yZConstructionPlane,
    }
    return planes[key.upper()]


def create_or_reset_section(
    root_comp: adsk.fusion.Component,
    name: str,
    plane: adsk.fusion.ConstructionPlane,
    offset_cm: float,
    visible: bool,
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


def body_label(body: adsk.fusion.BRepBody) -> str:
    occ = body.assemblyContext
    owner = occ.name if occ is not None else body.parentComponent.name
    return f"{owner}:{body.name}"


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif Fusion 360 Design bulunamadi.")

    root_comp = design.rootComponent
    printable, reference = collect_bodies(root_comp)

    print(f"Printable solid count: {printable.count} | Reference_BOM count: {reference.count}")

    # 1) Boyut (mm) ve tabla siniri kontrolu (montaj yonunde; nihai kontrol export scriptinde)
    bed_sorted = sorted(BED_SIZE_MM)
    oversize = 0
    for i in range(printable.count):
        b = printable.item(i)
        bb = b.boundingBox
        dx = (bb.maxPoint.x - bb.minPoint.x) * 10.0
        dy = (bb.maxPoint.y - bb.minPoint.y) * 10.0
        dz = (bb.maxPoint.z - bb.minPoint.z) * 10.0
        flag = ""
        # Herhangi bir yonde sigabilir mi? (siralanmis boyut karsilastirmasi)
        if any(p > q for p, q in zip(sorted((dx, dy, dz)), bed_sorted)):
            flag = "  [KRITIK: TABLAYA SIGMAZ]"
            oversize += 1
        print(f"BODY '{body_label(b)}' -> {dx:.2f} x {dy:.2f} x {dz:.2f} mm{flag}")

    # 2) Cakisma Testi (Tum yazdirilabilir govdeler + Reference_BOM birlikte)
    all_check = adsk.core.ObjectCollection.create()
    for i in range(printable.count):
        all_check.add(printable.item(i))
    for i in range(reference.count):
        all_check.add(reference.item(i))

    interference_count = 0
    if all_check.count >= 2:
        int_input = design.createInterferenceInput(all_check)
        int_input.areCoincidentFacesIncluded = False
        results = design.analyzeInterference(int_input)
        interference_count = results.count
        print(f"INTERFERENCE COUNT: {results.count}")
        for k in range(results.count):
            res = results.item(k)
            vol_mm3 = res.interferenceBody.volume * 1000.0
            print(
                f"  COLLISION #{k+1}: {body_label(res.entityOne)} <-> {body_label(res.entityTwo)}"
                f" | Vol = {vol_mm3:.2f} mm^3"
            )
    else:
        print("INTERFERENCE COUNT: 0 (yeterli govde cifti yok)")

    # 3) Kesit Analizleri
    for sec_name, plane_key, offset_mm in SECTION_PLANES:
        sec = create_or_reset_section(
            root_comp,
            name=sec_name,
            plane=plane_for(root_comp, plane_key),
            offset_cm=offset_mm / 10.0,
            visible=SHOW_SECTIONS,
        )
        print(f"SECTION: {sec.name} ({plane_key} @ {offset_mm:.2f} mm) | visible={sec.isLightBulbOn}")

    # 4) Timeline Saglik Ozeti
    unhealthy = []
    for i in range(design.timeline.count):
        item = design.timeline.item(i)
        if item.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            unhealthy.append(f"{item.name}: {item.errorOrWarningMessage}")
    print(f"UNHEALTHY TIMELINE ITEMS: {len(unhealthy)}")
    for u in unhealthy:
        print(" ", u)

    verdict = "PASS" if (interference_count == 0 and not unhealthy and oversize == 0) else "FAIL"
    print(
        f"QA VERDICT: {verdict} | interference={interference_count} | "
        f"unhealthy={len(unhealthy)} | oversize={oversize}"
    )
