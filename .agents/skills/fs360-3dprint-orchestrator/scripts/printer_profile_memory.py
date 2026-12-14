"""Kalıcı Yazıcı Profili Hafızası ve Genel Cihaz Özelliği Eşleyicisi.

Kullanıcının yazıcı modelini yalnızca 1 defa sorup `~/.fs360_3dprint/printer_profile.json`
dosyasına kaydeder; sonraki tüm projelerde 4 genel cihaz özelliğini (Tabla Hacmi,
Açık/Kapalı Kasa, Modern Kalibreli / Klasik Sınıf, Nozzle Çapı) otomatik sağlar.

1) CLI Kullanımı:
    python -B printer_profile_memory.py get
    python -B printer_profile_memory.py set --model "Bambu Lab P1S" --nozzle 0.4
    python -B printer_profile_memory.py check --material ABS --size 240 100 50
    python -B printer_profile_memory.py export-bootstrap --material PETG   # bootstrap ayar blogu
    python -B printer_profile_memory.py reset

2) Fusion 360 MCP (`fusion_mcp_execute`) Kullanımı:
    `def run(_context: str):` yalnızca `bed_x`, `bed_y`, `bed_z` yazar. Tolerans ve nozzle
    parametrelerinin tek yazarı `fusion_parametric_bootstrap.py`'dir; ona profil
    `export-bootstrap` çıktısıyla aktarılır.

Not: `validate_skill_tree.py` gereği try/except içermez.
"""

import argparse
import json
import pathlib
import sys


DEFAULT_PROFILE_PATH = pathlib.Path.home() / ".fs360_3dprint" / "printer_profile.json"

# Populer seriler -> genel 4 ozellik: (anahtar_kelimeler, bed_xyz_mm, enclosure, tier)
GENERAL_MODEL_HINTS = (
    # SIRA ONEMLI: daha ozel adlar (Max/Plus) genel seriden ONCE gelmeli,
    # aksi halde "Neptune 4 Max" -> "neptune 4" ile eslesip yanlis tabla alir.
    (("a1 mini", "a1-mini"), (180.0, 180.0, 180.0), "open", "modern_calibrated"),
    (("x1c", "x1e", "x1", "p1s", "p1p", "p2"), (256.0, 256.0, 256.0), "enclosed", "modern_calibrated"),
    (("bambu a1", "bambu lab a1"), (256.0, 256.0, 256.0), "open", "modern_calibrated"),
    (("h2d",), (350.0, 320.0, 325.0), "enclosed", "modern_calibrated"),
    (("prusa core one", "core one"), (250.0, 220.0, 270.0), "enclosed", "modern_calibrated"),
    (("prusa xl",), (360.0, 360.0, 360.0), "open", "modern_calibrated"),
    (("prusa mini",), (180.0, 180.0, 180.0), "open", "modern_calibrated"),
    (("mk4", "mk3.5", "mk3s", "mk3"), (250.0, 210.0, 220.0), "open", "modern_calibrated"),
    (("k2 plus",), (350.0, 350.0, 350.0), "enclosed", "modern_calibrated"),
    (("k1 max",), (300.0, 300.0, 300.0), "enclosed", "modern_calibrated"),
    (("k1c", "k1"), (220.0, 220.0, 250.0), "enclosed", "modern_calibrated"),
    (("ender 3 v3 plus", "ender-3 v3 plus"), (300.0, 300.0, 330.0), "open", "modern_calibrated"),
    (("neptune 4 max",), (420.0, 420.0, 480.0), "open", "modern_calibrated"),
    (("neptune 4 plus",), (320.0, 320.0, 385.0), "open", "modern_calibrated"),
    (("kobra max", "kobra 2 max"), (400.0, 400.0, 450.0), "open", "standard_classic"),
    (("ender 3 v3", "ender-3 v3", "ender 3 ke", "neptune 4"), (220.0, 220.0, 250.0), "open", "modern_calibrated"),
    (("cr-10", "cr10"), (300.0, 300.0, 400.0), "open", "standard_classic"),
    (("ender 3", "ender-3", "aquila", "kobra"), (220.0, 220.0, 250.0), "open", "standard_classic"),
    (("qidi plus 4", "plus4"), (305.0, 305.0, 280.0), "enclosed", "modern_calibrated"),
    (("q1 pro",), (245.0, 245.0, 240.0), "enclosed", "modern_calibrated"),
    (("voron 0", "v0"), (120.0, 120.0, 120.0), "enclosed", "modern_calibrated"),
    (("voron 2.4", "trident"), (300.0, 300.0, 280.0), "enclosed", "modern_calibrated"),
)

