"""Bağımsız FDM STL Baskı Analiz ve Demo Test Aracı.

Fusion 360 açık olmasa bile herhangi bir .stl (Binary veya ASCII) dosyasını
FDM üretilebilirlik (boyut, hacim/gramaj, tabla temas alanı, >45 derece çıkıntı
ve yatay köprü alanı) açısından analiz eder.

Kullanım:
    python -B tests/sample_stl_audit.py --demo
    python -B tests/sample_stl_audit.py path/to/model.stl
"""

import argparse
import math
import os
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


def parse_stl(path: pathlib.Path):
    """Binary veya ASCII STL dosyasından üçgen listesi [(v0, v1, v2), ...] döndürür."""
    data = path.read_bytes()
    if len(data) >= 84:
        tri_count = struct.unpack("<I", data[80:84])[0]
        if 84 + tri_count * 50 == len(data):
            tris = []
            offset = 84
            for _ in range(tri_count):
                vals = struct.unpack("<12fH", data[offset : offset + 50])
                v0 = (vals[3], vals[4], vals[5])
                v1 = (vals[6], vals[7], vals[8])
                v2 = (vals[9], vals[10], vals[11])
                tris.append((v0, v1, v2))
                offset += 50
            return tris

    # ASCII STL cozumleme
    text = data.decode("utf-8", errors="ignore")
    tris = []
    current = []
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 4 and parts[0].lower() == "vertex":
            current.append((float(parts[1]), float(parts[2]), float(parts[3])))
            if len(current) == 3:
                tris.append(tuple(current))
                current = []
    if not tris:
        raise ValueError(f"Gecerli STL ucgeni bulunamadi: {path}")
    return tris


