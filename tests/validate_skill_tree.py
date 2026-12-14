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
    "fs360-structural-strength-design",
}

FORBIDDEN_PATTERNS = ("sbrcn", "Beynim", "gho_")


def _literal_assign(path: pathlib.Path, name: str):
    """Bir Python dosyasindaki modul seviyesi `NAME = {...}` atamasini calistirmadan okur."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    return None


def check_material_tables() -> list:
    """Malzeme tolerans tablolari: bootstrap == yazici hafizasi == material-tolerance-matrix.md."""
    errs = []
    boot = _literal_assign(
        SKILLS_DIR / "fs360-parametric-cad-builder" / "scripts" / "fusion_parametric_bootstrap.py", "MATERIAL_FITS_MM"
    )
    prof = _literal_assign(
        SKILLS_DIR / "fs360-3dprint-orchestrator" / "scripts" / "printer_profile_memory.py", "MATERIAL_BASE_FIT_SLIP_MM"
    )
    if not boot or not prof:
        return ["Malzeme tablolari okunamadi (MATERIAL_FITS_MM / MATERIAL_BASE_FIT_SLIP_MM)"]
    if set(boot) != set(prof):
        errs.append(f"Malzeme anahtarlari farkli: bootstrap={sorted(boot)} profil={sorted(prof)}")
    for mat in set(boot) & set(prof):
        if abs(boot[mat][1] - prof[mat]) > 1e-9:
            errs.append(f"{mat} fit_slip uyusmuyor: bootstrap={boot[mat][1]} profil={prof[mat]}")

    matrix = (SKILLS_DIR / "fs360-fdm-dfam-rules" / "references" / "material-tolerance-matrix.md").read_text(encoding="utf-8")
    for mat, vals in boot.items():
        row = re.search(r"^\|\s*`" + re.escape(mat) + r"`\s*\|(.+)$", matrix, re.M)
        if not row:
            errs.append(f"material-tolerance-matrix.md 1b tablosunda {mat} satiri yok")
            continue
        nums = [float(x) for x in re.findall(r"`(\d+\.\d+)`", row.group(1))[:5]]
        if len(nums) != 5 or any(abs(a - b) > 1e-9 for a, b in zip(nums, vals)):
            errs.append(f"material-tolerance-matrix.md {mat} satiri bootstrap ile uyusmuyor: {nums} != {list(vals)}")
    return errs


def check_strength_tables() -> list:
    """structural_calc.py dayanim/SF degerleri == fdm-mechanics-and-materials.md (sigma_z = aralik alt siniri)."""
    errs = []
    calc_py = SKILLS_DIR / "fs360-structural-strength-design" / "scripts" / "structural_calc.py"
    mats = _literal_assign(calc_py, "FDM_MATERIALS")
    regime = _literal_assign(calc_py, "REGIME_SF")
    doc = (SKILLS_DIR / "fs360-structural-strength-design" / "references" / "fdm-mechanics-and-materials.md").read_text(
        encoding="utf-8"
    )
    name_map = {"PLA": "PLA", "TOUGH PLA": "TOUGH_PLA", "PETG": "PETG", "ABS": "ABS", "ASA": "ASA", "PETG-CF": "PETG-CF"}
    seen = set()
    for line in doc.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 7:
            continue
        name = cells[0].replace("*", "").replace("`", "").strip().upper()
        if name not in name_map:
            continue
        key = name_map[name]
        seen.add(key)
        nums = [[float(x) for x in re.findall(r"\d+(?:\.\d+)?", c)] for c in cells]
        doc_vals = (nums[1][0], min(nums[2]), nums[3][0], nums[6][0])
        if key not in mats:
            errs.append(f"structural_calc.py FDM_MATERIALS'ta {key} yok")
            continue
        sx, sz, e, _creep, hdt = mats[key]
        if (sx, sz, e, hdt) != doc_vals:
            errs.append(
                f"{key} dayanim degerleri dokumanla uyusmuyor: script(sxy,sz,E,HDT)={(sx, sz, e, hdt)} doc={doc_vals}"
            )
    missing = set(mats) - seen
    if missing:
        errs.append(f"fdm-mechanics-and-materials.md tablosunda eksik malzeme: {sorted(missing)}")

    sf_doc = [float(x) for x in re.findall(r"\|\s*\*{0,2}`>= (\d+\.\d+)`", doc)]
    if regime is None or sf_doc[:3] != [regime["static"], regime["sustained"], regime["impact"]]:
        errs.append(f"REGIME_SF {regime} dokumandaki SF tablosuyla ({sf_doc[:3]}) uyusmuyor")

    split_py = SKILLS_DIR / "fs360-model-remixer" / "scripts" / "fusion_remix_split_and_dowel.py"
    press = _literal_assign(split_py, "MATERIAL_FIT_PRESS_MM")
    boot = _literal_assign(
        SKILLS_DIR / "fs360-parametric-cad-builder" / "scripts" / "fusion_parametric_bootstrap.py", "MATERIAL_FITS_MM"
    )
    if press is None or boot is None or {k: v[0] for k, v in boot.items()} != press:
        errs.append("fusion_remix_split_and_dowel.py MATERIAL_FIT_PRESS_MM bootstrap fit_press sutunuyla uyusmuyor")
    return errs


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
        else:
            desc = " ".join(fm.split("description:", 1)[1].replace(">-", " ").split())
            if len(desc) > 1024:
                errors.append(f"Description > 1024 chars ({len(desc)}) in {sf.relative_to(ROOT)}")
            if "Use " not in desc:
                errors.append(f"Description lacks a 'Use when/in ...' trigger in {sf.relative_to(ROOT)}")

        # Skill klasorundeki her script SKILL.md'de anilmali (olu script kalmasin)
        for script in sorted((sf.parent / "scripts").glob("*.py")):
            if script.name not in text:
                errors.append(f"Script {script.name} not referenced in {sf.relative_to(ROOT)}")

        for link in re.findall(r"\[[^\]]+\]\((\.\.?/[^)]+)\)", text):
            target = (sf.parent / link).resolve()
            if not target.exists():
                errors.append(f"Broken relative link '{link}' in {sf.relative_to(ROOT)}")

    # references/*.md icindeki goreli linkler
    for ref_md in sorted(SKILLS_DIR.glob("*/references/*.md")):
        ref_text = ref_md.read_text(encoding="utf-8")
        for link in re.findall(r"\[[^\]]+\]\((\.\.?/[^)]+)\)", ref_text):
            if not (ref_md.parent / link).resolve().exists():
                errors.append(f"Broken relative link '{link}' in {ref_md.relative_to(ROOT)}")

    missing_skills = EXPECTED_SKILLS - found_skills
    if missing_skills:
        errors.append(f"Missing expected skills: {sorted(missing_skills)}")

    py_scripts = sorted(SKILLS_DIR.glob("*/scripts/*.py"))
    if len(py_scripts) < 10:
        errors.append(f"Expected at least 10 Fusion/helper Python scripts, found {len(py_scripts)}")

    # Zorunlu malzeme sorma ve kalici yazici hafizasi kurallarini dogrula
    orch_text = (SKILLS_DIR / "fs360-3dprint-orchestrator" / "SKILL.md").read_text(encoding="utf-8")
    if "Zorunlu FDM Baskı Malzemesi Teyidi" not in orch_text:
        errors.append("Missing mandatory FDM material confirmation rule in orchestrator SKILL.md")
    if "Kalıcı Yazıcı Profili Hafızası" not in orch_text:
        errors.append("Missing one-time printer profile memory rule in orchestrator SKILL.md")

    # Script Katalogu <-> gercek dosyalar (iki yonlu)
    catalog_paths = set(re.findall(r"`(fs360-[\w-]+/scripts/[\w.]+\.py)`", orch_text))
    for rel in sorted(catalog_paths):
        if not (SKILLS_DIR / rel).is_file():
            errors.append(f"Script Katalogu'nda olmayan dosya: {rel}")
    for pf in py_scripts:
        rel = f"{pf.parent.parent.name}/scripts/{pf.name}"
        if rel not in catalog_paths:
            errors.append(f"Script orkestrator Script Katalogu'nda yok: {rel}")

    errors.extend(check_material_tables())
    errors.extend(check_strength_tables())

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
        # allOccurrences ile bilesen filtreleyen scriptler ic ice yolu (fullPathName) kontrol etmeli;
        # aksi halde Reference_BOM altindaki alt bilesenler baski parcasi sanilir.
        if "allOccurrences" in code and "Reference_BOM" in code and "fullPathName" not in code:
            errors.append(f"Nested-unsafe Reference_BOM filter (use fullPathName) in {pf.relative_to(ROOT)}")
        if re.search(r"[\"'](/Users/|/home/|[A-Za-z]:\\\\Users)", code):
            errors.append(f"Hard-coded absolute user path in {pf.relative_to(ROOT)}")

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
        "descriptions, script references, relative links, AST, zero-try/except, "
        "nested-component filters, script catalog, material-table consistency and privacy checks all passed."
    )
    return 0


if __name__ == "__main__":
    sys.exit(validate_skill_tree())
