"""Bağımsız FDM Yapısal Mukavemet, Sünme (Creep), Sıcaklık ve Emniyet Katsayısı Hesaplayıcısı.

Yük durumları (`--case`):
- cantilever : tek ucu ankastre, ucundan yüklü kiriş (raf braketi, kanca kolu)
- simply     : iki ucu basit mesnetli, ortasından yüklü kiriş (köprü, taşıyıcı çubuk)
- tension    : delikli kulak/plaka çekmesi, delik üzerinden net kesit (askı kulağı)

Kesit: `--width-mm` (genişlik), `--height-mm` (yük yönündeki yükseklik / kulak kalınlığı),
`--wall-mm` (perimeter kabuk kalınlığı; 0 = dolu kesit; dolgu muhafazakâr olarak ihmal edilir).

Kullanım (herhangi bir proje dizininden <SKILL_DIR> ile):
    python -B "<SKILL_DIR>/scripts/structural_calc.py" --demo
    python -B "<SKILL_DIR>/scripts/structural_calc.py" --material PETG --orientation XY --regime sustained \
        --load-kg 6 --arm-mm 70 --width-mm 16 --height-mm 18 --wall-mm 2.4 --hole-dia-mm 4.5 --edge-dist-mm 10 --temp-c 35

Çıkış kodu: 0 = geçti, 2 = emniyet/sehim/sıcaklık/sünme sorunu, 1 = kullanım hatası.
Not: `validate_skill_tree.py` uyumu için try/except içermez ve `run(_context)` sunar.
"""

import argparse
import json
import sys


G = 9.81
# Muhafazakâr tasarım değerleri — fdm-mechanics-and-materials.md tablosuyla birebir
# (sigma_z = tablodaki aralığın ALT sınırı). validate_skill_tree.py eşitliği denetler.
#   sigma_xy MPa, sigma_z MPa, E GPa, sünmeye dayanıklı mı (sürekli yük), HDT °C
FDM_MATERIALS = {
    "PLA": (45.0, 18.0, 3.1, False, 55.0),
    "TOUGH_PLA": (42.0, 22.0, 2.6, False, 58.0),
    "PETG": (38.0, 22.0, 2.0, True, 70.0),
    "ABS": (34.0, 20.0, 2.1, True, 95.0),
    "ASA": (36.0, 21.0, 2.1, True, 98.0),
    "PETG-CF": (50.0, 15.0, 4.2, True, 75.0),
}
# Yük rejimine göre minimum emniyet katsayısı (fdm-mechanics-and-materials.md Bölüm 2)
REGIME_SF = {"static": 2.0, "sustained": 3.0, "impact": 4.5}
Z_TENSION_SF = 4.5          # Z yönünde katman ayıran yükler
PLA_SUSTAINED_SF = 4.5      # Sünen malzeme sürekli yükte
ROOM_C = 23.0
BEARING_RATIO = 0.6         # sigma_bearing <= 0.6 * sigma_allow
ALIASES = {
    "PETG_CF": "PETG-CF", "PETGCF": "PETG-CF", "TOUGHPLA": "TOUGH_PLA",
    "PLA+": "TOUGH_PLA", "PLA_PLUS": "TOUGH_PLA",
}


def normalize_material(material: str) -> str:
    key = material.strip().upper().replace(" ", "_")
    key = ALIASES.get(key, key)
    if key.startswith("TPU"):
        raise ValueError("TPU esnek malzemedir; rijit kiris/SF hesabi uygulanmaz. Yuk tasiyan parcada rijit filament secin.")
    if key not in FDM_MATERIALS:
        raise ValueError(f"Bilinmeyen malzeme: {material}. Secenekler: {sorted(FDM_MATERIALS)}")
    return key


