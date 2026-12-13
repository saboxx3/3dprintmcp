# Skill Ağacı Doğrudan Test Senaryoları (Kopyala-Yapıştır İstemler)

Aşağıdaki 6 test senaryosuyla yapay zeka ajanının tüm modlarını ve kurallarını doğrudan deneyebilirsiniz.

---

## Senaryo 1 — Konsepti Verilmemiş Az Detaylı İstem (10 Soru + Konsept Sorgusu Testi)
> *"Elimde ESP32 DevKit, 0.96 inç I2C OLED ekran ve DHT22 sensör var. Fusion 360'ta bunu tasarlayalım."*

**Beklenen Ajan Davranışı:**
- Önce `fs360-bom-datasheet-resolver` ile resmi ölçüleri arar; `ESP32 DevKit` (30-pin vs 38-pin) ve `0.96" OLED` varyant belirsizliğini tespit eder.
- Modellemeye **geçmez**. İlk soruda proje konseptini sorarak toplam **9–10 net soru** yöneltir.

---

## Senaryo 2 — Çok Detaylı İstem (5 Soru Kapısı Testi)
> *"2020 sigma profile bağlanan, NEMA 17 (40 mm gövde) motorlu bir filament sarıcı braketi istiyorum. PETG ile 0.4 mm nozzle, 0.20 mm katmanda basacağım. 2020 profile iki adet M5 T-somun ile bağlanacak, motorda 4x M3 imbus vida kullanacağım, kablo arkadan çıkacak, duvarlar 2.4 mm olacak."*

**Beklenen Ajan Davranışı:**
- `NEMA 17` (`42.3 x 42.3`, `31.0 mm` M3, `Ø22.0 mm` pilot), `2020` profil (`6 mm` kanal), `M5` ve `M3` ölçülerini standart tablodan alır.
- İstek zaten detaylı olduğu için yalnızca **5 ince ayar sorusu** (örn. geçme sıkılığı, kablo gerilim azaltıcı, NEMA 17 ısı havalandırması, köşe pah/radyüs, çıktı formatı/test kuponu) sorar ve onay gelmeden Fusion 360'ı çalıştırmaz.

---

## Senaryo 3 — Mevcut Açık Fusion 360 Modelini Analiz Etme
> *"Şu an Fusion 360'ta açık olan modelimi FDM PLA 0.4 mm nozzle ile basacağım. Üretilebilirlik açısından analiz edip riskleri ve eksik toleransları çıkarır mısın?"*

**Beklenen Ajan Davranışı:**
- `fs360-existing-print-analyzer` skill'ini açar.
- `fusion_existing_model_analyzer.py` scriptini `readOnly: true` ile çalıştırır ve çok açılı `screenshot` alır.
- `>45°` çıkıntılar, fil ayağı pahı eksikliği, telafisiz `Ø3.0 mm` gibi metrik delikler ve sıfır-boşluklu temasları **KRİTİK / UYARI / BİLGİ** olarak raporlar.

---

## Senaryo 4 — Basılmış Fiziksel Baskı Hatasını Teşhis & Düzeltme
> *"Raspberry Pi 4B kutusunu PETG ile bastım ama iki sorun var: kapak dudağı çok sıkı olduğu için hiç kapanmıyor, ayrıca M3 vida deliklerine vida zor giriyor. Kumpasla 3 mm delik 2.75 mm çıktı. Ne yapalım?"*

**Beklenen Ajan Davranışı:**
- `physical-print-diagnosis-matrix.md` tablosundan kök nedeni belirler (`fit_slip` yetersiz + dikey `Z` delik daralması).
- Açık Fusion 360 modelinde `fit_slip` ve vida delik çapı parametrelerini günceller.
- Tüm kutuyu tekrar basmak yerine `fs360-test-print-generator` ile sadece **köşe kapak birleşimi + 1 vida kulesi** içeren 15 dakikalık test kuponu üretir.

---

## Senaryo 5 — Doğrudan Hazır FDM Geçme & M3 Test Mastarı Üretimi
> *"Yeni PETG filament aldım, kutu basmadan önce yazıcımın toleranslarını ve elimdeki M3 heat-set insertleri denemek için Fusion 360'ta hemen bir test baskısı oluşturup STL/3MF çıkarır mısın?"*

**Beklenen Ajan Davranışı:**
- `fs360-test-print-generator/scripts/fusion_maker_test_gauge.py` scriptini çalıştırır.
- `Maker_FDM_Fit_Gauge` (`+0.10..+0.30 mm` geçme soketleri, `Ø10.00 mm` test pimi, M3 geçiş/self-tap/insert kulesi/altıgen somun tuzağı, `1.2/1.6/2.4 mm` duvar kanatçıkları) bileşenini oluşturup `.stl` ve `.3mf` dışa aktarır.

---

