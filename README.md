# Fusion 360 MCP 3D Baskı Modelleme Skill Ağacı (FDM)

Bu depo, yapay zeka ajanlarının **`autodesk-fusion` MCP** sunucusu aracılığıyla Autodesk Fusion 360 üzerinde **yalnızca FDM (PLA, PETG, ABS, ASA vb.)** yazıcılara uygun, resmi ölçülere dayalı, **gerçek mekanik mukavemetli**, parametrik ve üretime hazır 3D baskı modelleri tasarlamasını, mevcut modelleri analiz etmesini, **hazır modelleri (STL/3MF/STEP) remixlemesini** ve hızlı test baskıları üretmesini sağlayan modüler bir Antigravity Skill Ağacı içerir.

> **Mutlak Kural:** Kullanıcı hangi modda istek gönderirse göndersin, baskıda kullanacağı **FDM malzemesini (`PLA`, `PETG`, `ABS`, `ASA`, `CF` vb.) açıkça belirtmediyse** ajan asla varsayılan malzeme seçemez; işleme geçmeden önce **mutlaka hangi malzemeyle baskı alacağını sorar**.

---

## Mimari ve İş Akışı

```mermaid
flowchart TD
    U["Kullanıcı İsteği"] --> M{"Malzeme Belirtildi mi?"}
    M -->|"Hayır"| Q0["ZORUNLU: FDM Malzemesini Sor<br/>(PLA / PETG / ABS / ASA / CF vb.)"]
    M -->|"Evet"| R{"Çalışma Modu"}
    Q0 --> R

    R -->|"Mod 1: Yeni Tasarım"| P0["Faz 0–1: Konsept + Hibrit Resmi Ölçü<br/>(Standart Tablo + Electronics MCP + Datasheet)"]
    P0 --> P2["Faz 2: Dinamik 5–10 Soru Kapısı<br/>(HARD GATE: Kullanıcı Onayı)"]
    P2 --> P3["Faz 3–4: FDM DfAM + Mukavemet Hesabı + CAD<br/>(XY Yük, Perimeter, Gusset, Fillet, Reference_BOM)"]
    P3 --> P5["Faz 5: Kesit, Mukavemet Audit, Çakışma & Export<br/>(STL / 3MF / STEP)"]
    P5 --> T1["İsteğe Bağlı: 15 dk Kesit Test Kuponu"]

    R -->|"Mod 2: Mevcut Model / Baskı Analizi"| A1["fs360-existing-print-analyzer +<br/>fs360-structural-strength-design"]
    A1 --> T1

    R -->|"Mod 3: Doğrudan Test Baskısı"| T2["fs360-test-print-generator<br/>(Kesit Kuponu veya Maker FDM + M3 Test Mastarı)"]

    R -->|"Mod 4: Hazır Model Remixleme"| M1["fs360-model-remixer<br/>(Birim Kontrolü, Mesh->BRep, Mount Grafting, Pimli Bölme)"]
    M1 --> A1
```

---

## Skill Ağacı ve Test Yapısı

```text
.agents/skills/
├── fs360-3dprint-orchestrator/          # Ana orkestratör (4 mod + zorunlu malzeme & 1 defalık yazıcı hafızası)
│   ├── SKILL.md
│   ├── references/
│   │   ├── intake-question-rubric.md    # 10 kriterli detay puanlama -> 5..10 soru seçimi
│   │   └── report-template.md           # Standart Türkçe BOM + Mukavemet + Test + Slicer raporu
│   └── scripts/
│       └── printer_profile_memory.py    # 1 defalık yazıcı modeli sor & ~/.fs360_3dprint/ hafızasında tut
├── fs360-bom-datasheet-resolver/        # Hibrit resmi ölçü ve standart parça çözücü
│   ├── SKILL.md
│   └── references/
│       ├── standard-maker-hardware.md   # ISO vida/somun, insert, rulman, NEMA, 2020, RPi/Uno
│       └── datasheet-search-playbook.md # Resmi datasheet arama kalıpları ve fiş boşlukları
├── fs360-fdm-dfam-rules/                # Yalnızca FDM (PLA/PETG/ABS/ASA) DfAM kuralları
│   ├── SKILL.md
│   └── references/
│       ├── material-tolerance-matrix.md # Geçme toleransları, HDT ve çekme kuralları
│       ├── fdm-joinery-and-features.md  # Heat-set insert, somun tuzağı, lip&groove, snap-fit
│       └── printer-general-profiles.md  # 4 genel yazıcı özelliği (Tabla, Kabin, Sınıf, Nozzle) -> CAD parametreleri
├── fs360-structural-strength-design/    # Gerçek FDM mukavemet & dayanıklı tasarım kuralları
│   ├── SKILL.md
│   ├── references/
│   │   ├── fdm-mechanics-and-materials.md # XY/Z dayanım, sünme (creep), SF, ISO 7089/7093 pul
│   │   └── durable-design-patterns.md     # Çift gusset, Z-civata omurgası, pull-through insert, X-rib
│   └── scripts/
│       └── fusion_structural_reinforcer_audit.py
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
│       ├── fusion_existing_model_analyzer.py
│       └── stl_mesh_audit.py            # MCP'siz STL denetimi: su geçirmezlik, ters normal, birim, tabla, gramaj (--json)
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
        ├── fusion_remix_split_and_dowel.py
        └── stl_remix_ops.py             # MCP'siz STL birim düzeltme, Z=0 hizalama, delik-koruyucu uzatma (--json)

tests/
├── run_all.py                           # Tüm yerel testleri tek komutla çalıştırır
├── validate_skill_tree.py               # YAML/description, link, Script Kataloğu, malzeme tablosu tutarlılığı, AST, zero-try/except, gizlilik
├── sample_stl_audit.py                  # stl_mesh_audit.py skill scriptini çalıştırır (kopya kod yok)
├── test_stl_remix_ops.py                # stl_remix_ops.py skill scriptini çalıştırır (kopya kod yok)
├── test_structural_calc.py              # structural_calc.py skill scriptini + takma ad/anizotropi kontrollerini test eder
├── test_printer_profile_memory.py       # 1 defalık yazıcı modeli hafızası & genel cihaz profili testi
└── test_prompts_and_cases.md            # Ajanı tüm modlarda denemek için 10 hazır Türkçe test istemi
```

---

## Hızlı Doğrulama ve Yerel Testler

Depodaki yapısal bütünlüğü, STL analizini, STL remix işlemlerini, FDM mukavemet hesaplamalarını ve kalıcı yazıcı profili hafızasını Fusion 360 açmadan test etmek için:

```bash
python -B tests/run_all.py
```

(Tek tek: `validate_skill_tree.py`, `sample_stl_audit.py --demo`, `test_stl_remix_ops.py --demo`, `test_structural_calc.py --demo`, `test_printer_profile_memory.py --demo`.)

Herhangi bir STL'yi baskı öncesi denetlemek için:

```bash
python -B .agents/skills/fs360-existing-print-analyzer/scripts/stl_mesh_audit.py model.stl --material PETG --bed 256 256 256 --json
```

Özel bir yük taşıyan konsol braketini hızlıca boyutlandırmak için:

```bash
python -B tests/test_structural_calc.py --material PETG --orientation XY --load-n 60 --arm-mm 70 --width-mm 16 --height-mm 18 --wall-mm 2.4 --hole-dia-mm 4.5 --edge-dist-mm 10 --sustained
```

Ajanı Fusion 360 MCP üzerinde denemek için 10 hazır istem senaryosu: `tests/test_prompts_and_cases.md`.
