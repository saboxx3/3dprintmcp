---
name: fs360-structural-strength-design
description: >-
  Enforces real mechanical strength and durable FDM 3D printing design rules
  (anisotropic XY vs Z layer load paths, perimeter-driven shell stiffness,
  notch/fillet stress relief, PLA creep prevention, edge tear-out margins,
  washer/compression-limiter bosses, Z-axis through-bolt spines, and ribs/gussets).
  Requires confirming the exact filament material with the user before sizing
  or reinforcing any load-bearing part. Use in orchestrator Phase 3/5 for any
  bracket, hook, mount, hinge or part that carries load, screw preload or
  vibration (Turkish: "dayanıklı", "kırılmasın", "yük taşıyacak", "kg taşıyacak",
  "mukavemet", "braket", "askı").
---

# Gerçek FDM Mukavemet ve Dayanıklı Tasarım Skill'i

Bu skill, basılacak parçaların sadece "sığmasını" değil; gerçek mekanik yük, vida sıkma torku, titreşim, darbe ve zamanla oluşan plastik sünme (**creep**) altında **kırılmadan ve gevşemeden** yıllarca dayanmasını sağlar.

---

## Giriş Kapısı — Malzeme Bilinmiyorsa Dur ve Sor

> **MUTLAK KURAL:** Kullanıcı hangi FDM filamentle (`PLA`, `Tough PLA`, `PETG`, `ABS`, `ASA`, `PETG-CF`, `PA-CF` vb.) baskı alacağını **açıkça belirtmediyse**, hiçbir mukavemet veya tolerans hesabı yapma; önce mutlaka baskı malzemesini sor!

---

## 8 Dayanıklı FDM Mühendislik Kuralı

### 1. Anizotropik Yük Akışı (`XY` Lif Yönü vs `Z` Katman Ayrılması)
- FDM parça izotropik değildir: katmanlar arası çekme dayanımı ($\sigma_Z$), katman içi sürekli hat dayanımının ($\sigma_{XY}$) genelde **`%30–%55`** kadarıdır.
- Eğilme, çekme ve burulma yüklerini daima **`XY` düzleminde** sürekli duvar hatları karşılayacak şekilde baskı yönünü seç.
- **Karbon Fiber (`CF`) Uyarısı:** `PLA-CF` / `PETG-CF` yüksek `XY` sertliği verse de `Z` katman yapışması sade filamente göre daha düşüktür; `Z` ekseninde çekme alan ince kulaklarda saf `PETG`/`ABS`/`ASA` veya metal civata omurgası kullan.

### 2. Dolgu (`Infill`) Yerine Çevre Duvar (`Perimeter`) & Kesit Yüksekliği (`I_shell`)
- FDM mukavemetinin **`%75–%85`'ini dolgu yüzdesi değil dış kabuk duvar sayısı (`4–6+` perimeter = `1.6–2.4+ mm`) ve kesit yüksekliği** belirler.
- Eğilmeye çalışan kolu genişletmek yerine **yüksekliğini (kaburga / `T` veya `U` profil derinliğini)** artır: kesit atalet momenti $I \propto h^3$ ile büyür.

### 3. Keskin İç Köşe Yasağı (Çentik Etkisi $K_t$)
- Yük taşıyan L-braket, kanca veya kule diplerindeki $90^\circ$ keskin iç köşeler gerilmeyi **$2.5\text{–}3.5\times$** artırarak ilk çatlağı başlatır.
- Tüm iç köşe birleşimlerine en az **`R1.5–R3.0 mm` iç radyüs** veya önce $45^\circ$ gusset üstüne teğet radyüs uygula.

### 4. Sürekli Yük Altında Sünme (`Creep`) Koruması
- **`PLA` Uyarısı:** `PLA` kısa süreli çekmede sert ve güçlü görünse de, **sürekli statik yük altında** (sıkılı vida kulesi, yaylı mandal, sürekli askı yükü, $\ge 45^\circ\text{C}$ ortam) oda sıcaklığında bile haftalar içinde kalıcı sünme/gevşeme ve gevrek çatlama gösterir!
- Sürekli yük veya vida ön-gerilmesi taşıyan parçalarda kullanıcı `PLA` seçtiyse **`PETG`, `ASA` veya `ABS` öner**; yine de `PLA` basılacaksa metal burç/pul kullan ve emniyet katsayısını yükselt.