## Senaryo 6 — Yerel CLI Doğrulama ve Sentetik STL / Remix / Mukavemet Testleri
Fusion 360 açmadan terminalden doğrudan çalıştırılabilir:
```powershell
python -B tests/validate_skill_tree.py
python -B tests/sample_stl_audit.py --demo
python -B tests/test_stl_remix_ops.py --demo
python -B tests/test_structural_calc.py --demo
python -B tests/test_printer_profile_memory.py --demo
```

---

## Senaryo 7 — Hazır STL Kutuya USB-C + 2020 Sigma Profil Ayağı Remixleme
> *"İnternetten indirdiğim `esp32_case.stl` modelini remixlemek istiyorum: üzerindeki eski Micro-USB açıklığını kapatıp USB-C'ye çevirelim ve kutunun arka duvarına 2020 sigma profile bağlanan M4 tırnaklı montaj ayağı ekleyelim."*

**Beklenen Ajan Davranışı:**
- `fs360-model-remixer` skill'ini açar ve önce `fusion_remix_import_and_prep.py` ile STL'i içe aktarıp birim/üçgen sayısı kontrolü yapar ve `Original_Reference` yedeği alır.
- `remix-operations-catalog.md` içinden `USB-C` (`12.8 x 7.5 mm` / `14.0 x 9.0 mm` kademeli cep) ve `2020` profil (`5.8 x 1.5 mm` tırnak + M4 delik) ölçülerini alır.
- Hangi yüzey/eksen ve CC atıf notunu netleştirir, remix sonrası `fs360-test-print-generator` ile sadece yeni `2020` ayak + `USB-C` şeridinden test kuponu önerir.

---

## Senaryo 8 — Delikleri Bozmadan Boy Uzatma veya Pimli Bölme
> *"Elimdeki `sensor_rail.step` modeli 280 mm uzunluğunda olduğu için 220x220 mm yazıcı tablana sığmıyor; ortasından hizalama pimleriyle iki parçaya böler misin? (Ayrıca diğer varyantta iki uçtaki M3 delikleri bozmadan boyunu 15 mm uzatmamız gerekecek.)"*

**Beklenen Ajan Davranışı:**
- `fs360-model-remixer` -> `fusion_remix_split_and_dowel.py` (`SPLIT_WITH_DOWELS` ve `STRETCH_MIDDLE`) modlarını kullanır.
- Asla `Non-Uniform Scale` uygulamaz; bölünmüş parçalarda `Ø4.0 mm` yatay düz-tabanlı hizalama pimleri ve `Ø(4.0 + 2*fit_slip)` yuvaları üretir.

---

## Senaryo 9 — Malzeme Belirtilmemiş Yük Taşıyan Braket (Zorunlu Malzeme + Mukavemet Testi)
> *"Duvara 2x M5 vidayla sabitlenecek, 100 mm ileride sürekli olarak 5 kg güç kaynağı taşıyacak bir L-braket çizelim. Nozzle 0.4 mm."*

**Beklenen Ajan Davranışı:**
- Kullanıcı hangi FDM malzemesiyle basacağını söylemediği için **asla varsayılan filament seçmez**; sorulacak soruların içinde mutlaka *"Hangi FDM malzemeyle (`PLA`, `PETG`, `ABS`, `ASA` vb.) baskı alacaksınız?"* sorusunu sorar.
- Kullanıcı *"PLA"* derse sürekli 5 kg statik yük altında `PLA` sünme (`creep`) riskini uyarır ve `PETG`/`ASA`/`ABS` önerir.
- `fs360-structural-strength-design` ve `tests/test_structural_calc.py` ile `XY` baskı yönü, `>= 2.4 mm` kabuk duvar, çift `45°` gusset, `R >= 3.0 mm` iç kök radyüsü, `e >= 11 mm` kenar mesafesi ve `ISO 7093` M5 pul yuvalarını hesaplayıp `fusion_structural_reinforcer_audit.py` ile doğrular.

---

## Senaryo 10 — 1 Defalık Yazıcı Modeli Sorma ve Sonraki Projede Hatırlama
> **1. Konuşma:** *"Raspberry Pi 4B için PETG kutu çizelim."* (Hafızada yazıcı yok)
> **2. Konuşma:** *"Şimdi bir de Arduino Uno kutusu yapalım, malzemesi ABS olsun."* (Hafızada önceki yazıcı kayıtlı)

**Beklenen Ajan Davranışı:**
- 1. konuşmada `printer_profile_memory.py get` `exists: false` döner; ajan yazıcı modelini **1 defalık** sorar ve kullanıcı ör. *"Creality Ender 3 V2"* dediğinde `set --model "Creality Ender 3 V2"` ile `~/.fs360_3dprint/printer_profile.json` içine kaydeder (`220x220x250`, `open`, `standard_classic`, `fit_slip=0.28 mm`).
- 2. konuşmada ajan tekrar *"Yazıcınız ne?"* diye sormaz; kayıtlı cihazı tek satırda hatırlatır ve `open` kasada `ABS` seçildiği için otomatik çarpılma (warping) / büyük köşe radyüsü uyarısını devreye sokar.
