"""Bağımsız FDM STL Mesh Baskı Analiz Aracı (Fusion 360 gerektirmez).

Kontroller:
- Boyut, hacim, birim anomalisi (inch/metre şüphesi), tabla sığma (yazıcı profili ile)
- Su geçirmezlik: açık kenar, manifold olmayan kenar, tutarsız üçgen yönü, ters normal
- Kopuk gövde (shell) sayısı ve yüzen parça şüphesi
- Tabla temas alanı, >45° çıkıntı ve yatay köprü/tavan alanı
- Kabuk + doluluk tabanlı gramaj tahmini

Kullanım (herhangi bir proje dizininden <SKILL_DIR> ile):
    python -B "<SKILL_DIR>/scripts/stl_mesh_audit.py" --demo
    python -B "<SKILL_DIR>/scripts/stl_mesh_audit.py" model.stl --material PETG --infill 20 --bed 256 256 256 --json

Çıkış kodu: 0 = baskıya engel yok (uyarılar olabilir), 2 = KRITIK bulgu var, 1 = kullanım hatası.
Not: `validate_skill_tree.py` uyumu için try/except içermez ve `run(_context)` sunar.
"""

import argparse
import json
import math
import pathlib
import struct
import sys
import tempfile


# g/cm^3 — tipik filament yoğunlukları
DENSITY_G_CM3 = {
    "PLA": 1.24, "TOUGH_PLA": 1.22, "PETG": 1.27, "PETG-CF": 1.30,
    "ABS": 1.04, "ASA": 1.07, "TPU": 1.21,
}
WELD_TOL_MM = 1e-4  # köşe birleştirme toleransı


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


def _looks_ascii(data: bytes) -> bool:
    head = data[:512].lstrip().lower()
    return head.startswith(b"solid") and b"facet" in data[:4096].lower()


def parse_stl(path: pathlib.Path):
    """Binary veya ASCII STL dosyasından üçgen listesi [(v0, v1, v2), ...] döndürür."""
    data = path.read_bytes()
    if not _looks_ascii(data) and len(data) >= 84:
        tri_count = struct.unpack("<I", data[80:84])[0]
        # Bazı exporter'lar sona dolgu ekler: tam eşitlik yerine yeterli uzunluk iste
        if tri_count > 0 and 84 + tri_count * 50 <= len(data):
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


def write_binary_stl(path: pathlib.Path, tris: list, header_text: str = "3dprintmcp FDM STL"):
    header = header_text.encode("ascii", errors="ignore").ljust(80, b"\0")[:80]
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


def bbox_of(tris: list):
    xs = [v[0] for t in tris for v in t]
    ys = [v[1] for t in tris for v in t]
    zs = [v[2] for t in tris for v in t]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def check_unit_anomaly(tris: list) -> str:
    x0, x1, y0, y1, z0, z1 = bbox_of(tris)
    m = max(x1 - x0, y1 - y0, z1 - z0)
    if m < 5.0:
        return f"INCH_OR_METER_SUSPECTED (max={m:.3f} mm)"
    if m > 1000.0:
        return f"OVERSIZE_SUSPECTED (max={m:.1f} mm)"
    return "OK_MM"


