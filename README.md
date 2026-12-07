# Fusion 360 MCP 3D Baskı Modelleme Skill Ağacı (FDM)

Bu depo, yapay zeka ajanlarının **`autodesk-fusion` MCP** sunucusu aracılığıyla Autodesk Fusion 360 üzerinde **yalnızca FDM (PLA, PETG, ABS, ASA)** yazıcılara uygun, resmi ölçülere dayalı, parametrik ve üretime hazır 3D baskı modelleri tasarlamasını sağlayan modüler bir Antigravity Skill Ağacı içerir.

---

## Mimari ve İş Akışı

```mermaid
flowchart TD
    U["Kullanıcı İsteği (Konsept + BOM)"] --> P0["Faz 0: Konsept ve BOM Ön Kontrolü"]
    P0 --> P1["Faz 1: Hibrit Resmi Ölçü Çözümleme<br/>(Standart Tablo + Fusion Electronics + Datasheet Search)"]
    P1 --> P2["Faz 2: Dinamik 5–10 Soru Kapısı<br/>(Detay Tamlık Matrisi Puanına Göre)"]
    P2 -->|"HARD GATE: Kullanıcı Onayı"| P3["Faz 3: FDM DfAM Kuralları<br/>(PLA / PETG / ABS / ASA Tolerans & Baskı Yönü)"]
    P3 --> P4["Faz 4: Parametrik CAD İnşası<br/>(User Parameters + Reference_BOM + Artımlı Script)"]
    P4 --> P5["Faz 5: Çakışma, Kesit Analizi & Baskı Yönü Export<br/>(analyzeInterference + SectionAnalyses + STL/3MF/STEP)"]
    P5 --> P6["Faz 6: Özet BOM, Kaynakça & Slicer Raporu"]
```

---

## Skill Ağacı Yapısı

```text
.agents/skills/
├── fs360-3dprint-orchestrator/          # Ana orkestratör (6 fazlı iş akışı ve kapılar)
│   ├── SKILL.md
│   └── references/
│       ├── intake-question-rubric.md    # 10 kriterli detay puanlama -> 5..10 soru seçimi
│       └── report-template.md           # Standart Türkçe BOM + Slicer teslimat raporu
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
└── fs360-qa-orient-export/              # Çakışma testi, kesit analizi ve baskı yönü export
    ├── SKILL.md
    └── scripts/
        ├── fusion_qa_and_section.py
        └── fusion_orient_and_export.py
```

---

## Temel Tasarım İlkeleri

1. **Konsept + BOM Doğrulaması:** Kullanıcı projenin konseptini söylemezse ajan ilk olarak ne tasarlandığını ve nasıl kullanılacağını sorar.
2. **Sıfır Ölçü Uydurma (Hibrit Kaynak):** Standart donanımlar (M2–M8 ISO vidalar, somunlar, heat-set insert'ler, rulmanlar, NEMA motorlar, 2020/2040 profiller, orijinal RPi/Uno) doğrulanmış yerel tablolardan; ticari modül/kart/ekran/sensörler üretici resmi datasheet aramasından (`search_web`) veya açık Fusion Electronics PCB belgesinden alınır. Belirsiz varyantlar (ör. 30-pin vs 38-pin ESP32) kullanıcıya sorulur.
3. **Detaya Göre 5–10 Dinamik Soru:**
   - **Çok detaylı istem (8–10 kriter dolu):** Tam **5 soru** (ince tolerans, kablo yönü, estetik vb.).
   - **Orta detaylı istem (5–7 kriter dolu):** **6–7 soru**.
   - **Kısa/genel istem (0–4 kriter dolu):** **8–10 soru**.
4. **FDM Odaklı Mühendislik:** Baskı yönü (`Z = 0`), nozzle katı duvar (`wall_t`), katman katı taban (`floor_t`), 45° desteksiz pahlar, fil ayağı koruması, kademeli kurban köprüler (`sacrificial bridge`) ve malzeme-özel geçme toleransları.
5. **Bozulmayan Montaj & Doğrulanmış Çıktı:** `Reference_BOM` ile sıfır çakışma (`analyzeInterference`), `SectionAnalyses` ile kesit kontrolü ve `Print_Plate_Export` bileşeni üzerinden baskı yönüne yatırılmış `.stl`, `.3mf` ve `.step` dışa aktarımı.

---

## Örnek Kullanım Senaryoları

- **Az detaylı istek (9–10 soru tetikler):**
  > *"Elimde ESP32 DevKit, 0.96 OLED ve DHT22 sensör var. Fusion 360'ta bir şey çizelim."*
  *(Ajan önce resmi ölçüleri kontrol eder, ESP32/OLED varyant belirsizliklerini yakalar, ardından konsept, filament, nozzle, montaj ve port yönleri için ~9–10 soru sorar.)*

- **Çok detaylı istek (5 soru tetikler):**
  > *"2020 sigma profile bağlanan, NEMA 17 (40mm gövde) motorlu bir filament sarıcı braketi istiyorum. PETG, 0.4 mm nozzle, 0.20 mm katmanla basacağım. 2020 profile iki adet M5 T-somun ile bağlanacak, motorda 4x M3 imbus vida kullanacağım, kablo arkadan çıkacak."*
  *(Ajan NEMA 17 ve M5/M3 resmi ölçülerini alır; konsept ve malzeme zaten net olduğu için yalnızca ince tolerans, kablo gerilim azaltıcı, sıcaklık/havalandırma boşluğu, yüzey pahı ve çıktı formatı hakkında tam 5 net soru sorar.)*
