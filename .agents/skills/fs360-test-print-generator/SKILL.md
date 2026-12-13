---
name: fs360-test-print-generator
description: >-
  Generates fast 10-15 minute FDM test prints in Fusion 360 via MCP: slices
  critical fit zones (PCB hole slabs, lid corners, port strips, bearing rings)
  from an existing master assembly into Z=0 test coupons without altering the
  design, and builds a ready-to-print Maker FDM Fit & M3 Hardware Gauge. Use
  before long prints, after a CAD fix, or when the user wants to calibrate
  tolerances (Turkish: "test baskısı", "kupon", "tolerans testi", "kalibrasyon",
  "M3 test").
---

# Test Baskısı Üretici Skill'i (Modele Özel Kupon & FDM Test Mastarı)

Büyük veya saatler süren bir 3D baskıya geçmeden önce geçme toleranslarını, vida/insert yuvalarını ve port açıklıklarını **10–15 dakikalık küçük bir test baskısıyla** doğrulamak için kullanılır.

---

## İki Çalışma Aracı

### 1. Modele Özel Kesit Test Kuponu (`fusion_slice_test_coupon.py`)
Açık Fusion 360 montajındaki ana bileşenleri **hiç bozmadan**, yalnızca kritik temas bölgelerini `TemporaryBRepManager` kesişim kutusuyla keser, `Z = 0` tablasına yatırır ve `.stl` / `.3mf` olarak dışa aktarır:
- [fusion_slice_test_coupon.py](./scripts/fusion_slice_test_coupon.py)
- Strateji seçimi için [test-coupon-strategies.md](./references/test-coupon-strategies.md) rehberini oku ve `COUPONS` listesini doldur.
- Script, modele dokunmadan önce kupon tanımlarını doğrular (eksik alan, ters kutu, `> 80 mm` kutu uyarısı).
- Kuponlar geçici `Test_Coupons_Export` bileşeninde oluşturulur ve export sonrasında ana montaj görünümünü korumak için bu bileşen gizlenir (`isLightBulbOn = False`).

### 2. Doğrudan Çalıştırılabilir Hazır FDM Test & M3 Donanım Kartı (`fusion_maker_test_gauge.py`)
Kullanıcı mevcut yazıcısı ve filamenti için doğrudan bir test baskısı istediğinde veya elindeki `M3` vida/somun/heat-set insert toleranslarını kalibre etmek istediğinde [fusion_maker_test_gauge.py](./scripts/fusion_maker_test_gauge.py) scriptini doğrudan çalıştır:
- `78 x 46 x 5 mm` kompakt taban plakası + yanında `Ø10.00 mm` kademeli test pimi (`Test_Plug_10mm`)
- `+0.10`, `+0.15`, `+0.20`, `+0.25`, `+0.30 mm` (tek taraflı) geçme test yuvaları (`Ø10.20–10.60 mm`); her yuvanın üstünde **1–5 adet sıra noktası** (1 nokta = `+0.10`, 5 nokta = `+0.30`)
- Gerçek `M3` donanım istasyonu: `Ø3.40 mm` serbest geçiş, `Ø2.70 mm` plastik diş pilotu, `Ø8.00 mm` kule içinde `Ø4.00 x 7.5 mm` M3 heat-set insert yuvası (`M3x5.7` için `insert_len + 1.5 = 7.2 mm` kuralını karşılar) ve `5.75 mm` altıgen somun tuzağı
- `1.20 / 1.60 / 2.40 mm` dikey duvar esneme kanatçıkları
- Çıktı: `~/Desktop/3dprint_exports/Maker_FDM_Fit_Gauge.stl` ve `.3mf`.

---

## Kullanım Protokolü
0. **Zorunlu Malzeme Teyidi:** Test baskısı üretmeden önce kullanıcının hangi FDM malzemeyle (`PLA`, `PETG`, `ABS`, `ASA` vb.) baskı alacağını bilmiyorsan mutlaka sor (geçme boşlukları ve büzülme davranışı malzemeye göre değişir).
1. Büyük gövdeli yeni tasarımlarda Faz 5 sonunda kullanıcıya *"Tam baskı öncesi 10–15 dakikalık test kuponu çıkarmamı ister misiniz?"* diye sor veya kullanıcı istediğinde doğrudan uygula.
2. Kupon veya test kartı basıldıktan sonra gelen kumpas / geçme sonucuyla `fs360-existing-print-analyzer` skill'indeki düzeltme formüllerini kullanarak ana modeli güncelle.
3. **Mastar sonucunu parametreye çevirme:** Pimin rahat ama boşluksuz girdiği en dar yuvanın nokta sayısı `n` ise `fit_slip = 0.05 + 0.05 * n mm` (ör. 3 nokta → `0.20 mm`); bir sıkı olanı `fit_press` adayıdır. Insert/somun/self-tap istasyonları iyi ise ilgili tablo değerlerini değiştirme.
