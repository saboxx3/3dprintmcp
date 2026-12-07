"""Bağımsız STL Remix İşlemleri Doğrulama & Yardımcı CLI Aracı.

Fusion 360 açık olmasa da yerel STL modelleri üzerinde:
1. Birim anomalisi kontrolü (<5 mm inch/metre veya >1000 mm uyarısı),
2. XY merkezleme ve Z=0 tabanına oturtma (`ground_and_center_xy`),
3. Delikleri elipsleştirmeden orta kesitten boy uzatma (`mid_plane_stretch_x`)
işlemlerini gerçekleştirir ve `--demo` modunda matematiksel olarak doğrular.

Kullanım:
    python -B tests/test_stl_remix_ops.py --demo
    python -B tests/test_stl_remix_ops.py input.stl --stretch-x 15 --out remixed.stl
"""

import argparse
import math
import pathlib
import struct
import sys
import tempfile


def vec_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vec_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def vec_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def parse_binary_or_ascii_stl(path: pathlib.Path) -> list:
    data = path.read_bytes()
    if len(data) >= 84:
        tri_count = struct.unpack("<I", data[80:84])[0]
        if 84 + tri_count * 50 == len(data):
            tris = []
            offset = 84
            for _ in range(tri_count):
                vals = struct.unpack("<12fH", data[offset : offset + 50])
                tris.append(
                    (
                        (vals[3], vals[4], vals[5]),
                        (vals[6], vals[7], vals[8]),
                        (vals[9], vals[10], vals[11]),
                    )
                )
                offset += 50
            return tris

    text = data.decode("utf-8", errors="ignore")
    tris, cur = [], []
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 4 and parts[0].lower() == "vertex":
            cur.append((float(parts[1]), float(parts[2]), float(parts[3])))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []
    if not tris:
        raise ValueError(f"Gecerli STL ucgeni bulunamadi: {path}")
    return tris


def write_binary_stl(path: pathlib.Path, tris: list):
    header = b"3dprintmcp remix STL output".ljust(80, b"\0")[:80]
    chunks = [header, struct.pack("<I", len(tris))]
    for v0, v1, v2 in tris:
        n = vec_cross(vec_sub(v1, v0), vec_sub(v2, v0))
        length = math.sqrt(vec_dot(n, n)) or 1.0
        chunks.append(
            struct.pack(
                "<12fH",
                n[0] / length, n[1] / length, n[2] / length,
                v0[0], v0[1], v0[2],
                v1[0], v1[1], v1[2],
                v2[0], v2[1], v2[2],
                0,
            )
        )
    path.write_bytes(b"".join(chunks))


def bbox_of(tris: list):
    xs = [v[0] for t in tris for v in t]
    ys = [v[1] for t in tris for v in t]
    zs = [v[2] for t in tris for v in t]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def volume_cm3(tris: list) -> float:
    v_mm3 = sum(vec_dot(v0, vec_cross(v1, v2)) for v0, v1, v2 in tris) / 6.0
    return v_mm3 / 1000.0


def check_unit_anomaly(tris: list) -> str:
    x0, x1, y0, y1, z0, z1 = bbox_of(tris)
    m = max(x1 - x0, y1 - y0, z1 - z0)
    if m < 5.0:
        return f"INCH_OR_METER_SUSPECTED (max={m:.3f} mm)"
    if m > 1000.0:
        return f"OVERSIZE_SUSPECTED (max={m:.1f} mm)"
    return "OK_MM"


def ground_and_center_xy(tris: list) -> list:
    x0, x1, y0, y1, z0, _ = bbox_of(tris)
    dx = -0.5 * (x0 + x1)
    dy = -0.5 * (y0 + y1)
    dz = -z0
    return [
        tuple((v[0] + dx, v[1] + dy, v[2] + dz) for v in tri)
        for tri in tris
    ]


def mid_plane_stretch_x(tris: list, split_x: float, delta_x: float) -> list:
    """split_x > 0 tarafındaki tüm köşeleri +delta_x kaydırır (delikleri elipsleştirmez)."""
    out = []
    for tri in tris:
        new_tri = []
        for x, y, z in tri:
            if x > split_x + 1e-6:
                new_tri.append((x + delta_x, y, z))
            else:
                new_tri.append((x, y, z))
        out.append(tuple(new_tri))
    return out


