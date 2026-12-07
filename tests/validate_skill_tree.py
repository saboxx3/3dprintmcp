"""Skill Ağacı Yapısal ve Statik Doğrulama Testi.

Çalıştırma:
    python -B tests/validate_skill_tree.py
"""

import ast
import pathlib
import re
import sys


ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / ".agents" / "skills"

EXPECTED_SKILLS = {
    "fs360-3dprint-orchestrator",
    "fs360-bom-datasheet-resolver",
    "fs360-fdm-dfam-rules",
    "fs360-parametric-cad-builder",
    "fs360-qa-orient-export",
    "fs360-existing-print-analyzer",
    "fs360-test-print-generator",
    "fs360-model-remixer",
}

FORBIDDEN_PATTERNS = ("sbrcn", "Beynim", "gho_")


def validate_skill_tree() -> int:
    errors = []
    found_skills = set()

    if not SKILLS_DIR.is_dir():
        print(f"[FAIL] Skills directory missing: {SKILLS_DIR}")
        return 1

    skill_md_files = sorted(SKILLS_DIR.glob("*/SKILL.md"))
    for sf in skill_md_files:
        folder_name = sf.parent.name
        found_skills.add(folder_name)
        text = sf.read_text(encoding="utf-8")

        m = re.match(r"^---\n(.*?)\n---", text, re.S)
        if not m:
            errors.append(f"Missing YAML frontmatter: {sf.relative_to(ROOT)}")
            continue
        fm = m.group(1)
        if f"name: {folder_name}" not in fm:
            errors.append(f"Frontmatter name mismatch in {sf.relative_to(ROOT)}")
        if "description:" not in fm:
            errors.append(f"Missing description in {sf.relative_to(ROOT)}")

        for link in re.findall(r"\[[^\]]+\]\((\.\.?/[^)]+)\)", text):
            target = (sf.parent / link).resolve()
            if not target.exists():
                errors.append(f"Broken relative link '{link}' in {sf.relative_to(ROOT)}")

    missing_skills = EXPECTED_SKILLS - found_skills
    if missing_skills:
        errors.append(f"Missing expected skills: {sorted(missing_skills)}")

    py_scripts = sorted(SKILLS_DIR.glob("*/scripts/*.py"))
    if len(py_scripts) < 8:
        errors.append(f"Expected at least 8 Fusion Python scripts, found {len(py_scripts)}")

    for pf in py_scripts:
        code = pf.read_text(encoding="utf-8")
        try:
            ast.parse(code, filename=str(pf))
        except SyntaxError as exc:
            errors.append(f"Syntax error in {pf.relative_to(ROOT)}: {exc}")
            continue
        if "def run(_context: str):" not in code:
            errors.append(f"Missing 'def run(_context: str):' entry point in {pf.relative_to(ROOT)}")
        if re.search(r"^\s*(try|except)\b", code, re.M):
            errors.append(f"Forbidden try/except block in Fusion script {pf.relative_to(ROOT)}")

    # Gizlilik / sabit kullanici yolu taramasi
    for fpath in ROOT.rglob("*"):
        if not fpath.is_file() or ".git" in fpath.parts or "__pycache__" in fpath.parts:
            continue
        if fpath.resolve() == pathlib.Path(__file__).resolve():
            continue
        if fpath.suffix.lower() in {".md", ".py", ".json", ".txt"}:
            content = fpath.read_text(encoding="utf-8", errors="ignore")
            for pat in FORBIDDEN_PATTERNS:
                if pat.lower() in content.lower():
                    errors.append(f"Forbidden pattern '{pat}' found in {fpath.relative_to(ROOT)}")

    if errors:
        print(f"[FAIL] {len(errors)} validation issue(s):")
        for err in errors:
            print("  -", err)
        return 1

    print(
        f"[PASS] {len(skill_md_files)} skills, {len(py_scripts)} Fusion scripts, "
        "relative links, AST, zero-try/except, and privacy checks all passed."
    )
    return 0


if __name__ == "__main__":
    sys.exit(validate_skill_tree())
