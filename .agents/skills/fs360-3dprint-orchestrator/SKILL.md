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
  STL/3MF/STEP export, and final BOM/slicer reporting. Turkish triggers: "3D
  baskı", "kutu tasarla", "braket", "muhafaza", "Fusion 360'ta modelle",
  "STL çıkar", "baskıya hazırla", "remix", "test baskısı".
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
8. **Gerçek Mukavemet & Dayanıklı Tasarım:** `fs360-structural-strength-design` (`../fs360-structural-strength-design/SKILL.md`)

---

## MUTLAK KURAL — Zorunlu FDM Baskı Malzemesi Teyidi

> **TÜM MODLARDA (`Mod 1..4`) GEÇERLİDİR:** Kullanıcı mesajında hangi FDM filamentle (`PLA`, `Tough PLA`, `PETG`, `ABS`, `ASA`, `TPU`, `PETG-CF` vb.) baskı alacağını **açıkça belirtmediyse**, ajan asla kendi kendine `PLA` veya `PETG` varsayımıyla modellemeye/analize/remixe geçemez. **İlk soru turunda mutlaka ama mutlaka hangi malzemeyle baskı alacağını sormak zorundadır.**
> Kullanıcı malzemeyi belirttiğinde bile ajan seçilen malzemeyi yük süresi (**sünme/creep**), sıcaklık ve katman ayrılması yönü açısından denetler.
>
> **Script malzeme anahtarları (tek liste):** `PLA`, `TOUGH_PLA` (`PLA+`), `PETG`, `PETG-CF`, `ABS`, `ASA`, `TPU`. Takma adlar scriptlerde otomatik eşlenir. Bunların dışında bir filament (ör. `PA-CF`, `PC`) seçilirse en yakın anahtarı kullan, raporda **"tablo dışı malzeme — test mastarıyla kalibre edin"** notu düş ve Mod 3 test mastarını öner. `TPU` rijit mukavemet hesabına (`structural_calc.py`) sokulmaz.

---

## Kalıcı Yazıcı Profili Hafızası (1 Defalık Sor & Hatırla)

Yazıcı modeli projeden projeye değişmediği için kullanıcıya **yalnızca 1 defa** sorulur ve kalıcı hafızada (`~/.fs360_3dprint/printer_profile.json`) saklanır:

> **Yol Kuralı (Global Kullanım):** Bu skill ağacı başka projelerden de yüklenebilir. Komutlarda `<SKILL_DIR>` = bu `SKILL.md` dosyasının bulunduğu klasörün mutlak yolu demektir. Tüm CLI araçları skill klasörlerinin `scripts/` altında yerleşiktir; komutları her zaman `<SKILL_DIR>` mutlak yollarıyla çalıştır, aktif çalışma alanına göre göreli yol kullanma.

1. **Başlangıçta Hafızayı Oku (`Faz 0`):** Her yeni konuşmada soru sormadan önce [printer_profile_memory.py](./scripts/printer_profile_memory.py) aracını çalıştır:
   - `python -B "<SKILL_DIR>/scripts/printer_profile_memory.py" get`
2. **Hafızada Kayıt Varsa (`exists: true`):**
   - Kullanıcıya **bir daha yazıcı modeli veya tabla boyutu sorma!**
   - Soruların üstünde tek satırda bilgi ver: *"Kayıtlı yazıcınız: `<model>` (`XxYxZ mm`, `<open/enclosed>`, `<nozzle> mm` nozzle) — farklı bir cihaz kullanacaksanız belirtebilirsiniz."*
3. **Hafızada Kayıt Yoksa (`exists: false`):**
   - İlk soru turunda **1 defalık** kullanıcının yazıcı marka/modelini (ve `0.4 mm` dışında bir nozzle kullanıyorsa nozzle çapını) sor.
   - Kullanıcı yanıtladığı anda 4 genel cihaz özelliğini (`Tabla Hacmi`, `Açık/Kapalı Kasa`, `Modern Kalibreli / Klasik Sınıf`, `Nozzle Çapı`) kaydedip kalıcı hale getir:
     `python -B "<SKILL_DIR>/scripts/printer_profile_memory.py" set --model "<Model>" --nozzle <0.4>`
