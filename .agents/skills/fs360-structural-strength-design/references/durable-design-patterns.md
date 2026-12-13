# Dayanıklı FDM Geometrik Tasarım Kalıpları

Fusion 360 üzerinde ağır yük, titreşim ve uzun ömürlü mekanik bağlantılar için uygulanan 6 standart kalıp:

---

## 1. Çift Gusset + Kök Radyüslü Konsol L-Braket
- **Baskı Yönü:** L profilinin yan profili (`L` şekli) **`XY` tabla düzleminde** yatırılır; böylece sürekli filament hatları L köşesini kesintisiz döner.
- **Takviye:** Yatay ve dikey kolun iki yan kenarına `t_gusset = 1.6–2.4 mm` kalınlığında üçgen gusset ekle (tek orta gusset yerine çift yan gusset kesit atalet momentini dramatik biçimde artırır).
- **Kök Radyüsü:** İç `90°` köşede minimum **`R3.0 mm`** (ağır yükte `R5.0 mm`) radyüs kullan.

## 2. Boydan Civatalı (`Z`-Ön-Gerilmeli) Kırılmaz Kule / Mil Yatağı
- `Z` ekseni boyunca yükselmek zorunda olan bir kule/kol çekmeye veya yanal darbeye maruz kalıyorsa:
  - Kulenin ortasından tabana kadar `M3` (`Ø3.4 mm`) veya `M4` (`Ø4.5 mm`) tam boy delik aç,
  - Altta gömülü altıgen somun cebi, üstte `ISO 7089` pul yuvası bırak,
  - Boydan takılan metal civata sıkıldığında tüm katmanlar basınç altında kilitlenir ve **katman ayrılması ortadan kalkar**.

## 3. Arka Yüzden Çektirmeli (`Pull-Through`) Heat-Set Insert Yuvası
- Insert'ü hiçbir zaman çekme kuvvetinin doğrudan baktığı ön yüze yerleştirme!
- **Doğru Yöntem:** Insert'ü plastiğin **arka yüzünden** eriterek yerleştir; vida önden gelip plastiği geçirsin ve insert'ü plastiğe doğru çekerek sıkıştırsın. Böylece yük tek bir pirinç tırtıla değil tüm kule kesitine yayılır.

## 4. Burulma Önleyici `45° X-Rib` Şasi Tabanı
- Açık U-kesitli veya uzun tabanlı plakalar burulmada kolayca döner.
- Taban plakası içine **`45°` açılı çapraz `X-Rib` kafesi** (`rib_t = 0.65 * wall_t`, yükseklik `<= 5 * rib_t`) örerek desteksiz basılabilen yüksek burulma rijitliği elde et.

## 5. Yüksek Yüklü Rulman / Burç Yatağı
- Rulman çevresinde radyal et kalınlığı en az **`3.2–4.0 mm`** (`8–10` nozzle hattı) olmalıdır; `1.2 mm` ince halka rulmanı sıkarken çatlar.
- Rulman yuvasının bir tarafına iç bileziğe sürtmeyecek, yalnızca dış bileziğe dayanan **`1.0–1.5 mm` kalınlığında eksenel omuz (shoulder)** ekle.

## 6. Kırılan `Living Hinge` Yerine Gerçek M3 / Pim Mafsal (`Knuckle Hinge`)
- İnce tek-katmanlı plastik bükme menteşeleri (`living hinge`) `PLA` ve `PETG`'de hızla yorulup kopar (yalnızca `PP`/`TPU` ile sınırlıdır).
- `PLA/PETG/ABS/ASA` kutu ve kelepçelerde iki yarıyı birbirine **`Ø2.0–3.0 mm` paslanmaz pim** veya **`M3` tam dişsiz gövdeli (shoulder) vida + fiberli somun** ile mafsallandır (`fit_hinge = +0.40 mm` eksenel boşluk).
