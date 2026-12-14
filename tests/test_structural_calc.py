"""structural_calc.py skill scriptini dogrudan test eder (kopya kod yok).

Kullanim:
    python -B tests/test_structural_calc.py --demo
    python -B tests/test_structural_calc.py --material PETG --orientation XY --load-n 60 --arm-mm 70 ...
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "fs360-structural-strength-design" / "scripts"))

import structural_calc as sc  # noqa: E402


def run_extra_checks() -> None:
    # Takma adlar ve TPU reddi
    assert sc.evaluate_cantilever("PLA+", "XY", 10, 30, 16, 18, 2.4)["material"] == "TOUGH_PLA"
    assert sc.evaluate_cantilever("petg cf", "XY", 10, 30, 16, 18, 2.4)["material"] == "PETG-CF"
    try:
        sc.evaluate_cantilever("TPU", "XY", 10, 30, 16, 18, 2.4)
        rejected = False
    except ValueError:
        rejected = True
    assert rejected, "TPU rijit konsol hesabinda reddedilmeli"
    # XY yonu Z yonunden her zaman daha guvenli olmali
    xy = sc.evaluate_cantilever("PETG", "XY", 40, 60, 16, 18, 2.4)
    z = sc.evaluate_cantilever("PETG", "Z", 40, 60, 16, 18, 2.4)
    assert xy["safety_factor"] > z["safety_factor"]
    print("[PASS] structural_calc takma ad ve anizotropi kontrolleri gecti.")


if __name__ == "__main__":
    if len(sys.argv) == 1 or "--demo" in sys.argv:
        code = sc.run_demo()
        run_extra_checks()
        sys.exit(code)
    sys.exit(sc.main())