4. **Profili Scriptlere Aktar (tek kaynak, elle kopyalama yok):** Ayrıca soru sorma:
   - `fusion_parametric_bootstrap.py`: `python -B "<SKILL_DIR>/scripts/printer_profile_memory.py" export-bootstrap --material <FILAMENT>` çıktısındaki satırları ayar bloğundaki karşılıklarının yerine yapıştır (`MATERIAL`, `PRINTER_PROFILE`).
   - `fusion_qa_and_section.py` / `fusion_orient_and_export.py`: aynı çıktıdaki `BED_SIZE_MM` satırını kullan.
   - **Tolerans kuralı:** `fit_slip` = kalibre değer (varsa) > malzeme tabanı + sınıf farkı (`standard_classic` +0.05) + nozzle farkı (`>= 0.6 mm` +0.05). `check` komutu aynı kuralla `recommended_params.fit_slip_mm` döndürür.
5. **Otomatik Tabla & Kasa Denetimi (`Faz 3 & Faz 5`):**
   - `printer_profile_memory.py check --material <FILAMENT> --size <X Y Z>` çalıştırarak parça tablayı aşıyorsa pimli bölme (`fs360-model-remixer`), açık kasada `ABS/ASA` seçildiyse çarpılma önlemi uygula.

---

## Verimlilik Kuralları (Token & MCP Çağrısı Bütçesi)

1. **Tembel yükleme:** Yalnızca aktif modun/fazın ihtiyaç duyduğu alt skill'i ve referans dosyasını oku. Örn. Mod 3'te BOM çözücüyü veya soru rubriğini açma; Faz 3'e gelmeden `fdm-joinery-and-features.md`'yi okuma.
2. **Hazır script önce:** Aşağıdaki Script Kataloğu'nda karşılığı olan bir iş için sıfırdan script yazma; şablonu kopyala, yalnızca dosyanın başındaki `# --- Projeye Gore Uyarlanacak ...` bloğunu değiştir.
3. **Tek çağrıda topla:** Birbirinden bağımsız `fusion_mcp_read` sorgularını (belge, aktif komut) ve `search_web` aramalarını aynı turda paralel gönder.
4. **Ekran görüntüsü yalnızca kilometre taşlarında:** Bootstrap sonrası, ana kabuk sonrası, QA kesiti ve export sonrası. Her küçük feature için screenshot alma; script çıktısındaki ölçü/health satırları yeterlidir.
5. **Hata = tek düzeltme döngüsü:** Script hatası gelirse satır numarasını oku, yalnızca hatalı adımı `undo` + düzeltilmiş adımla tekrarla; tüm modeli baştan kurma.
6. **API imzası şüphesi:** Tahmin yerine bir kez `fusion_mcp_read` `apiDocumentation` sorgusu yap; aynı sınıfı oturum içinde tekrar sorgulama.

## Script Kataloğu (Hangi İş → Hangi Şablon)

