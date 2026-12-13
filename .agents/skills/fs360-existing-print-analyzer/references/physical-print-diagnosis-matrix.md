# Basılmış Fiziksel Parça Teşhis ve CAD Düzeltme Matrisi

Fiziksel FDM baskıdan gelen ölçüm/kusur geri bildirimini doğrudan Fusion 360 `User Parameters` düzeltmesine veya slicer ayarına çevirir.

---

| # | Fiziksel Belirti | Muhtemel Kök Neden | Slicer / Yazıcı Tarafı mı, CAD Tarafı mı? | Fusion 360 Parametrik Düzeltme Formülü |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Dikey (`Z`) deliğe vida / mil / rulman girmiyor** | FDM kiriş etkisi ve köşe taşması deliği `0.15–0.30 mm` daraltır | **CAD** (veya Slicer *XY Hole Compensation*) | `yeni_CAD_cap = eski_CAD_cap + (hedef_cap - kumpas_olcumu)` (ör. CAD `Ø3.40`, ölçülen `Ø3.15`, hedef `Ø3.40` → yeni CAD `Ø3.65`); fark `hole_comp` parametresine yazılır. Referans: `M3` serbest geçiş `Ø3.40 mm`, rulman için `D + 0.15 mm`. |
| 2 | **Yatay (`X/Y`) delik üstten basık / elips** | Delik tepe kemeri yerçekimiyle sarkar | **CAD** | `Ø6.0 mm` ve üzeri yatay deliklerin tepe noktasına `45°` damla (teardrop) profili ver; küçük deliklerde dikey çapa `+0.25..0.35 mm` ekle. |
| 3 | **Kapak dudağı çok sıkı / hiç kapanmıyor** | `fit_slip` yetersiz veya dudak `Z` dibe vuruyor | **CAD** | `yeni_fit_slip = eski_fit_slip + 0.10 mm` (`PLA: 0.20->0.30`, `PETG/ABS: 0.25->0.35`); dudak ucunda `Z` boşluğunu `>= 0.25 mm` yap. |
| 4 | **Sadece taban katmanındaki geçme / delik dar** | İlk katman ezilmesi (elephant foot) | **Hibrit** (CAD + Z-offset) | `elephant_chamfer = 0.45..0.60 mm` (`45°`) taban kenar pahı ekle; Slicer'da *Elephant Foot Compensation: 0.15–0.20 mm* öner. |
| 5 | **Heat-set insert basarken kule çatladı / dışta iz çıktı** | Kule et kalınlığı ince veya destek kaburgası duvardan kalın | **CAD** | `boss_od >= 2 * insert_hole_d` (M3 için min `Ø8.0 mm`) ve `rib_t = 0.6 * wall_t` yap; giriş ağzına `0.5 mm x 45°` pah ekle. |
| 6 | **ABS/ASA köşeleri tabladan kalktı / çatladı** | Keskin 90° dış köşe termal gerilme topluyor | **Hibrit** (CAD + Kapalı Kabin) | Dış dikey köşeleri `corner_r >= 3.0–4.0 mm` yuvarla; Slicer'da `5–8 mm` brim veya köşe kulakçığı (mouse-ear) ekle. |
| 7 | **Snap-fit tırnak veya ince pim tabandan kırıldı** | Kuvvet `Z` katman ayrılması yönüne dik değil | **CAD** | Baskı yönünü esneme düzlemi `XY`'ye gelecek şekilde değiştir (veya ayrı takılan pim yap); tırnak köküne `R0.8–1.2 mm` iç radyüs ekle. |
| 8 | **USB-C / DC jak sokete tam oturmuyor** | Kablo fişinin plastik kalıbı kutu duvarına çarpıyor | **CAD** | Soket açıklığını metal ağız yerine fiş kalıbına göre `13.5 x 8.0 mm` genişlet veya dıştan `<= 1.6 mm` et kalacak şekilde kademeli cep aç. |
| 9 | **Destek altı yüzey çok pürüzlü / yapışmış** | Yatay çıkıntı `0°–40°` aralığında veya kör delik havada | **CAD** | Alt kenar radyüsünü `45°` paha çevir; ters vida kafası yuvalarına `1 * layer_h` (`0.20 mm`) sacrificial köprü zarı koy. |
| 10 | **Tüm parça genel olarak `%0.5–0.8` küçük** | ABS/ASA termal büzülmesi telafi edilmemiş | **Tek Nokta Seçimi** | Model nominal ise Slicer `Shrinkage Compensation` değerini `%100.6–100.7` yap (veya CAD `shrink_scale` kullan — ikisini birden yapma!). |
