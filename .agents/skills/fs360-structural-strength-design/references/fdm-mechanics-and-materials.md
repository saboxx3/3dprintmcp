# FDM Mekaniği, Malzeme Dayanım Değerleri ve Pul Tabloları

Bu değerler, filament üreticilerinin ideal laboratuvar verileri yerine **tipik kalibreli `0.4 mm` nozzle FDM baskılar için muhafazakar mühendislik tasarım değerleridir**.

---

## 1. FDM Filament Mekanik Tasarım Tablosu (`XY` vs `Z`)

| Malzeme | $\sigma_{XY}$ Çekme/Eğilme (MPa) | $\sigma_Z$ Katman Yapışması (MPa) | Elastik Modül $E$ (GPa) | Sünme (Creep) Direnci | Darbe Dayanımı | HDT (°C) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`PLA`** | `45` | `18 – 24` | `3.1` | **Düşük (Sürekli yükte sünür!)** | Düşük (Gevrek) | `~55°C` |
| **`Tough PLA`** | `42` | `22 – 28` | `2.6` | Düşük-Orta | Orta-Yüksek | `~58°C` |
| **`PETG`** | `38` | `22 – 27` | `2.0` | **Orta-İyi** | İyi | `~70°C` |
| **`ABS`** | `34` | `20 – 25` | `2.1` | **İyi** | Yüksek | `~95°C` |
| **`ASA`** | `36` | `21 – 26` | `2.1` | **İyi (UV Dirençli)** | Yüksek | `~98°C` |
| **`PETG-CF`** | `50` | **`15 – 20`** | `4.2` | İyi | Orta (Z düşük) | `~75°C` |

> **Hesapta kullanılan değer:** `structural_calc.py` muhafazakâr kalmak için $\sigma_Z$ aralığının **alt sınırını** kullanır. Bu tablo ile scriptteki `FDM_MATERIALS` `tests/validate_skill_tree.py` tarafından eşitlik açısından denetlenir.
>
> **Sıcaklık düşürmesi (yaklaşık):** Dayanım ve rijitlik `23°C`'de `%100`'den `HDT − 10°C`'de `%50`'ye doğrusal düşürülür; `HDT − 10°C` ve üstünde parça taşıyıcı kabul edilmez (`TEMP_CRITICAL`).
>
> **Sehim sınırı:** Aksi belirtilmedikçe `δ ≤ açıklık / 100`. Görsel/hassas hizalama gereken parçalarda (kamera, sensör) daha sıkı sınır ver.

---

## 2. Yük Rejimine Göre Zorunlu Emniyet Katsayısı (`SF`)

| Yük Rejimi | Minimum `SF` | Not |
| :--- | :---: | :--- |
| Hafif / Kısa Süreli Statik Yük (`XY`) | `>= 2.0` | Anlık montaj, hafif sensör braketi |
| **Sürekli Statik Yük / Titreşimli Montaj** | **`>= 3.0`** | Raf, duvar askısı, motor braketi (`PLA` kullanılacaksa `>= 4.5` veya vazgeç!) |
| **Darbeli Yük veya `Z`-Ekseni Çekme** | **`>= 4.5`** | Tercihen `Z` yerine `XY` yönüne çevir veya boydan metal civata ekle |

---

## 3. Temel Boyutlandırma Formülleri

- **İçi Boş Dikdörtgen Kabuk Kiriş Atalet Momenti ($I_{shell}$):**
  Dış boyutlar $(B, H)$ ve çevre duvar/taban kalınlığı $t$:
  $$I_{shell} = \frac{B H^3 - (B - 2t)(H - 2t)^3}{12}$$
  Maksimum eğilme gerilmesi ($\sigma_{max} = \frac{F \cdot L \cdot (H / 2)}{I_{shell}}$) ve uç sehim ($\delta = \frac{F \cdot L^3}{3 E I_{shell}}$).
- **Vida Kenar Yırtılma ve Yatak Ezilme Kontrolü:**
  - Minimum kenar mesafesi: **`e >= 2.0 * d_hole`** (tercihen `2.5 * d_hole`)
  - İki delik arası merkez mesafesi: **`p >= 3.0 * d_hole`**
  - Yatak ezilme alanı ($A_b = d_{bolt} \cdot t_{flange}$): $\sigma_b = F_{bolt} / A_b \le 0.6 \cdot \sigma_{XY}$

---

## 4. Pul Yuvası (`ISO 7089` / `ISO 7093`) ve Minimum Kenar Mesafesi Tablosu

Yük altındaki plastik deliklerde vida başının plastiği ezmesini engellemek için pul yuvası çapını aşağıdaki değerlere göre aç:

| Vida | Delik (`d_hole`) | Min Kenar (`e >= 2*d`) | `ISO 7089` Std Pul (`OD x h`) | `ISO 7093` Geniş Pul (`OD x h`) | Önerilen Fusion Pul Yuvası (`+0.5 mm`) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `M2.5` | `2.90` | `6.00` | `6.0 x 0.5` | — | `6.50` |
| `M3` | `3.40` | `7.00` | `7.0 x 0.5` | `9.0 x 0.8` | `7.50` (`9.50` geniş) |
| `M4` | `4.50` | `9.00` | `9.0 x 0.8` | `12.0 x 1.0` | `9.50` (`12.50` geniş) |
| `M5` | `5.50` | `11.00` | `10.0 x 1.0` | `15.0 x 1.2` | `10.60` (`15.60` geniş) |
| `M6` | `6.60` | `13.50` | `12.0 x 1.6` | `18.0 x 1.6` | `12.60` (`18.60` geniş) |
| `M8` | `9.00` | `18.00` | `16.0 x 1.6` | `24.0 x 2.0` | `16.60` (`24.60` geniş) |