| İş | Script | `readOnly` | Ayar Bloğunda Değiştirilecekler |
| :--- | :--- | :---: | :--- |
| Parametre + bileşen iskeleti | `fs360-parametric-cad-builder/scripts/fusion_parametric_bootstrap.py` | Hayır | `MATERIAL`, `NOZZLE_MM`, `LAYER_MM`, `COMPONENTS`, `EXTRA_PARAMS` |
| Çakışma + boyut + kesit QA | `fs360-qa-orient-export/scripts/fusion_qa_and_section.py` | Hayır* | `BED_SIZE_MM`, `SECTION_PLANES` |
| Baskı yönü + STL/3MF/STEP | `fs360-qa-orient-export/scripts/fusion_orient_and_export.py` | Hayır | `PROJECT_NAME`, `BED_SIZE_MM`, `PART_DOWN_NORMALS`, `SHRINK_SCALE` |
| Mevcut model FDM denetimi | `fs360-existing-print-analyzer/scripts/fusion_existing_model_analyzer.py` | **Evet** | — |
| Modelden kesit test kuponu | `fs360-test-print-generator/scripts/fusion_slice_test_coupon.py` | Hayır | `COUPONS` |
| Hazır FDM/M3 test mastarı | `fs360-test-print-generator/scripts/fusion_maker_test_gauge.py` | Hayır | — |
| Hazır model içe aktarma | `fs360-model-remixer/scripts/fusion_remix_import_and_prep.py` | Hayır | `SOURCE_FILE`, `MESH_UNITS` |
| Pimli bölme / deliksiz uzatma | `fs360-model-remixer/scripts/fusion_remix_split_and_dowel.py` | Hayır | `MATERIAL`, `BED_SIZE_MM`, `OPERATION_MODE`, `SPLIT_AXIS`, `SPLIT_POS_MM`, `STRETCH_DELTA_MM`, (gerekirse `TARGET_BODY_NAME`, `DOWEL_POSITIONS_MM`) |
| Mukavemet denetimi (baskı yönünde Z narinlik, gerçek delik et kalınlığı, keskin köşe konumları) | `fs360-structural-strength-design/scripts/fusion_structural_reinforcer_audit.py` | **Evet** | `PART_DOWN_NORMALS` (export ile aynı) |
| Mukavemet ön boyutlandırma: konsol / basit kiriş / kulak çekmesi, SF, sehim, sıcaklık, ezilme (CLI) | `fs360-structural-strength-design/scripts/structural_calc.py` | — | `--material --case --regime --load-kg --temp-c ...` (çıktı her zaman JSON) |
| Yazıcı profili hafızası (CLI) | `fs360-3dprint-orchestrator/scripts/printer_profile_memory.py` | — | `get` / `set` / `check` |
| STL denetimi: su geçirmezlik, ters normal, birim, tabla, çıkıntı, gramaj (CLI) | `fs360-existing-print-analyzer/scripts/stl_mesh_audit.py` | — | `<stl> --material --bed --json` |
| STL birim düzeltme / Z=0 hizalama / delik-koruyucu uzatma (CLI) | `fs360-model-remixer/scripts/stl_remix_ops.py` | — | `<stl> --auto-units --stretch-x --split-x --out --json` |

**CLI çıktı sözleşmesi:** CLI araçları `--json` ile tek JSON nesnesi yazar; çıkış kodu `0` = engel yok, `2` = kritik bulgu / emniyet yetersiz, `1` = kullanım hatası. Çıktıyı ekran görüntüsü veya ek MCP çağrısı yerine doğrudan karar için kullan.

\* QA scripti kesit analizi oluşturduğu için `readOnly: false` gerekir; geometriye dokunmaz.

Tüm scriptler **ortak bileşen adlandırmasını** kullanır ve şu bileşenleri (alt bileşenleriyle birlikte) baskı parçası saymaz: `Reference_BOM`, `Original_Reference`, `Print_Plate_Export`, `Test_Coupons_Export`, `Remix_Output_Export`, `Maker_FDM_Fit_Gauge`. Bu adları değiştirme.

---

## Çalışma Modu Yönlendiricisi

Kullanıcı isteğine göre ilgili modu seç:

- **Mod 1 — Sıfırdan BOM Tabanlı Yeni Tasarım (Varsayılan):** Aşağıdaki Faz 0–6 akışını uygula; büyük/uzun baskılarda Faz 5 sonunda `fs360-test-print-generator` ile 10–15 dakikalık doğrulama kuponu öner.
- **Mod 2 — Mevcut Model / Basılmış Parça Analizi ve Revizyonu:** Kullanıcı açık Fusion 360 modelini, STL/STEP dosyasını veya basılmış fiziksel bir parçayı analiz edip düzeltmek istiyorsa doğrudan `fs360-existing-print-analyzer` skill'ini uygula (yalnızca `.stl` varsa önce MCP'siz `stl_mesh_audit.py` çalıştır); CAD revizyonu sonrası `fs360-test-print-generator` ile sadece değişen bölgeden test kuponu üret.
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