def add_hole_tile(
    tris: list,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    hole_r: float,
):
    """Dörtgen plakada merkezli dairesel delik + iç delik duvarı üretir."""
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    hx = 0.5 * (x1 - x0)
    hy = 0.5 * (y1 - y0)

    # Köşelerin tam oturması için pi/4 katları + ara açılar (16 dilim)
    angles = [k * (2.0 * math.pi / 16.0) for k in range(16)]
    c_pts = [(cx + hole_r * math.cos(a), cy + hole_r * math.sin(a)) for a in angles]
    b_pts = []
    for a in angles:
        ca, sa = math.cos(a), math.sin(a)
        s = 1.0 / max(abs(ca), abs(sa))
        b_pts.append((cx + hx * ca * s, cy + hy * sa * s))

    for k in range(16):
        kn = (k + 1) % 16
        c0, c1 = c_pts[k], c_pts[kn]
        b0, b1 = b_pts[k], b_pts[kn]
        # Ust kapak (+Z)
        tris.append(((c0[0], c0[1], z1), (b0[0], b0[1], z1), (b1[0], b1[1], z1)))
        tris.append(((c0[0], c0[1], z1), (b1[0], b1[1], z1), (c1[0], c1[1], z1)))
        # Alt kapak (-Z)
        tris.append(((c0[0], c0[1], z0), (b1[0], b1[1], z0), (b0[0], b0[1], z0)))
        tris.append(((c0[0], c0[1], z0), (c1[0], c1[1], z0), (b1[0], b1[1], z0)))
        # Ic delik duvari (merkeze donuk normal)
        tris.append(((c0[0], c0[1], z0), (c0[0], c0[1], z1), (c1[0], c1[1], z1)))
        tris.append(((c0[0], c0[1], z0), (c1[0], c1[1], z1), (c1[0], c1[1], z0)))


