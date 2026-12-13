# Fusion 360 MCP 3D Baskı Modelleme Skill Ağacı (FDM)

Bu depo, yapay zeka ajanlarının **`autodesk-fusion` MCP** sunucusu aracılığıyla Autodesk Fusion 360 üzerinde **yalnızca FDM (PLA, PETG, ABS, ASA)** yazıcılara uygun, resmi ölçülere dayalı, parametrik ve üretime hazır 3D baskı modelleri tasarlamasını, mevcut modelleri analiz etmesini, **hazır modelleri (STL/3MF/STEP) remixlemesini** ve hızlı test baskıları üretmesini sağlayan modüler bir Antigravity Skill Ağacı içerir.

---

## Mimari ve İş Akışı

```mermaid
flowchart TD
    U["Kullanıcı İsteği"] --> R{"Çalışma Modu"}
    R -->|"Mod 1: Yeni Tasarım"| P0["Faz 0–1: Konsept + Hibrit Resmi Ölçü<br/>(Standart Tablo + Electronics MCP + Datasheet)"]
    P0 --> P2["Faz 2: Dinamik 5–10 Soru Kapısı<br/>(HARD GATE: Kullanıcı Onayı)"]
    P2 --> P3["Faz 3–4: FDM DfAM + Parametrik CAD<br/>(User Parameters + Reference_BOM)"]
    P3 --> P5["Faz 5: Çakışma, Kesit & Baskı Yönü Export<br/>(STL / 3MF / STEP)"]
    P5 --> T1["İsteğe Bağlı: 15 dk Kesit Test Kuponu"]

    R -->|"Mod 2: Mevcut Model / Baskı Analizi"| A1["fs360-existing-print-analyzer<br/>(45° Çıkıntı, Delik, Temas & Kumpas Teşhisi)"]
    A1 --> T1

    R -->|"Mod 3: Doğrudan Test Baskısı"| T2["fs360-test-print-generator<br/>(Kesit Kuponu veya Maker FDM + M3 Test Mastarı)"]

    R -->|"Mod 4: Hazır Model Remixleme"| M1["fs360-model-remixer<br/>(Birim Kontrolü, Mesh->BRep, Mount Grafting, Pimli Bölme)"]
    M1 --> A1
```

---

## Skill Ağacı ve Test Yapısı

```text
.agents/skills/
├── fs360-3dprint-orchestrator/          # Ana orkestratör (4 mod + 6 fazlı iş akışı)
│   ├── SKILL.md
│   └── references/
│       ├── intake-question-rubric.md    # 10 kriterli detay puanlama -> 5..10 soru seçimi
│       └── report-template.md           # Standart Türkçe BOM + Test + Remix + Slicer raporu
├── fs360-bom-datasheet-resolver/        # Hibrit resmi ölçü ve standart parça çözücü
│   ├── SKILL.md
│   └── references/
│       ├── standard-maker-hardware.md   # ISO vida/somun, insert, rulman, NEMA, 2020, RPi/Uno
│       └── datasheet-search-playbook.md # Resmi datasheet arama kalıpları ve fiş boşlukları
├── fs360-fdm-dfam-rules/                # Yalnızca FDM (PLA/PETG/ABS/ASA) DfAM kuralları
│   ├── SKILL.md
│   └── references/
│       ├── material-tolerance-matrix.md # Geçme toleransları, HDT ve çekme kuralları
│       └── fdm-joinery-and-features.md  # Heat-set insert, somun tuzağı, lip&groove, snap-fit
├── fs360-parametric-cad-builder/        # Fusion 360 MCP parametrik Python modelleme
│   ├── SKILL.md
│   └── scripts/
│       └── fusion_parametric_bootstrap.py
├── fs360-qa-orient-export/              # Çakışma testi, kesit analizi ve baskı yönü export
│   ├── SKILL.md
│   └── scripts/
│       ├── fusion_qa_and_section.py
│       └── fusion_orient_and_export.py
├── fs360-existing-print-analyzer/       # Mevcut CAD/STL ve basılmış parça analizörü
│   ├── SKILL.md
│   ├── references/
│   │   └── physical-print-diagnosis-matrix.md
│   └── scripts/
│       └── fusion_existing_model_analyzer.py
├── fs360-test-print-generator/          # Modele özel kesit kuponu & M3/geçme test mastarı
│   ├── SKILL.md
│   ├── references/
│   │   └── test-coupon-strategies.md
│   └── scripts/
│       ├── fusion_slice_test_coupon.py
│       └── fusion_maker_test_gauge.py
└── fs360-model-remixer/                 # Hazır STL/3MF/OBJ/STEP remixleme ve uyarlama
    ├── SKILL.md
    ├── references/
    │   └── remix-operations-catalog.md  # Defeature, Split-Stretch, 2020/VESA/Skadis/GoPro, Pimli Bölme
    └── scripts/
        ├── fusion_remix_import_and_prep.py
        └── fusion_remix_split_and_dowel.py

tests/
├── validate_skill_tree.py               # YAML/description, link, script referansı, AST, zero-try/except, iç içe bileşen filtresi ve gizlilik testi
├── sample_stl_audit.py                  # Bağımsız STL FDM analiz aracı + --demo sentetik test
├── test_stl_remix_ops.py                # Bağımsız STL hizalama, birim kontrolü & delik-koruyucu uzatma testi
└── test_prompts_and_cases.md            # Ajanı tüm modlarda denemek için 8 hazır Türkçe test istemi
```

---

## Hızlı Doğrulama ve Yerel Testler

Depodaki yapısal bütünlüğü, bağımsız STL analiz motorunu ve STL remix işlemlerini Fusion 360 açmadan test etmek için:

```bash
python -B tests/validate_skill_tree.py
python -B tests/sample_stl_audit.py --demo
python -B tests/test_stl_remix_ops.py --demo
```

Elindeki herhangi bir `.stl` dosyasını yerel olarak denetlemek veya `Z = 0` merkezine oturtup uzatmak için:

```bash
python -B tests/sample_stl_audit.py modelim.stl
python -B tests/test_stl_remix_ops.py modelim.stl --stretch-x 15 --out remixed.stl
```

Ajanı Fusion 360 MCP üzerinde denemek için 8 hazır istem senaryosu: `tests/test_prompts_and_cases.md`.