def topology_report(tris: list) -> dict:
    """Kenar sayımıyla su geçirmezlik, yön tutarlılığı ve kopuk gövde sayısını çıkarır."""
    inv = 1.0 / WELD_TOL_MM
    vid = {}

    def key(v):
        k = (round(v[0] * inv), round(v[1] * inv), round(v[2] * inv))
        if k not in vid:
            vid[k] = len(vid)
        return vid[k]

    directed = {}
    degenerate = 0
    faces = []
    for t in tris:
        a, b, c = key(t[0]), key(t[1]), key(t[2])
        if a == b or b == c or a == c:
            degenerate += 1
            continue
        faces.append((a, b, c))
        for e in ((a, b), (b, c), (c, a)):
            directed[e] = directed.get(e, 0) + 1

    open_edges = nonmanifold = flipped = 0
    seen = set()
    for (u, v), n_uv in directed.items():
        und = (u, v) if u < v else (v, u)
        if und in seen:
            continue
        seen.add(und)
        n_vu = directed.get((v, u), 0)
        total = n_uv + n_vu
        if total == 1:
            open_edges += 1
        elif total > 2:
            nonmanifold += 1
        elif n_uv == 2 or n_vu == 2:
            flipped += 1  # iki komşu üçgen kenarı aynı yönde dolaşıyor -> normal ters

    parent = list(range(len(vid)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in faces:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    used = {v for f in faces for v in f}
    shells = len({find(v) for v in used})

    return {
        "degenerate_tris": degenerate,
        "open_edges": open_edges,
        "nonmanifold_edges": nonmanifold,
        "inconsistent_orientation_edges": flipped,
        "watertight": open_edges == 0 and nonmanifold == 0,
        "shells": shells,
    }


def estimate_mass_g(vol_cm3: float, area_mm2: float, material: str, infill_pct: float, shell_mm: float) -> float:
    """Kabuk (perimeter + üst/alt) dolu, içi infill oranında kabul edilerek gramaj tahmini."""
    density = DENSITY_G_CM3.get(material.upper().replace(" ", "_"), 1.24)
    vol_mm3 = vol_cm3 * 1000.0
    shell_mm3 = min(vol_mm3, area_mm2 * shell_mm)
    core_mm3 = max(0.0, vol_mm3 - shell_mm3)
    return (shell_mm3 + core_mm3 * infill_pct / 100.0) / 1000.0 * density


def audit_stl(
    path: pathlib.Path,
    material: str = "PLA",
    infill_pct: float = 20.0,
    shell_mm: float = 1.2,
    bed_xyz=None,
    quiet: bool = False,
) -> dict:
    tris = parse_stl(path)
    x0, x1, y0, y1, min_z, z1 = bbox_of(tris)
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

    topo = topology_report(tris)
    vol_cm3 = abs(signed_vol_mm3) / 1000.0
    dims = [x1 - x0, y1 - y0, z1 - min_z]
    units = check_unit_anomaly(tris)

    critical, warnings = [], []
    if not topo["watertight"]:
        critical.append(
            f"Mesh su gecirmez degil (acik kenar={topo['open_edges']}, manifold disi={topo['nonmanifold_edges']}); "
            "slicer'da bosluk/eksik katman olusur -> Fusion Mesh > Repair veya kaynak CAD'den yeniden export."
        )
    if signed_vol_mm3 <= 0:
        critical.append("Hacim negatif: normaller ters cevrilmis -> Mesh > Reverse Normal.")
    if topo["inconsistent_orientation_edges"]:
        warnings.append(f"{topo['inconsistent_orientation_edges']} kenarda tutarsiz ucgen yonu (kismi ters normal).")
    if units != "OK_MM":
        critical.append(f"Birim anomalisi: {units} -> inch ise x25.4, metre ise x1000 olcekleyin.")
    if bed_area < 25.0:
        critical.append(f"Tabla temas alani cok dusuk ({bed_area:.1f} mm^2): duz yuzeyi Z=0'a yatirin veya brim ekleyin.")
    if topo["shells"] > 1:
        warnings.append(f"{topo['shells']} kopuk govde var: kasitli coklu parca degilse yuzen/kopuk parca suphesi.")
    if overhang_area > 50.0:
        warnings.append(
            f"Desteksiz >45 deg cikinti {overhang_area:.0f} mm^2 (kopru/tavan {bridge_area:.0f} mm^2): "
            "45 deg pah ekleyin, parcayi yatirin veya destek planlayin."
        )
    fits_bed = None
    if bed_xyz:
        bx, by, bz = [float(v) for v in bed_xyz]
        fits_bed = ((dims[0] <= bx and dims[1] <= by) or (dims[1] <= bx and dims[0] <= by)) and dims[2] <= bz
        if not fits_bed:
            critical.append(
                f"Parca ({dims[0]:.0f}x{dims[1]:.0f}x{dims[2]:.0f}) tablaya ({bx:.0f}x{by:.0f}x{bz:.0f}) sigmiyor "
                "-> yatirin veya fs360-model-remixer SPLIT_WITH_DOWELS."
            )

    result = {
        "file": path.name,
        "triangles": len(tris),
        "dims_mm": [round(d, 3) for d in dims],
        "volume_cm3": round(vol_cm3, 3),
        "units": units,
        "topology": topo,
        "bed_area_mm2": round(bed_area, 3),
        "overhang_area_mm2": round(overhang_area, 3),
        "bridge_area_mm2": round(bridge_area, 3),
        "mass_g_estimate": round(estimate_mass_g(vol_cm3, total_area, material, infill_pct, shell_mm), 1),
        "mass_basis": f"{material.upper()} | infill %{infill_pct:.0f} | kabuk {shell_mm} mm",
        "fits_bed": fits_bed,
        "critical": critical,
        "warnings": warnings,
        "verdict": "FAIL" if critical else ("WARN" if warnings else "PASS"),
    }
    if not quiet:
        print(
            f"=== STL ANALIZ: {path.name} ===\n"
            f"  Boyut: {dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f} mm | Hacim: {vol_cm3:.2f} cm^3 | Birim: {units}\n"
            f"  Topoloji: su gecirmez={topo['watertight']} | acik kenar={topo['open_edges']} | "
            f"manifold disi={topo['nonmanifold_edges']} | govde={topo['shells']}\n"
            f"  Tabla Temas: {bed_area:.1f} mm^2 | >45 deg Cikinti: {overhang_area:.1f} mm^2 | Kopru: {bridge_area:.1f} mm^2\n"
            f"  Tahmini Agirlik: ~{result['mass_g_estimate']} g ({result['mass_basis']})"
        )
        for c in critical:
            print("  [KRITIK]", c)
        for w in warnings:
            print("  [UYARI]", w)
        print(f"  STL VERDICT: {result['verdict']}")
    return result


def build_demo_bracket_tris() -> list:
    """Test amaçlı kapalı (manifold) C-braket: 20x25 mm askıda yatay çıkıntı içerir."""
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

    # XZ çokgeni CCW; +Y ekstrüzyonunda dışa bakan normaller için y0 kapağı (a,b,c), y1 kapağı (a,c,b)
    for a, b, c in cap_tris:
        tris.append(((a[0], y0, a[1]), (b[0], y0, b[1]), (c[0], y0, c[1])))
        tris.append(((a[0], y1, a[1]), (c[0], y1, c[1]), (b[0], y1, b[1])))
    for i in range(n):
        p0, p1 = poly_xz[i], poly_xz[(i + 1) % n]
        v00, v10, v11, v01 = (p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (p1[0], y1, p1[1]), (p0[0], y1, p0[1])
        tris.append((v00, v01, v11))
        tris.append((v00, v11, v10))
    return tris


def build_demo_bracket_stl(path: pathlib.Path):
    write_binary_stl(path, build_demo_bracket_tris(), "3dprintmcp FDM STL audit demo")


def run_demo() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        demo_path = pathlib.Path(tmp) / "demo_overhang_bracket.stl"
        build_demo_bracket_stl(demo_path)
        res = audit_stl(demo_path, material="PETG", bed_xyz=(256, 256, 256))
        assert abs(res["bed_area_mm2"] - 1000.0) < 1e-3
        assert abs(res["overhang_area_mm2"] - 500.0) < 1e-3
        assert abs(res["bridge_area_mm2"] - 500.0) < 1e-3
        assert res["topology"]["watertight"] and res["topology"]["shells"] == 1
        assert res["volume_cm3"] > 0 and res["fits_bed"] is True and res["verdict"] == "WARN"

        # Bir üçgeni sil -> açık kenar yakalanmalı
        holed_path = pathlib.Path(tmp) / "demo_holed.stl"
        write_binary_stl(holed_path, build_demo_bracket_tris()[1:])
        holed = audit_stl(holed_path, quiet=True)
        assert holed["topology"]["open_edges"] == 3 and holed["verdict"] == "FAIL"

        # Tüm üçgenleri ters çevir -> negatif hacim yakalanmalı
        flipped_path = pathlib.Path(tmp) / "demo_flipped.stl"
        write_binary_stl(flipped_path, [(a, c, b) for a, b, c in build_demo_bracket_tris()])
        flipped = audit_stl(flipped_path, quiet=True)
        assert any("Hacim negatif" in c for c in flipped["critical"])

        # Tablaya sığmama
        small_bed = audit_stl(demo_path, bed_xyz=(30, 30, 30), quiet=True)
        assert small_bed["fits_bed"] is False and small_bed["verdict"] == "FAIL"
    print("[PASS] stl_mesh_audit demo OK (alan, su gecirmezlik, ters normal, tabla).")
    return 0


def run(_context: str):
    run_demo()


def main() -> int:
    parser = argparse.ArgumentParser(description="FDM STL printability auditor")
    parser.add_argument("stl_path", nargs="?", help="Analiz edilecek .stl dosya yolu")
    parser.add_argument("--demo", action="store_true", help="Sentetik demo STL testleri")
    parser.add_argument("--material", default="PLA", help="Gramaj tahmini icin filament (PLA/PETG/ABS/ASA/TPU...)")
    parser.add_argument("--infill", type=float, default=20.0, help="Doluluk yuzdesi")
    parser.add_argument("--shell-mm", type=float, default=1.2, help="Perimeter + ust/alt kabuk kalinligi")
    parser.add_argument("--bed", nargs=3, type=float, default=None, metavar=("X", "Y", "Z"),
                        help="Tabla hacmi (printer_profile_memory.py get -> bed_xyz_mm)")
    parser.add_argument("--json", action="store_true", help="Yalnizca makine okunur JSON yazdir")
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
    res = audit_stl(target, args.material, args.infill, args.shell_mm, args.bed, quiet=args.json)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    return 2 if res["critical"] else 0


if __name__ == "__main__":
    sys.exit(main())