### 5. Vida Kenar Yırtılması, `ISO 7089 / 7093` Pullar ve Ezilme Sınırlayıcı
- Vida deliği merkezinden parça dış kenarına olan mesafe en az **`e >= 2.0 * d_hole`** (yüksek yükte `2.5 * d_hole`), iki delik arası en az `3.0 * d_hole` olmalıdır.
- Yük altındaki `M4–M8` vida başlarının altına plastik ezilmesini önlemek için [fdm-mechanics-and-materials.md](./references/fdm-mechanics-and-materials.md) tablosundan **`ISO 7089` / `ISO 7093` pul yuvası** veya sıkma sınırlayıcı metal burç ekle.

### 6. Basma Yüklü (`Compression-Loaded`) Insert & Somun Yerleşimi
- Heat-set insert ve somunu, vida çektiğinde **plastiği dışarı koparacak yönde değil**, plastiği **karşı duvara sıkıştıracak (arka yüzden çektirme / pull-through)** şekilde konumlandır.

### 7. `Z`-Eksenli Kolonlarda Boydan Metal Saplama Omurgası (`Through-Bolt Z-Spine`)
- Geometri gereği `Z` yönünde basılmak zorunda kalan yüksek dikey kule/kolonların (`H / min(X, Y) > 2.5`) merkezine boydan boya geçen **`M3` / `M4` tam boy civata veya çelik pim** kanalı aç. Civata sıkıldığında tüm katmanları **basma (compression)** altında tutarak katman ayrılmasını imkansız kılar.

### 8. Kaburga (`Rib`), `45°` Çift Gusset ve Burulmaya Karşı `X-Rib` / Kapalı Kutu
- Kaburga kalınlığı: `t_rib = 0.60..0.75 * wall_t` (dış yüzde büzülme çöküntüsü yapmaması için), yüksekliği `<= 5 * t_rib`.
- Burulma yükü alan açık U-profillere `45°` çapraz `X-Rib` ızgara veya kapalı kutu kesit uygula ([durable-design-patterns.md](./references/durable-design-patterns.md)).

---

## Uygulama ve Doğrulama Araçları
1. **Tasarım Öncesi Hesap (Faz 3, onay özetinden önce):** [structural_calc.py](./scripts/structural_calc.py) CLI aracını kullanıcının yük tarifine göre çalıştır:
   ```
   python -B "<SKILL_DIR>/scripts/structural_calc.py" --material <FILAMENT> --orientation XY|Z \
     --case cantilever|simply|tension --regime static|sustained|impact --load-kg <kg> \
     --arm-mm <kol> --width-mm <b> --height-mm <h> --wall-mm <kabuk; 0=dolu> \
     [--hole-dia-mm d --edge-dist-mm e --flange-mm t --bolts n] [--temp-c <ortam °C>] [--max-deflection-mm <limit>]
   ```
   - **Yük rejimi eşlemesi:** anlık/hafif → `static` (SF ≥ 2.0); raf, askı, vida ön-gerilmesi, titreşim → `sustained` (SF ≥ 3.0; PLA/Tough PLA'da ≥ 4.5 + `CREEP_RISK`); düşme, çarpma, darbe → `impact` (SF ≥ 4.5). `--orientation Z` (yük katmanları ayırıyor) her zaman SF ≥ 4.5 ister.
   - **Yük durumu eşlemesi:** duvar braketi/kanca kolu → `cantilever`; iki ucu tutulan çubuk/raf → `simply`; askı kulağı/çekilen plaka → `tension` (`--width-mm` kulak genişliği, `--height-mm` kalınlık).
   - Sehim varsayılan sınırı `açıklık/100`; araba içi, güneş, motor yakını gibi ortamlarda `--temp-c` mutlaka ver (HDT yakınında dayanım düşürülür, `HDT-10°C` üstünde `TEMP_CRITICAL`).
   - Çıkış kodu `2` veya `flags` doluysa tasarımı büyüt (önce `--height-mm`, sonra `--wall-mm`), baskı yönünü `XY`'ye çevir veya malzemeyi değiştir; sonucu onay özetinin "Mukavemet & Risk" satırına yaz.
2. **Model Sonrası Fusion Denetimi (Faz 5, export'tan önce):** [fusion_structural_reinforcer_audit.py](./scripts/fusion_structural_reinforcer_audit.py) scriptini `readOnly: true` ile çalıştır. `PART_DOWN_NORMALS` sözlüğünü `fusion_orient_and_export.py` ile **aynı** doldur; narinlik ve delik yönü baskı yönüne göre ölçülür. Delik kenar mesafesi gövde kutusuna göre değil, delik çevresindeki gerçek malzeme yoklanarak (komşu delikler dahil) ölçülür; keskin iç köşeler konumlarıyla listelenir.
   - Son satır `STRUCT VERDICT: FAIL` (delik yırtılma riski) ise export'a geçme; düzelt ve tekrar çalıştır. `WARN` ise uyarıları rapora yaz ve yük taşıyan köşeleri düzelt.
