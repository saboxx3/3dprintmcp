"""Bağımsız FDM Yapısal Mukavemet, Sünme (Creep) ve Emniyet Katsayısı Hesaplayıcısı.

Kullanım:
    python -B tests/test_structural_calc.py --demo
    python -B tests/test_structural_calc.py --material PETG --orientation XY --load-n 60 --arm-mm 70 --width-mm 16 --height-mm 18 --wall-mm 2.4 --hole-dia-mm 4.5 --edge-dist-mm 10 --sustained
"""

import argparse
import sys


# Muhafazakar FDM mekanik tasarim degerleri: (sigma_xy MPa, sigma_z MPa, E_GPa, creep_ok_sustained)
FDM_MATERIALS = {
    "PLA": (45.0, 20.0, 3.1, False),
    "TOUGH_PLA": (42.0, 24.0, 2.6, False),
    "PETG": (38.0, 23.0, 2.0, True),
    "ABS": (34.0, 21.0, 2.1, True),
    "ASA": (36.0, 22.0, 2.1, True),
    "PETG-CF": (50.0, 17.0, 4.2, True),
}


def compute_shell_inertia_mm4(width_mm: float, height_mm: float, wall_mm: float) -> float:
    """İçi boş dikdörtgen kabuk kesit atalet momentini (mm^4) hesaplar."""
    if width_mm <= 2.0 * wall_mm or height_mm <= 2.0 * wall_mm:
        return (width_mm * (height_mm ** 3)) / 12.0
    i_outer = width_mm * (height_mm ** 3)
    i_inner = (width_mm - 2.0 * wall_mm) * ((height_mm - 2.0 * wall_mm) ** 3)
    return (i_outer - i_inner) / 12.0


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
    """Konsol kiriş eğilmesi, sehim, sünme (creep) ve delik kenar yırtılmasını hesaplar."""
    mat_key = material.upper().replace(" ", "_")
    if mat_key not in FDM_MATERIALS:
        raise ValueError(f"Bilinmeyen malzeme: {material}. Secenekler: {sorted(FDM_MATERIALS)}")

    sigma_xy, sigma_z, e_gpa, creep_ok = FDM_MATERIALS[mat_key]
    orient = orientation.upper()
    if orient not in ("XY", "Z"):
        raise ValueError("orientation 'XY' veya 'Z' olmalidir.")

    allow_mpa = sigma_xy if orient == "XY" else sigma_z
    i_mm4 = compute_shell_inertia_mm4(width_mm, height_mm, wall_mm)
    moment_nmm = load_n * arm_mm
    c_mm = height_mm * 0.5
    sigma_max_mpa = (moment_nmm * c_mm) / i_mm4 if i_mm4 > 0 else 999.0
    sf = allow_mpa / sigma_max_mpa if sigma_max_mpa > 0 else 999.0

    # Uctaki egilme sehimi: delta = F * L^3 / (3 * E * I), E_MPa = E_GPa * 1000
    e_mpa = e_gpa * 1000.0
    deflection_mm = (load_n * (arm_mm ** 3)) / (3.0 * e_mpa * i_mm4)

    flags = []
    req_sf = 3.0 if (sustained or orient == "Z") else 2.0
    if sf < req_sf:
        flags.append(f"LOW_SAFETY_FACTOR (SF={sf:.2f} < {req_sf:.1f})")
    if sustained and not creep_ok:
        flags.append(f"CREEP_RISK ({mat_key} surekli yukte oda sicakliginda suner/gevser; PETG/ASA/ABS secin)")
    if hole_dia_mm > 0.0 and edge_dist_mm < 2.0 * hole_dia_mm:
        flags.append(
            f"TEAR_OUT_RISK (e={edge_dist_mm:.2f} mm < 2.0*d={2.0 * hole_dia_mm:.2f} mm)"
        )

    return {
        "material": mat_key,
        "orientation": orient,
        "allow_mpa": allow_mpa,
        "i_shell_mm4": i_mm4,
        "sigma_max_mpa": sigma_max_mpa,
        "safety_factor": sf,
        "deflection_mm": deflection_mm,
        "flags": flags,
        "passed": len(flags) == 0,
    }