TIER_DEFAULTS = {
    "modern_calibrated": {
        "fit_slip_mm": 0.20,
        "fit_press_mm": 0.08,
        "elephant_chamfer_mm": 0.40,
    },
    "standard_classic": {
        "fit_slip_mm": 0.28,
        "fit_press_mm": 0.10,
        "elephant_chamfer_mm": 0.55,
    },
}


# fusion_parametric_bootstrap.py MATERIAL_FITS_MM ile ayni taban (0.4 mm nozzle, tek taraf)
MATERIAL_BASE_FIT_SLIP_MM = {
    "PLA": 0.20, "TOUGH_PLA": 0.20, "PETG": 0.25, "PETG-CF": 0.25,
    "ABS": 0.28, "ASA": 0.28, "TPU": 0.30,
}
MATERIAL_ALIASES = {
    "PLA+": "TOUGH_PLA", "PLA_PLUS": "TOUGH_PLA", "TOUGHPLA": "TOUGH_PLA",
    "PETG_CF": "PETG-CF", "PETGCF": "PETG-CF", "TPU_95A": "TPU", "TPU95A": "TPU",
}
# Yazici sinifinin malzeme tabanina ekledigi pay
TIER_FIT_SLIP_OFFSET_MM = {"modern_calibrated": 0.00, "standard_classic": 0.05}
# Bootstrap ile ayni esik: 0.4 mm'den buyuk nozzle (0.5/0.6/0.8) +0.05 mm
BIG_NOZZLE_THRESHOLD_MM = 0.45


def normalize_material(name: str) -> str:
    key = name.strip().upper().replace(" ", "_")
    return MATERIAL_ALIASES.get(key, key)


def nozzle_extra_mm(nozzle_mm: float) -> float:
    return 0.05 if float(nozzle_mm) > BIG_NOZZLE_THRESHOLD_MM else 0.0


def recommended_fit_slip(profile: dict, material: str) -> float:
    """Tek kural: kalibre edilmis deger > malzeme tabani + sinif farki + nozzle farki > sinif varsayilani."""
    if profile.get("fit_slip_calibrated"):
        return float(profile["fit_slip_mm"])
    base = MATERIAL_BASE_FIT_SLIP_MM.get(normalize_material(material))
    if base is None:
        return float(profile["fit_slip_mm"])
    return round(base + TIER_FIT_SLIP_OFFSET_MM[profile["tier"]] + nozzle_extra_mm(profile.get("nozzle_dia_mm", 0.4)), 3)


def infer_general_specs(model_name: str):
    """Yazıcı model adından genel tabla, kasa ve hassasiyet sınıfını çıkarır."""
    low = model_name.strip().lower()
    for keys, bed_xyz, enclosure, tier in GENERAL_MODEL_HINTS:
        if any(k in low for k in keys):
            return {
                "preset_matched": True,
                "bed_xyz_mm": list(bed_xyz),
                "enclosure": enclosure,
                "tier": tier,
            }
    return {
        "preset_matched": False,
        "bed_xyz_mm": [220.0, 220.0, 250.0],
        "enclosure": "open",
        "tier": "standard_classic",
    }


def load_profile(profile_path: pathlib.Path) -> dict:
    """Kayıtlı yazıcı profilini JSON olarak okur; yoksa exists=False döndürür."""
    if not profile_path.is_file():
        return {"exists": False, "path": str(profile_path)}
    raw = profile_path.read_text(encoding="utf-8").strip()
    if not raw:
        return {"exists": False, "path": str(profile_path)}
    data = json.loads(raw)
    data["exists"] = True
    data["path"] = str(profile_path)
    return data


def save_profile(
    profile_path: pathlib.Path,
    model: str,
    bed_xyz=None,
    enclosure: str = None,
    tier: str = None,
    nozzle_mm: float = 0.4,
    fit_slip_mm: float = None,
    fit_press_mm: float = None,
) -> dict:
    """Yazıcı modelini ve türetilmiş 4 genel özelliği kalıcı hafızaya kaydeder."""
    inferred = infer_general_specs(model)
    final_bed = list(bed_xyz) if bed_xyz is not None else inferred["bed_xyz_mm"]
    final_enclosure = enclosure if enclosure is not None else inferred["enclosure"]
    final_tier = tier if tier is not None else inferred["tier"]

    base = TIER_DEFAULTS[final_tier]
    final_slip = fit_slip_mm if fit_slip_mm is not None else round(base["fit_slip_mm"] + nozzle_extra_mm(nozzle_mm), 3)
    final_press = fit_press_mm if fit_press_mm is not None else base["fit_press_mm"]

    payload = {
        "model": model.strip(),
        "preset_matched": inferred["preset_matched"] or (bed_xyz is not None and enclosure is not None),
        "bed_xyz_mm": [float(v) for v in final_bed],
        "enclosure": final_enclosure,
        "tier": final_tier,
        "nozzle_dia_mm": float(nozzle_mm),
        "fit_slip_mm": float(final_slip),
        # True: deger Maker_FDM_Fit_Gauge ile kullanicinin yazicisinda olculdu -> malzeme tablosunu ezer
        "fit_slip_calibrated": fit_slip_mm is not None,
        "fit_press_mm": float(final_press),
        "elephant_chamfer_mm": float(base["elephant_chamfer_mm"]),
    }

    profile_path.parent.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    payload["exists"] = True
    payload["path"] = str(profile_path)
    return payload


