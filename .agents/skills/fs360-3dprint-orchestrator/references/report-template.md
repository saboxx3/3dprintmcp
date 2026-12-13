# Teslimat Raporu Şablonu (Faz 6)

Fusion 360 modellemesi, kesit/çakışma kontrolü ve baskı yönü dışa aktarımı tamamlandığında kullanıcıya aşağıdaki yapıyı kullanarak eksiksiz bir Türkçe mühendislik raporu sun. Rapor içinde yalnızca gerçekten doğrulanmış ölçüleri, araç çıktılarını ve dosya yollarını yaz; tahmin veya doğrulanmamış bilgi ekleme.

---

```markdown
## 1. Proje ve FDM Baskı Profili Özeti
- **Proje Konsepti:** <Kısa açıklama>
- **Aktif Yazıcı Profili (Hafıza):** `<Örn. Bambu Lab P1S | 256x256x256 mm | Kapalı Kabin | Modern Kalibreli>`
- **Hedef Filament:** <PLA / PETG / ABS / ASA>
- **Nozzle / Katman:** <örn. 0.4 mm nozzle / 0.20 mm layer height>
- **Termal Çekme Stratejisi:** <PLA/PETG için yok | ABS/ASA için: Model nominal basıldı (Slicer'da %100.6 ölçekleyin) VEYA STL içine %X çekme telafisi gömüldü — Slicer'da tekrar ölçeklemeyin!>
- **Anahtar Toleranslar:** Kayar geçme `<X mm>`, Sıkı geçme `<Y mm>`, Serbest vida deliği `<Z mm>`

## 2. BOM ve Resmi Ölçü Kaynakçası
| Parça | Adet | Kritik Ölçüler (mm) | Uygulanan Boşluk (mm) | Resmi Kaynak / Standart |
| :--- | :---: | :--- | :--- | :--- |
| `<Örn. Raspberry Pi 4B>` | 1 | `85.0 x 56.0`, delik `58.0 x 49.0 (Ø2.7)` | `+0.30 mm` çevre, `+1.5 mm` alt pay | `datasheets.raspberrypi.com` (Resmi Mekanik Çizim) |
| `<Örn. M3x4x5 Heat-Set Insert>` | 4 | Delik `Ø4.0 mm`, derinlik `6.5 mm` | Kule dış çap `Ø8.0 mm` | `standard-maker-hardware.md` (Ruthex/CNC Kitchen) |

## 3. Fusion 360 Anahtar `User Parameters`
| Parametre | İfade / Değer | Açıklama |
| :--- | :--- | :--- |
| `wall_t` | `... mm` | Nozzle katı duvar kalınlığı |
| `floor_t` | `... mm` | Katman yüksekliği katı taban/tavan kalınlığı |
| `fit_slip` | `... mm` | Kapak/PCB kayar geçme boşluğu |

## 4. Kalite Kontrol ve Kesit Analizi Doğrulaması
- **Çakışma Testi (`analyzeInterference`):** `<0 çakışma doğrulandı / çözülen çakışma özeti>`
- **Kesit Analizi (`SectionAnalyses`):** `<Örn. XZ ve YZ kesitlerinde PCB alt lehim boşluğu, konnektör pencere hizası ve insert kule et kalınlığı doğrulandı.>`
- **Görsel Kontrol Açıları:** `<iso-top-right, front, top, kesit görünümleri>`

## 4.5. Yapısal Mukavemet ve Dayanıklılık Doğrulaması
- **Malzeme, Yük Rejimi & Sünme (Creep) Kontrolü:** `<Seçilen filamentin yük/sıcaklık/sünme uygunluğu>`
- **Yük Akışı & Baskı Yönü:** `<Ana eğilme/çekme yüklerinin XY sürekli duvar hatlarında karşılandığı veya boydan civata/omurga ile kilitlendiği doğrulaması>`
- **Yapısal Detaylar:** `<Çevre duvar sayısı (perimeter), iç köşe radyüsleri (R >= 1.5 mm), gusset/kaburga ve e >= 2.0*d delik kenar mesafesi / pul yuvaları>`
- **Hesaplanan Emniyet Katsayısı (`SF`):** `<Varsa test_structural_calc.py veya fusion_structural_reinforcer_audit.py sonucu>`

## 5. Parça Bazlı Baskı Yönü ve Slicer Talimatları
| Parça | Tabla Yönü (`Z=0` Yüzeyi) | Duvar / Üst-Alt | Dolgu | Destek |
| :--- | :--- | :--- | :--- | :--- |
| `<Enclosure_Base>` | `<Dış taban düzlemi tablaya>` | `<4 duvar / 5 üst-alt>` | `<20% Gyroid>` | `<Yok (Desteksiz)>` |
| `<Enclosure_Lid>` | `<Üst dış yüzey ters olarak tablaya>` | `<4 duvar / 5 üst-alt>` | `<20% Gyroid>` | `<Yok (Desteksiz)>` |

## 5.5. Test Baskısı (Doğrulama Kuponu — Önerilen)
- **Üretilen Test Kuponu:** `<Örn. Corner_Fit_Base_TEST.3mf / PCB_Footprint_TEST.3mf veya Maker_FDM_Fit_Gauge.3mf>`
- **Tahmini Test Süresi / Gramajı:** `<~12 dk / ~6 g>`
- **Kontrol Kriteri:** `<Tam baskıya geçmeden önce vida/insert oturması ve kapak geçme sıkılığı bu kupon üzerinde doğrulanmalıdır.>`

## 5.6. Remix Özeti & Lisans Notu (Yalnızca Hazır Model Remixlendiyse)
- **Kaynak Model & Orijinal Boyut:** `<Dosya / URL — Orijinal X x Y x Z mm>`
- **Yapılan Remix Değişiklikleri:** `<Örn. Eski Micro-USB kapatıldı -> USB-C 13.5x8.0 mm açıldı; alta 2020 sigma tırnağı aşılandı / X ekseninde deliksiz +15 mm uzatıldı.>`
- **Lisans / Atıf Uyarısı:** `<Varsa Creative Commons atıf gereksinimi veya ND kısıtı notu>`

## 6. Dışa Aktarılan Üretim Dosyaları
- **Baskı Dosyaları (Baskı Yönüne Yatırılmış):**
  - `<Tam dosya yolu .3mf>`
  - `<Tam dosya yolu .stl>`
- **Parametrik CAD Değişimi (STEP):**
  - `<Tam dosya yolu .step>`

> **Fusion 360 Belgesi:** Değişiklikleri Fusion 360 bulut/yerel projenize kaydetmemi ister misiniz? (Onayınız olmadan otomatik `save` çalıştırılmamıştır.)
```
