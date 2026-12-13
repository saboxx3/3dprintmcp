---
name: fs360-model-remixer
description: >-
  Remixes and adapts existing 3D models (STL, 3MF, OBJ, STEP) in Autodesk Fusion
  360 via MCP for FDM 3D printing. Handles unit detection, Original_Reference
  backup, triangle-count-aware mesh-to-BRep conversion, hole-preserving
  split-stretch-join resizing, mount grafting (2020 extrusion, VESA, Skadis,
  keyhole, GoPro, magnets), port/insert swaps, and alignment-dowel splitting.
  Use when the user has a ready-made/downloaded model to modify (Turkish: "remix",
  "indirdiğim STL", "uzat", "tablaya sığmıyor", "böl", "montaj ayağı ekle",
  "USB-C'ye çevir").
---

# Hazır Model Remixleme Skill'i (`STL / 3MF / OBJ / STEP`)

Bu skill, kullanıcının elindeki veya internetten indirdiği hazır bir 3D modeli Fusion 360'ta sıfırdan çizmek yerine **orijinal geometrisini koruyarak** FDM baskıya uygun biçimde uyarlamasını (remixlemesini) sağlar.

---

## 6 Adımlı Zorunlu Remix Protokolü

### Adım 1 — İçe Aktarma, Birim Kontrolü & `Original_Reference` Yedeği
1. [fusion_remix_import_and_prep.py](./scripts/fusion_remix_import_and_prep.py) şablonunu uyarlayarak dosyayı içe aktar (ya da sahnede zaten açık olan gövdeyi seç):
   - `.step` / `.stp` -> doğrudan temiz `BRepBody` (`importManager`).
   - `.stl` / `.3mf` / `.obj` -> `MeshBody` (`meshBodies.add`).
   - STL/OBJ biriminin `mm` olmadığı biliniyorsa `MESH_UNITS` (`"in"`, `"cm"`, `"m"`) ayarla. `Remix_Workspace` doluysa script ikinci kez içe aktarmayı reddeder (kopya gövde oluşmasın diye).
   - Çok gövdeli dosyalarda tüm gövdeler **tek blok halinde** hizalanır; göreli konumlar korunur.
2. **Birim Anomalisi Kontrolü:** İçe aktarılan gövde boyutunu `mm` cinsinden ölç. En büyük boyut `< 5.0 mm` ise muhtemelen `inch` veya `metre` biriminden kaynaklı `25.4x` / `1000x` küçülme vardır; `> 1000 mm` ise ters birim uyuşmazlığı vardır. Kullanıcıdan teyit almadan körlemesine devam etme.
3. **Yedek Kuralı:** Orijinal gövdeyi daima gizli **`Original_Reference`** bileşeninde sakla; tüm kesme/ekleme işlemlerini `Remix_Workspace` kopyası üzerinde yürüt.

### Adım 2 — Üçgen Sayısına Göre Mesh -> BRep Dönüşümü & Hizalama
1. Çalışma kopyasını `Z = 0` tabanına ve `(X=0, Y=0)` merkezine oturt; ölçülen `remix_orig_x`, `remix_orig_y`, `remix_orig_z` değerlerini `User Parameters` tablosuna yaz.
2. Eğer kaynak bir `MeshBody` ise üçgen sayısını denetle:
   - **`<= 20,000` üçgen (Mekanik parça):** `meshConvertFeatures` (`FacetedMeshConvertMethodType`; lisans uygunsa `Prismatic`) ile katı BRep'e çevir (canlı oturumda `fusion_mcp_read` `apiDocumentation` ile `MeshConvertFeature` imzasını teyit et).
   - **`> 20,000` üçgen (Yoğun / Organik mesh):** Fusion'ı dondurmamak için önce `meshReduceFeatures` ile basitleştir veya orijinal mesh'e hiç dokunmadan yeni eklenecek montaj ayağı/adaptör `BRepBody` gövdelerini tam temas/geçme ekseninde ayrı çizip çok gövdeli `.3mf` olarak birleştir.

