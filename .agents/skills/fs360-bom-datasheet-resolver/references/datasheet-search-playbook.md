# Resmi Datasheet ve Mekanik Çizim Arama Rehberi

Ticari modüller, geliştirme kartları, sensörler, ekranlar, fanlar ve güç kaynakları için `search_web` aracını kullanarak resmi mekanik çizim çıkarma protokolü.

---

## 1. Yüksek Güvenilirlikli Arama Sorgu Kalıpları

- **PDF Datasheet / Mekanik Çizim:**
  - `"<parça tam adı>" "mechanical drawing" OR "dimensions" filetype:pdf`
  - `"<parça tam adı>" "mounting holes" "mm" datasheet`
- **Resmi Üretici Siteleri:**
  - Raspberry Pi: `site:datasheets.raspberrypi.com "<model>" mechanical drawing`
  - Espressif: `site:docs.espressif.com "<board>" dimensions`
  - Adafruit (GitHub/Learn CAD): `site:learn.adafruit.com "<parça>" "downloads" OR "dimensions"`
  - Waveshare: `site:waveshare.com/wiki "<parça>" dimensions`
  - SparkFun: `site:sparkfun.com "<parça>" "dimensional drawing"`
  - MeanWell / Güç Kaynağı: `site:meanwell.com "<model>" mechanical specification`
  - BigTreeTech / Voron / Elektronik: `site:github.com "<parça>" "dimensions" OR "STEP" OR "DXF"`

---

## 2. Konnektör ve Kablo Erişim Boşlukları (Keep-Out Zones)

Sadece soketin metal ağzını kesmek yeterli değildir; kablo fişinin plastik kalıbı (overmold) kutu duvarına çarparsa kablo takılamaz!

| Arayüz | Soket Metal Ağzı (Yaklaşık) | Önerilen Dış Fiş Erişim Penceresi (`W x H`) | Maks Duvar Kalınlığı veya Kademeli Girinti |
| :--- | :---: | :---: | :--- |
| **USB Type-C (Fiş kalıbı dahil)** | `9.0 x 3.2 mm` | **`12.8 x 7.5 mm`** (veya `13.5 x 8.0 mm` dış cep) | Soket ağız duvarı `<= 1.6 mm`; kutu duvarı kalınsa dıştan `14 x 9 mm` kademeli cep aç! |
| **Micro-USB** | `8.0 x 3.0 mm` | **`11.5 x 6.5 mm`** | Ağız duvarı `<= 1.6 mm` veya kademeli cep |
| **USB-A (Tekli)** | `14.5 x 7.0 mm` | **`16.5 x 8.5 mm`** | Fiş kalıbı için dışarıdan `+1.5 mm` pay |
| **MicroSD Kart Yuvası** | `12.0 x 1.8 mm` | **`15.0 x 4.5 mm`** + parmak/cımbız çentiği | Yaylı mekanizma kartı `~2.5 mm` dışarı iter |
| **Dupont Jumper Üst Payı** | — | Kart üst yüzeyi + pin header üstü **`+14.0 mm` min** | Kablo bükülmesi için `16–18 mm` ideal |
| **JST-XH / JST-PH Yatay** | — | Konnektör arkası **`+10.0 mm` min** | Bükülme yarıçapı dahil |

---

## 3. Doğrulama Kontrol Listesi

Bir web kaynağından ölçü aldıktan sonra şu 3 soruyu kontrol et:
1. Sayfa birim olarak `mm` mi yoksa `inch` mi vermiş? (`1 inch = 25.4 mm` dönüşümü doğrulandı mı?)
2. Ölçüler **PCB kenarından delik merkezine** mi yoksa **delik merkezinden delik merkezine (pitch)** mi verilmiş?
3. Kartın **alt yüzeyinde** lehimlenmiş bacak, SD yuvası veya SMD bileşen var mı? (Varsa montaj kulesi yüksekliğini en az `2.0–3.5 mm` belirle.)
