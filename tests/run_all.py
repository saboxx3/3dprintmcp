"""Tum yerel testleri tek komutla calistirir (Fusion 360 gerektirmez).

Kullanim:
    python -B tests/run_all.py
"""

import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent

SUITES = [
    ["validate_skill_tree.py"],
    ["sample_stl_audit.py", "--demo"],
    ["test_stl_remix_ops.py", "--demo"],
    ["test_structural_calc.py", "--demo"],
    ["test_printer_profile_memory.py", "--demo"],
]


def main() -> int:
    failed = []
    for suite in SUITES:
        proc = subprocess.run(
            [sys.executable, "-B", str(HERE / suite[0]), *suite[1:]],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        status = "PASS" if proc.returncode == 0 else "FAIL"
        print(f"[{status}] {' '.join(suite)}")
        if proc.returncode != 0:
            failed.append(suite[0])
            print(proc.stdout[-2000:], proc.stderr[-2000:], sep="\n")
    print(f"\n{len(SUITES) - len(failed)}/{len(SUITES)} test paketi gecti.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
