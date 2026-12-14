# Tasarım Onay Özeti Şablonu (Faz 3 Sonu — Modelleme Öncesi HARD GATE)

Kullanıcı soruları yanıtladıktan ve Faz 3 DfAM/mukavemet planlaması yapıldıktan **sonra**, modellemeye başlamadan önce bu şablonu birebir doldurup kullanıcıya sun. Kullanıcı açıkça onaylamadan (`"onay"`, `"devam"`, `"tamam"` vb.) `fusion_mcp_execute` ile hiçbir değiştirici script çalıştırma.

**Kurallar:**
- Her değerin yanına kaynağını yaz: `[kullanıcı]`, `[datasheet: <URL>]`, `[standart tablo]`, `[profil]`, `[varsayılan]`, `[hesap]`.
- `DOĞRULANAMADI` durumunda kalan tek bir ölçü bile varsa özeti sunma; önce o ölçüyü iste.
- Onaydan sonra kullanıcı bir değeri değiştirirse yalnızca o satırı güncelleyip **değişen satırları** tekrar onaya sun; tüm özeti baştan yazma.
- Bu özet Faz 4 için **sözleşmedir**: modellemede buradaki parça adları, baskı yönleri ve parametre adları aynen kullanılır.

---

```markdown
## Tasarım Onay Özeti — <Proje Adı>

**Amaç:** <1 cümle: ne, nerede, nasıl kullanılacak>
**Malzeme / Yazıcı:** <FILAMENT> [kullanıcı] · <Yazıcı modeli>, tabla <X×Y×Z> mm, <açık/kapalı>, <nozzle> mm nozzle [profil] · katman <0.20> mm
**Ortam & Yük:** <iç/dış mekan, max °C> · <yük N/kg, anlık/sürekli> (yük yoksa "yük taşımaz")

### 1. Basılacak Parçalar
| Parça (Fusion bileşen adı) | Yaklaşık dış ölçü (mm) | Baskı yönü (`Z=0` tabla yüzeyi) | Destek | Not |
|---|---|---|---|---|
| `Enclosure_Base` | 96 × 66 × 32 | Taban yüzeyi aşağı | Yok | |
| `Enclosure_Lid` | 96 × 66 × 6 | Dış yüzey aşağı | Yok | |

### 2. Referans Parçalar (`Reference_BOM`)
| Parça | Ölçü / delik eksenleri | Kaynak |
|---|---|---|
| <Raspberry Pi 4B> | 85 × 56 mm, M2.5 delikler 58 × 49 mm | [datasheet: …] |

### 3. Ana Parametreler (Fusion `User Parameters`)
| Parametre | Değer | Kaynak |
|---|---|---|
| `wall_t` | 1.6 mm (4 × nozzle) | [hesap] |
| `floor_t` | 1.2 mm (6 × katman) | [hesap] |
| `fit_slip` | 0.25 mm | [profil/malzeme] |
| `<bom_param>` | … | … |

### 4. Birleştirme, Erişim & Montaj
- Kapak bağlantısı: <M3 heat-set insert ×4 / snap-fit / lip & groove> [kullanıcı]
- Port / kablo açıklıkları: <USB-C sağ yüz, güç arka yüz> [kullanıcı]
- Sabitleme: <duvar vida kulağı / 2020 profil / masaüstü ayak> [kullanıcı]

### 5. Mukavemet & Risk (yük taşıyorsa veya riskli malzeme/ortamda)
- `structural_calc.py` sonucu: SF = <x.xx> (hedef ≥ <2.0/3.0>) [hesap]
- Riskler ve önlemler: <PLA + sürekli yük → PETG önerildi>, <açık kasa + ABS → R3 köşe + brim>

### 6. Varsayılanla Doldurulanlar
- <Kullanıcının "sen karar ver" dediği her kalem: değer [varsayılan]>

**Onaylıyor musunuz? Değiştirmek istediğiniz satırı belirtmeniz yeterli.**
```