### Faz 2 — Detay Yoğunluğuna Göre Dinamik 5–10 Soru Turu
[intake-question-rubric.md](./references/intake-question-rubric.md) dosyasındaki **10 Kriterli Detay Tamlık Matrisi**ni uygula:
1. Kullanıcının verdiği bilgileri 10 kriter üzerinden puanla (`0–10` arası dolu kriter).
2. Puan karşılığı kadar soru üret (**her zaman 5 ile 10 soru arası**):
   - **8–10 kriter dolu (Çok detaylı istek):** Tam **5 soru** (ince tolerans, kablo bükülme/erişim payı, montaj yönü, birleştirme detayı, yüzey/estetik).
   - **5–7 kriter dolu (Orta detaylı istek):** **6–7 soru**.
   - **3–4 kriter dolu (Kısa istek):** **8–9 soru**.
   - **0–2 kriter dolu (Çok genel istek):** **10 soru** (konsept, belirsiz BOM varyantları, filament türü, yazıcı nozzle/katman, birleştirme, port erişimi, sabitleme dahil).
3. **Kural:** Kullanıcının zaten net cevapladığı hiçbir kriteri tekrar sorma. Belirsiz kalan resmi parça ölçülerini (`30-pin` vs `38-pin`, buton çapı vb.) soru sayısının içine dahil et.
4. **Modelleme Yasağı sürer:** Cevaplar gelince doğrudan modellemeye geçme; önce Faz 3 planlamasını yap ve Faz 3 sonundaki **Tasarım Onay Özeti** kapısından geç.
5. **Varsayılanla devam:** Kullanıcı bazı sorulara cevap vermeden *"sen karar ver / varsayılanlar olsun"* derse, o soruların yanındaki önerilen varsayılanları kullan ve onay özetinde **"varsayılan"** etiketiyle göster; tekrar sorma. İki istisna bu kapsama girmez: **baskı malzemesi** (Mutlak Kural — kullanıcı açıkça seçmeli) ve `DOĞRULANAMADI` işaretli ölçüler (ürün kodu/kumpas ölçüsü şarttır).

### Faz 3 — FDM DfAM, Mukavemet ve Parametre Planlaması
Kullanıcı cevapları (baskı malzemesi dahil) ve onaylanan resmi ölçüler geldikten sonra `fs360-fdm-dfam-rules` ve yük taşıyan/mekanik parçalarda `fs360-structural-strength-design` skill'lerini oku:
1. Seçilen FDM filamentine (`PLA`, `PETG`, `ABS`, `ASA` vb.) göre tek/çift taraflı geçme boşluklarını, duvar kalınlıklarını (`N * nozzle_dia` — yük altında min `4–6` perimeter), taban/tavan katlarını (`M * layer_h`) ve ısı/çekme/sünme stratejisini belirle.
2. Her basılacak parça için **baskı yönünü (`Z = 0` tabla yüzeyi)** modellemeye başlamadan önce kararlaştır; eğilme/çekme yüklerinin `XY` sürekli hat yönünde karşılanmasını, keskin iç köşelerde `R >= 1.5–3.0 mm` radyüs bulunmasını ve gerekirse boydan civata/gusset/pul yuvası eklenmesini planla.
3. Kritik yük taşıyan parçalarda boyutlandırmayı `<SKILL_DIR>/../fs360-structural-strength-design/scripts/structural_calc.py` ile doğrula.
4. Tahmini dış ölçülerle `printer_profile_memory.py check --material <FILAMENT> --size <X Y Z>` çalıştır; tablaya sığmama veya malzeme uyarılarını özete taşı.
5. **HARD GATE — Tasarım Onay Özeti:** [design-approval-template.md](./references/design-approval-template.md) şablonunu birebir doldurup sun (parça listesi + her parçanın baskı yönü, `Reference_BOM` ölçüleri, ana `User Parameters`, birleştirme/erişim, mukavemet/riskler, varsayılanla doldurulanlar — her değer kaynağıyla). Kullanıcı açıkça onaylamadan `fusion_mcp_execute` ile **hiçbir değiştirici script çalıştırma**. Onaylanan özet Faz 4 için sözleşmedir: bileşen adları, baskı yönleri ve parametre adları aynen kullanılır.

