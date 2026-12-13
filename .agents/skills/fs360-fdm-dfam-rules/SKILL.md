---
name: fs360-fdm-dfam-rules
description: >-
  Defines strict Design for Additive Manufacturing (DfAM) rules exclusively for
  FDM 3D printers (PLA, PETG, ABS, ASA). Covers build orientation, nozzle/layer
  quantization, 45-degree supportless geometry, horizontal/vertical hole
  compensation, elephant-foot chamfers, single-point shrinkage compensation, and
  FDM joinery recipes. Use in orchestrator Phase 3, or whenever choosing wall
  thickness, clearances, hole sizes, print orientation, snap-fits or inserts
  (Turkish: "tolerans", "boşluk", "duvar kalınlığı", "desteksiz", "geçme").
---

# FDM 3D Baskı Tasarım Kuralları (Yalnızca FDM: PLA, PETG, ABS, ASA)

Bu skill, Fusion 360'ta çizilecek her gövdenin **desteksiz veya minimum destekle**, ilk seferde doğru geçme toleransıyla ve katman ayrılması olmadan basılmasını garanti eder.

---

## 7 Altın FDM Mühendislik Kuralı

### 1. Baskı Yönü (`Z = 0` Tabla Yüzeyi) Öncelikli Modelleme
- Modellemeye başlamadan önce her parçanın **baskı tablasına oturacak düzlemini** belirle.
- Çekme, burulma ve esneme yükleri katman çizgilerine **paralel (`XY` düzleminde)** taşınmalıdır.
- **Snap-fit tırnaklar, ince sabitleme kulakları ve kanca klipsler asla `Z` ekseni boyunca ince kesit olarak basılmamalıdır**; aksi halde katmanlar arası ayrılma (delamination) ile hemen kırılır.

### 2. Nozzle ve Katman Yüksekliği Kuantizasyonu
- **Dikey duvar kalınlıkları (`wall_t`):** Nozzle çapının tam katı veya `perimeter` hesabına uygun seçilir.
  - `0.4 mm` nozzle için: `1.2 mm` (hafif kapak/yan duvar), **`1.6 mm` (standart gövde)**, `2.0–2.4 mm` (yük taşıyan braket).
  - *Not:* `1.0 mm` veya `1.5 mm` gibi `0.4 mm`'ye bölünmeyen duvarlar dilimleyicide boşluk (gap-fill) ve titreşim yaratır.
- **Yatay taban ve tavan kalınlıkları (`floor_t`, `roof_t`):** Katman yüksekliğinin (`layer_h`, varsayılan `0.20 mm`) en az `5–6` katı (`1.0–1.2 mm`) olmalıdır.

### 3. Desteksiz Geometri (Zero-Support First & 45° Kuralı)
- `45°`'den yatık çıkıntılardan (overhang) kaçın.
- **Alt kenar kuralı:** Baskı tablasına değen veya alttan havaya açılan kenarlarda **asla direkt `Fillet` (radyüs) kullanma!** Radyüs `0°` yatay teğetle başladığı için altı sarkar. Bunun yerine **45° `Chamfer` (pah)** kullan (istenirse pahın üst kenarına küçük radyüs atılabilir).
- Yatay uzun köprülemelerde (`bridge`) maksimum desteksiz açıklık malzemeye göre sınırlıdır ([material-tolerance-matrix.md](./references/material-tolerance-matrix.md)).

### 4. Havada Kalan Vida Kafaları İçin Sacrificial Köprü (Sacrificial Layer)
- Ters duran imbus/altıköşe kafa yuvalarında (büyük çaptan küçük vida deliğine geçiş havada kalıyorsa), doğrudan daire ortasında boşlukta başlangıç yapmak yerine iki kademe arasına **`1 * layer_h` (`0.20 mm`) tek katmanlı kurban köprü (sacrificial membrane)** ekle veya kademeli dikdörtgen köprü (`counterbore bridge`) geometrisi kur. Kullanıcı baskıdan sonra `0.20 mm` zarı matkap ucu veya tornavidayla tek dokunuşta deler; sonuç tertemiz çıkar.

### 5. Fil Ayağı (Elephant-Foot) ve Warping Koruması
- Tablaya oturan tüm dış çevre ve iç delik alt kenarlarına **`0.4–0.5 mm x 45°` pah** uygula. Böylece ilk katman ezilmesi dış çapı veya vida deliğini daraltmaz.
- `ABS` ve `ASA` tasarımlarında keskin 90° dış dikey köşeler tabla kalkmasını (warping) tetikler; dış köşelerde en az **`R2.5–R4.0 mm` dikey radyüs** (ve uzun düz duvarlarda gerekirse kaburga/kademe) kullan.

### 6. Dikey (`Z`) ve Yatay (`X/Y`) Delik Telafisi
- **Dikey (`Z`) delikler:** FDM nozzle yolu kiriş etkisiyle küçük delikleri `0.15–0.25 mm` daraltır.
- **Yatay (`X/Y`) delikler:** Delik tavanı düz veya sarkık çıktığı için düşey eksende daralır. `Ø6.0 mm` ve üzeri yatay deliklerde üst tepeye **`45°` damla (teardrop) profili** vererek mükemmel dairesel oturma sağla.

### 7. Tek-Noktadan Termal Çekme Telafisi (`ABS` / `ASA`)
- `ABS` ve `ASA` soğurken yaklaşık **`%0.6–%0.7`** çekme yapar. Çift ölçekleme hatasını önlemek için **yalnızca tek yöntem** uygulanır:
  - **Varsayılan:** Fusion 360 modeli nominal boyut + malzeme-özel geçme toleransıyla üretilir; raporda kullanıcıya dilimleyicide `Shrinkage Compensation: %100.6` açması söylenir.
  - **Kullanıcı isterse:** STL/3MF dışa aktarımında `shrink_scale = 1.006` uygulanır ve raporda *"Model çekme paylı üretilmiştir, Slicer'da tekrar ölçeklemeyin"* uyarısı kalın yazılır.

---

## Referans Dokümanlar

- Malzeme bazlı geçme toleransları ve sıcaklık limitleri: [material-tolerance-matrix.md](./references/material-tolerance-matrix.md) — `fusion_parametric_bootstrap.py` içindeki `MATERIAL_FITS_MM` tablosu bu matrisle aynıdır; birini değiştirirsen diğerini de güncelle.
- Heat-set insert, somun tuzağı, kapak dudağı, snap-fit ve havalandırma tarifleri: [fdm-joinery-and-features.md](./references/fdm-joinery-and-features.md)
- Genel yazıcı özellikleri (Tabla, Kabin, Sınıf, Nozzle) ve tolerans eşlemesi: [printer-general-profiles.md](./references/printer-general-profiles.md)