def check_part_against_profile(profile: dict, material: str, size_xyz: list) -> dict:
    """Parça boyutu ve malzemeyi kayıtlı yazıcının tabla ve kasa özellikleriyle denetler."""
    if not profile.get("exists"):
        return {"ok": False, "error": "Kayitli yazici profili yok; once 1 defalik yazici modeli alinmali."}

    bed_x, bed_y, bed_z = profile["bed_xyz_mm"]
    px, py, pz = [float(v) for v in size_xyz]

    # X/Y tablasinda 90 derece dondurme dahil sigip sigmadigini kontrol et
    fits_xy = (px <= bed_x and py <= bed_y) or (py <= bed_x and px <= bed_y)
    fits_z = pz <= bed_z
    fits_bed = fits_xy and fits_z

    warnings = []
    if not fits_bed:
        warnings.append(
            f"Parca boyutu ({px:.1f}x{py:.1f}x{pz:.1f} mm) kayitli '{profile['model']}' "
            f"tablasini ({bed_x:.0f}x{bed_y:.0f}x{bed_z:.0f} mm) asiyor -> "
            "fs360-model-remixer ile SPLIT_WITH_DOWELS (pimli bolme) uygulayin."
        )

    mat_upper = normalize_material(material)
    if mat_upper not in MATERIAL_BASE_FIT_SLIP_MM:
        warnings.append(
            f"'{material}' tolerans tablosunda yok ({sorted(MATERIAL_BASE_FIT_SLIP_MM)}); "
            "sinif varsayilani kullanildi -> Maker_FDM_Fit_Gauge ile kalibre edin."
        )
    if profile["enclosure"] == "open" and mat_upper in ("ABS", "ASA"):
        warnings.append(
            f"'{profile['model']}' acik kasali cihazdir ve {mat_upper} secilmistir: "
            "yuksek warping/catlama riski! Dis koselere min R3-4 mm radyus + 8 mm brim ekleyin "
            "veya PETG tercih edin."
        )
    if mat_upper == "PETG-CF":
        warnings.append("PETG-CF asindirici: sertlestirilmis celik nozzle (>=0.4, tercihen 0.6 mm) sart.")
    if mat_upper == "TPU":
        warnings.append(
            "TPU esnek: yavas baski (~20-40 mm/s), dogrudan surus ekstruder tercih; "
            "Bowden'da besleme sorunu riski. Gecmeleri test mastariyla dogrulayin."
        )

    return {
        "ok": True,
        "model": profile["model"],
        "fits_bed": fits_bed,
        "enclosure": profile["enclosure"],
        "recommended_params": {
            "nozzle_dia_mm": profile["nozzle_dia_mm"],
            "fit_slip_mm": recommended_fit_slip(profile, material),
            "fit_slip_source": (
                "calibrated" if profile.get("fit_slip_calibrated")
                else ("material+tier" if mat_upper in MATERIAL_BASE_FIT_SLIP_MM else "tier_default")
            ),
            "fit_press_mm": profile["fit_press_mm"],
            "elephant_chamfer_mm": profile["elephant_chamfer_mm"],
        },
        "warnings": warnings,
    }


def export_bootstrap_block(profile: dict, material: str) -> str:
    """Bootstrap / QA / export scriptlerinin ayar bloguna aynen yapistirilacak Python satirlarini uretir."""
    if not profile.get("exists"):
        raise RuntimeError("Kayitli yazici profili yok; once `set --model ...` ile kaydedin.")
    mat = normalize_material(material)
    keys = ("model", "bed_xyz_mm", "enclosure", "tier", "nozzle_dia_mm", "fit_slip_mm", "fit_slip_calibrated")
    prof = {k: profile[k] for k in keys if k in profile}
    bed = tuple(float(v) for v in profile["bed_xyz_mm"])
    lines = [
        "# --- printer_profile_memory.py export-bootstrap ciktisi (elle degistirme) ---",
        f"MATERIAL = {mat!r}",
        f"PRINTER_PROFILE = {prof!r}",
        f"BED_SIZE_MM = {bed!r}  # QA, orient/export ve remix split scriptleri",
        f"# Onerilen fit_slip ({mat}): {recommended_fit_slip(profile, mat)} mm",
    ]
    return "\n".join(lines)


