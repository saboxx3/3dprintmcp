# Genel Yazıcı Özellikleri ve Tolerans Eşlemesi

Ajan, dev ve kırılgan marka/model veritabanları tutmak yerine kullanıcının **1 defalık** belirttiği yazıcı modelinden şu **4 genel cihaz özelliğini** çıkarıp `~/.fs360_3dprint/printer_profile.json` hafızasına kaydeder:

---

## 1. Dört Genel Cihaz Özelliği

| Genel Özellik | Seçenekler | Fusion 360 Tasarımına Doğrudan Etkisi |
| :--- | :--- | :--- |
| **1. Tabla Hacmi (`bed_xyz_mm`)** | Kompakt (`180³`) / Standart (`220–256 mm`) / Büyük (`300+ mm`) | Parça boyutunu aşarsa otomatik olarak `fs360-model-remixer` -> `SPLIT_WITH_DOWELS` (pimli bölme) önerilir. |
| **2. Kabin Yapısı (`enclosure`)** | **Açık Kasa (`open`)** vs **Kapalı Kabin (`enclosed`)** | Açık kasada `ABS` veya `ASA` seçilirse yüksek warping uyarısı verilir; köşe radyüsleri min `R3.0–4.0 mm` yapılır ve brim önerilir. |
| **3. Kalibrasyon / Hassasiyet Sınıfı (`tier`)** | **Modern Otomatik Kalibreli (`modern_calibrated`)** vs **Klasik / Standart (`standard_classic`)** Sınıf varsayılanı (malzeme bilinmiyorsa): `modern_calibrated` `fit_slip = 0.20 mm`, `elephant_chamfer = 0.40 mm`; `standard_classic` `fit_slip = 0.28 mm`, `elephant_chamfer = 0.55 mm`.<br>**Malzeme biliniyorsa:** `fit_slip = malzeme tabanı (material-tolerance-matrix.md) + sınıf farkı` (`modern` +0.00, `classic` +0.05). |
| **4. Nozzle Çapı (`nozzle_dia_mm`)** | `0.4 mm` (varsayılan) / `0.6 mm` / `0.8 mm` | Dikey duvarlar `N * nozzle_dia` katına sabitlenir; `>= 0.6 mm` nozzle'da `fit_slip` değerine `+0.05 mm` eklenir. |

---

## 2. Kişisel Kalibrasyon Güncellemesi (Opsiyonel)
Kullanıcı `fs360-test-print-generator` içindeki `Maker_FDM_Fit_Gauge` test baskısını alıp *"benim yazıcımda `+0.15 mm` tam oturdu"* derse, `printer_profile_memory.py set --model "..." --fit-slip 0.15` ile bu değer kalıcı hafızada güncellenir (`fit_slip_calibrated: true`) ve tüm sonraki projelerde malzeme tablosunun yerine kullanılır.
