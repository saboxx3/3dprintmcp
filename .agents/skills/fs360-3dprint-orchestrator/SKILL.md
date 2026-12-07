---
name: fs360-3dprint-orchestrator
description: >-
  Orchestrates end-to-end 3D printing CAD modeling in Autodesk Fusion 360 via MCP
  (autodesk-fusion) for FDM printers (PLA, PETG, ABS, ASA). Use this primary skill
  first whenever the user wants to design, model, enclose, mount, or 3D print a
  maker project, enclosure, bracket, mechanical assembly, or BOM-based part in
  Fusion 360 / fs360. Enforces concept verification, hybrid official BOM dimension
  lookup, dynamic 5-10 clarifying questions based on request completeness, FDM
  DfAM rules, parametric modeling, section/interference QA, print-oriented
  STL/3MF/STEP export, and final BOM/slicer reporting.
---

# Fusion 360 MCP 3D Baskı Modelleme Orkestratörü (FDM)

Bu skill, kullanıcının fikrinden ve malzeme listesinden (BOM) başlayarak Autodesk Fusion 360 (`autodesk-fusion` MCP) üzerinde **yalnızca FDM (PLA, PETG, ABS, ASA)** baskıya hazır, parametrik, kesit/çakışma doğrulamalı ve baskı yönüne yatırılmış STL/3MF/STEP çıktısı üreten 6 fazlı ana iş akışını yönetir.

## Alt Skill Ağacı

Aşağıdaki uzman alt skill'ler bu orkestratör tarafından devreye alınır:

1. **Ölçü & Datasheet Çözümleme:** `fs360-bom-datasheet-resolver` (`../fs360-bom-datasheet-resolver/SKILL.md`)
2. **FDM Üretilebilirlik (DfAM) Kuralları:** `fs360-fdm-dfam-rules` (`../fs360-fdm-dfam-rules/SKILL.md`)
3. **Fusion 360 Parametrik Modelleme:** `fs360-parametric-cad-builder` (`../fs360-parametric-cad-builder/SKILL.md`)
4. **Kesit Analizi, Kalite Kontrol & Dışa Aktarım:** `fs360-qa-orient-export` (`../fs360-qa-orient-export/SKILL.md`)
5. **Mevcut Baskı & Model Analizi:** `fs360-existing-print-analyzer` (`../fs360-existing-print-analyzer/SKILL.md`)
6. **Test Baskısı & Kalibrasyon Mastarı Üretici:** `fs360-test-print-generator` (`../fs360-test-print-generator/SKILL.md`)
7. **Hazır Model Remixleme:** `fs360-model-remixer` (`../fs360-model-remixer/SKILL.md`)

---

## Çalışma Modu Yönlendiricisi

Kullanıcı isteğine göre ilgili modu seç:

- **Mod 1 — Sıfırdan BOM Tabanlı Yeni Tasarım (Varsayılan):** Aşağıdaki Faz 0–6 akışını uygula; büyük/uzun baskılarda Faz 5 sonunda `fs360-test-print-generator` ile 10–15 dakikalık doğrulama kuponu öner.
- **Mod 2 — Mevcut Model / Basılmış Parça Analizi ve Revizyonu:** Kullanıcı açık Fusion 360 modelini, STL/STEP dosyasını veya basılmış fiziksel bir parçayı analiz edip düzeltmek istiyorsa doğrudan `fs360-existing-print-analyzer` skill'ini uygula; CAD revizyonu sonrası `fs360-test-print-generator` ile sadece değişen bölgeden test kuponu üret.
- **Mod 3 — Doğrudan Test Baskısı / Kalibrasyon Kartı Üretimi:** Kullanıcı yazıcı/filament toleranslarını veya M3 donanımını test etmek ya da açık modelden hızlı test kesiti almak istiyorsa doğrudan `fs360-test-print-generator` skill'ini uygula.
- **Mod 4 — Hazır Model Remixleme / Uyarlama (`STL / 3MF / OBJ / STEP`):** Kullanıcı elindeki veya internetten indirdiği hazır bir modele yeni montaj ayağı (2020 profil, VESA, Skadis, Keyhole, GoPro), yeni port/insert yuvası eklemek, delikleri bozmadan boyunu uzatmak veya tablaya sığması için pimli bölmek istiyorsa `fs360-model-remixer` skill'ini uygula.

---

## Zorunlu 6 Fazlı İş Akışı ve Kapılar (Hard Gates)

### Faz 0 — Konsept & BOM Ön Kontrolü
1. Kullanıcının ilk mesajını incele:
   - **Projenin konsepti/amacı** belirtilmiş mi? (Örn. ne işe yarayacak, nasıl kullanılacak, masaüstü kutu mu, duvara monte braket mi, hareketli mekanizma mı?)
   - **Malzeme listesi (BOM)** verilmiş mi?
2. Eğer kullanıcı konsepti hiç belirtmediyse (yalnızca malzeme listesi attıysa veya belirsiz bıraktıysa) ya da BOM hiç yoksa, Faz 1–2 sorularının **en başında** konsepti ve eksik BOM kalemlerini açıkça sor.