def add_extruded_xz_polygon(tris: list, poly_xz: list, y0: float, y1: float):
    """Saat yönünün tersi (CCW) X-Z çokgenini Y0..Y1 boyunca kapalı (manifold) STL olarak extrude eder."""
    # Y=y0 ön yüz (-Y normali -> saat yönünde veya +Y bakışa göre ayarlanır)
    # 2D (x, z) CCW iken (x1-x0, 0, z1-z0) x (0, 1, 0) dışa bakar:
    # Fan üçgenleme için (x0,y0,z0)-(x2,y0,z2)-(x1,y0,z1) -> -Y normali
    n = len(poly_xz)
    # Basit konveks/L-profili kulak kırpma (ear-clipping) ile Y=y0 ve Y=y1 kapakları
    remaining = list(range(n))

    def tri_area_2d(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def point_in_tri(p, a, b, c):
        s1 = tri_area_2d(a, b, p)
        s2 = tri_area_2d(b, c, p)
        s3 = tri_area_2d(c, a, p)
        return s1 >= -1e-9 and s2 >= -1e-9 and s3 >= -1e-9

    cap_tris = []
    while len(remaining) > 2:
        clipped = False
        m = len(remaining)
        for i in range(m):
            ia = remaining[(i - 1) % m]
            ib = remaining[i]
            ic = remaining[(i + 1) % m]
            a, b, c = poly_xz[ia], poly_xz[ib], poly_xz[ic]
            if tri_area_2d(a, b, c) <= 1e-9:
                continue
            if any(
                k not in (ia, ib, ic) and point_in_tri(poly_xz[k], a, b, c)
                for k in remaining
            ):
                continue
            cap_tris.append((a, b, c))
            remaining.pop(i)
            clipped = True
            break
        if not clipped:
            raise ValueError("Kapak ucgenleme basarisiz")

    for a, b, c in cap_tris:
        # On kapak (Y=y0, normal -Y) -> (a, b, c)
        tris.append(((a[0], y0, a[1]), (b[0], y0, b[1]), (c[0], y0, c[1])))
        # Arka kapak (Y=y1, normal +Y) -> (a, c, b)
        tris.append(((a[0], y1, a[1]), (c[0], y1, c[1]), (b[0], y1, b[1])))

    # Yan duvarlar (her kenar p_i -> p_{i+1})
    for i in range(n):
        p0 = poly_xz[i]
        p1 = poly_xz[(i + 1) % n]
        v00 = (p0[0], y0, p0[1])
        v10 = (p1[0], y0, p1[1])
        v11 = (p1[0], y1, p1[1])
        v01 = (p0[0], y1, p0[1])
        tris.append((v00, v01, v11))
        tris.append((v00, v11, v10))


def write_binary_stl(path: pathlib.Path, tris: list):
    """Üçgen listesini Binary STL dosyasına yazar."""
    header = b"3dprintmcp demo FDM overhang bracket".ljust(80, b"\0")[:80]
    chunks = [header, struct.pack("<I", len(tris))]
    for v0, v1, v2 in tris:
        n = vec_cross(vec_sub(v1, v0), vec_sub(v2, v0))
        length = math.sqrt(vec_dot(n, n)) or 1.0
        nx, ny, nz = n[0] / length, n[1] / length, n[2] / length
        chunks.append(
            struct.pack(
                "<12fH",
                nx, ny, nz,
                v0[0], v0[1], v0[2],
                v1[0], v1[1], v1[2],
                v2[0], v2[1], v2[2],
                0,
            )
        )
    path.write_bytes(b"".join(chunks))


def build_demo_bracket_stl(path: pathlib.Path):
    """Test amaçlı tek parçalı (manifold) desteksiz çıkıntılı C-braket üretir."""
    # X-Z kesiti (CCW):
    # Taban: 40x4 mm (Z=0..4), Govde: 10x16 mm (Z=4..20), Ust raf: 30x4 mm (Z=20..24)
    # Alt cikinti: X=10..30 @ Z=20 -> 20 x 25 = 500 mm^2 askida yatay yuzey!
    poly_xz = [
        (0.0, 0.0),
        (40.0, 0.0),
        (40.0, 4.0),
        (10.0, 4.0),
        (10.0, 20.0),
        (30.0, 20.0),
        (30.0, 24.0),
        (0.0, 24.0),
    ]
    tris = []
    add_extruded_xz_polygon(tris, poly_xz, 0.0, 25.0)
    write_binary_stl(path, tris)


def audit_stl(path: pathlib.Path) -> dict:
    """STL mesh üzerinde FDM baskı analizi yapar ve özet sözlük döndürür."""
    tris = parse_stl(path)
    xs = [v[0] for tri in tris for v in tri]
    ys = [v[1] for tri in tris for v in tri]
    zs = [v[2] for tri in tris for v in tri]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    signed_vol_mm3 = 0.0
    total_area_mm2 = 0.0
    bed_area_mm2 = 0.0
    overhang_area_mm2 = 0.0
    bridge_area_mm2 = 0.0

    for v0, v1, v2 in tris:
        cross = vec_cross(vec_sub(v1, v0), vec_sub(v2, v0))
        norm_len = math.sqrt(vec_dot(cross, cross))
        if norm_len < 1e-12:
            continue
        area = 0.5 * norm_len
        total_area_mm2 += area
        nz = cross[2] / norm_len
        signed_vol_mm3 += vec_dot(v0, vec_cross(v1, v2)) / 6.0

        on_bed = (
            abs(v0[2] - min_z) < 0.05
            and abs(v1[2] - min_z) < 0.05
            and abs(v2[2] - min_z) < 0.05
        )
        if nz < -0.95 and on_bed:
            bed_area_mm2 += area
        elif nz < -0.7071 and not on_bed:
            overhang_area_mm2 += area
            if nz < -0.96:
                bridge_area_mm2 += area

    vol_cm3 = abs(signed_vol_mm3) / 1000.0
    dx, dy, dz = max_x - min_x, max_y - min_y, max_z - min_z
    overhang_pct = (overhang_area_mm2 / total_area_mm2 * 100.0) if total_area_mm2 else 0.0

    print(f"=== STL FDM ANALIZ RAPORU: {path.name} ===")
    print(f"  Ucgen Sayisi       : {len(tris)}")
    print(f"  Dis Boyut (mm)     : {dx:.2f} x {dy:.2f} x {dz:.2f} mm")
    print(f"  Hacim              : {vol_cm3:.2f} cm^3")
    print(
        f"  Tahmini Agirlik    : PLA ~{vol_cm3 * 0.45 * 1.24:.1f} g (%20) / "
        f"{vol_cm3 * 1.24:.1f} g (%100) | PETG ~{vol_cm3 * 0.45 * 1.27:.1f} g (%20)"
    )
    print(f"  Tabla Temas Alani  : {bed_area_mm2:.1f} mm^2 (Z_min={min_z:.2f} mm)")
    print(
        f"  >45 deg Cikinti    : {overhang_area_mm2:.1f} mm^2 (%{overhang_pct:.1f}) | "
        f"Yatay Kopru/Tavan: {bridge_area_mm2:.1f} mm^2"
    )

    if signed_vol_mm3 <= 0:
        print("  [KRITIK] Mesh hacmi negatif/ters normal gorunuyor; normal yonlerini onarin.")
    if bed_area_mm2 < 25.0:
        print("  [KRITIK] Tabla temas alani cok dusuk! Yuzeyi Z=0'a yatirin veya Brim ekleyin.")
    if overhang_area_mm2 > 50.0:
        print(
            "  [UYARI] Desteksiz >45 deg cikinti tespit edildi! "
            "45 deg destek pahı (chamfer) ekleyin veya parcayi yan/ters yatirin."
        )
    else:
        print("  [OK] Desteksiz >45 deg cikinti sinirlar icinde.")

    return {
        "dx": dx,
        "dy": dy,
        "dz": dz,
        "bed_area_mm2": bed_area_mm2,
        "overhang_area_mm2": overhang_area_mm2,
        "bridge_area_mm2": bridge_area_mm2,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="FDM STL printability auditor")
    parser.add_argument("stl_path", nargs="?", help="Analiz edilecek .stl dosya yolu")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Sentetik hatalı bir demo STL uretip analizi test eder",
    )
    args = parser.parse_args()

    if args.demo:
        with tempfile.TemporaryDirectory() as tmp:
            demo_path = pathlib.Path(tmp) / "demo_overhang_bracket.stl"
            build_demo_bracket_stl(demo_path)
            res = audit_stl(demo_path)
            assert abs(res["bed_area_mm2"] - 1000.0) < 1e-3, "Demo bed area mismatch"
            assert abs(res["overhang_area_mm2"] - 500.0) < 1e-3, "Demo overhang mismatch"
            assert abs(res["bridge_area_mm2"] - 500.0) < 1e-3, "Demo bridge mismatch"
            print("[PASS] Demo STL sentetik hata tespiti dogrulandi.")
        return 0

    if not args.stl_path:
        parser.print_help()
        return 1

    target = pathlib.Path(args.stl_path)
    if not target.is_file():
        print(f"[HATA] Dosya bulunamadi: {target}")
        return 1

    audit_stl(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
