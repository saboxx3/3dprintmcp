"""Bağımsız FDM STL Mesh Baskı Analiz Aracı.

Kullanım (herhangi bir proje dizininden <SKILL_DIR> ile):
    python -B "<SKILL_DIR>/scripts/stl_mesh_audit.py" --demo
    python -B "<SKILL_DIR>/scripts/stl_mesh_audit.py" path/to/model.stl

Not: `validate_skill_tree.py` uyumu için try/except içermez ve `run(_context)` sunar.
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
                tris.append(((vals[3], vals[4], vals[5]), (vals[6], vals[7], vals[8]), (vals[9], vals[10], vals[11])))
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
    header = b"3dprintmcp FDM STL audit".ljust(80, b"\0")[:80]
    chunks = [header, struct.pack("<I", len(tris))]
    for v0, v1, v2 in tris:
        n = vec_cross(vec_sub(v1, v0), vec_sub(v2, v0))
        length = math.sqrt(vec_dot(n, n)) or 1.0
        chunks.append(
            struct.pack(
                "<12fH",
                n[0] / length, n[1] / length, n[2] / length,
                v0[0], v0[1], v0[2], v1[0], v1[1], v1[2], v2[0], v2[1], v2[2], 0,
            )
        )
    path.write_bytes(b"".join(chunks))


def build_demo_bracket_stl(path: pathlib.Path):
    """Test amaçlı kapalı (manifold) L-köprü braket STL üretir."""
    poly_xz = [
        (0.0, 0.0), (40.0, 0.0), (40.0, 4.0), (10.0, 4.0),
        (10.0, 20.0), (30.0, 20.0), (30.0, 24.0), (0.0, 24.0),
    ]
    tris = []
    y0, y1 = 0.0, 25.0
    n = len(poly_xz)
    remaining = list(range(n))

    def tri_area_2d(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def point_in_tri(p, a, b, c):
        return tri_area_2d(a, b, p) >= -1e-9 and tri_area_2d(b, c, p) >= -1e-9 and tri_area_2d(c, a, p) >= -1e-9

    cap_tris = []
    while len(remaining) > 2:
        clipped = False
        m = len(remaining)
        for i in range(m):
            ia, ib, ic = remaining[(i - 1) % m], remaining[i], remaining[(i + 1) % m]
            a, b, c = poly_xz[ia], poly_xz[ib], poly_xz[ic]
            if tri_area_2d(a, b, c) <= 1e-9:
                continue
            if any(k not in (ia, ib, ic) and point_in_tri(poly_xz[k], a, b, c) for k in remaining):
                continue
            cap_tris.append((a, b, c))
            remaining.pop(i)
            clipped = True
            break
        if not clipped:
            raise ValueError("Kapak ucgenleme basarisiz")

    for a, b, c in cap_tris:
        tris.append(((a[0], y0, a[1]), (b[0], y0, b[1]), (c[0], y0, c[1])))
        tris.append(((a[0], y1, a[1]), (c[0], y1, c[1]), (b[0], y1, b[1])))
    for i in range(n):
        p0, p1 = poly_xz[i], poly_xz[(i + 1) % n]
        v00, v10, v11, v01 = (p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (p1[0], y1, p1[1]), (p0[0], y1, p0[1])
        tris.append((v00, v01, v11))
        tris.append((v00, v11, v10))
    write_binary_stl(path, tris)


def audit_stl(path: pathlib.Path) -> dict:
    tris = parse_stl(path)
    xs = [v[0] for tri in tris for v in tri]
    ys = [v[1] for tri in tris for v in tri]
    zs = [v[2] for tri in tris for v in tri]
    min_z = min(zs)
    signed_vol_mm3, total_area, bed_area, overhang_area, bridge_area = 0.0, 0.0, 0.0, 0.0, 0.0

    for v0, v1, v2 in tris:
        cross = vec_cross(vec_sub(v1, v0), vec_sub(v2, v0))
        norm_len = math.sqrt(vec_dot(cross, cross))
        if norm_len < 1e-12:
            continue
        area = 0.5 * norm_len
        total_area += area
        nz = cross[2] / norm_len
        signed_vol_mm3 += vec_dot(v0, vec_cross(v1, v2)) / 6.0
        on_bed = abs(v0[2] - min_z) < 0.05 and abs(v1[2] - min_z) < 0.05 and abs(v2[2] - min_z) < 0.05
        if nz < -0.95 and on_bed:
            bed_area += area
        elif nz < -0.7071 and not on_bed:
            overhang_area += area
            if nz < -0.96:
                bridge_area += area

    vol_cm3 = abs(signed_vol_mm3) / 1000.0
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min_z
    print(
        f"=== STL ANALIZ: {path.name} ===\n"
        f"  Boyut: {dx:.2f} x {dy:.2f} x {dz:.2f} mm | Hacim: {vol_cm3:.2f} cm^3\n"
        f"  Tabla Temas: {bed_area:.1f} mm^2 | >45 deg Cikinti: {overhang_area:.1f} mm^2 | Kopru: {bridge_area:.1f} mm^2"
    )
    return {"bed_area_mm2": bed_area, "overhang_area_mm2": overhang_area, "bridge_area_mm2": bridge_area}


def run_demo() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        demo_path = pathlib.Path(tmp) / "demo_overhang_bracket.stl"
        build_demo_bracket_stl(demo_path)
        res = audit_stl(demo_path)
        assert abs(res["bed_area_mm2"] - 1000.0) < 1e-3
        assert abs(res["overhang_area_mm2"] - 500.0) < 1e-3
        assert abs(res["bridge_area_mm2"] - 500.0) < 1e-3
    print("[PASS] stl_mesh_audit demo OK.")
    return 0


def run(_context: str):
    run_demo()


def main() -> int:
    parser = argparse.ArgumentParser(description="FDM STL printability auditor")
    parser.add_argument("stl_path", nargs="?", help="Analiz edilecek .stl dosya yolu")
    parser.add_argument("--demo", action="store_true", help="Sentetik hatalı demo STL analizi")
    args = parser.parse_args()
    if args.demo:
        return run_demo()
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