### Adım 3 — Yeni Donanım Ölçüsü & Hedefli Remix Soruları (HARD GATE)
1. Modele yeni bir parça/soket/vida eklenecekse (ör. `Micro-USB -> USB-C`, `2020 profil ayağı`, `M3 insert`) resmi ölçüyü `fs360-bom-datasheet-resolver` ile çek.
2. Kullanıcıya yalnızca eksik remix kararlarını (genelde 3–5 net soru) sor ve onay al:
   - **Hangi FDM malzemeyle (`PLA`, `PETG`, `ABS`, `ASA` vb.) baskı alacaksınız?** *(Kullanıcı ilk mesajda belirtmediyse MUTLAKA sor; geçme boşlukları ve yük mukavemeti buna bağlıdır!)*
   - Değişiklik hangi yüzeye/eksende yapılacak (`ön/arka/alt/üst`), eski delik/logo kapatılacak mı?
   - Parça uzatılacaksa veya daraltılacaksa hangi vida/delik eksenleri **sabit kalmalı**?
   - Eklenti parça tek gövde (`Union`) mi olacak, yoksa sökülebilir kızak/vida bağlantılı mı?
   - **Lisans Kontrolü:** Model Creative Commons `ND` (NoDerivatives / Türev Yasak) veya ticari kısıt içeriyor mu? (Yalnızca kişisel kullanım vs paylaşım uyarısı.)

### Adım 4 — 6 Temel Parametrik Remix Operasyonu
[remix-operations-catalog.md](./references/remix-operations-catalog.md) içindeki doğrulanmış ölçülerle ilgili operasyonu uygula:
1. **Defeature / Plug & Patch** (eski delik/logo/pencere kapatma),
2. **Split-Stretch-Join** (delikleri elipsleştirmeden boy uzatma/kısaltma — *asla non-uniform scale kullanma!*),
3. **Mount Grafting** (`2020` profil, `Keyhole`, `VESA`, `IKEA Skadis`, `GoPro`, mıknatıs cebi),
4. **Hardware & Port Swap** (`Micro-USB -> USB-C`, plastik delik -> `M3 Heat-Set Insert`),
5. **Split-to-Fit with Dowels** (tablaya sığmayan büyük modeli `Ø4.0 mm` düz-tabanlı pimlerle bölme),
6. **Emboss / Deboss & 45° Havalandırma**.

Bu işlemler için [fusion_remix_split_and_dowel.py](./scripts/fusion_remix_split_and_dowel.py) şablonunu kullan:
- `SPLIT_WITH_DOWELS`: Yarılar varsayılan olarak **kesim yüzü tablaya** yatırılır (`CUT_FACE_DOWN = True`). Script her pim yuvasının gövde içinde kaldığını hacimle doğrular; `DOWEL CHECK: KONUMLARI DUZELTIN` çıkarsa `DOWEL_POSITIONS_MM` ile pimleri kesitin et kalınlığı yüksek bölgelerine elle yerleştir.
- `STRETCH_MIDDLE`: `SPLIT_POS_MM` düzlemi çevresindeki `STRETCH_SLICE_MM` dilimin profili sabit olmalıdır (delik/soket/pah yok); dolgu ikiye katlama yöntemiyle `log2(uzatma / dilim)` boolean ile kurulur.

### Adım 5 — FDM Denetimi + Sadece Remix Bölgesinden Test Kuponu
1. Remix sonrası modeli `fs360-existing-print-analyzer` ile (`>45°` çıkıntı, yatay/dikey delik telafisi, sıfır-boşluklu temas) denetle.
2. Orijinal model büyükse, tüm parçayı tekrar basmadan `fs360-test-print-generator` ile **yalnızca remixlenen yeni yuva/bağlantı bölgesinden 10–15 dakikalık test kuponu** çıkar.
3. Ardından `fs360-qa-orient-export` ile kesit (`SectionAnalyses`) + baskı yönünde `.stl` / `.3mf` / `.step` dışa aktar.

### Adım 6 — Remix Değişiklik & Lisans Raporu
Teslimat raporunda orijinal vs yeni dış boyutları, kapatılan/eklenen özellikleri, uygulanan FDM toleranslarını ve varsa kaynak model atıf/CC lisans bilgisini özetle.
