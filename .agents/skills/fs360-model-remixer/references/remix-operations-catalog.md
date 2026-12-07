# Hazır Model Remix Operasyonları Kataloğu (FDM)

Tüm ölçüler **milimetre (`mm`)** cinsindendir. Yeni eklenen her özellik `fs360-fdm-dfam-rules` kurallarına (45° desteksiz pah, `wall_t = N * nozzle_dia`, `XY` yük yönü) uymalıdır.

---

## 1. Defeature / Plug & Patch (Eski Özellikleri Kapatma)
- Eski vida deliklerini, kullanılmayan konnektör pencerelerini veya kabartma logoları kapatmak için delik içinden duvar boyunca uzanan bir yama katısı (`Patch`) oluştur.
- Boolean `Join` işleminde eş-düzlemsel (coplanar) sıfır kalınlık hatasını önlemek için yama kalınlığını duvar yüzeyinden içeriye doğru **`+0.05..0.10 mm` taşır** veya dış yüzeyle birebir hizalı ayrı sketch profiliyle doldur.
- Kapatılan delik sonradan tekrar delinecekse önce yamayı `Join` ile tek katı yap, ardından yeni deliği `Cut` ile aç.

---

## 2. Split-Stretch-Join (Delikleri Elipsleştirmeden Uzatma / Kısaltma)
- **Altın Kural:** İçinde vida deliği, rulman yuvası, snap-fit veya konnektör penceresi bulunan bir modeli **ASLA tek eksende ölçekleyerek (`Non-Uniform Scale`) uzatma/daraltma!** Tek eksenli ölçek tüm daireleri elipse, vida eksen aralıklarını ise bozuk ölçülere çevirir.
- **Doğru Yöntem:**
  1. Modeli üzerinde delik/soket olmayan düz orta bölgesinden (`SPLIT_POS_MM`) ikiye böl.
  2. Pozitif yarıyı `+STRETCH_DELTA_MM` (kısaltmada `-DELTA` kesip çıkararak) kaydır.
  3. Kesim düzleminden alınan kesit profilini boşluk kadar uzatıp (`Extrude` veya kesit dilimi birleştirme) `Union` ile tek parça yap.
  - Bkz. [fusion_remix_split_and_dowel.py](../scripts/fusion_remix_split_and_dowel.py) (`OPERATION_MODE = "STRETCH_MIDDLE"`).

---

## 3. Mount Grafting (Hazır Modele Standart Montaj Aşılama)

| Montaj Standardı | Resmi / Doğrulanmış FDM Ölçüleri (`mm`) | Baskı Yönü & Destek Notu |
| :--- | :--- | :--- |
| **`2020` V-Slot / T-Slot Ayağı** | Kanal hizalama tırnağı: `5.80 mm` genişlik x `1.50 mm` çıkıntı; `M4` (`Ø4.50 mm`) veya `M5` (`Ø5.50 mm`) vida deliği; profil sırtı `>= 20.0 mm` | Tırnak kenarlarını `0.4 mm` pahla; çıkıntı altta kalıyorsa `45°` gusset ekle. |
| **Duvar Keyhole (Anahtar Deliği)** | Alt giriş dairesi: `Ø8.50 mm`; üst kanal: `4.50 mm` genişlik, `9.0 mm` boy; arka vida başı cebi: `Ø9.50 mm`, derinlik `3.5 mm` | Arka cep tavanına `45°` damla/konik geçiş ver ki destek gerekmesin. |
| **`VESA 75 x 75` / `100 x 100`** | `4 x Ø4.50 mm` (`M4` serbest geçiş) veya `4 x M4` heat-set insert (`Ø5.60 x 9.6 mm`), kare eksen `75.0` veya `100.0 mm` | Et kalınlığı en az `4.0 mm` (`2.4 mm` kabuk + `1.6 mm` iç takviye). |
| **`IKEA Skadis` Kanca Bağlantısı** | Delik hatvesi: `40.0 mm` yatay / `40.0 mm` dikey (kaydırmalı sıra `20.0 mm`), kanca genişliği `4.50 mm`, pano kalınlığı boşluğu `5.30 mm` | **Kritik:** Kancayı gövdeyle dikey basma (kırılır)! Gövdeye kırlangıç/T-slot yuvası açıp kancayı **`XY` düzleminde ayrı basarak** tak! |
| **`GoPro` 2/3-Kulak Bağlantı** | Kulak kalınlığı `3.00 mm`, kulaklar arası boşluk `3.20 mm` (`+0.20 mm` paylı), dış çap `Ø15.0 mm`, merkez `Ø5.20 mm` (M5), dış kulakta `8.25 mm` M5 somun cebi | Kulak ekseni yatayda kalıyorsa `Ø5.20` deliğe üstte hafif damla pahı ver. |
| **Neodimyum Mıknatıs Yuvası** | `Ø(D_nom + 0.20 mm)` x `(H_nom + 0.20 mm)` derinlik (örn. `6x2`, `8x3`, `10x3 mm`) | Yapıştırmasız tutma için iç duvara `3` adet `0.20 mm` crush rib ekle. |

---

## 4. Hardware & Port Swap (Donanım ve Soket Değişimi)
- **Plastik Vida -> `M3` Heat-Set Insert:** Mevcut `Ø2.7–3.0 mm` deliği `Ø4.00 mm` (`derinlik >= 5.5–7.2 mm`) yap ve etrafındaki kule dış çapının en az `Ø8.00 mm` olmasını sağla (inceyse kule dışına `Ø8.00 mm` takviye silindiri `Join` et).
- **`Micro-USB` -> `USB-C` Geçişi:** Eski açıklığı kapat veya genişlet; dış fiş kalıbı için `12.8 x 7.5 mm` (`<= 1.6 mm` duvar) ya da kalın duvarda dıştan `14.0 x 9.0 mm` kademeli cep aç.
- **Fan Adaptörü (`4010` <-> `5015` / `60 mm`):** Eski vida eksenlerini kapatıp yeni kare vida eksenlerini (`32.0 mm` 40 mm fan; `50.0 mm` 60 mm fan) `Ø4.5 mm` ile aç; hava geçiş konisinde `>= 45°` eğim kullan.

---

## 5. Tablaya Sığdırma Bölmeleri (`Split-to-Fit with Alignment Dowels`)
- Model yazıcı tablasını aşıyorsa kesim düzleminde en az **`2` adet hizalama pimi** oluştur:
  - **Yuva (Her iki yarıda):** `Ø(4.00 + 2*fit_slip)` (örn. `Ø4.50 mm`), derinlik `6.50 mm` (`+0.5 mm` yapıştırıcı/hava payı).
  - **Ayrı Basılan Pim (`Dowel_Pin`):** `Ø4.00 mm` çapında, `11.50 mm` boyunda. **Yatay (`XY`) basılabilmesi ve yuvarlanmaması için alt/üstünden `0.35 mm` düz kesit (D-taban) bırak ve uçlara `0.6 mm x 45°` takma pahı ver!** (Katmanlar boyuna uzandığı için kesme kuvvetine çok dayanıklıdır.)

---

## 6. Kabartma / Oyma Etiket & Havalandırma
- **Üst/Alt Yüzey (`XY`):** Oyma (`Deboss`) derinliği `0.60 mm` (`3 * 0.20 mm` katman); kabartma (`Emboss`) yüksekliği `0.40–0.60 mm`.
- **Dikey Duvar (`X/Y`):** Oyma derinliği maksimum `0.50 mm` (`<= 0.60 mm` olursa desteksiz temiz çıkar).
