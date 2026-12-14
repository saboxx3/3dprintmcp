"""Bağımsız STL Remix İşlemleri CLI (Fusion 360 gerektirmez).

İşlemler (sırasıyla uygulanır):
1. Birim düzeltme: `--scale 25.4` (inch) / `--scale 1000` (metre) veya `--auto-units`
2. XY merkezleme + Z=0 tabanına oturtma
3. Delikleri elipsleştirmeden düzlemsel uzatma: `--stretch-x 15 --split-x 0`
   (split düzleminin + tarafındaki tüm köşeler kaydırılır; split düzlemi delik/özellik
   kesmeyen düz bir gövde bölgesinden geçmelidir)
4. Sonuç STL'yi `stl_mesh_audit` ile yeniden denetleme

Kullanım (herhangi bir proje dizininden <SKILL_DIR> ile):
    python -B "<SKILL_DIR>/scripts/stl_remix_ops.py" --demo
    python -B "<SKILL_DIR>/scripts/stl_remix_ops.py" in.stl --auto-units --stretch-x 15 --split-x 0 --out out.stl --json

Not: `validate_skill_tree.py` uyumu için try/except içermez ve `run(_context)` sunar.
"""

import argparse
import json
import math
import pathlib
import sys
import tempfile


# Ortak STL okuma/yazma/denetim tek kaynaktan: kardeş skill fs360-existing-print-analyzer
_AUDIT_DIR = pathlib.Path(__file__).resolve().parents[2] / "fs360-existing-print-analyzer" / "scripts"
if str(_AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(_AUDIT_DIR))

import stl_mesh_audit as sma  # noqa: E402

parse_stl = sma.parse_stl
write_binary_stl = sma.write_binary_stl
bbox_of = sma.bbox_of
check_unit_anomaly = sma.check_unit_anomaly


def volume_cm3(tris: list) -> float:
    v_mm3 = sum(sma.vec_dot(v0, sma.vec_cross(v1, v2)) for v0, v1, v2 in tris) / 6.0
    return v_mm3 / 1000.0


def suggest_unit_scale(tris: list) -> float:
    """En büyük boyut < 5 mm ise inch (x25.4) veya metre (x1000) önerir; aksi halde 1.0."""
    x0, x1, y0, y1, z0, z1 = bbox_of(tris)
    m = max(x1 - x0, y1 - y0, z1 - z0)
    if m >= 5.0:
        return 1.0
    # inch'te 0.2..5 in arası tipik maker parçası; daha küçükse metre (0.005..0.2 m)
    return 25.4 if m >= 0.2 else 1000.0


def scale_uniform(tris: list, factor: float) -> list:
    return [tuple((v[0] * factor, v[1] * factor, v[2] * factor) for v in tri) for tri in tris]


def ground_and_center_xy(tris: list) -> list:
    x0, x1, y0, y1, z0, _ = bbox_of(tris)
    dx, dy, dz = -0.5 * (x0 + x1), -0.5 * (y0 + y1), -z0
    return [tuple((v[0] + dx, v[1] + dy, v[2] + dz) for v in tri) for tri in tris]


def mid_plane_stretch_x(tris: list, split_x: float, delta_x: float) -> list:
    """split_x düzleminin + tarafındaki tüm köşeleri +delta_x kaydırır (delikleri elipsleştirmez)."""
    return [
        tuple((x + delta_x, y, z) if x > split_x + 1e-6 else (x, y, z) for x, y, z in tri)
        for tri in tris
    ]


def split_plane_crossing_tris(tris: list, split_x: float) -> int:
    """Split düzlemini kesen üçgen sayısı: yüksekse düzlem bir özellikten (delik vb.) geçiyor olabilir."""
    count = 0
    for tri in tris:
        xs = [v[0] for v in tri]
        if min(xs) < split_x - 1e-6 and max(xs) > split_x + 1e-6:
            count += 1
    return count


# --- Demo geometrisi: iki ucunda 2'şer Ø3.40 mm delikli 40x25x5 mm plaka ---
def add_hole_tile(tris, x0, x1, y0, y1, z0, z1, hole_r):
    cx, cy, hx, hy = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (x1 - x0), 0.5 * (y1 - y0)
    angles = [k * (2.0 * math.pi / 16.0) for k in range(16)]
    c_pts = [(cx + hole_r * math.cos(a), cy + hole_r * math.sin(a)) for a in angles]
    b_pts = []
    for a in angles:
        ca, sa = math.cos(a), math.sin(a)
        s = 1.0 / max(abs(ca), abs(sa))
        b_pts.append((cx + hx * ca * s, cy + hy * sa * s))
    for k in range(16):
        kn = (k + 1) % 16
        c0, c1, b0, b1 = c_pts[k], c_pts[kn], b_pts[k], b_pts[kn]
        tris.append(((c0[0], c0[1], z1), (b0[0], b0[1], z1), (b1[0], b1[1], z1)))
        tris.append(((c0[0], c0[1], z1), (b1[0], b1[1], z1), (c1[0], c1[1], z1)))
        tris.append(((c0[0], c0[1], z0), (b1[0], b1[1], z0), (b0[0], b0[1], z0)))
        tris.append(((c0[0], c0[1], z0), (c1[0], c1[1], z0), (b1[0], b1[1], z0)))
        tris.append(((c0[0], c0[1], z0), (c0[0], c0[1], z1), (c1[0], c1[1], z1)))
        tris.append(((c0[0], c0[1], z0), (c1[0], c1[1], z1), (c1[0], c1[1], z0)))


