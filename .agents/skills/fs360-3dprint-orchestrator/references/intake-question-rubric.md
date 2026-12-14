# Dinamik Soru Kapısı Rehberi (5–10 Soru Rubriği)

Ajan, Faz 1'de BOM ölçülerini araştırdıktan sonra kullanıcının ilk mesajını aşağıdaki **10 Kriterli Detay Tamlık Matrisi** ile değerlendirir. Amaç, kullanıcının zaten verdiği bilgileri tekrar sormadan, modelleme için kritik tüm boşlukları **5 ila 10 net soruyla** kapatmaktır.

---

## 1. Detay Tamlık Matrisi (10 Kriter)

Her kriter için kullanıcının mesajını kontrol et (`1 = Net verilmiş`, `0 = Eksik / Belirsiz`):

| # | Kriter | Ne Zaman `1` Sayılır? |
|---|---|---|
| 1 | **Proje Konsepti & Kullanım Senaryosu** | Parçanın/kutunun ne olduğu, nerede ve nasıl çalışacağı net anlatılmışsa. |
| 2 | **Tam BOM ve Net Varyantlar** | Malzeme listesi verilmiş ve tüm modüllerin tam modeli/pini/boyutu belirsiz değilse (`0` ise eksik ölçü de sorulur). |
| 3 | **Kritik Dış Kısıtlar / Sınır Ölçüleri** | Maksimum dış boyut, mevcut boşluk veya referans montaj ekseni verilmişse (ya da serbest olduğu söylenmişse). |
| 4 | **FDM Filament Malzemesi (ZORUNLU)** | `PLA`, `Tough PLA`, `PETG`, `ABS`, `ASA`, `TPU`, `CF` vb. açıkça yazılmışsa (`0` ise **MUTLAKA SORULUR**, asla varsayılamaz!). |
| 5 | **Yazıcı Profili (Hafıza Öncelikli)** | Hafızada (`printer_profile.json`) kayıt varsa **otomatik `1` sayılır ve tekrar sorulmaz!** Kayıt yoksa kullanıcı model/nozzle/tabla verdiğinde `1` sayılır (`0` ise **1 defalık sorulup hafızaya kaydedilir**). |
| 6 | **Birleştirme & Kapatma Yöntemi** | Heat-set insert, somun tuzağı, doğrudan vida, snap-fit veya tek parça gövde tercihi verilmişse. |
| 7 | **Port, Ekran, Buton & Kablo Çıkışları** | Hangi portların/ekranların dışa açık olacağı ve kabloların hangi yönden çıkacağı belirtilmişse. |
| 8 | **Çalışma Ortamı, Mekanik Yük & Süre** | İç/dış mekan, sıcaklık, titreşim, taşınacak yük (kg/N) ve yükün anlık mı sürekli statik mi (sünme/creep) olduğu belirtilmişse. |
| 9 | **Sabitleme / Montaj Yüzeyi** | Masaüstü ayak, duvar montajı, 2020/2040 profil, DIN ray, mıknatıs veya elde kullanım netse. |
| 10 | **Estetik, Soğutma & Ergonomi** | Havalandırma deliği, köşe pah/radyüs, kapak açılma yönü, kabartma/oyma yazı tercihi belirtilmişse. |

---

## 2. Puan -> Soru Sayısı Eşleme Kuralı

Toplam puan (`S = 0..10`) hesaplanır ve **soru sayısı tam olarak 5–10 aralığında** tutulur:

| Dolu Kriter (`S`) | İstek Detay Düzeyi | Sorulacak Soru Sayısı | Odak |
|---|---|---|---|
| `8 – 10` | **Çok Detaylı** | **5 soru** | İnce geçme/tolerans tercihi, kablo bükülme yönü, servis/sök-tak kolaylığı, baskı yüzeyi/estetik ve ABS/ASA varsa çekme telafi tercihi. |
| `5 – 7` | **Orta Detaylı** | **6 – 7 soru** | Eksik kalan 3–5 ana kriter + belirsiz BOM varyant doğrulamaları + kritik tolerans onayı. |
| `3 – 4` | **Az Detaylı** | **8 – 9 soru** | Eksik kriterlerin tamamı + BOM varyantları + filament/nozzle + montaj ve port yönleri. |
| `0 – 2` | **Çok Genel / Eksik** | **10 soru** | **1. soru mutlaka Proje Konsepti & Kullanımı** (belirtilmediyse) ve eksik BOM listesi olur; kalan 8–9 soru malzeme, yazıcı, birleştirme, erişim ve montaj kısıtlarını toplar. |

> **Altın Kural 1 (Soru Sayısı):** Soru sayısı hiçbir zaman 5'in altına düşmez, 10'un üstüne çıkmaz. Eksik kriter sayısı 5'ten azsa (ör. `S = 9`), kalan kontenjan **üretime ve montaja doğrudan etki eden derinleştirici mühendislik sorularıyla** 5'e tamamlanır.
> **Altın Kural 2 (Zorunlu Malzeme Sorusu):** Kriter #4 (`FDM Filament Malzemesi`) kullanıcı mesajında `0` ise, `S` puanı kaç olursa olsun **sorulacak 5–10 sorunun içinde mutlaka açıkça yer almak zorundadır** ("Hangi FDM malzemeyle baskı alacaksınız?"). Ajan asla varsayılan malzeme uydurarak devam edemez.
> **Altın Kural 3 (1 Defalık Yazıcı Modeli Hafızası):** Önce `printer_profile_memory.py get` kontrol edilir. Kayıt varsa yazıcı modeli tekrar sorulmaz (yalnızca tek satırda hatırlatılır). Kayıt yoksa yazıcı modeli 1 defalık sorulup kalıcı hafızaya kaydedilir.