def compute_shell_inertia_mm4(width_mm: float, height_mm: float, wall_mm: float) -> float:
    """İçi boş dikdörtgen kabuk (wall_mm <= 0 veya kesit dolu ise dolu) atalet momenti (mm^4)."""
    if wall_mm <= 0.0 or width_mm <= 2.0 * wall_mm or height_mm <= 2.0 * wall_mm:
        return (width_mm * (height_mm ** 3)) / 12.0
    i_outer = width_mm * (height_mm ** 3)
    i_inner = (width_mm - 2.0 * wall_mm) * ((height_mm - 2.0 * wall_mm) ** 3)
    return (i_outer - i_inner) / 12.0


def temperature_factor(temp_c: float, hdt_c: float) -> float:
    """Yaklaşık dayanım/rijitlik tutma oranı: 23°C'de 1.0, (HDT-10)°C'de 0.5'e doğrusal iner."""
    if temp_c <= ROOM_C:
        return 1.0
    limit = hdt_c - 10.0
    if temp_c >= limit:
        return 0.0
    return 1.0 - 0.5 * (temp_c - ROOM_C) / (limit - ROOM_C)


def evaluate(
    material: str,
    orientation: str = "XY",
    load_n: float = 50.0,
    arm_mm: float = 60.0,
    width_mm: float = 16.0,
    height_mm: float = 18.0,
    wall_mm: float = 2.4,
    hole_dia_mm: float = 0.0,
    edge_dist_mm: float = 0.0,
    regime: str = "static",
    case: str = "cantilever",
    temp_c: float = ROOM_C,
    max_deflection_mm: float = None,
    bolts: int = 1,
    flange_mm: float = None,
) -> dict:
    """Genel FDM parça değerlendirmesi: eğilme/çekme gerilmesi, SF, sehim, sünme, sıcaklık, yırtılma, ezilme."""
    mat_key = normalize_material(material)
    sigma_xy, sigma_z, e_gpa, creep_ok, hdt_c = FDM_MATERIALS[mat_key]
    orient = orientation.strip().upper()
    if orient not in ("XY", "Z"):
        raise ValueError("orientation 'XY' veya 'Z' olmalidir.")
    regime = regime.strip().lower()
    if regime not in REGIME_SF:
        raise ValueError(f"regime {sorted(REGIME_SF)} olmalidir.")
    case = case.strip().lower()
    if case not in ("cantilever", "simply", "tension"):
        raise ValueError("case 'cantilever', 'simply' veya 'tension' olmalidir.")

    t_factor = temperature_factor(temp_c, hdt_c)
    allow_mpa = (sigma_xy if orient == "XY" else sigma_z) * t_factor
    e_mpa = e_gpa * 1000.0 * max(t_factor, 1e-6)

    i_mm4 = compute_shell_inertia_mm4(width_mm, height_mm, wall_mm)
    deflection_mm = None
    if case == "tension":
        net_area = max(width_mm - hole_dia_mm, 0.0) * height_mm
        sigma_max_mpa = load_n / net_area if net_area > 0 else float("inf")
    else:
        moment_nmm = load_n * arm_mm if case == "cantilever" else load_n * arm_mm / 4.0
        sigma_max_mpa = (moment_nmm * height_mm * 0.5) / i_mm4 if i_mm4 > 0 else float("inf")
        k = 3.0 if case == "cantilever" else 48.0
        deflection_mm = (load_n * (arm_mm ** 3)) / (k * e_mpa * i_mm4) if i_mm4 > 0 else float("inf")
        if max_deflection_mm is None:
            max_deflection_mm = arm_mm / 100.0

    sf = (allow_mpa / sigma_max_mpa) if sigma_max_mpa > 0 else float("inf")
    req_sf = REGIME_SF[regime]
    if orient == "Z":
        req_sf = max(req_sf, Z_TENSION_SF)
    if regime == "sustained" and not creep_ok:
        req_sf = max(req_sf, PLA_SUSTAINED_SF)

    flags = []
    if t_factor <= 0.0:
        flags.append(f"TEMP_CRITICAL ({temp_c:.0f}C >= {mat_key} HDT-10 = {hdt_c - 10:.0f}C; malzemeyi degistirin)")
    elif temp_c > hdt_c - 25.0:
        flags.append(f"TEMP_NEAR_HDT ({temp_c:.0f}C, {mat_key} HDT ~{hdt_c:.0f}C; dayanim x{t_factor:.2f})")
    if sf < req_sf:
        flags.append(f"LOW_SAFETY_FACTOR (SF={sf:.2f} < {req_sf:.1f})")
    if regime == "sustained" and not creep_ok:
        flags.append(f"CREEP_RISK ({mat_key} surekli yukte oda sicakliginda suner/gevser; PETG/ASA/ABS secin)")
    if deflection_mm is not None and deflection_mm > max_deflection_mm:
        flags.append(f"EXCESS_DEFLECTION ({deflection_mm:.2f} mm > {max_deflection_mm:.2f} mm)")
    if hole_dia_mm > 0.0 and edge_dist_mm < 2.0 * hole_dia_mm:
        flags.append(f"TEAR_OUT_RISK (e={edge_dist_mm:.2f} mm < 2.0*d={2.0 * hole_dia_mm:.2f} mm)")

    bearing_mpa = None
    if hole_dia_mm > 0.0:
        t_flange = flange_mm if flange_mm else height_mm
        bearing_mpa = (load_n / max(bolts, 1)) / (hole_dia_mm * t_flange)
        if bearing_mpa > BEARING_RATIO * allow_mpa:
            flags.append(
                f"BEARING_CRUSH (sigma_b={bearing_mpa:.1f} MPa > {BEARING_RATIO}*{allow_mpa:.1f}; "
                "ISO 7093 genis pul / metal burc ekleyin)"
            )

    return {
        "material": mat_key,
        "orientation": orient,
        "case": case,
        "regime": regime,
        "temp_c": temp_c,
        "temp_factor": round(t_factor, 3),
        "allow_mpa": allow_mpa,
        "i_shell_mm4": i_mm4,
        "sigma_max_mpa": sigma_max_mpa,
        "safety_factor": sf,
        "required_sf": req_sf,
        "deflection_mm": deflection_mm,
        "max_deflection_mm": max_deflection_mm,
        "bearing_mpa": bearing_mpa,
        "flags": flags,
        "passed": len(flags) == 0,
    }