def add_quad_wall(tris, p0, p1, z0, z1):
    tris.append(((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1)))
    tris.append(((p0[0], p0[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)))


def build_demo_4hole_bracket(shift_xyz=(120.0, -45.0, 18.0)) -> list:
    tris = []
    r_hole, z0, z1 = 1.70, 0.0, 5.0
    add_hole_tile(tris, 0.0, 12.0, 0.0, 12.5, z0, z1, r_hole)
    add_hole_tile(tris, 0.0, 12.0, 12.5, 25.0, z0, z1, r_hole)
    add_hole_tile(tris, 28.0, 40.0, 0.0, 12.5, z0, z1, r_hole)
    add_hole_tile(tris, 28.0, 40.0, 12.5, 25.0, z0, z1, r_hole)

    # Karoların sınır köşeleri: T-birleşim olmaması için orta gövde ve dış duvarlar bunları paylaşır
    top_pts = {(round(v[0], 9), round(v[1], 9)) for t in tris for v in t if abs(v[2] - z1) < 1e-9}

    def on(cond):
        return [p for p in top_pts if cond(p)]

    # Orta düz gövde [12..28] x [0..25]: merkez fanı (CCW, +Z)
    mid = (
        [(12.0, 0.0), (28.0, 0.0)]
        + sorted(on(lambda p: abs(p[0] - 28.0) < 1e-9 and 0.0 < p[1] < 25.0), key=lambda p: p[1])
        + [(28.0, 25.0), (12.0, 25.0)]
        + sorted(on(lambda p: abs(p[0] - 12.0) < 1e-9 and 0.0 < p[1] < 25.0), key=lambda p: -p[1])
    )
    cen = (20.0, 12.5)
    for i in range(len(mid)):
        a, b = mid[i], mid[(i + 1) % len(mid)]
        tris.append(((cen[0], cen[1], z1), (a[0], a[1], z1), (b[0], b[1], z1)))
        tris.append(((cen[0], cen[1], z0), (b[0], b[1], z0), (a[0], a[1], z0)))

    # Dış çevre duvarları: tüm sınır köşelerinden CCW sıralı
    ring = (
        sorted(on(lambda p: abs(p[1]) < 1e-9), key=lambda p: p[0])
        + sorted(on(lambda p: abs(p[0] - 40.0) < 1e-9 and 0.0 < p[1]), key=lambda p: p[1])
        + sorted(on(lambda p: abs(p[1] - 25.0) < 1e-9 and p[0] < 40.0), key=lambda p: -p[0])
        + sorted(on(lambda p: abs(p[0]) < 1e-9 and 0.0 < p[1] < 25.0), key=lambda p: -p[1])
    )
    for i in range(len(ring)):
        add_quad_wall(tris, ring[i], ring[(i + 1) % len(ring)], z0, z1)
    sx, sy, sz = shift_xyz
    return [tuple((v[0] + sx, v[1] + sy, v[2] + sz) for v in tri) for tri in tris]


def measure_right_hole_span(tris: list):
    x0, x1, _, y1, _, z1 = bbox_of(tris)
    pts = [
        (x, y)
        for tri in tris
        for (x, y, z) in tri
        if abs(z - z1) < 1e-4 and (x1 - 9.0) < x < (x1 - 2.0) and (y1 - 9.5) < y < (y1 - 2.5)
    ]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (max(xs) - min(xs), max(ys) - min(ys))


def run_demo() -> int:
    tiny = [((0.0, 0.0, 0.0), (1.5, 0.0, 0.0), (0.0, 1.0, 0.0))]
    assert check_unit_anomaly(tiny).startswith("INCH_OR_METER_SUSPECTED")
    assert suggest_unit_scale(tiny) == 25.4

    raw = build_demo_4hole_bracket()
    assert check_unit_anomaly(raw) == "OK_MM" and suggest_unit_scale(raw) == 1.0
    aligned = ground_and_center_xy(raw)
    x0, x1, y0, y1, z0, z1 = bbox_of(aligned)
    assert abs(z0) < 1e-6 and abs(x0 + x1) < 1e-6 and abs(y0 + y1) < 1e-6
    assert abs((x1 - x0) - 40.0) < 1e-5 and volume_cm3(aligned) > 0
    assert split_plane_crossing_tris(aligned, 0.0) <= 8  # yalnızca orta düz gövde kapakları + 2 duvar

    stretched = mid_plane_stretch_x(aligned, split_x=0.0, delta_x=15.0)
    sx0, sx1, sy0, sy1, sz0, sz1 = bbox_of(stretched)
    hx, hy = measure_right_hole_span(stretched)
    assert abs((sx1 - sx0) - 55.0) < 1e-5
    assert abs((sy1 - sy0) - 25.0) < 1e-5 and abs((sz1 - sz0) - 5.0) < 1e-5
    assert abs(hx - 3.40) < 1e-3 and abs(hy - 3.40) < 1e-3, f"Hole deformed: {hx}x{hy}"
    assert volume_cm3(stretched) > volume_cm3(aligned)

    with tempfile.TemporaryDirectory() as tmp:
        out_path = pathlib.Path(tmp) / "demo_remixed_bracket.stl"
        write_binary_stl(out_path, stretched)
        assert len(parse_stl(out_path)) == len(stretched)
        audit = sma.audit_stl(out_path, quiet=True)
        assert audit["topology"]["watertight"], audit["topology"]

    print(
        f"[PASS] stl_remix_ops demo OK | 40->{sx1 - sx0:.1f} mm uzatma, "
        f"delik {hx:.2f}x{hy:.2f} mm (elipslesme yok), sonuc su gecirmez."
    )
    return 0


def run(_context: str):
    run_demo()


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone STL remix ops (units, ground, stretch)")
    parser.add_argument("stl_path", nargs="?", help="Remixlenecek STL dosyasi")
    parser.add_argument("--demo", action="store_true", help="Sentetik 4-delikli braket remix testi")
    parser.add_argument("--scale", type=float, default=None, help="Uniform olcek (inch->mm: 25.4)")
    parser.add_argument("--auto-units", action="store_true", help="Birim anomalisinde olcegi otomatik uygula")
    parser.add_argument("--stretch-x", type=float, default=0.0, help="Uzatma miktari (mm)")
    parser.add_argument("--split-x", type=float, default=0.0, help="Merkezlenmis modelde split duzlemi X (mm)")
    parser.add_argument("--out", help="Cikti STL dosya yolu")
    parser.add_argument("--json", action="store_true", help="Makine okunur JSON ozet")
    args = parser.parse_args()

    if args.demo:
        return run_demo()
    if not args.stl_path:
        parser.print_help()
        return 1
    src = pathlib.Path(args.stl_path)
    if not src.is_file():
        print(f"[HATA] Dosya bulunamadi: {src}")
        return 1

    tris = parse_stl(src)
    summary = {"source": src.name, "units_before": check_unit_anomaly(tris), "applied": []}
    factor = args.scale if args.scale else (suggest_unit_scale(tris) if args.auto_units else 1.0)
    if factor != 1.0:
        tris = scale_uniform(tris, factor)
        summary["applied"].append(f"scale x{factor}")
    tris = ground_and_center_xy(tris)
    summary["applied"].append("ground_z0_center_xy")
    if args.stretch_x > 0.0:
        crossing = split_plane_crossing_tris(tris, args.split_x)
        summary["split_crossing_tris"] = crossing
        if crossing > 64:
            summary["warning"] = (
                f"Split duzlemi {crossing} ucgeni kesiyor: delik/egrisel ozellikten geciyor olabilir; "
                "duz bir govde bolgesi secin."
            )
        tris = mid_plane_stretch_x(tris, split_x=args.split_x, delta_x=args.stretch_x)
        summary["applied"].append(f"stretch_x +{args.stretch_x} mm @ x={args.split_x}")

    x0, x1, y0, y1, z0, z1 = bbox_of(tris)
    summary["dims_mm"] = [round(x1 - x0, 3), round(y1 - y0, 3), round(z1 - z0, 3)]
    summary["units_after"] = check_unit_anomaly(tris)
    if args.out:
        out = pathlib.Path(args.out)
        write_binary_stl(out, tris, "3dprintmcp remix STL output")
        summary["out"] = str(out)
        audit = sma.audit_stl(out, quiet=True)
        summary["audit_verdict"] = audit["verdict"]
        summary["audit_critical"] = audit["critical"]

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        for k, v in summary.items():
            print(f"{k}: {v}")
    return 2 if summary.get("audit_critical") else 0


if __name__ == "__main__":
    sys.exit(main())