### Faz 4 — Fusion 360 MCP Parametrik Modelleme
`fs360-parametric-cad-builder` skill'ini oku ve uygula:
1. Önce açık belgeyi ve aktif komutu kontrol et (`fusion_mcp_read`). Tasarım **boş/yeni bir belgede** başlar; açık belge başka bir tasarım içeriyorsa kullanıcıdan yeni belge açmasını iste (bootstrap bunu ayrıca denetler ve durur).
2. `printer_profile_memory.py export-bootstrap --material <FILAMENT>` çıktısını bootstrap'ın ayar bloğuna **aynen yapıştır** (elle değer kopyalama) ve `User Parameters` tablosunu kur (`nozzle_dia`, `layer_h`, `wall_t`, `fit_slip`, `fit_press`, `bed_x/y/z` ve onay özetindeki tüm BOM ölçüleri). Bootstrap bu parametrelerin **tek yazarıdır**.
3. Bileşenleri ayır: `Reference_BOM` (hayalet kontrol gövdeleri) ve basılacak bileşenler (`Enclosure_Base`, `Enclosure_Lid`, `Bracket_...`).
4. Artımlı ve atomik Python scriptleri ile (`try/except` kullanmadan, `cm = mm / 10.0` kuralıyla) katman katman inşa et; pah ve radyüsleri timeline sonuna bırak; ara adımlarda timeline sağlığını kontrol et.

### Faz 5 — Kesit Analizi, Mukavemet Denetimi, Çakışma Testi ve Baskı Yönünde Export
`fs360-qa-orient-export` skill'ini (ve yük taşıyan parçalarda `fs360-structural-strength-design/scripts/fusion_structural_reinforcer_audit.py` denetimini) oku ve uygula:
0. Yük taşıyan parça varsa önce mukavemet denetimini (`readOnly: true`, `PART_DOWN_NORMALS` export ile aynı) çalıştır; `STRUCT VERDICT: FAIL` ise export'a geçme.
1. Tüm basılacak parçalar ile `Reference_BOM` arasında `analyzeInterference` çalıştır; script çıktısındaki `QA VERDICT: PASS` satırını (0 çakışma, 0 sağlıksız timeline, tablaya sığma) doğrula.
2. Kritik montaj eksenlerinden `SectionAnalyses` kesiti oluştur ve kesit açıkken `screenshot` alıp iç boşlukları/oturmaları görsel olarak denetle.
3. Kesiti gizleyip (`isLightBulbOn = False`) `iso-top-right`, `front`, `top` ekran görüntüleri al.
4. Ana montajı bozmadan `Print_Plate_Export` bileşeni içinde parçaları seçilen `Z = 0` baskı yönüne yatırıp diz; `.stl`, `.3mf` ve `.step` dosyalarını dışa aktar ve `Print_Plate_Export` görünürlüğünü kapat.
5. **Son Kapı — Diskteki Dosyayı Doğrula (HARD GATE):** Her `<Proje>_<Parca>_PRINT.stl` için `stl_mesh_audit.py <stl> --material <FILAMENT> --bed <bed_xyz_mm> --json` çalıştır. `verdict: FAIL` (açık mesh, ters normal, tablaya sığmama, tabla teması yok) olan dosyayı **baskıya hazır olarak teslim etme**; nedenini düzelt ve yeniden export et. Raporun gramaj ve çıkıntı satırlarını bu çıktıdan doldur.

### Faz 6 — Teslimat Raporu
[report-template.md](./references/report-template.md) şablonunu birebir doldurarak kullanıcıya şu özetleri sun:
- FDM baskı profili & çekme/tolerans stratejisi,
- BOM, resmi ölçüler ve kaynak URL/standart tablosu,
- Anahtar Fusion 360 `User Parameters` listesi,
- Çakışma ve kesit analizi doğrulama sonucu,
- Parça bazlı baskı yönü ve slicer ayarları,
- Dışa aktarılan `.3mf` / `.stl` / `.step` dosya yolları.

> **Kaydetme Hatırlatması:** Fusion 360 MCP kuralı gereği `document: save` işlemini kullanıcı açıkça istemeden otomatik çalıştırma; rapor sonunda belgeyi kaydetmek isteyip istemediğini sor.