def evaluate_cantilever(
    material: str,
    orientation: str,
    load_n: float,
    arm_mm: float,
    width_mm: float,
    height_mm: float,
    wall_mm: float,
    hole_dia_mm: float = 0.0,
    edge_dist_mm: float = 0.0,
    sustained: bool = False,
) -> dict:
    """Geriye dönük uyumlu kısayol: konsol kiriş, statik veya sürekli yük."""
    return evaluate(
        material, orientation, load_n, arm_mm, width_mm, height_mm, wall_mm,
        hole_dia_mm, edge_dist_mm, regime="sustained" if sustained else "static",
    )


def run_demo() -> int:
    res_z = evaluate("PETG", "Z", 65.0, 70.0, 14.0, 16.0, 2.0)
    res_xy = evaluate("PETG", "XY", 65.0, 70.0, 14.0, 20.0, 2.4, 4.5, 10.0, regime="sustained", flange_mm=8.0)
    res_pla = evaluate("PLA", "XY", 30.0, 50.0, 16.0, 20.0, 2.4, regime="sustained")
    res_tear = evaluate("ASA", "XY", 25.0, 40.0, 14.0, 18.0, 2.4, 5.5, 7.5)
    res_sag = evaluate("PETG", "XY", 20.0, 150.0, 12.0, 8.0, 2.0)
    res_hot = evaluate("PLA", "XY", 5.0, 30.0, 16.0, 18.0, 2.4, temp_c=60.0)
    res_lug = evaluate("PETG", "XY", 600.0, 0.0, 12.0, 4.0, 0.0, 4.5, 9.0, case="tension")
    # Ayni parca statikte gecer, darbeli rejimde (SF>=4.5) kalir
    res_stat = evaluate("PETG", "XY", 110.0, 70.0, 14.0, 20.0, 2.4, max_deflection_mm=5.0)
    res_imp = evaluate("PETG", "XY", 110.0, 70.0, 14.0, 20.0, 2.4, regime="impact", max_deflection_mm=5.0)
    assert res_stat["passed"], res_stat["flags"]

    assert not res_z["passed"] and res_z["required_sf"] == 4.5
    assert res_xy["passed"], res_xy["flags"]
    assert any("CREEP_RISK" in f for f in res_pla["flags"]) and res_pla["required_sf"] == 4.5
    assert any("TEAR_OUT_RISK" in f for f in res_tear["flags"])
    assert any("EXCESS_DEFLECTION" in f for f in res_sag["flags"])
    assert any("TEMP_CRITICAL" in f for f in res_hot["flags"])
    assert any("LOW_SAFETY_FACTOR" in f for f in res_lug["flags"]) and res_lug["deflection_mm"] is None
    assert any("BEARING_CRUSH" in f for f in res_lug["flags"])
    assert res_imp["required_sf"] == 4.5 and not res_imp["passed"]
    assert normalize_material("pla+") == "TOUGH_PLA"

    print(
        f"[PASS] structural_calc demo OK | Z_SF={res_z['safety_factor']:.2f}/{res_z['required_sf']}, "
        f"XY_SF={res_xy['safety_factor']:.2f}, sag={res_sag['deflection_mm']:.1f} mm, "
        f"lug_SF={res_lug['safety_factor']:.2f}"
    )
    return 0


