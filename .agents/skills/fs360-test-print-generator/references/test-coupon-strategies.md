# Modele Özel Test Kuponu (Fit Coupon) Seçim Stratejileri

Saatler süren ana parçayı basmadan önce kritik toleransları 10–15 dakikada doğrulamak için `fusion_slice_test_coupon.py` içindeki `COUPONS` listesini (`name`, `component`, `box_min_mm`, `box_max_mm`, `down_normal`) aşağıdaki stratejilerden uygun olanlarla doldur.

---

## 1. `PCB_FOOTPRINT_SLAB` (Kart Montaj Tabanı Kuponu)
- **Ne Zaman Seçilir:** Kutu tabanında 4 adet PCB kulesi ve yanında USB/SD konnektör duvarı varsa.
- **Kesim Kutusu (`box_min_mm` – `box_max_mm`):**
  - `X/Y`: PCB dış zarfının etrafından `+4..6 mm` (duvar dahil)
  - `Z`: Kutu tabanından kule tepesinin `+2 mm` üstüne kadar (tüm üst boşluğu basmaya gerek yoktur!)
- **Test Edilenler:** Kart oturuyor mu, M2.5/M3 insert/vida eksenleri kaymış mı, konnektör fişi duvarı geçiyor mu?

## 2. `LID_CORNER_FIT` (Kapak Dudak & Köşe Birleşimi Kuponu)
- **Ne Zaman Seçilir:** Kutu gövdesi ile kapak `Lip & Groove` veya `Snap-fit` ile kapanıyorsa.
- **Kesim Kutusu:**
  - Kutu + kapak montajının bir köşesinden `25 x 25 mm` alan, birleşim düzleminin `±8 mm` altı ve üstü (`Base` ve `Lid` iki ayrı `COUPONS` girdisi olarak kesilir; kapak için `down_normal = (0, 0, 1)`).
- **Test Edilenler:** `fit_slip` geçme sıkılığı (`0.20 vs 0.25 vs 0.30 mm`), köşe vida hizası ve dudak `Z` oturması.

## 3. `PORT_PANEL_STRIP` (Ön/Yan Panel Konnektör Şeridi)
- **Ne Zaman Seçilir:** Yan duvarda birden fazla USB-C, HDMI, DC jak, Rocker Switch veya OLED penceresi varsa.
- **Kesim Kutusu:**
  - İlgili yan duvarı kapsayan `10 mm` kalınlığında şerit.
- **Test Edilenler:** Anahtarın geçmesi, USB-C kablo fiş kalıbının duvara çarpmadan tam oturması, ekran aktif penceresi hizası.

## 4. `BOSS_BEARING_RING` (Rulman / NEMA 17 Pilot Yuvası Kuponu)
- **Ne Zaman Seçilir:** `608` / `625` rulman yuvası veya `NEMA 17 Ø22 mm` pilot fatura yuvası basılacaksa.
- **Kesim Kutusu:**
  - Yuvanın merkezinden `±18 mm` kare alan, yuva kalınlığı boyunca kesit.
- **Test Edilenler:** Rulman veya motor faturası zorlamadan/boşluksuz oturuyor mu, M3 delik eksenleri `31.0 mm` tam tutuyor mu?

---

## Genel Kurallar
- Kesim kutusunun en uzun kenarı `<= 80 mm` olmalıdır (script daha büyüğünde uyarır); hedef `10–15 dk` / `< 10 g`.
- Kutunun alt sınırını parçanın tabla yüzeyinin `1–2 mm` altına koy ki kupon düz bir tabla yüzeyiyle başlasın.
- Kutu kesim düzlemlerini delik/kule eksenlerinden **geçirme**; test edilen özelliği bütün olarak içine al.
