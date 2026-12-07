# FDM Birleştirme ve Geometrik Detay Tarifleri

Fusion 360 üzerinde parametrik olarak uygulanacak standart FDM alt-özellikleri:

---

## 1. Pirinç Heat-Set Insert Kulesi (Boss)
- **Delik Çapı (`insert_hole_d`):** `standard-maker-hardware.md` tablosundan al (ör. `M3` için `Ø4.00 mm`).
- **Üst Giriş Pahı:** Delik ağzında `0.5 mm x 45°` giriş pahı aç (insert'ün havyayla dik oturmasını kolaylaştırır ve eriyik taşma taşmasını gizler).
- **Derinlik:** `insert_len + 1.5 mm` minimum kör delik derinliği (`M3x4` -> `5.5 mm`, `M3x5.7` -> `7.2 mm`).
- **Kule Dış Çapı (`boss_od`):** En az `2 * insert_hole_d` (M3 için `>= Ø8.0 mm`).
- **Taban Bağlantısı ve Kaburgalar:** Kule bir yan duvara yakınsa duvarla birleştir veya altına/yanına `rib_t = 0.6 * wall_t` kalınlığında destek kaburgası (`45°` üçgen gusset) ekle. Dış duvarda büzülme çöküntüsü (sink mark) yaratmamak için kaburgayı ana duvardan kalın yapma.

---

## 2. Gömülü Somun Tuzağı (Captive Nut Trap)

### Yöntem A — Yandan Sürmeli (Side-Slot Nut Trap) — *En Güvenilir*
- Parça yanından somunu içeri sürecek dikdörtgen kanal (`genişlik = nut_s + 2*fit_slip`, `yükseklik = nut_m + 0.3 mm`, `derinlik = nut_e/2 + pay`).
- Tavan tamamen düz köprüdür, destek gerektirmez.

### Yöntem B — Eksenel Gömülü Altıgen Yuva (Ters Yüzde Vida)
- Vida deliği somunun altından geçiyorsa, altıgen cep ile vida deliği arasına **`0.20 mm` (1 katman) sacrificial köprü** bırak; köprü olmadan büyük altıgenden küçük daireye geçiş baskıda sarkar!

---

## 3. Kutu Kapağı Birleştirme (`Lip & Groove / Rabbet Joint`)
Kutu tabanı ve kapağın kaymadan hizalanması için:
- **Dış Duvar:** `wall_t` (ör. `1.6 mm` veya `2.4 mm`).
- **Kademeli Dudak (Lip):** Kutu veya kapak çevresinde `lip_t = 0.5 * wall_t` (min `1.0–1.2 mm`), yükseklik `lip_h = 2.0–3.0 mm`.
- **Çevresel Geçme Boşluğu:** Dudağın oturduğu karşılık kanalında tek taraflı `fit_slip` (`PLA: 0.20 mm`, `PETG: 0.25 mm`, `ABS/ASA: 0.25–0.30 mm`) ve `Z` ekseninde `0.20 mm` tepe boşluğu (dudağın dibe vurup dış yüzeyi aralık bırakmaması için!).
- **Tablaya Oturan Kenar:** Kademeli dudağı **kapağın üst kenarından aşağı uzatmak yerine** kapak ters basılacaksa dudağı desteksiz `45°` iç geçişle tasarlayarak sıfır destek elde et.

---

## 4. FDM Snap-Fit (Kancalı Geçme)
- **Zorunlu Baskı Yönü:** Esneyen kolun bükülme düzlemi mutlaka **`XY` tabla düzlemi** içinde olmalıdır. Kolun yukarı/aşağı (`Z` katmanları yönünde) büküldüğü dikey tırnaklardan kaçın.
- **Oranlar:** Kol kalınlığı `>= 1.2 mm` (`3 * 0.4 mm` duvar), uzunluk/kalınlık oranı `>= 8:1`, kanca açısı `45°` (geçerken rahat açılır ve desteksiz basılır), geri tutma yüzü `75°–90°` (veya sökülebilir olması için `60°`).
- Kanca köşesinde gerilme yığılmasını önlemek için kök bölgesine min `R0.8 mm` iç radyüs ver.

---

## 5. Havalandırma Panjuru ve Kablo Gerilim Azaltıcı
- **Dikey Duvar Havalandırması:** Dikdörtgen delikler üst kenarı düz olduğu için sarkabilir; bunun yerine **`45°` eğimli slotlar** veya **altıgen/elmas (diamond) ızgara** kullan (`slot genişliği 2.4–3.2 mm`, aradaki çıta `>= 1.6 mm`).
- **Kablo Çıkışı / Strain Relief:** Kablo delik kenarında keskin kenar yerine `0.8–1.0 mm` pah/radyüs ver; mümkünse kablo bağının (zip-tie) geçeceği `4.0 x 1.8 mm` çift slotlu ankraj kanalı ekle.
