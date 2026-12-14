---
name: fs360-qa-orient-export
description: >-
  Performs post-modeling quality assurance and production export in Fusion 360
  via MCP: runs interference checks against Reference_BOM, creates live
  SectionAnalyses cross-sections, captures multi-angle visual screenshots, and
  orients printable bodies onto Z=0 in an isolated Print_Plate_Export component
  to export 3MF, STL, and STEP files without disturbing the master assembly.
  Use in orchestrator Phase 5 or whenever the user asks to check fit, take a
  section, or export print files (Turkish: "çakışma kontrolü", "kesit al",
  "STL/3MF çıkar", "baskı yönüne yatır").
---

# Kesit Analizi, Kalite Kontrol ve Baskı Yönünde Export

Bu skill, parametrik tasarım bittikten sonra modelin hem mekanik doğruluğunu hem de FDM baskıya hazır dosya üretimini gerçekleştirir.

---

## 4 Aşamalı Doğrulama ve Dışa Aktarım Hattı

### Aşama 5.1 — Geometrik & Çakışma Denetimi (`analyzeInterference`)
[fusion_qa_and_section.py](./scripts/fusion_qa_and_section.py) şablonunu çalıştırarak:
1. Tüm basılacak gövdeler ile `Reference_BOM` gövdeleri (iç içe alt bileşenler dahil) arasında `design.analyzeInterference(...)` çalıştır. `Original_Reference`, `Print_Plate_Export`, `Test_Coupons_Export`, `Remix_Output_Export` ve `Maker_FDM_Fit_Gauge` otomatik hariç tutulur.
2. **Sıfır (`0`) çakışma** doğrulanmalıdır. Çakışma çıkarsa hangi iki gövde arasında ve kaç `mm³` olduğu raporlanır; tasarım düzeltilip tekrar test edilir.
3. `BED_SIZE_MM` ile her gövdenin herhangi bir yönde tablaya sığıp sığmadığını ve timeline sağlığını kontrol et. Son satırdaki **`QA VERDICT: PASS|FAIL`** özetini oku; `FAIL` ise export'a geçme.

### Aşama 5.2 — Kesit (`SectionAnalyses`) ve Çok Açılı Görsel Denetim
1. Aynı script `SECTION_PLANES` listesindeki her düzlemden (`("QA_Section_XZ", "XZ", ofset_mm)` biçiminde) kesit oluşturur. Ofsetleri kritik montaj eksenlerinden (PCB kuleleri, konnektör penceresi, rulman/mil ekseni) geçecek şekilde ayarla.
2. `fusion_mcp_read` `{"queryType": "screenshot", "direction": "iso-top-right"}` ve dik kesit yönünden (`front` veya `right`) ekran görüntüsü al. Görüntüyü bizzat inceleyerek:
   - PCB altı lehim pini boşluğunu,
   - Kapak dudağı (lip & groove) oturma boşluğunu,
   - Insert/vida deliği derinliği ve duvar et kalınlığını,
   - Konnektör fiş açıklığını görsel olarak onayla.
3. Kesit analizini silmek yerine gizle — böylece kullanıcı Fusion 360 *Analysis* klasöründen istediği zaman tek tıkla açabilir. QA scriptini (pahalı çakışma analizi) tekrar çalıştırma; şu kısa script yeterlidir:
   ```python
   import adsk.core, adsk.fusion
   def run(_context: str):
       d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
       secs = d.rootComponent.analyses.sectionAnalyses
       for i in range(secs.count):
           if secs.item(i).name.startswith("QA_Section"):
               secs.item(i).isLightBulbOn = False
   ```
4. Ardından tam modelin `iso-top-right`, `front` ve `top` ekran görüntülerini alarak dış yüzey, fil ayağı pahı ve köşe radyüslerini doğrula.

### Aşama 5.3 — Ana Montajı Bozmadan Baskı Yönüne Yatırma & Export
[fusion_orient_and_export.py](./scripts/fusion_orient_and_export.py) şablonunu uyarlayarak çalıştır:
1. **Ana Montajı Koruma Kuralı:** `Enclosure_Base`, `Enclosure_Lid` vb. ana montaj bileşenleri yerinde bırakılır. Eski `Print_Plate_Export` STEP alınmadan **önce** silinir (STEP'e eski tabla kopyaları girmez). Gizli gövdeler (`SKIP_HIDDEN_BODIES = True`) baskıya gönderilmez.
2. Her basılacak gövde için `TemporaryBRepManager.get().copy(body)` ile geçici kopya oluşturulur.
3. Parça için planlanan baskı yüzeyi normali `-Z` (`(0, 0, -1)`) yönüne bakacak şekilde `Matrix3D.setToRotateTo(from_normal, (0,0,-1), fallback_axis)` ile döndürülür (`180°` dönüşlerde `fallback_axis = (1, 0, 0)` verilir).
4. Döndürülmüş kopyanın yeni `boundingBox` alt noktası `Z = 0` düzlemine oturtulur ve parçalar `X` ekseninde `+15 mm` boşlukla yan yana dizilir (`ABS/ASA` için doğrudan STL çekme telafisi istendiyse `Matrix3D` ile uniform `SHRINK_SCALE` uygulanır). Baskı yönündeki gerçek boyut `BED_SIZE_MM` ile tekrar kontrol edilir; sığmayan parça `[KRITIK]` olarak raporlanır.
5. Yatırılmış kopyalar **`Print_Plate_Export`** adlı ayrı bir bileşen içine (`BaseFeature` olarak) yerleştirilir; her parça için ayrı:
   - `<Proje>_<Parca>_PRINT.stl` (`MeshRefinementHigh`)
   - `<Proje>_<Parca>_PRINT.3mf` (ve tüm tabla için `<Proje>_All_Plates_PRINT.3mf`)
   ve ana montaj için:
   - `<Proje>_Assembly.step`
   dışa aktarılır.
6. Dışa aktarım bitince `Print_Plate_Export` bileşeninin görünürlüğü kapatılır (`occ.isLightBulbOn = False`), böylece kullanıcının ekranında düzenli ana montaj görünümü kalır.
7. Son olarak `Print_Plate_Export` geçici açıkken `top` ekran görüntüsü alınıp tekrar gizlenerek baskı yönünün doğru yattığı doğrulanabilir.

### Aşama 5.4 — Diskteki STL'nin Bağımsız Son Denetimi (HARD GATE)
Fusion içi QA, export'tan sonra dosyada oluşabilecek hataları (açık mesh, ters normal, yanlış yön/tabla taşması) görmez. Her `*_PRINT.stl` için MCP çağrısı gerektirmeyen CLI'ı çalıştır:
`python -B "<SKILL_DIR>/../fs360-existing-print-analyzer/scripts/stl_mesh_audit.py" <dosya_PRINT.stl> --material <FILAMENT> --bed <X Y Z> --json`
- `verdict: FAIL` → dosyayı teslim etme; `critical` listesindeki nedeni düzelt, yeniden export et.
- `bed_area_mm2` çok düşükse baskı yönü yanlış yatmıştır (`PART_DOWN_NORMALS` kontrol).
- `mass_g_estimate` ve `overhang_area_mm2` değerlerini Faz 6 raporuna aktar.

---

## Doğrulama Notu
- Script içinde `try/except` kullanma; hata ayıklama şeffaf olmalıdır.
- Dışa aktarılan dosya yolları mutlaka kullanıcıya verilecek Faz 6 raporunda listelenmelidir.
