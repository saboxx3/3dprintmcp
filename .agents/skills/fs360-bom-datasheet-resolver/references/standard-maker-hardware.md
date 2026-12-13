# Standart Maker Donanım ve Resmi Mekanik Ölçü Tabloları

Tüm ölçüler **milimetre (`mm`)** cinsindendir. Fusion 360 Python API'sine yazarken `cm = mm / 10.0` dönüşümünü veya `".. mm"` ifadeli `User Parameters` girdisini kullan.

---

## 1. ISO Metrik Vidalar (Nominal Kafa & Gövde Ölçüleri)

> Aşağıdaki değerler standart nominal ölçülerdir; 3D baskı geçiş delik ve kafa yuvası boşlukları için `fs360-fdm-dfam-rules/references/material-tolerance-matrix.md` tablosundaki clearance değerini ekle.

### ISO 4762 (DIN 912) İmbus / Silindirik Başlı (SHCS)
| Boyut | Diş Adımı | Kafa Çapı (`dk` maks) | Kafa Yüksekliği (`k` maks) | Önerilen Yuva Çapı (`+0.4..0.6 mm`) |
| :---: | :---: | :---: | :---: | :---: |
| `M2` | 0.4 | 3.80 | 2.00 | 4.20 |
| `M2.5` | 0.45 | 4.50 | 2.50 | 4.90 |
| `M3` | 0.5 | 5.50 | 3.00 | 6.00 |
| `M4` | 0.7 | 7.00 | 4.00 | 7.50 |
| `M5` | 0.8 | 8.50 | 5.00 | 9.00 |
| `M6` | 1.0 | 10.00 | 6.00 | 10.60 |
| `M8` | 1.25 | 13.00 | 8.00 | 13.60 |

### ISO 7380 Bombe Başlı & Havşa Başlı (90° Countersunk: DIN 7991 / ISO 10642)
| Boyut | ISO 7380 `dk` | ISO 7380 `k` | DIN 7991 `dk` | DIN 7991 `k` | ISO 10642 `dk` (teorik maks) | ISO 10642 `k` (maks) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `M2` | 3.50 | 1.30 | 4.00 | 1.20 | — | — |
| `M2.5` | 4.50 | 1.50 | 5.00 | 1.50 | — | — |
| `M3` | 5.70 | 1.65 | 6.00 | 1.70 | 6.72 | 1.86 |
| `M4` | 7.60 | 2.20 | 8.00 | 2.30 | 8.96 | 2.48 |
| `M5` | 9.50 | 2.75 | 10.00 | 2.80 | 11.20 | 3.10 |
| `M6` | 10.50 | 3.30 | 12.00 | 3.30 | 13.44 | 3.72 |

> **Havşa yuvası kuralı:** Kullanıcının vidası DIN mi ISO mu bilinmiyorsa havşa yuvasını **ISO 10642 teorik `dk` + `0.2 mm`** çapında, `90°` açıyla aç (ör. `M3` → `Ø6.9 mm`). DIN 7991 ölçüsüyle açılan yuvada ISO vidanın kafası yüzeyden taşar.

---

## 2. Somun Yuvaları (ISO 4032 Altıköşe & DIN 562 Kare)

> Somun tuzağı (nut trap) tasarlarken düzden düze (`s`) ölçüsüne malzeme clearance ekle (`PLA: +0.20 mm`, `PETG/ABS/ASA: +0.25..0.30 mm`); köşeden köşeye (`e`) otomatik oluşur.

| Boyut | ISO 4032 `s` (Anahtar Ağzı) | ISO 4032 `e` (Min Köşe) | ISO 4032 `m` (Kalınlık) | DIN 562 Kare `s` | DIN 562 Kare `m` |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `M2` | 4.00 | 4.32 | 1.60 | 4.00 | 1.20 |
| `M2.5` | 5.00 | 5.45 | 2.00 | 5.00 | 1.60 |
| `M3` | 5.50 | 6.01 | 2.40 | 5.50 | 1.80 |
| `M4` | 7.00 | 7.66 | 3.20 | 7.00 | 2.20 |
| `M5` | 8.00 | 8.79 | 4.70 | 8.00 | 2.70 |
| `M6` | 10.00 | 11.05 | 5.20 | 10.00 | 3.20 |
| `M8` | 13.00 | 14.38 | 6.80 | 13.00 | 4.00 |

---

## 3. Pirinç Heat-Set Insert Standartları (CNC Kitchen / Ruthex Tipi)