### Faz 1 — BOM Ayrıştırma ve Hibrit Resmi Ölçü Toplama (Sorulardan ÖNCE!)
Kullanıcıya soru sormadan **önce** `fs360-bom-datasheet-resolver` skill'ini okuyup uygula:
1. Açık bir Fusion Electronics PCB belgesi varsa `fusion_mcp_electronics_read` ile gerçek kart/delik/komponent ölçülerini çek.
2. Standart bağlantı ve mekanik elemanları (ISO vidalar, somunlar, heat-set insert, rulman, NEMA motorlar, 2020/2040 profiller, temel kart şablonları) yerel standart tablodan al.
3. Ticari modüller, sensörler, ekranlar, batarya yuvaları ve özel parçalar için `search_web` ile resmi üretici datasheet / mekanik çizim ara.
4. Varyantı veya ölçüsü belirsiz kalan her parçayı **`DOĞRULANAMADI`** olarak işaretle; **asla yaklaşık ölçü uydurma**. Bu belirsizlikleri Faz 2'deki soru paketinin içine yerleştir.

### Faz 2 — Detay Yoğunluğuna Göre Dinamik 5–10 Soru Kapısı (HARD GATE)
[intake-question-rubric.md](./references/intake-question-rubric.md) dosyasındaki **10 Kriterli Detay Tamlık Matrisi**ni uygula:
1. Kullanıcının verdiği bilgileri 10 kriter üzerinden puanla (`0–10` arası dolu kriter).
2. Puan karşılığı kadar soru üret (**her zaman 5 ile 10 soru arası**):
   - **8–10 kriter dolu (Çok detaylı istek):** Tam **5 soru** (ince tolerans, kablo bükülme/erişim payı, montaj yönü, birleştirme detayı, yüzey/estetik).
   - **5–7 kriter dolu (Orta detaylı istek):** **6–7 soru**.
   - **3–4 kriter dolu (Kısa istek):** **8–9 soru**.
   - **0–2 kriter dolu (Çok genel istek):** **10 soru** (konsept, belirsiz BOM varyantları, filament türü, yazıcı nozzle/katman, birleştirme, port erişimi, sabitleme dahil).
3. **Kural:** Kullanıcının zaten net cevapladığı hiçbir kriteri tekrar sorma. Belirsiz kalan resmi parça ölçülerini (`30-pin` vs `38-pin`, buton çapı vb.) soru sayısının içine dahil et.
4. **HARD GATE (Modelleme Yasağı):** Kullanıcı bu 5–10 soruyu yanıtlayıp özet ölçü/tasarım planını onaylamadan Fusion 360 MCP araçlarıyla (`fusion_mcp_execute`) **hiçbir modelleme komutu çalıştırma**.

### Faz 3 — FDM DfAM ve Parametre Planlaması
Kullanıcı cevapları ve onaylanan resmi ölçüler geldikten sonra `fs360-fdm-dfam-rules` skill'ini oku:
1. Seçilen FDM filamentine (`PLA`, `PETG`, `ABS`, `ASA`) göre tek/çift taraflı geçme boşluklarını, duvar kalınlıklarını (`N * nozzle_dia`), taban/tavan katlarını (`M * layer_h`) ve ısı/çekme stratejisini belirle.
2. Her basılacak parça için **baskı yönünü (`Z = 0` tabla yüzeyi)** modellemeye başlamadan önce kararlaştır; askıda kalacak delik, köprü ve 45° desteksiz pah stratejisini planla.

### Faz 4 — Fusion 360 MCP Parametrik Modelleme
`fs360-parametric-cad-builder` skill'ini oku ve uygula:
1. Önce açık belgeyi ve aktif komutu kontrol et (`fusion_mcp_read`).
2. `User Parameters` tablosunu kur (`nozzle_dia`, `layer_h`, `wall_t`, `fit_slip`, `fit_press` ve tüm BOM ölçüleri).
3. Bileşenleri ayır: `Reference_BOM` (hayalet kontrol gövdeleri) ve basılacak bileşenler (`Enclosure_Base`, `Enclosure_Lid`, `Bracket_...`).
4. Artımlı ve atomik Python scriptleri ile (`try/except` kullanmadan, `cm = mm / 10.0` kuralıyla) katman katman inşa et; pah ve radyüsleri timeline sonuna bırak; ara adımlarda timeline sağlığını kontrol et.

### Faz 5 — Kesit Analizi, Çakışma Testi ve Baskı Yönünde Export
`fs360-qa-orient-export` skill'ini oku ve uygula:
1. Tüm basılacak parçalar ile `Reference_BOM` arasında `analyzeInterference` çalıştır ve **0 çakışma** doğrula.
2. Kritik montaj eksenlerinden `SectionAnalyses` kesiti oluştur ve kesit açıkken `screenshot` alıp iç boşlukları/oturmaları görsel olarak denetle.
3. Kesiti gizleyip (`isLightBulbOn = False`) `iso-top-right`, `front`, `top` ekran görüntüleri al.
4. Ana montajı bozmadan `Print_Plate_Export` bileşeni içinde parçaları seçilen `Z = 0` baskı yönüne yatırıp diz; `.stl`, `.3mf` ve `.step` dosyalarını dışa aktar ve `Print_Plate_Export` görünürlüğünü kapat.

### Faz 6 — Teslimat Raporu
[report-template.md](./references/report-template.md) şablonunu birebir doldurarak kullanıcıya şu özetleri sun:
- FDM baskı profili & çekme/tolerans stratejisi,
- BOM, resmi ölçüler ve kaynak URL/standart tablosu,
- Anahtar Fusion 360 `User Parameters` listesi,
- Çakışma ve kesit analizi doğrulama sonucu,
- Parça bazlı baskı yönü ve slicer ayarları,
- Dışa aktarılan `.3mf` / `.stl` / `.step` dosya yolları.

> **Kaydetme Hatırlatması:** Fusion 360 MCP kuralı gereği `document: save` işlemini kullanıcı açıkça istemeden otomatik çalıştırma; rapor sonunda belgeyi kaydetmek isteyip istemediğini sor.
