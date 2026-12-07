---
name: fs360-qa-orient-export
description: >-
  Performs post-modeling quality assurance and production export in Fusion 360
  via MCP: runs interference checks against Reference_BOM, creates live
  SectionAnalyses cross-sections, captures multi-angle visual screenshots, and
  orients printable bodies onto Z=0 in an isolated Print_Plate_Export component
  to export 3MF, STL, and STEP files without disturbing the master assembly.
---

# Kesit Analizi, Kalite Kontrol ve Baskı Yönünde Export

Bu skill, parametrik tasarım bittikten sonra modelin hem mekanik doğruluğunu hem de FDM baskıya hazır dosya üretimini gerçekleştirir.

---

## 4 Aşamalı Doğrulama ve Dışa Aktarım Hattı

### Aşama 5.1 — Geometrik & Çakışma Denetimi (`analyzeInterference`)
[fusion_qa_and_section.py](./scripts/fusion_qa_and_section.py) şablonunu çalıştırarak:
1. Tüm basılacak bileşenler (`Reference_BOM` ve `Print_Plate_Export` hariç tüm gövdeler) ile `Reference_BOM` gövdeleri arasında `design.analyzeInterference(...)` çalıştır.
2. **Sıfır (`0`) çakışma** doğrulanmalıdır. Çakışma çıkarsa hangi iki gövde arasında ve kaç `mm³` olduğu raporlanır; tasarım düzeltilip tekrar test edilir.
3. Her basılacak gövdenin toplam dış boyutunu (`X x Y x Z mm`) yazıcı tabla sınırıyla karşılaştır ve timeline'daki tüm öğelerin sağlıklı (`HealthyFeatureHealthState`) olduğunu doğrula.

### Aşama 5.2 — Kesit (`SectionAnalyses`) ve Çok Açılı Görsel Denetim
1. Aynı script içinde (veya özel kesit düzlemleriyle) `rootComp.analyses.sectionAnalyses` kullanarak kritik montaj eksenlerinden (ör. PCB montaj kuleleri, konnektör penceresi, rulman/mil ekseni) geçen bir kesit analizi (`QA_Section_XZ` / `QA_Section_YZ`) oluştur.
2. `fusion_mcp_read` `{"queryType": "screenshot", "direction": "iso-top-right"}` ve dik kesit yönünden (`front` veya `right`) ekran görüntüsü al. Görüntüyü bizzat inceleyerek:
   - PCB altı lehim pini boşluğunu,
   - Kapak dudağı (lip & groove) oturma boşluğunu,
   - Insert/vida deliği derinliği ve duvar et kalınlığını,
   - Konnektör fiş açıklığını görsel olarak onayla.
3. Kesit analizini silmek yerine gizle (`section.isLightBulbOn = False`) — böylece kullanıcı Fusion 360 *Analysis* klasöründen istediği zaman tek tıkla açabilir.
4. Ardından tam modelin `iso-top-right`, `front` ve `top` ekran görüntülerini alarak dış yüzey, fil ayağı pahı ve köşe radyüslerini doğrula.

### Aşama 5.3 — Ana Montajı Bozmadan Baskı Yönüne Yatırma & Export
[fusion_orient_and_export.py](./scripts/fusion_orient_and_export.py) şablonunu uyarlayarak çalıştır:
1. **Ana Montajı Koruma Kuralı:** `Enclosure_Base`, `Enclosure_Lid` vb. ana montaj bileşenleri yerinde bırakılır.
2. Her basılacak gövde için `TemporaryBRepManager.get().copy(body)` ile geçici kopya oluşturulur.
3. Parça için planlanan baskı yüzeyi normali `-Z` (`(0, 0, -1)`) yönüne bakacak şekilde `Matrix3D.setToRotateTo(from_normal, (0,0,-1), fallback_axis)` ile döndürülür (`180°` dönüşlerde `fallback_axis = (1, 0, 0)` verilir).
4. Döndürülmüş kopyanın yeni `boundingBox` alt noktası `Z = 0` düzlemine oturtulur ve parçalar `X` ekseninde `+15 mm` boşlukla yan yana dizilir (`ABS/ASA` için doğrudan STL çekme telafisi istendiyse `Matrix3D` ile uniform `shrink_scale` uygulanır).
5. Yatırılmış kopyalar **`Print_Plate_Export`** adlı ayrı bir bileşen içine (`BaseFeature` olarak) yerleştirilir; her parça için ayrı:
   - `<Proje>_<Parca>_PRINT.stl` (`MeshRefinementHigh`)
   - `<Proje>_<Parca>_PRINT.3mf` (ve tüm tabla için `<Proje>_All_Plates_PRINT.3mf`)
   ve ana montaj için:
   - `<Proje>_Assembly.step`
   dışa aktarılır.
6. Dışa aktarım bitince `Print_Plate_Export` bileşeninin görünürlüğü kapatılır (`occ.isLightBulbOn = False`), böylece kullanıcının ekranında düzenli ana montaj görünümü kalır.
7. Son olarak `Print_Plate_Export` geçici açıkken `top` ekran görüntüsü alınıp tekrar gizlenerek baskı yönünün doğru yattığı doğrulanabilir.

---

## Doğrulama Notu
- Script içinde `try/except` kullanma; hata ayıklama şeffaf olmalıdır.
- Dışa aktarılan dosya yolları mutlaka kullanıcıya verilecek Faz 6 raporunda listelenmelidir.
