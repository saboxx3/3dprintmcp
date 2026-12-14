---
name: fs360-existing-print-analyzer
description: >-
  Audits existing Fusion 360 models, imported STEP/STL meshes, or already
  3D-printed physical parts for FDM printability and dimensional fit. Inspects
  overhangs (>45 deg), unsupported bridges, bed contact area, uncompensated
  nominal metric holes, zero-clearance contacts, and translates caliper
  measurements or print defects into User Parameter updates. Use when the user
  asks to check/audit an existing design or STL, or reports a failed print (Turkish:
  "modelimi kontrol et", "basılır mı", "kapak girmedi", "delik dar", "köşe kalktı",
  "vida tutmadı").
---

# Mevcut Baskı ve Model Analiz Skill'i (FDM)

Bu skill iki senaryoda devreye girer:
1. **Akış A — Baskı Öncesi Mevcut Model / İçe Aktarılmış Parça Denetimi:** Kullanıcının Fusion 360'ta zaten açık olan tasarımını veya içe aktardığı `.step` / `.stl` dosyasını basmadan önce FDM üretilebilirlik ve tolerans risklerine karşı tarar.
2. **Akış B — Basılmış Fiziksel Parça (Post-Print) Teşhisi:** Kullanıcının hâlihazırda 3D yazıcıdan çıkardığı parçadaki ölçü sapmasını (kumpas ölçüsü), geçme sorununu veya baskı kusurunu analiz edip CAD `User Parameters` düzeltmesine ve gerekirse hızlı test kuponuna dönüştürür.

---

## Akış A — Açık Fusion 360 / İçe Aktarılmış Model Analizi

> **ZORUNLU MALZEME KONTROLÜ:** Kullanıcı analiz istediği model için hangi FDM filamentle (`PLA`, `PETG`, `ABS`, `ASA` vb.) baskı alacağını belirtmediyse, analizi veya tolerans/mukavemet tavsiyesini kesinleştirmeden önce **mutlaka hangi malzemeyle basacağını sor**.

1. **Salt-Okunur Denetim Scriptini Çalıştır:**
   - [fusion_existing_model_analyzer.py](./scripts/fusion_existing_model_analyzer.py) ve yük taşıyan parçalarda `../fs360-structural-strength-design/scripts/fusion_structural_reinforcer_audit.py` scriptlerini `fusion_mcp_execute` (`featureType: "script"`, `readOnly: true`) ile çalıştır.
   - Bu script açık tasarımın hiçbir yerini değiştirmez ve şunları `mm` cinsinden raporlar:
     - Katı/yüzey/mesh durumu, dış zarf (`X x Y x Z mm`), hacim ve tahmini filament gramajı,
     - `Z_min` tabla temas alanı (`mm²`) ve taban `45°` fil ayağı pahı durumu,
     - `>45°` çıkıntılar (`overhang`) ve yatay köprü (`bridge`) yüzeyleri,
     - Eğri yüzeylerde tek nokta yerine parametrik ızgara örneklemesiyle hesaplanan `>45°` çıkıntı oranı,
     - Dikey (`Z`) ve yatay (`X/Y`) iç silindirik delikler — telafisiz ham metrik çap uyarısı (ör. `Ø3.00 mm` yerine `Ø3.40 mm` gerekir) ve `> Ø6 mm` yatay deliklerde damla (teardrop) profili uyarısı,
     - Çoklu gövdelerde hem hacimsel çakışma hem de `0.00 mm` sıfır-boşluklu temas yüzeyi uyarısı.
   - `Reference_BOM` (alt bileşenleri dahil) referans olarak, `Original_Reference` / export / test bileşenleri ise hiç analiz edilmez.
2. **Çok Açılı Görsel Denetim:**
   - `fusion_mcp_read` (`{"queryType": "screenshot", "direction": "iso-top-right"}`, `front`, `bottom`) ile alt çıkıntıları ve tabla temasını gözle teyit et.
3. **3 Seviyeli Analiz Raporu Sun:**
   - **KRİTİK (Baskıda Başarısız Olur / Parça Girmez):** Açık mesh/surface, `0 mm²` veya çok dar tabla teması, sıfır-boşluklu geçme (`0.00 mm`), telafisiz ham delik veya desteksiz asılı ada.
   - **UYARI (Destek / Tolerans Riski):** `>45°` çıkıntı alanları, fil ayağı pahı eksikliği, `> Ø6 mm` yatay dairesel delik, `PLA` ile yüksek ısı riski.
   - **BİLGİ (Üretim Özeti):** Dış boyut, hacim, yaklaşık gramaj ve önerilen tabla yönü.

> **Fusion 360 açık değilse veya yalnızca `.stl` varsa (ilk tercih — MCP çağrısı gerektirmez):** [stl_mesh_audit.py](./scripts/stl_mesh_audit.py) CLI aracını çalıştır:
> `python -B "<SKILL_DIR>/scripts/stl_mesh_audit.py" <dosya.stl> --material <FILAMENT> --bed <X Y Z> --json`
> (`--bed` değerini `printer_profile_memory.py get` → `bed_xyz_mm` alanından al.) Çıktıdaki `critical` listesi doğrudan **KRİTİK**, `warnings` listesi **UYARI** seviyesine eşlenir; `verdict` = `PASS | WARN | FAIL`, çıkış kodu `2` = kritik bulgu. Denetlenenler: su geçirmezlik (açık / manifold dışı kenar), ters normal, birim anomalisi (inch/metre), kopuk gövde, tabla sığma, tabla teması, `>45°` çıkıntı/köprü alanı ve kabuk+doluluk tabanlı gramaj.

---

## Akış B — Basılmış Fiziksel Parça (Post-Print) Teşhisi

Kullanıcı *"baskıyı aldım ama kapak girmedi / delik dar / köşe kalktı / vida tutmadı"* dediğinde:

1. **Eksikse 3 Temel Veriyi Sor:**
   - Hangi filament, nozzle ve katman yüksekliğiyle basıldı?
   - Parça tablaya hangi yüzeyiyle oturtularak basıldı?
   - Kumpasla ölçülen gerçek değer vs beklenen nominal değer nedir (veya sorun tam olarak neresinde)?
2. **Kök Neden Ayrımı ([physical-print-diagnosis-matrix.md](./references/physical-print-diagnosis-matrix.md)):**
   - Sorunun **yazıcı/slicer kalibrasyonu** mu (ör. aşırı akış / flow, yüksek ilk katman ezilmesi, yatak yapışması) yoksa **CAD tasarım/tolerans hatası** mı olduğunu net ayır.
3. **Parametrik CAD Düzeltmesi ve 15 Dakikalık Doğrulama:**
   - Açık Fusion 360 modelindeki ilgili `User Parameters` (`fit_slip`, `hole_comp`, `elephant_chamfer`, `wall_t` vb.) güncellenir ve `fs360-qa-orient-export` ile kesit tekrar doğrulanır.
   - Parametre güncellemesi için tüm modeli yeniden kurma; tek satırlık script yeterlidir: `design.userParameters.itemByName("fit_slip").expression = "0.30 mm"`. Bootstrap scripti varsayılan olarak mevcut değerleri ezmez (`OVERWRITE_EXISTING = False`).
   - Kullanıcının tüm modeli tekrar basıp saatler kaybetmemesi için `fs360-test-print-generator` skill'i ile **sadece düzeltilen bölgeden 10–15 dakikalık kesit test kuponu** üretilmesi önerilir.
