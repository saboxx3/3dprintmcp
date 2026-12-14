---
name: fs360-parametric-cad-builder
description: >-
  Builds parametric, multi-component 3D printable CAD assemblies in Autodesk
  Fusion 360 via the autodesk-fusion MCP server. Enforces Fusion's internal
  centimeter unit conversion, no-try-except script debugging, User Parameters,
  Reference_BOM ghost bodies, and incremental timeline-verified execution. Use in
  orchestrator Phase 4 after the user approved the dimension/design plan.
---

# Fusion 360 MCP Parametrik CAD Oluşturucu

Bu skill, onaylanan BOM ölçülerini ve FDM DfAM kurallarını `autodesk-fusion` MCP sunucusu üzerinden temiz, parametrik ve düzenlenebilir bir Fusion 360 modeline dönüştürür.

---

## Zorunlu MCP Ön Kontrolleri

Modelleme scripti göndermeden **önce** sırasıyla çağır:

1. **Açık Belge ve Aktif Komut Kontrolü:**
   - `call_mcp_tool` -> `ServerName: "autodesk-fusion"`, `ToolName: "fusion_mcp_read"`, `Arguments: {"queryType": "document", "operation": "open"}`
   - `call_mcp_tool` -> `ServerName: "autodesk-fusion"`, `ToolName: "fusion_mcp_read"`, `Arguments: {"queryType": "activeCommand"}`
   - Eğer aktif bir komut diyaloğu açıksa (`isDefaultCommand` false ise), değiştirici script çalışmaz; kullanıcıdan açık diyaloğu kapatmasını iste (yalnızca inceleme için `readOnly: true` kullanılabilir).
2. **API Dokümanı Doğrulaması:**
   - Emin olunmayan her Fusion sınıfı/metodu için tahmin yürütme; önce `fusion_mcp_read` `{"queryType": "apiDocumentation", "searchPattern": "<ClassOrMethod>"}` ile imzasını kontrol et.

---

## Kritik Fusion 360 Python Kuralları

### 1. Birim Kuralı (`1 cm = 10 mm`)
- Fusion 360 Python API dahili uzunluk birimi **her zaman santimetredir (`cm`)** — belgenin görüntü birimi `mm` ayarlı olsa bile!
- `Point3D.create(x_mm / 10.0, y_mm / 10.0, z_mm / 10.0)` veya `mm(x)` yardımcı fonksiyonunu kullan.
- Parametrik boyutları sketch ve extrude içine `adsk.core.ValueInput.createByString("wall_t")` veya `"pcb_len + 2 * fit_slip"` şeklinde bağla ki kullanıcı Fusion'da *Modify -> Change Parameters* açtığında tüm model canlı güncellensin!

### 2. Hata Yakalama Yasağı (NO `try/except`)
- `fusion_mcp_execute` (`featureType: "script"`) şeması gereği `def run(_context: str):` içinde **ASLA `try: ... except:` kullanma!**
- Hata yakalanırsa ajanın hatayı ve satır numarasını görmesi engellenir. Bunun yerine koruma kontrollerini `if obj is not None:` ve `hasattr(...)` ile yap; gerçek API hataları doğrudan çıksın.

### 3. Artımlı (Incremental) ve Atomik Script Stratejisi
Tek seferde dev bir script göndermek yerine tasarımı **4 temiz adımda** yürüt:
- **Adım 4.1 — Bootstrap & `User Parameters`:** [fusion_parametric_bootstrap.py](./scripts/fusion_parametric_bootstrap.py) şablonunu temel alarak tasarımın `ParametricDesignType` olduğunu doğrula, `User Parameters` tablosunu kur, ana bileşenleri oluştur. Yalnızca baştaki ayar bloğunu değiştir:
  - `MATERIAL` + `PRINTER_PROFILE`: `python -B "<SKILL_DIR>/../fs360-3dprint-orchestrator/scripts/printer_profile_memory.py" export-bootstrap --material <FILAMENT>` çıktısını **aynen yapıştır** (değerleri elle kopyalama). `fit_*`, `wall_t`, `corner_r`, `elephant_chamfer` ve `bed_x/y/z` buradan türetilir. `NOZZLE_MM` / `PRINTER_TIER` yalnızca profil yokken yedek olarak kullanılır; çıktıda `Yazici: yedek sabitler` görürsen profil yapıştırılmamış demektir.
  - `COMPONENTS`: Tasarım Onay Özeti'ndeki bileşen adlarıyla birebir (ör. braket için `["Reference_BOM", "Bracket_Main"]`).
  - `EXTRA_PARAMS`: Onay özetindeki BOM ölçüleri (kaynak yorumda).
  - `OVERWRITE_EXISTING = False` (varsayılan): Script tekrar çalıştırılınca teşhis sonrası ayarlanmış değerler korunur.
  - **Belge koruması:** Açık belge bu şablonla kurulmamış başka bir tasarım içeriyorsa script hiçbir şeyi değiştirmeden `DURDURULDU` hatası verir. Kullanıcıdan yeni boş belge açmasını iste; yalnızca mevcut belgeye eklemeyi açıkça isterse `ALLOW_NON_EMPTY_DOCUMENT = True` yap.
- **Adım 4.2 — `Reference_BOM` (Hayalet Referans Parçalar) + Ana Kabuk:**
  - Önce BOM'daki kart/motor/rulman/pil gibi gerçek parçaların basitleştirilmiş 3D zarf + konnektör + delik modellerini `Reference_BOM` bileşenine çiz (opaklığı `%35` yap veya farklı renk ver ki çakışma/hiza gözle görülsün; `Reference_BOM` dışa aktarımda baskı parçalarına karıştırılmaz).
  - Ardından `Enclosure_Base` ve varsa `Enclosure_Lid` ana gövde kabuklarını oluştur.
- **Adım 4.3 — Montaj Kuleleri, Delikler ve Port Pencereleri:**
  - Stand-off kuleleri, heat-set insert delikleri (`insert_len + 1.5 mm`), somun tuzakları, konnektör/kablo erişim pencereleri (`Cut`) ve kapak dudak (`Lip & Groove`) özelliklerini ekle.
- **Adım 4.4 — FDM Detayları (Pah, Fil Ayağı, Radyüs, Havalandırma):**
  - **Kural:** Tüm `Chamfer` (fil ayağı `0.45 mm x 45°`, desteksiz alt pahlar) ve `Fillet` (dış köşeler, iç gerilme azaltma) işlemlerini **timeline'ın en sonunda** uygula!

### 4. Her Adım Sonrası Sağlık ve Görsel Denetim
- Her script sonunda `design.timeline` içindeki tüm öğelerin `healthState == adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState` olduğunu yazdır.
- Bir adım bozulursa ya da beklenen geometriyi vermezse `fusion_mcp_update` (`{"featureType": "undo"}`) ile temiz şekilde geri al ve düzelt.
- Önemli aşamalarda `fusion_mcp_read` (`{"queryType": "screenshot", "direction": "iso-top-right"}`) ile görsel kontrol yap.
- **Kaydetme Yasağı:** Kullanıcı açıkça *"kaydet"* demedikçe `document: save` çağırma.