def run(_context: str):
    """CLI dışı çağrılar için yerleşik doğrulamayı çalıştırır."""
    run_demo()


def main() -> int:
    parser = argparse.ArgumentParser(description="FDM structural & durability calculator")
    parser.add_argument("--demo", action="store_true", help="Muhendislik senaryolarini dogrular")
    parser.add_argument("--material", default="PETG")
    parser.add_argument("--orientation", default="XY", help="XY: yuk katman ici; Z: yuk katmanlari ayirir")
    parser.add_argument("--case", default="cantilever", choices=["cantilever", "simply", "tension"])
    parser.add_argument("--regime", default=None, choices=sorted(REGIME_SF), help="static | sustained | impact")
    parser.add_argument("--sustained", action="store_true", help="(eski) --regime sustained kisayolu")
    parser.add_argument("--load-n", type=float, default=50.0)
    parser.add_argument("--load-kg", type=float, default=None, help="Kutle (kg) -> N (x9.81); --load-n'i ezer")
    parser.add_argument("--arm-mm", type=float, default=60.0, help="Konsol kolu / mesnet acikligi (mm)")
    parser.add_argument("--width-mm", type=float, default=16.0)
    parser.add_argument("--height-mm", type=float, default=18.0)
    parser.add_argument("--wall-mm", type=float, default=2.4, help="0 = dolu kesit")
    parser.add_argument("--hole-dia-mm", type=float, default=0.0)
    parser.add_argument("--edge-dist-mm", type=float, default=0.0)
    parser.add_argument("--flange-mm", type=float, default=None, help="Vida deligindeki et kalinligi (yatak ezilmesi)")
    parser.add_argument("--bolts", type=int, default=1, help="Yuku paylasan vida sayisi")
    parser.add_argument("--temp-c", type=float, default=ROOM_C, help="Calisma ortami sicakligi")
    parser.add_argument("--max-deflection-mm", type=float, default=None, help="Varsayilan: aciklik/100")
    args = parser.parse_args()

    if args.demo:
        return run_demo()

    regime = args.regime or ("sustained" if args.sustained else "static")
    load_n = args.load_kg * G if args.load_kg is not None else args.load_n
    res = evaluate(
        args.material, args.orientation, load_n, args.arm_mm, args.width_mm, args.height_mm,
        args.wall_mm, args.hole_dia_mm, args.edge_dist_mm, regime, args.case, args.temp_c,
        args.max_deflection_mm, args.bolts, args.flange_mm,
    )
    res["load_n"] = load_n
    out = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in res.items()}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