> **Kural:** Delik derinliği mutlaka `insert_len + 1.5 mm` olmalıdır (vida ucu taşması/eriyik akışı için). Kule dış çapı `boss_od = max(2.0 * D, D + 3.2 mm)` olmalıdır (her tarafta en az 4 × 0.4 mm duvar halkası). Aşağıdaki tablo bu formülle hesaplanmıştır.

| Boyut | Tipik Insert Dış Çapı | Tipik Insert Boyu | Fusion Delik Çapı (`D`) | Min Delik Derinliği | Min Kule Dış Çapı (`boss_od`) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `M2` (Kısa/Std) | 3.60 | 3.0 – 4.0 | `3.20` | `insert_len + 1.5` | `6.40` |
| `M2.5` | 4.00 | 4.0 – 5.7 | `3.50 – 3.60` | `insert_len + 1.5` | `7.20` |
| `M3` (Kısa) | 4.60 | 4.0 | `4.00` | `5.50` | `8.00` |
| `M3` (Std) | 4.60 | 5.7 | `4.00` | `7.20` | `8.00` |
| `M4` | 6.30 | 8.1 | `5.60` | `9.60` | `11.20` |
| `M5` | 7.10 | 9.5 | `6.40` | `11.00` | `12.80` |
| `M6` | 8.70 | 12.7 | `8.00` | `14.20` | `16.00` |

> **Önemli:** Kullanıcının elinde kısa (`M3x4`) veya farklı marka (`Voron M3x5x4`) insert varsa Faz 2'de teyit et.

---

## 4. Standart Rulmanlar (ISO 15 / DIN 625 & Lineer)

| Rulman Kodu | İç Çap (`d`) | Dış Çap (`D`) | Genişlik (`B`) | Not / Omuz (Shoulder) |
| :--- | :---: | :---: | :---: | :--- |
| `608` (2RS/ZZ) | 8.0 | 22.0 | 7.0 | İç bilezik dayama omuzu Ø12.0 max |
| `623` | 3.0 | 10.0 | 4.0 | İç omuz Ø5.2 max |
| `624` | 4.0 | 13.0 | 5.0 | İç omuz Ø6.5 max |
| `625` | 5.0 | 16.0 | 5.0 | İç omuz Ø7.8 max |
| `6000` | 10.0 | 26.0 | 8.0 | İç omuz Ø14.0 max |
| `MR105` | 5.0 | 10.0 | 4.0 | İnce kesit rulman |
| `F695-2RS` (Flanşlı) | 5.0 | 13.0 | 4.0 | Flanş Ø15.0 × 1.0 mm |
| `LM8UU` | 8.0 | 15.0 | 24.0 | Lineer bilyalı burç (2x segman kanalı) |
| `LM10UU` | 10.0 | 19.0 | 29.0 | Lineer bilyalı burç |

---

## 5. Step ve Servo Motorlar

### NEMA 17 Step Motor (Standart Yüz Ölçüleri)
- **Gövde Kesiti:** `42.3 x 42.3 mm` (maks zarf; köşe pahlı)
- **Montaj Delikleri:** `4 x M3` (dişli delik, derinlik `4.5 mm`), kare dizilim eksenleri **`31.0 x 31.0 mm`**
- **Merkezleme Faturası (Pilot Boss):** **`Ø22.0 mm`**, yükseklik **`2.0 mm`** (3D baskı yuvasına `22.0 + 2*fit_slip` ver!)
- **Mil:** `Ø5.0 mm` (`D-cut` varsa düz kısım `4.5 mm`)
- **Doğrulanması Gereken:** Gövde boyu (`34 mm`, `40 mm`, `48 mm`, `60 mm`) ve arka JST-PH 6-pin konnektör çıkıntısı (`+6..10 mm`).

### NEMA 14 Step Motor
- **Gövde Kesiti:** `35.2 x 35.2 mm` | **Delikler:** `4 x M3`, **`26.0 x 26.0 mm`** | **Pilot Boss:** `Ø22.0 x 2.0 mm` | **Mil:** `Ø5.0 mm`

### SG90 Mikro Servo & MG996R Standart Servo (Tipik Değerler + Klon Uyarısı)
- **SG90:** Gövde ~`22.5 x 11.8 x 22.7 mm`, kulak toplamı ~`32.2 mm`, vida ekseni ~`27.5 mm` (`2 x Ø2.0 mm`). *Klon markalar arasında ±0.5 mm fark olabildiği için kullanıcıdaki gerçek servo teyit edilmelidir.*
- **MG996R:** Gövde ~`40.7 x 19.7 x 42.9 mm`, kulak toplamı ~`54.0 mm`, vida ekseni `48.5 mm x 10.0 mm` (`4 x Ø4.2 mm`).

---

## 6. Sigma Profil, Hareket ve Panel Elemanları

