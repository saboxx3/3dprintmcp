# FDM Malzeme ve Geçme Toleransı Matrisi

Tüm toleranslar **0.4 mm nozzle / 0.20 mm katman yüksekliği** kalibreli bir FDM yazıcı varsayımıyla **tek taraflı (per-side / radial) boşluk (`mm`)** olarak verilmiştir. (Çap veya iki duvar arası toplam boşluk için `2x` al.)

---

## 1. Filament Karakteristikleri ve Geçme Boşlukları

| Özellik / Tolerans | `PLA` | `PETG` | `ABS` | `ASA` |
| :--- | :---: | :---: | :---: | :---: |
| **Isı Dayanımı (HDT / Güvenli Max)** | `~55°C` (Düşük!) | `~70°C` | `~95°C` | `~98°C` |
| **Dış Mekan / UV Dayanımı** | Zayıf | Orta | Orta | **Çok İyi** |
| **Sıkı Geçme (`fit_press` tek taraf)** | `+0.05..0.08 mm` | `+0.08..0.10 mm` | `+0.10 mm` | `+0.10 mm` |
| **Kayar / Kapak Geçme (`fit_slip` tek taraf)** | **`+0.20 mm`** | **`+0.25 mm`** | **`+0.25..0.30 mm`** | **`+0.25..0.30 mm`** |
| **Rahat / Kolay Sökülür Geçme (`fit_loose`)** | `+0.30 mm` | `+0.35 mm` | `+0.35..0.40 mm` | `+0.35..0.40 mm` |
| **Hareketli / Menteşe Boşluğu (`fit_hinge`)** | `+0.35..0.40 mm` | `+0.40..0.45 mm` | `+0.40..0.45 mm` | `+0.40..0.45 mm` |
| **Min Güvenli Dikey Duvar (`wall_t`)** | `1.20 mm` | `1.60 mm` | `1.60 mm` | `1.60 mm` |
| **Maks Desteksiz Köprü (`max_bridge`)** | `~25 mm` | `~18 mm` | `~20 mm` | `~20 mm` |
| **Termal Çekme (Linear Shrinkage)** | `~%0.2` (İhmal) | `~%0.2–0.3` | **`%0.6–0.7`** | **`%0.5–0.7`** |

### 1b. Türev Filamentler (scriptlerdeki `MATERIAL` anahtarları)

Scriptler (`fusion_parametric_bootstrap.py`, `printer_profile_memory.py`) şu 7 anahtarı tanır; takma adlar otomatik eşlenir (`PLA+` → `TOUGH_PLA`, `PETG CF` → `PETG-CF`, `TPU 95A` → `TPU`):

| Anahtar | `fit_press` | `fit_slip` | `fit_loose` | `fit_hinge` | `corner_r` | Not |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `PLA` | `0.06` | `0.20` | `0.30` | `0.35` | `2.0` | |
| `TOUGH_PLA` | `0.06` | `0.20` | `0.30` | `0.35` | `2.0` | PLA ile aynı geçme; sünme yine düşük |
| `PETG` | `0.08` | `0.25` | `0.35` | `0.40` | `2.0` | |
| `PETG-CF` | `0.08` | `0.25` | `0.35` | `0.40` | `2.0` | Sertleştirilmiş nozzle şart; `Z` yapışması düşük |
| `ABS` | `0.10` | `0.28` | `0.38` | `0.42` | `3.0` | |
| `ASA` | `0.10` | `0.28` | `0.38` | `0.42` | `3.0` | |
| `TPU` | `0.00` | `0.30` | `0.40` | `0.50` | `1.0` | Esnek: sıkı geçme sıfır boşlukla çalışır; `wall_t` +1 perimeter; değerler yaklaşık — test mastarıyla doğrula |

Bu tablo ile scriptlerdeki tablolar `tests/validate_skill_tree.py` tarafından eşitlik açısından denetlenir; birini değiştirirsen diğerlerini de güncelle.

> **Isı Güvenlik Uyarısı:** Projede sürekli çalışan step motor (`NEMA 17` gövdesi `55–75°C` olabilir), güç regülatörü (`LM2596`), ısıtıcı yatak yakınlığı veya güneş gören dış mekan kullanımı varsa **kullanıcı `PLA` seçse bile Faz 2/3'te `PETG` veya `ASA/ABS` öner!**

---

## 2. Vida Geçiş Delikleri ve Doğrudan Plastik Diş Çapları (FDM)

| Vida | Serbest Geçiş (`Clearance` - Rahat) | Yakın Geçiş (`Close Fit`) | Doğrudan Plastik Diş Pilot Deliği (`Self-Tap`, Düşük Sök-Tak) |
| :---: | :---: | :---: | :---: |
| `M2` | `2.40 mm` | `2.20 mm` | `1.70 – 1.80 mm` |
| `M2.5` | `2.90 mm` | `2.70 mm` | `2.15 – 2.25 mm` |
| `M3` | **`3.40 mm`** | `3.20 mm` | `2.65 – 2.75 mm` |
| `M4` | **`4.50 mm`** | `4.30 mm` | `3.50 – 3.60 mm` |
| `M5` | **`5.50 mm`** | `5.30 mm` | `4.40 – 4.50 mm` |
| `M6` | `6.60 mm` | `6.40 mm` | `5.30 – 5.40 mm` |

---

## 3. Rulman ve Mıknatıs Yuvası Reçetesi

- **Rulman Yuvası (`608` = 22 mm, `625` = 16 mm vb.):**
  - Rulman dış çapına `PLA` için `+0.10..0.15 mm` (`diametral`), `PETG/ABS` için `+0.15..0.20 mm` ver; sıkı oturması isteniyorsa yuvanın iç çevresine `3` adet `0.25 mm` yükseklikte ezilebilir dikey **sıkıştırma kaburgası (crush rib)** ekle — böylece rulman baskı varyasyonunda bile eksenden kaçmadan sıkı tutunur!
- **Neodimyum Mıknatıs Yuvası:**
  - Çap için `+0.15..0.20 mm` (`diametral`), derinlik için `+0.20 mm` ver (genelde küçük bir damla siyanoakrilat/epoksi veya sürtünmeli press-fit için).

---

## 4. `0.6 mm` veya `0.8 mm` Nozzle Düzeltmesi

Kullanıcı `0.6 mm` veya `0.8 mm` nozzle kullanacağını belirttiyse:
1. `wall_t` değerini `nozzle_dia`'nın `2` veya `3` katına güncelle (`0.6 mm` için `1.8 mm` veya `2.4 mm`).
2. `fit_slip` değerine **`+0.05 mm`** ekle (`0.4 mm`'den büyük her nozzle için; scriptlerde eşik `> 0.45 mm`) (büyük nozzle'da köşe taşması ve hat genişliği varyasyonu daha yüksektir).
3. İnce yazılar ve `1.0 mm` altı tırnak/slot detaylarını büyüt (minimum detay kalınlığı `>= 1.5 * nozzle_dia`).
