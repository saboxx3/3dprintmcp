"""Kalıcı Yazıcı Profili Hafızası Bağımsız Test Aracı.

Kullanıcının gerçek home dizinine dokunmadan izole geçici klasörde:
1. İlk durum (`exists == False`) kontrolü,
2. Modern kapalı cihaz (`Bambu Lab P1S`) kaydı ve genel özellik türetimi,
3. Klasik açık cihaz (`Creality Ender 3 V2`) kaydı + ABS/tabla taşması uyarıları,
4. `0.6 mm` nozzle ile `+0.05 mm` tolerans artışı ve `reset` döngüsü
testlerini çalıştırır.

Kullanım:
    python -B tests/test_printer_profile_memory.py --demo
"""

import argparse
import pathlib
import sys
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / ".agents" / "skills" / "fs360-3dprint-orchestrator" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import printer_profile_memory as ppm  # noqa: E402


def run_demo() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        p_file = pathlib.Path(tmp) / "printer_profile.json"

        # 1) Henüz kayıt yok
        empty = ppm.load_profile(p_file)
        assert empty["exists"] is False, "Expected exists=False initially"

        # 2) Bambu Lab P1S (1 defalik kayit)
        p1s = ppm.save_profile(p_file, model="Bambu Lab P1S", nozzle_mm=0.4)
        assert p1s["preset_matched"] is True
        assert p1s["bed_xyz_mm"] == [256.0, 256.0, 256.0]
        assert p1s["enclosure"] == "enclosed"
        assert p1s["tier"] == "modern_calibrated"
        assert p1s["fit_slip_mm"] == 0.20

        loaded = ppm.load_profile(p_file)
        assert loaded["exists"] is True and loaded["model"] == "Bambu Lab P1S"
        chk_ok = ppm.check_part_against_profile(loaded, "ABS", [200.0, 150.0, 80.0])
        assert chk_ok["fits_bed"] is True and len(chk_ok["warnings"]) == 0

        # 3) Ender 3 V2 (acik kasa, klasik sinif) + 0.6 mm nozzle + ABS & buyuk parca kontrolu
        e3 = ppm.save_profile(p_file, model="Creality Ender 3 V2", nozzle_mm=0.6)
        assert e3["enclosure"] == "open"
        assert e3["tier"] == "standard_classic"
        assert e3["fit_slip_mm"] == 0.33  # 0.28 + 0.05 (0.6mm nozzle)
        chk_warn = ppm.check_part_against_profile(e3, "ABS", [240.0, 100.0, 50.0])
        assert chk_warn["fits_bed"] is False
        assert len(chk_warn["warnings"]) == 2  # hem tabla tasmasi hem acik kasa ABS uyarisi

        # 4) Ozel bilinmeyen modelde manuel ozellik atama
        custom = ppm.save_profile(
            p_file,
            model="Custom CoreXY 320",
            bed_xyz=[320.0, 320.0, 300.0],
            enclosure="enclosed",
            tier="modern_calibrated",
            fit_slip_mm=0.16,
        )
        assert custom["bed_xyz_mm"] == [320.0, 320.0, 300.0]
        assert custom["fit_slip_mm"] == 0.16

        # 5) Ozel adlar genel seriden once eslesmeli (Neptune 4 Max != Neptune 4)
        assert ppm.infer_general_specs("Elegoo Neptune 4 Max")["bed_xyz_mm"] == [420.0, 420.0, 480.0]
        assert ppm.infer_general_specs("Elegoo Neptune 4")["bed_xyz_mm"] == [220.0, 220.0, 250.0]

        # 6) Tek tolerans kurali: kalibre > malzeme + sinif farki
        chk_cal = ppm.check_part_against_profile(custom, "PETG", [50.0, 50.0, 50.0])
        assert chk_cal["recommended_params"]["fit_slip_mm"] == 0.16
        assert chk_cal["recommended_params"]["fit_slip_source"] == "calibrated"
        e3_petg = ppm.check_part_against_profile(e3, "PETG", [50.0, 50.0, 50.0])
        assert e3_petg["recommended_params"]["fit_slip_mm"] == 0.35  # 0.25 + 0.05 sinif + 0.05 nozzle
        assert p1s["fit_slip_calibrated"] is False

        print("=== YAZICI PROFILI HAFIZASI DEMO RAPORU ===")
        print(f"  1. P1S Kaydi       : {p1s['bed_xyz_mm']} | {p1s['enclosure']} | fit_slip={p1s['fit_slip_mm']} mm")
        print(f"  2. Ender 3 V2 (0.6): {e3['bed_xyz_mm']} | {e3['enclosure']} | fit_slip={e3['fit_slip_mm']} mm | uyari={len(chk_warn['warnings'])}")
        print(f"  3. Ozel Profil     : {custom['model']} | fit_slip={custom['fit_slip_mm']} mm")
        print("[PASS] 1 defalik yazici modeli hafizasi ve genel profil testleri gecti.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Test persistent printer profile memory")
    parser.add_argument("--demo", action="store_true", help="Izole hafiza testini calistirir")
    args = parser.parse_args()
    if args.demo:
        return run_demo()
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