def add_quad_wall(tris: list, p0, p1, z0: float, z1: float):
    tris.append(((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1)))
    tris.append(((p0[0], p0[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)))


def build_demo_4hole_bracket(shift_xyz=(120.0, -45.0, 18.0)) -> list:
    """40 x 25 x 5 mm boyutunda, iki ucunda 4x Ø3.40 mm delikli örnek STL üretir."""
    tris = []
    r_hole = 1.70  # Ø3.40 mm M3 serbest gecis
    z0, z1 = 0.0, 5.0

    # Sol ucta 2 delikli karo: [0..12] x [0..12.5] ve [0..12] x [12.5..25]
    add_hole_tile(tris, 0.0, 12.0, 0.0, 12.5, z0, z1, r_hole)
    add_hole_tile(tris, 0.0, 12.0, 12.5, 25.0, z0, z1, r_hole)
    # Sag ucta 2 delikli karo: [28..40] x [0..12.5] ve [28..40] x [12.5..25]
    add_hole_tile(tris, 28.0, 40.0, 0.0, 12.5, z0, z1, r_hole)
    add_hole_tile(tris, 28.0, 40.0, 12.5, 25.0, z0, z1, r_hole)

    # Orta duz govde [12..28] x [0..25] (ust ve alt kapak)
    tris.append(((12.0, 0.0, z1), (28.0, 0.0, z1), (28.0, 25.0, z1)))
    tris.append(((12.0, 0.0, z1), (28.0, 25.0, z1), (12.0, 25.0, z1)))
    tris.append(((12.0, 0.0, z0), (28.0, 25.0, z0), (28.0, 0.0, z0)))
    tris.append(((12.0, 0.0, z0), (12.0, 25.0, z0), (28.0, 25.0, z0)))

    # Dis cevre duvarlari (CCW siralama)
    add_quad_wall(tris, (0.0, 0.0), (40.0, 0.0), z0, z1)
    add_quad_wall(tris, (40.0, 0.0), (40.0, 25.0), z0, z1)
    add_quad_wall(tris, (40.0, 25.0), (0.0, 25.0), z0, z1)
    add_quad_wall(tris, (0.0, 25.0), (0.0, 0.0), z0, z1)

    sx, sy, sz = shift_xyz
    return [tuple((v[0] + sx, v[1] + sy, v[2] + sz) for v in tri) for tri in tris]


def measure_right_hole_span(tris: list):
    """Sağ üst delik köşelerinin X ve Y çapını ölçer."""
    # Ust yuzeyde r < 3 mm icindeki delik koselerini gruplamak yerine
    # orijinal/remixed sag ucun en sagdaki delik merkez cevresindeki X/Y yayilimini olc
    x0, x1, _, y1, _, z1 = bbox_of(tris)
    pts = [
        (x, y)
        for tri in tris
        for (x, y, z) in tri
        if abs(z - z1) < 1e-4 and (x1 - 9.0) < x < (x1 - 2.0) and (y1 - 9.5) < y < (y1 - 2.5)
    ]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (max(xs) - min(xs), max(ys) - min(ys))


def run_demo() -> int:
    # 1) Inch birim anomalisi testi
    tiny_tris = [((0.0, 0.0, 0.0), (1.5, 0.0, 0.0), (0.0, 1.0, 0.0))]
    assert check_unit_anomaly(tiny_tris).startswith("INCH_OR_METER_SUSPECTED")

    # 2) Kaymis ornek 4 delikli braketi uret, Z=0 ve (0,0)'a hizala
    raw_tris = build_demo_4hole_bracket(shift_xyz=(120.0, -45.0, 18.0))
    assert check_unit_anomaly(raw_tris) == "OK_MM"
    aligned = ground_and_center_xy(raw_tris)
    x0, x1, y0, y1, z0, z1 = bbox_of(aligned)
    assert abs(z0) < 1e-6 and abs(x0 + x1) < 1e-6 and abs(y0 + y1) < 1e-6
    assert abs((x1 - x0) - 40.0) < 1e-5
    vol_before = volume_cm3(aligned)

    # 3) Orta duz govdeden (X=0) +15.0 mm uzat -> delikler bozulmamali!
    stretched = mid_plane_stretch_x(aligned, split_x=0.0, delta_x=15.0)
    sx0, sx1, sy0, sy1, sz0, sz1 = bbox_of(stretched)
    vol_after = volume_cm3(stretched)
    hx, hy = measure_right_hole_span(stretched)

    assert abs((sx1 - sx0) - 55.0) < 1e-5, f"Expected 55 mm, got {sx1 - sx0}"
    assert abs((sy1 - sy0) - 25.0) < 1e-5
    assert abs((sz1 - sz0) - 5.0) < 1e-5
    assert abs(hx - 3.40) < 1e-3 and abs(hy - 3.40) < 1e-3, f"Hole deformed: {hx}x{hy}"

    with tempfile.TemporaryDirectory() as tmp:
        out_path = pathlib.Path(tmp) / "demo_remixed_bracket.stl"
        write_binary_stl(out_path, stretched)
        reloaded = parse_binary_or_ascii_stl(out_path)
        assert len(reloaded) == len(stretched)

    print("=== STL REMIX DEMO RAPORU ===")
    print(f"  Birim Anomali Testi (1.5 mm) : {check_unit_anomaly(tiny_tris)}")
    print(f"  Hizali Orijinal Boyut        : {x1-x0:.2f} x {y1-y0:.2f} x {z1-z0:.2f} mm | Hacim: {vol_before:.2f} cm^3")
    print(f"  +15 mm Uzatilmis Boyut       : {sx1-sx0:.2f} x {sy1-sy0:.2f} x {sz1-sz0:.2f} mm | Hacim: {vol_after:.2f} cm^3")
    print(f"  Sag Uc Delik Capi (X x Y)    : {hx:.2f} x {hy:.2f} mm (Elipslesme YOK!)")
    print("[PASS] STL hizalama, birim kontrolu ve delik bozmadan uzatma remix testi gecti.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone STL remix helper & test")
    parser.add_argument("stl_path", nargs="?", help="Remixlenecek STL dosyasi")
    parser.add_argument("--demo", action="store_true", help="Sentetik 4-delikli braket remix testini calistirir")
    parser.add_argument("--stretch-x", type=float, default=0.0, help="X=0 duzleminden uzatma (mm)")
    parser.add_argument("--out", help="Cikti STL dosya yolu")
    args = parser.parse_args()

    if args.demo:
        return run_demo()

    if not args.stl_path:
        parser.print_help()
        return 1

    src = pathlib.Path(args.stl_path)
    tris = parse_binary_or_ascii_stl(src)
    print(f"Birim Kontrolu: {check_unit_anomaly(tris)}")
    tris = ground_and_center_xy(tris)
    if args.stretch_x > 0.0:
        tris = mid_plane_stretch_x(tris, split_x=0.0, delta_x=args.stretch_x)

    x0, x1, y0, y1, z0, z1 = bbox_of(tris)
    print(f"Yeni Boyut (Z=0, Merkez 0,0): {x1-x0:.2f} x {y1-y0:.2f} x {z1-z0:.2f} mm")
    if args.out:
        write_binary_stl(pathlib.Path(args.out), tris)
        print(f"Kaydedildi: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
