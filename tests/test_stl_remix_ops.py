"""stl_remix_ops.py skill scriptini dogrudan calistirir (kopya kod yok).

Kullanim:
    python -B tests/test_stl_remix_ops.py --demo
    python -B tests/test_stl_remix_ops.py input.stl --auto-units --stretch-x 15 --out remixed.stl
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "fs360-model-remixer" / "scripts"))

import stl_remix_ops as sro  # noqa: E402

if __name__ == "__main__":
    sys.exit(sro.main())