- **2020 Alüminyum Profil (V-Slot / T-Slot):** `20.0 x 20.0 mm`, kanal ağzı `6.0 mm` (3D baskı hizalama tırnağı için `5.7–5.8 mm` genişlik, `1.5 mm` derinlik), M4/M5 T-somun.
- **2040 Alüminyum Profil:** `20.0 x 40.0 mm`, paralel iki kanal merkezi `20.0 mm` aralıklı.
- **T8 Trapez Somun (Pirinç Flanşlı):** Göbek çapı `Ø10.2 mm`, flanş çapı `Ø22.0 mm`, flanş kalınlığı `3.5 mm`, delik eksen çapı (PCD) `16.0 mm` üzerinde 4×Ø3.5 mm.
- **GT2 Kayış (2 mm hatve):** Kayış sırt kalınlığı ~`1.38 mm` (diş dahil), diş derinliği `0.75 mm`, genişlik `6.0 mm` (veya `9.0 mm`). Kıstırma yuvası için `6.4 mm` kanal yüksekliği.
- **Standart Panel Elemanları:**
  - `KCD1-101` Dikdörtgen Rocker Switch: Kesim penceresi `19.2 x 13.0 mm` (duvar maks `2.5 mm`).
  - `SMA` Dişi Pigtail Anten: Delik `Ø6.4–6.5 mm`, tek taraflı düz D-anahtarlama `5.9 mm` (dönmeyi önlemek için), duvar maks `3.0 mm`.
  - `XT60E-M` Panel Tipi Konnektör: İki M3 montaj deliğinin ekseni `24.0 mm` (kesim ve arka pay resmi çizimle teyit edilir).

---

## 7. Resmi Kart Şablonları (Sadece Orijinal Standart Kartlar)

### Raspberry Pi 4 Model B & Raspberry Pi 5
- **Kart Boyutu:** `85.0 x 56.0 mm` (köşe radyüsü `R3.0 mm`)
- **Montaj Delikleri:** `4 x Ø2.75 mm` (M2.5 vida için; RPi kulesi dış çapı `<= Ø6.0 mm`, komşu komponent kep-out `Ø6.2 mm`)
  - Sol kenardan ilk delik ekseni: `3.5 mm`; Alt kenardan: `3.5 mm`
  - Delikler arası mesafe (pitch): **`58.0 x 49.0 mm`**
- **Kritik RPi 4B vs RPi 5 Farkı:** RPi 4B ve RPi 5 aynı `85 x 56 mm` ve `58 x 49 mm` delik dizilimine sahip olsa da, **Ethernet (RJ45) ve USB-A portlarının sağ kenardaki sırası RPi 4B ile RPi 5 arasında yer değiştirmiştir!** Ayrıca RPi 5'te güç butonu ve PCIe/RTC konnektörü vardır. Mutlaka hangi RPi modeli olduğu teyit edilmelidir!

### Raspberry Pi Zero / Zero 2 W
- **Kart Boyutu:** `65.0 x 30.0 mm` (`R3.0 mm` köşe)
- **Montaj Delikleri:** `4 x Ø2.75 mm` (`M2.5`), köşeden `3.5 mm` içeride, **`58.0 x 23.0 mm`** dikdörtgen dizilim.

### Arduino Uno R3
- **Kart Boyutu:** `68.6 x 53.3 mm` (`2.7" x 2.1"`)
- **Montaj Delikleri (Asimetrik — `4 x Ø3.2 mm`, M3):** Sol alt köşe `(0, 0)` referansıyla:
  - Delik 1: `(13.97, 2.54) mm`
  - Delik 2: `(15.24, 50.80) mm`
  - Delik 3: `(66.04, 7.62) mm`
  - Delik 4: `(66.04, 35.56) mm`

### Klon/Varyant Zorunlu Kontrol Listesi (BURADAN ÖLÇÜ ALINMAZ!)
Aşağıdaki parçalar için mutlaka kullanıcıdaki tam sürüm veya `search_web` resmi çizimi alınmalıdır:
- `ESP32 DevKit` (`DOIT V1 30-pin`, `DevKitC V4 38-pin`, `ESP32-S3-DevKitC-1`, `C3 SuperMini` hepsi farklı boydadır!)
- `0.96"` ve `1.3" I2C OLED` ekranlar (PCB yüksekliği `25 mm` vs `27 mm` vs `35 mm` değişir)
- `18650` tekli/çiftli pil yuvaları (yaylı vs yaprak kontaklı boy farkı `75–78 mm`)
- `LM2596` / `XL4015` / `MP1584` / `TP4056` modülleri (klon PCB boyutları ve vida delik yerleri üreticiye göre değişir)
