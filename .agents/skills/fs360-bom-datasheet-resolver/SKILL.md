---
name: fs360-bom-datasheet-resolver
description: >-
  Resolves exact mechanical dimensions for general maker BOM items using a
  hybrid policy: local verified ISO/maker tables for standard hardware,
  Fusion Electronics MCP inspection for active PCBs, and official manufacturer
  datasheet web searches for commercial modules, boards, motors, and displays.
  Never guesses missing dimensions. Use during orchestrator Phase 1 or whenever a
  part's real size, hole pattern or connector position is needed (Turkish:
  "ölçüsü nedir", "delik aralığı", "datasheet", "resmi ölçü").
---

# BOM & Hibrit Resmi Ölçü Çözücü

Bu skill, kullanıcının malzeme listesindeki (BOM) her parça için **tahmine dayanmayan, resmi kaynaklı mekanik ölçüleri** toplar ve hangi parçaların varyantının belirsiz olduğunu Faz 2 soru kapısından önce ortaya çıkarır.

---

## Hibrit Çözümleme Politikası (Sıralı Kontrol)

### Adım A — Aktif Fusion Electronics PCB Tasarımı Kontrolü
Eğer kullanıcı kendi PCB tasarımını Fusion 360 içinde açık tutuyorsa veya özel bir karttan söz ediyorsa, `fusion_mcp_electronics_read` aracını kullan:
- `electronics.Board`: Kart dış boyutları / konturu
- `electronics.Hole`: Kart üzerindeki vida/montaj deliklerinin tam XY koordinatları ve çapları
- `electronics.Element` & `electronics.Package3D`: Yüksek kondansatör, konnektör ve soket konumları

### Adım B — Standart Bağlantı ve Mekanik Maker Parçaları (Yerel Tablo)
Aşağıdaki parçalar için doğrudan doğrulanmış yerel referans tablosunu kullan:
- [standard-maker-hardware.md](./references/standard-maker-hardware.md)
  - ISO metrik vidalar (`M2`–`M8`, DIN 912 / ISO 4762, ISO 7380, ISO 10642)
  - Altıköşe ve kare somunlar (ISO 4032, DIN 562 / DIN 557)
  - Pirinç heat-set insert'ler (`M2`–`M6`)
  - Rulmanlar (`608`, `623`, `624`, `625`, `6000`, `MR105`, `LM8UU`, `LM10UU`)
  - Step/Servo motorlar (`NEMA 17`, `NEMA 14`, `SG90`, `MG996R`)
  - `2020`/`2040` sigma profiller, `GT2` kayış, `T8` somun flanşı, panel konnektörler
  - Resmi orijinal kartlar (`Raspberry Pi 4B / 5 / Zero 2 W`, `Arduino Uno R3`)

> **Kritik Uyarı:** `ESP32 DevKit`, `0.96"/1.3" OLED`, `LM2596/MP1584 buck`, `18650 pil yuvası` ve klon sensör kartları **standart tek boy değildir**. Kullanıcı tam model kodunu vermediyse asla yerel tahmini ölçü kullanma!

### Adım C — Ticari Modüller ve Özel Parçalar İçin Resmi Datasheet Araması
Standart tabloda olmayan her ticari parça (ör. `BME280 modül`, `ILI9341 2.8" TFT`, `MeanWell LRS-350`, `Raspberry Pi Camera Module 3`, `Noctua NF-A4x10`, `BTT SKR Mini E3`) için [datasheet-search-playbook.md](./references/datasheet-search-playbook.md) stratejisiyle `search_web` araması yap:
- Yalnızca **üretici resmi dokümanlarını** (`datasheets.raspberrypi.com`, `espressif.com`, `adafruit.com`, `sparkfun.com`, `waveshare.com`, `meanwell.com`, `bigtreetech` resmi GitHub vb.) veya resmi `.pdf` mekanik çizimleri kabul et.
- Forumdaki tahmini/ölçülmemiş yorumları veya satıcı kopyala-yapıştır başlıklarını tek başına resmi ölçü olarak alma.

### Adım D — Her Parça İçin Zorunlu 5'li Geometrik Veri (5-Tuple)
Her BOM kalemi için modellemeye geçmeden önce şu 5 alanı çıkar:

1. **Dış Zarf (`L x W x H mm`):** Maksimum komponent yüksekliği + PCB altı lehim pini payı (`min +1.5..2.0 mm`) dahil.
2. **Montaj Delikleri:** Adet, çap (`Ø`), X/Y eksenler arası mesafe (`pitch_x`, `pitch_y`) ve kart/gövde köşesinden referans ofseti.
3. **Dış Arayüzler:** USB, HDMI, SD kart, anten, ekran aktif penceresi (`active viewport`), buton, mil ekseni — referans köşeye göre `X, Y, Z` konumları.
4. **Konnektör & Kablo Boşluğu (`Keep-Out Zone`):** Fiş kalıbı genişliği, duvar kalınlığı sınırı (`<= 1.8 mm` veya kademeli oyuk) ve kablo bükülme payı.
5. **Kaynak Referansı:** Kullanılan standart kodu veya doğrulanmış resmi URL.

---

## Verimli Arama Sırası

- Önce yerel tabloya bak (A/B); yalnızca tabloda olmayan parçalar için `search_web` yap.
- Birden fazla ticari parça varsa aramaları **aynı turda paralel** gönder; parça başına en fazla 2 sorgu kalıbı dene, ardından `DOĞRULANAMADI` işaretle (sonsuz arama yapma).
- Bulunan ölçüyü tek satırlık 5'li formatta kaydet; aynı oturumda aynı parçayı tekrar arama:
  `Parça | Zarf LxWxH | Delikler (adet, Ø, pitch, ofset) | Arayüzler (X,Y,Z) | Kaynak`

---

## Sıfır-Uydurma (Zero-Guessing) Kuralı

- Bir parçanın montaj deliği ekseni, varyant boyu (örn. 30-pin vs 38-pin) veya motor gövde uzunluğu resmi kaynakta bulunamıyorsa / birden fazla varyant çıkıyorsa:
  1. Ölçüyü **`DOĞRULANAMADI`** olarak işaretle.
  2. Faz 2'deki 5–10 soruluk paketin içine ekleyerek kullanıcıdan tam ürün linki/model kodu veya kumpasla ölçülen `en x boy x delik ekseni` değerini iste.
  3. Asla "genelde 25.4 mm oluyor" diyerek kendi kendine sayı uydurma.