def run_demo() -> int:
    # 1) Z-ekseninde basilan konsol braket -> katman ayrilmasiyla yetersiz kalir
    res_z = evaluate_cantilever(
        material="PETG", orientation="Z",
        load_n=65.0, arm_mm=70.0, width_mm=14.0, height_mm=16.0, wall_mm=2.0,
    )
    # 2) Ayni braket XY yonunde ve 18 mm yukseklik + 2.4 mm duvarla basilirsa SF > 3.0 gecer
    res_xy = evaluate_cantilever(
        material="PETG", orientation="XY",
        load_n=65.0, arm_mm=70.0, width_mm=14.0, height_mm=18.0, wall_mm=2.4,
        hole_dia_mm=4.5, edge_dist_mm=10.0, sustained=True,
    )
    # 3) Surekli statik yuk altinda PLA -> CREEP_RISK uyarisi yakalar
    res_pla_creep = evaluate_cantilever(
        material="PLA", orientation="XY",
        load_n=30.0, arm_mm=50.0, width_mm=16.0, height_mm=20.0, wall_mm=2.4,
        sustained=True,
    )
    # 4) Yetersiz delik kenar mesafesi -> TEAR_OUT_RISK yakalar
    res_tear = evaluate_cantilever(
        material="ASA", orientation="XY",
        load_n=25.0, arm_mm=40.0, width_mm=14.0, height_mm=18.0, wall_mm=2.4,
        hole_dia_mm=5.5, edge_dist_mm=7.5,
    )

    assert not res_z["passed"] and any("LOW_SAFETY_FACTOR" in f for f in res_z["flags"])
    assert res_xy["passed"] and res_xy["safety_factor"] >= 3.0
    assert not res_pla_creep["passed"] and any("CREEP_RISK" in f for f in res_pla_creep["flags"])
    assert not res_tear["passed"] and any("TEAR_OUT_RISK" in f for f in res_tear["flags"])

    print("=== FDM MUKAVEMET & DAYANIKLILIK DEMO TESTI ===")
    for label, r in (
        ("1) PETG Z-Katman Yonu (Zayif)", res_z),
        ("2) PETG XY + 2.4mm Duvar (Guvenli)", res_xy),
        ("3) PLA Surekli Yuk (Creep Testi)", res_pla_creep),
        ("4) ASA Yetersiz Kenar Payi (Yirtilma)", res_tear),
    ):
        status = "OK" if r["passed"] else f"RISK -> {'; '.join(r['flags'])}"
        print(
            f"  {label}: SF={r['safety_factor']:.2f} | "
            f"Sigma={r['sigma_max_mpa']:.1f}/{r['allow_mpa']:.1f} MPa | "
            f"I_shell={r['i_shell_mm4']:.0f} mm^4 | Sehim={r['deflection_mm']:.2f} mm | {status}"
        )
    print("[PASS] Anizotropi (XY vs Z), PLA creep, kabuk I_shell ve kenar yirtilma testleri gecti.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="FDM structural cantilever & durability calculator")
    parser.add_argument("--demo", action="store_true", help="4 muhendislik senaryosunu dogrular")
    parser.add_argument("--material", default="PETG")
    parser.add_argument("--orientation", default="XY")
    parser.add_argument("--load-n", type=float, default=50.0)
    parser.add_argument("--arm-mm", type=float, default=60.0)
    parser.add_argument("--width-mm", type=float, default=16.0)
    parser.add_argument("--height-mm", type=float, default=18.0)
    parser.add_argument("--wall-mm", type=float, default=2.4)
    parser.add_argument("--hole-dia-mm", type=float, default=0.0)
    parser.add_argument("--edge-dist-mm", type=float, default=0.0)
    parser.add_argument("--sustained", action="store_true")
    args = parser.parse_args()

    if args.demo:
        return run_demo()

    res = evaluate_cantilever(
        material=args.material,
        orientation=args.orientation,
        load_n=args.load_n,
        arm_mm=args.arm_mm,
        width_mm=args.width_mm,
        height_mm=args.height_mm,
        wall_mm=args.wall_mm,
        hole_dia_mm=args.hole_dia_mm,
        edge_dist_mm=args.edge_dist_mm,
        sustained=args.sustained,
    )
    print(res)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