---

## 3. Sunum Kuralları

1. Soruları **tek seferde** numaralı (`1..N`) ve kısa, net seçeneklerle sor (uygunsa çoktan seçmeli/önerilen varsayılanlı `ask_question` aracını veya numaralı markdown listeyi kullan; 5'ten fazla soruda iki kısa tur yerine kullanıcıya tek bir düzenli blok veya 2 grup halinde sunabilirsin ama toplam soru sayısı 5–10 kuralına uymalıdır).
2. **Faz 1 bulgularını paylaş:** Soruların üstünde kısaca hangi parçaların resmi ölçülerini bulduğunu ve **hangi parçaların ölçüsünün/varyantının belirsiz olduğunu** 2–3 satırda özetle.
3. Her sorunun yanında önerilen bir mühendislik varsayılanı belirt (örn. `Varsayılan öneri: PETG, 0.4 mm nozzle, 0.20 mm katman`).
4. **Cevaplardan sonra:** Doğrudan modellemeye geçme; Faz 3 planlamasını yapıp [design-approval-template.md](./design-approval-template.md) ile Tasarım Onay Özeti'ni sun. Modelleme kapısı orasıdır.

---

## 4. Kategori Bazlı Soru Şablonları (Gerekenleri Seç ve Uyarla)

- **Konsept (Sadece belirtilmediyse #1):** "Bu parçalarla tam olarak ne tasarlamak istiyorsunuz? (Örn. masaüstü akıllı sensör kutusu, 2020 profile takılan motor braketi, elde tutulan test aparatı; cihazın kullanım duruşu nasıl olacak?)"
- **Belirsiz BOM Varyantı / Resmi Ölçü:** "Listenizdeki `<Parça>` için piyasada birden fazla PCB/gövde varyantı var (örn. 30-pin vs 38-pin ESP32, M8 vs M11 DC jak). Elinizdeki tam üretici model kodunu/linkini veya kumpasla dış en×boy×delik ekseni ölçülerini paylaşabilir misiniz?"
- **FDM Filament & Ortam (BELİRTİLMEDİYSE MUTLAKA SOR):** "Hangi FDM malzemeyle/filamentle baskı alacaksınız (`PLA`, `PETG`, `ABS`, `ASA`, `CF` katkılı vb.)? Ayrıca parça yüksek ısı (motor/güneş/elektronik >50°C), dış mekan veya sürekli statik yük görecek mi?"
- **Mekanik Yük, Yön & Süre (Yük Taşıyan Parçalarda):** "Parça ne kadar yük taşıyacak (yaklaşık kg/N), yük hangi yönden gelecek ve bu yük kısa süreli mi yoksa sürekli statik / titreşimli mi (PLA sünme ve katman yönü hesabı için)?"
- **Yazıcı Modeli (YALNIZCA hafızada kayıt YOKSA — `exists: false`):** "Hangi 3D yazıcıyı kullanıyorsunuz (marka/model)? `0.4 mm` dışında bir nozzle kullanıyorsanız çapını da belirtin." (Tabla/kasa/sınıf modelden otomatik çıkarılır; tabla ölçüsünü ayrıca sorma. Kayıt varsa bu soru hiç sorulmaz, yalnızca tek satır hatırlatma yapılır.)
- **Katman Yüksekliği (yalnızca ince detay/yazı veya hızlı taslak söz konusuysa):** "Varsayılan `0.20 mm` katman uygun mu, yoksa ince detay için `0.12–0.16 mm` mi?"
- **Birleştirme & Sök-Tak:** "Kapak ve parça birleşiminde hangi yöntemi tercih edersiniz? (M3 pirinç heat-set insert, gömülü altıgen/kare somun tuzağı, doğrudan vida dişi veya desteksiz XY snap-fit klips)"
- **Port, Ekran & Kablo Çıkışı:** "Hangi portların/ekranların/butonların dışarıdan erişilebilir olması gerekiyor ve güç/veri kabloları kutunun hangi yüzünden (`arka`, `sağ`, `alt`) çıkmalı?"
- **Sabitleme & Dış Montaj:** "Tasarım nasıl sabitlenecek? (Masaüstü kaydırmaz ayak, duvar vida kulağı, 2020/2040 sigma profil, DIN ray, VESA veya mıknatıs yuvası)"
- **Geçme Toleransı Karakteri:** "Kutu kapağı ve parça yuvaları için geçme sıkılığı nasıl olsun? (Sıkı/sıfıra yakın press-fit, standart rahat montaj `+0.20–0.25 mm`, yoksa kolay sökülen gevşek geçme mi?)"
- **Soğutma, Sızdırmazlık & Estetik:** "Yan/üst yüzeylerde pasif havalandırma panjuru (`45° desteksiz`), özel köşe radyüsü veya kapakta kabartma/oyma yazı/logo ister misiniz?"
- **ABS/ASA Çekme Payı (Sadece ABS/ASA seçildiyse):** "ABS/ASA'nın `%0.6–0.7` termal çekme telafisini dilimleyicide (Slicer `Shrinkage/Scale %100.6`) mi vereceksiniz, yoksa dışa aktarılan STL/3MF dosyasına doğrudan gömelim mi?"