OVERWRITE_EXISTING = False  # True: mevcut Fusion parametrelerini profil degerleriyle ez


def upsert_param(user_params, name: str, val_mm: float, comment: str):
    """Fusion 360 UserParameter ekler; mevcutsa yalnizca OVERWRITE_EXISTING ise gunceller."""
    expr = f"{val_mm:.3f} mm"
    existing = user_params.itemByName(name)
    if existing is not None:
        if not OVERWRITE_EXISTING:
            return existing
        existing.expression = expr
        existing.comment = comment
        return existing
    import adsk.core
    return user_params.add(name, adsk.core.ValueInput.createByString(expr), "mm", comment)


def run(_context: str):
    """Fusion 360 içinde çalıştırıldığında kayıtlı yazıcı profilini User Parameters'a işler."""
    import adsk.core
    import adsk.fusion

    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Aktif bir Fusion 360 Design belgesi bulunamadi.")

    profile = load_profile(DEFAULT_PROFILE_PATH)
    if not profile.get("exists"):
        raise RuntimeError(
            f"Kayitli yazici profili bulunamadi ({DEFAULT_PROFILE_PATH}). "
            "Once kullanicidan 1 defalik yazici modeli alip CLI ile kaydedin."
        )

    # Tolerans/nozzle parametrelerinin TEK yazari fusion_parametric_bootstrap.py'dir
    # (PRINTER_PROFILE ile). Burada yalnizca bootstrap'siz belgeler icin tabla sinirlari yazilir.
    up = design.userParameters
    bx, by, bz = profile["bed_xyz_mm"]
    upsert_param(up, "bed_x", bx, "Yazici tabla X siniri")
    upsert_param(up, "bed_y", by, "Yazici tabla Y siniri")
    upsert_param(up, "bed_z", bz, "Yazici tabla Z siniri")
    print(f"Loaded bed limits of '{profile['model']}' into Fusion User Parameters (toleranslar: bootstrap).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Persistent FDM printer profile memory")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_get = sub.add_parser("get")
    p_get.add_argument("--profile-path", default=str(DEFAULT_PROFILE_PATH))

    p_set = sub.add_parser("set")
    p_set.add_argument("--model", required=True)
    p_set.add_argument("--bed", nargs=3, type=float, default=None, metavar=("X", "Y", "Z"))
    p_set.add_argument("--enclosure", choices=["open", "enclosed"], default=None)
    p_set.add_argument("--tier", choices=["modern_calibrated", "standard_classic"], default=None)
    p_set.add_argument("--nozzle", type=float, default=0.4)
    p_set.add_argument("--fit-slip", type=float, default=None)
    p_set.add_argument("--fit-press", type=float, default=None)
    p_set.add_argument("--profile-path", default=str(DEFAULT_PROFILE_PATH))

    p_chk = sub.add_parser("check")
    p_chk.add_argument("--material", required=True)
    p_chk.add_argument("--size", nargs=3, type=float, required=True, metavar=("X", "Y", "Z"))
    p_chk.add_argument("--profile-path", default=str(DEFAULT_PROFILE_PATH))

    p_exp = sub.add_parser("export-bootstrap")
    p_exp.add_argument("--material", required=True)
    p_exp.add_argument("--profile-path", default=str(DEFAULT_PROFILE_PATH))

    p_rst = sub.add_parser("reset")
    p_rst.add_argument("--profile-path", default=str(DEFAULT_PROFILE_PATH))

    args = parser.parse_args()
    p_path = pathlib.Path(args.profile_path)

    if args.cmd == "get":
        print(json.dumps(load_profile(p_path), indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "set":
        res = save_profile(
            p_path,
            model=args.model,
            bed_xyz=args.bed,
            enclosure=args.enclosure,
            tier=args.tier,
            nozzle_mm=args.nozzle,
            fit_slip_mm=args.fit_slip,
            fit_press_mm=args.fit_press,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "check":
        prof = load_profile(p_path)
        res = check_part_against_profile(prof, args.material, args.size)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("ok") else 1
    if args.cmd == "export-bootstrap":
        prof = load_profile(p_path)
        if not prof.get("exists"):
            print(json.dumps({"ok": False, "error": "Kayitli yazici profili yok; once set --model ile kaydedin."}))
            return 1
        print(export_bootstrap_block(prof, args.material))
        return 0
    if args.cmd == "reset":
        existed = p_path.is_file()
        if existed:
            p_path.unlink()
        print(json.dumps({"reset": True, "existed": existed, "path": str(p_path)}, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
