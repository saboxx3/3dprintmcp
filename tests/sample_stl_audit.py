"""stl_mesh_audit.py skill scriptini dogrudan calistirir (kopya kod yok).

Kullanim:
    python -B tests/sample_stl_audit.py --demo
    python -B tests/sample_stl_audit.py path/to/model.stl --material PETG --json
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "fs360-existing-print-analyzer" / "scripts"))

import stl_mesh_audit as sma  # noqa: E402

if __name__ == "__main__":
    sys.exit(sma.main())
