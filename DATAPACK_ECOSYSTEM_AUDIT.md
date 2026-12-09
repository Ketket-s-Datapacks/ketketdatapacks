# Ketket’s Datapacks — Phase 0.1 ekosistem denetimi

10 Aralık 2026 · Mevcut durum analizi

## 1. Yönetici özeti

- **Kapsam.** Portal deposu, 16 bağımsız datapack deposunun yerel Git kopyası, iki eski iç checkout, medya alt modülü ve portal içindeki iki beta paket incelendi. Paketleme ve duyuru araçları, arşivler ve erişilebilen kamuya açık GitHub sayfaları çapraz kontrol edildi.
- **Temel engel kaynak seçimidir.** Portalın canlı çalışma ağacı ile 26.4 proje checkout’larının 13’ünde `data/` aynı. FurniCraft, Player Shops ve Displaycases farklı. Bu üç projenin en yeni yerel ZIP’leri portalın çalışma ağacıyla eşleşiyor. Bir `main` adı, Git etiketi veya ZIP dosya adı tek başına yayımlanan kaynağı belirlemeye yetmiyor.
- **Otomasyon zaten kısmen var.** 16 bağımsız checkout’un 11’inde aynı commit’e sabitlenmiş GitHub Actions çağrısı var. Yerel PowerShell aracı ise aynı paketi GitHub, Modrinth ve CurseForge’a gönderebiliyor ve Discord duyurusu yapabiliyor. İki yayın yolunun ortak sorumlulukları henüz tanımlı değil.
- **Paket sözleşmesi büyük ölçüde ortak.** Yayıma kayıtlı 16 kaynakta `pack.mcmeta` Minecraft Java 26.3–26.4 beyan ediyor. 26.4 klasöründe 20 ZIP ve her biri için bir yayın notu var. ZIP’lerin içerik sınırı değişiyor. FurniCraft v7.7 ZIP’i geliştirme istemlerini ve prototipi de taşıyor.
- **Oyun davranışı geçişin referansıdır.** Özellikle yerleştirme dönüşümleri, dünya verisi, envanter, mezar ve ticaret durumları ile oyuncu trigger’ları korunması gereken sözleşmeler. Bu denetim dosya ve Git kanıtına dayanıyor. Sunucu çalıştırılmadı, platforma yazılmadı.

## 2. İncelenen repository envanteri

Yollar portal köküne göre verildi. `R/<repo>`, `.migration-26.3/github-26.4/<repo>` kısaltmasıdır. Envanterde **HEAD** bağımsız kopyadaki yerel commit’i, **tag** aynı kopyada görülen en yüksek sürüm etiketini gösterir. Bunlar canlı GitHub yayın durumu kanıtı değildir. Karşılaştırmada `data/` dosyalarının yolları ve içerikleri, satır sonları eşitlenerek kontrol edildi. ZIP ve JAR’lar açılmadan, arşiv girdileri üzerinden okundu.

| Portal kaynak klasörü | GitHub deposu ve yerel `R/` alt dizini | Yerel HEAD | Yerel en yüksek tag |
|---|---|---|---|
| Better Cauldron | [datapack-better-cauldrons](https://github.com/Ketket-s-Datapacks/datapack-better-cauldrons) | `cb91c0c` | `v0.5` |
| Better Hanging Signs | [datapack-better-hanging-signs](https://github.com/Ketket-s-Datapacks/datapack-better-hanging-signs) | `970e264` | `v6.4` |
| Crops Drop Experience | [datapack-crops-drop-xp](https://github.com/Ketket-s-Datapacks/datapack-crops-drop-xp) | `fa5f1ed` | `v1.0.1` |
| Custom NPC | [datapack-mannequins](https://github.com/Ketket-s-Datapacks/datapack-mannequins) | `3ae1181` | `v1.4` |
| Displaycases | [datapack-display-cases](https://github.com/Ketket-s-Datapacks/datapack-display-cases) | `945d4fc` | `v0.6` |
| EasyCoords | [datapack-easy-coords](https://github.com/Ketket-s-Datapacks/datapack-easy-coords) | `b9527b9` | `v1.4` |
| Expanded Villager Trades | [datapack-expanded-villager-trades](https://github.com/Ketket-s-Datapacks/datapack-expanded-villager-trades) | `4e1823c` | `v1.0.0` |
| FurniCraft | [datapack-furnicraft](https://github.com/Ketket-s-Datapacks/datapack-furnicraft) | `402e346` | `v7.6` |
| Graves | [datapack-graves](https://github.com/Ketket-s-Datapacks/datapack-graves) | `196b65b` | `v2.5` |
| Mobs Can Sit on Cushions | [datapack-mobs-sit-cushions](https://github.com/Ketket-s-Datapacks/datapack-mobs-sit-cushions) | `69f79c6` | `v1.0.0` |
| Player Shops | [datapack-player-shops](https://github.com/Ketket-s-Datapacks/datapack-player-shops) | `e7cb09e` | `v4.8` |
| Quick Shulker Boxes | [datapack-quick-shulker-boxes](https://github.com/Ketket-s-Datapacks/datapack-quick-shulker-boxes) | `685f706` | `v1.4` |
| SilkFortune Switch | [datapack-silk-fortune-switch](https://github.com/Ketket-s-Datapacks/datapack-silk-fortune-switch) | `397ee9d` | `v1.5` |
| Stackraft | [datapack-stackraft](https://github.com/Ketket-s-Datapacks/datapack-stackraft) | `2a5d2c8` | `v2.4` |
| TotemRefill | [datapack-totem-refill](https://github.com/Ketket-s-Datapacks/datapack-totem-refill) | `87edbed` | `v1.4` |
| Wolf Pack | [datapack-wolf-backpack](https://github.com/Ketket-s-Datapacks/datapack-wolf-backpack) | `3780f20` | `v1.0` |

| Ek kaynak | Denetimdeki rolü |
|---|---|
| [ketketdatapacks](https://github.com/Ketket-s-Datapacks/ketketdatapacks), portal kökü | Yerel `main` `f5f0052`, yereldeki `origin/main` `667bafe`. Kök Git ağacı paket kaynaklarını da izliyor. Çalışma ağacında önceden var olan değişiklikler ve izlenmeyen dosyalar mevcut. `projects.json` 16 proje eşlemesi tutuyor. |
| `FurniCraft/.git`, `Player Shops/.git` | Aynı projelerin iki ek Git checkout’u. HEAD’ler sırasıyla `3803b91` ve `6c952cb`. Eski kullanıcı remote adları ile proje organizasyonuna ait daha yeni commit/tag kayıtları bir arada bulunuyor. Portal da bu konumlardaki paket yollarını izliyor. |
| [Ketket-s-Datapacks/.media](https://github.com/Ketket-s-Datapacks/.media) | Yerel submodule içeriği ve Git ağacı erişilebilir. Portalın kayıtlı işaretçisi ve alt modül HEAD’i `54384a8`. |
| `Better Lectern/`, `Custom NPC Shops/` | Portalda kaynak olarak mevcut iki beta paket. `README.md` ve `docs/repo-creation-checklist.md` bunları bağımsız yayın kapsamı dışında tutuyor. |
| Masaüstündeki `discordbot/src/announce-cli.js` | Yerel VS Code çalışma alanındaki yayın duyurusu entegrasyonu. Datapack deposu sayısına dahil edilmedi. |

### Erişim sınırları

- **Merkezi Actions deposu `Ketket-s-Datapacks/.github` erişilemedi.** Yerel checkout bulunmadı. Depo sayfası ile sabitlenen [workflow dosyasına](https://github.com/Ketket-s-Datapacks/.github/blob/4076fa696c6b6e579253d17ac28c517eccf9acc8/.github/workflows/datapack-release-v2.yml) web üzerinden erişilemedi. İş akışının iç adımları ve canlı çalışma sonuçları doğrulanamadı.
- **Bu uzaktaki depo sayfaları web aracında açılamadı:** `.media`, `datapack-crops-drop-xp`, `datapack-mannequins`, `datapack-easy-coords`, `datapack-expanded-villager-trades`, `datapack-stackraft`, `datapack-wolf-backpack`. Hepsinin yerel Git kopyası incelendi. Diğer kamuya açık sayfalar farklı zamanlara ait görüntüler sundu. [GitHub organizasyonu](https://github.com/Ketket-s-Datapacks).
- GitHub API bağlantısı kısıtlıydı. Özel ve organizasyon dışında kalan başka depoların varlığı, branch protection, Actions izinleri ve tüm platformlardaki güncel yayın durumu doğrulanamadı. Platform eşlemeleri ve yerel makbuzlar bu raporda yapılandırma ve işlem izi olarak kullanıldı.

## 3. Proje bazlı mevcut durum analizi

Paket yolları ilgili portal kaynak klasörünün içinden başlar. Namespace, dosya sayısı, sürüm, tick ve kaldırma ayrıntıları §4’te karşılaştırıldı.

| Proje | Mimari, ayar ve korunacak davranış | Birincil kanıt |
|---|---|---|
| Better Cauldron | Küçük, düz function ağacı. Tick, yıkanabilir eşyayı tespit eder ve kazan/deri verisi için `ketket_bcauldron:wash` storage’ını kullanır. Geçerli yıkama ve geçersiz eşyanın korunması pilot JAR için de referanstır. | `Better Cauldron/data/ketket_bcauldron/function/{tick,iswashable,washit,leather}.mcfunction` |
| Better Hanging Signs | `click/` ve `spawnitems/` alt akışları ile advancement ve tick birlikte çalışır. `hs.itemcount`, `hs.sneaking` ve tabela entity tag’ları kullanılır. Balmumu geçişi ve kırınca item iadesi önemlidir. | `Better Hanging Signs/data/ketket_signs/function/{load,tick,uninstall}.mcfunction`, `advancement/bhs_adv*.json` |
| Crops Drop Experience | Olgunluk ve loot davranışı vanilla `minecraft` loot tabloları ile paket predicate, modifier ve advancement’larına bölünmüş. Kalıcı scoreboard veya storage tanımı görülmedi. Vanilla loot değişiklikleri beraber kurulan paketle öncelik çatışması yaratabilir. | `Crops Drop Experience/data/minecraft/loot_table/`, `data/crops_drop_experience/{advancement,predicate,item_modifier,function}/`, `README.md` |
| Custom NPC / Mannequins | `interaction/` ve `modifier/` ile NPC görünümü, poz ve etkileşimi yönetiliyor. `npc.id`, `npc.pose`, `npc.hp`, `ket.npc` ve holder tag’ları dünya varlıklarına bağlı. NPC oluşturma, ekipman ve kaldırma korunmalı. | `Custom NPC/data/ketket_npc/function/`, `data/ketket_npc/recipe/` |
| Displaycases | `place/`, `click/` ve `legacy/` ayrı. Portal v0.9’da eski item dönüşümü için `dc.convert` trigger’ı, `frame_placement` storage’ı ve dönüşüm predicate’i var. Sergi içeriğinin iadesi ve eski kutunun dönüşümü ayrı test gerektirir. | `Displaycases/data/ketket_dc/function/{place,click,legacy}/`, `predicate/legacy/held_item.json` |
| EasyCoords | Koordinat, ölüm konumu, zamanlayıcı ve görünüm ayarları scoreboard, oyuncu tag’ları ve trigger’larla sunuluyor. `guicolor`, `sendlocation`, `showcoordinates`, `hidecoordinates` adları kullanıcı arayüzünün parçası. | `EasyCoords/data/ketket_navigator/function/{load,tick,uninstall}.mcfunction`, `function/timer/` |
| Expanded Villager Trades | 82 `villager_trade` tanımı, 33 vanilla meslek/seviye tag dosyası ve yalnızca load bildirimi. Yeni teklifler vanilla seçim havuzuna ekleniyor. README mevcut tekliflerin kalıcı olduğunu ve değişikliklerin dünya yeniden açılınca değerlendirildiğini belgeliyor. | `Expanded Villager Trades/data/expanded_villager_trades/villager_trade/`, `data/minecraft/tags/villager_trade/`, `{README,TRADE_CATALOG,TRADE_SHOWCASE}.md` |
| FurniCraft | En büyük kaynak ağacı. Bench/katalog, yerleştirme, tıklama, oturma ve sökme akışları ayrı. Loot tablosu ve item modifier eşleri, model kimlikleri, storage makroları ve entity tag’ları bağlanıyor. Portal v7.8’de `fc.convert`, `getcatalog` ve ortak yerleştirme temizliği mevcut. | `FurniCraft/data/ketket_furnitures/{function,loot_table,item_modifier}/`, `data/ketket_placement/function/cleanup_detectors.mcfunction`, `docs/furniture-development.md` |
| Graves | `install`, `settings`, `grave_settings/` ve `uninstall` ayrı. `ket.grave_settings` ve `ket.setcooldown` ile koruma/cooldown yönetiliyor. Storage ve `gamerule keep_inventory` dünya düzeyinde etki yaratıyor. Mezar envanteri, XP ve başka oyuncunun erişimi referans davranış. | `Graves/data/grave_ketket/function/{install,load,settings,uninstall}.mcfunction`, `function/{death_detect,grave_settings}/` |
| Mobs Can Sit on Cushions | Advancement, predicate ve `capture/` ile `proxy/` akışları. Load, tick’e ek olarak `capture/tick` için 5 tick’lik schedule başlatıyor. Oyuncu çömelip sağ tıklayarak minder üzerinde entity tag’ıyla tutulan Mob Sit seçeneğini değiştiriyor. | `Mobs Can Sit on Cushions/data/mob_cushions/function/{load,capture,proxy}`, `README.md` |
| Player Shops | `menu/`, `selling/`, `display/` ve `place/` stok, fiyat, ödeme, sahiplik ve sunumu ayırıyor. Portal v4.10’da `ps.convert` ve ortak yerleştirme temizliği mevcut. Eski item miktarı, sahipliği ve dükkânın stok/iade davranışı korunmalı. | `Player Shops/data/ketket_shops/function/{load,menu,selling,legacy}`, `data/ketket_placement/function/cleanup_detectors.mcfunction` |
| Quick Shulker Boxes | Advancement, tick ve `writer/` akışı şulker oturumunu ve içerik senkronunu yönetiyor. `minecraft:ket` storage, `ket.ID` ve kilit/oturum tag’ları kullanılıyor. Aç/kapat ve içerik bütünlüğü birlikte sınanmalı. | `Quick Shulker Boxes/data/ketket_shulkers/{advancement,function}/` |
| SilkFortune Switch | Advancement ve tick, `sfscooldown` ile item modifier’lar üzerinden Silk Touch/Fortune değişimi yapıyor. Uygun alet ve diğer bileşenlerin korunması bekleniyor. | `SilkFortune Switch/data/sfswitch/{advancement,function,item_modifier}/` |
| Stackraft | 18 tarif ve 11 loot tablosu ile ağırlık veri dosyalarında. `return_count` ve `legacy/unpack` eski sıkıştırılmış item’ları kapsıyor. Tarif ve geri açma adedi eşleşmeli. | `Stackraft/data/ketket_stackraft/{recipe,loot_table,function}/`, `function/legacy/unpack.mcfunction` |
| TotemRefill | Advancement ve tick, eldeki totemin kullanımından sonra envanter veya şulker içinden yedek arıyor. `ket.hastotem`, `ket.hastotemshulker` ve storage yardımcı durum sağlıyor. | `TotemRefill/data/ketket_undyingrefill/{advancement,function}/` |
| Wolf Pack / Wolf Backpack | `attachment/`, `session/`, `release/` ve `interaction/` ayrı. `wolf_pack:sessions` ve `wolf_pack:work`, schedule ve entity tag’ları ile çanta oturumunu yönetiyor. Kapatma, kurt/çanta ayırma ve eşya iadesi kalıcı dünya verisini etkiliyor. | `Wolf Pack/data/wolf_pack/function/{load,attachment,session,release}`, `R/datapack-wolf-backpack/README.md` |
| Better Lectern | Kitap/kürsü mekanikleri `marker/`, `placetier/`, `player/` içine ayrılmış. `ket.split` ve storage kullanımı var. `pack.mcmeta` açıklaması 26.3, format aralığı 26.4’e kadar. Sürümlü load bildirimi ve `pack.png` görülmedi. | `Better Lectern/pack.mcmeta`, `data/ketket_lectern/function/` |
| Custom NPC Shops | Dört function içeren beta paket. `ketket_npc_shop` ayrı namespace kullanıyor. Load linki Mannequins’e, metadata açıklaması da aynı markaya gidiyor. Kaldırma işlevi Mannequins’in de kullandığı `ket.npc` tag’ına sahip varlıkları seçip öldürüyor. | `Custom NPC Shops/pack.mcmeta`, `data/ketket_npc_shop/function/{load,tick,uninstall}.mcfunction` |

## 4. Projeler arası karşılaştırma matrisi

**Sürüm** sütunu portal `load.mcfunction` metni / bağımsız yerel HEAD metnidir. Tek değer iki kaynağın aynı olduğunu gösterir. **F** portalın etkin `data/` ağacındaki `.mcfunction` sayısıdır. **U** ana namespace kökünde `uninstall.mcfunction` varlığını gösterir. **A** bağımsız checkout HEAD’inde `.github/workflows/release.yml` varlığını gösterir. Tüm satırlarda load tag’ı vardır. `ZIP` sütunu `projects.json` önekidir.

| Proje | Ana namespace | Sürüm | F | Tick | U | A | ZIP öneki |
|---|---|---|---:|:---:|:---:|:---:|---|
| Better Cauldron | `ketket_bcauldron` | 0.6 | 6 | ✓ | — | ✓ | `bcauldron` |
| Better Hanging Signs | `ketket_signs` | 6.5 | 13 | ✓ | ✓ | ✓ | `hsings` |
| Crops Drop Experience | `crops_drop_experience` | 1.0.2 | 4 | ✓ | — | — | `crops-drop-experience` |
| Custom NPC | `ketket_npc` | 1.5 | 29 | ✓ | ✓ | ✓ | `mannequins` |
| Displaycases | `ketket_dc` | 0.9 / 0.8 | 24 | ✓ | ✓ | ✓ | `displaycases` |
| EasyCoords | `ketket_navigator` | 1.5 | 14 | ✓ | ✓ | ✓ | `easycoords` |
| Expanded Villager Trades | `expanded_villager_trades` | 1.0.1 | 1 | — | — | — | `expanded-villager-trades` |
| FurniCraft | `ketket_furnitures` | 7.8 / 7.7 | 245 | ✓ | ✓ | ✓ | `furnicraft` |
| Graves | `grave_ketket` | 2.6 | 44 | ✓ | ✓ | ✓ | `graves` |
| Mobs Can Sit on Cushions | `mob_cushions` | 1.0.1 | 12 | ✓ | — | — | `mobs-on-cushions` |
| Player Shops | `ketket_shops` | 4.10 / 4.9 | 75 | ✓ | ✓ | ✓ | `playershops` |
| Quick Shulker Boxes | `ketket_shulkers` | 1.5 | 18 | ✓ | — | ✓ | `qshulkerboxes` |
| SilkFortune Switch | `sfswitch` | 1.6 | 9 | ✓ | — | ✓ | `silkfortuneswitch` |
| Stackraft | `ketket_stackraft` | 2.5 | 5 | ✓ | — | — | `stackraft` |
| TotemRefill | `ketket_undyingrefill` | 1.5 | 7 | ✓ | — | ✓ | `undyingrefill` |
| Wolf Pack | `wolf_pack` | 1.1 | 53 | ✓ | — | — | `wolf-backpack` |
| Better Lectern | `ketket_lectern` | Sürüm metni yok | 73 | ✓ | — | ∅ | ∅ |
| Custom NPC Shops | `ketket_npc_shop` | Sürüm metni yok | 4 | ✓ | ✓ | ∅ | ∅ |

`—` incelenen kaynakta görülmedi. `∅` iki beta için bağımsız release yapılandırması uygulanmıyor. `uninstall` varlığı temizliğin eksiksizliği hakkında runtime kanıt sağlamaz.

Sürüm sütunundaki farklara ek olarak `R/` içinde 16 deponun 15’inde yerel `origin/main`, HEAD’den farklı bir load sürümüne işaret ediyor. Expanded Villager Trades’ta HEAD ile `origin/main` aynı. Örneğin Displaycases `origin/main` v0.6, yerel HEAD v0.8, portal v0.9. FurniCraft ve Player Shops’ta eski iç checkout’ların `origin/main` kopyaları aynı projelerin `R/` içindeki `origin/main` kopyalarından daha ileri. Yayın kanıtında commit kimliği, checkout yolu ve referans birlikte kaydedilmeli.

## 5. Mevcut ortak standartlar

### Kaynak ağacı ve çalışma zamanı

- Bağımsız 16 checkout’ta `pack.mcmeta`, `pack.png`, `data/`, `LICENSE` ve `README.md` kökte. `data/<namespace>/function/` ve `data/minecraft/tags/function/` tekil dizin adlarıyla kullanılıyor. Runtime kimlikleri genellikle küçük harfli, GitHub depo isimleri `datapack-<slug>` biçiminde. Yerel insan adları, arşiv önekleri ve platform kimlikleri `projects.json` aracılığıyla eşleniyor.
- Load işlevi 16 yayın projesinin tamamında bir ürün adı, sürüm metni ve Modrinth bağlantısı içeriyor. Tick kaydı 15 projede var. Küçük paketlerde düz function yapısı, büyük paketlerde olay veya amaca göre alt klasörler kullanılıyor. Advancement ve predicate ile tetikleme, scoreboard sayaçları, entity tag’ları, storage ve makrolar sık tekrarlanan desenler. Statik olarak okunan 681 `data/**/*.json` dosyası JSON ayrıştırmasından geçti. Bu kontrol, Minecraft codec veya referans doğrulaması kapsamına girmez.
- 16 bağımsız paket kökünde MIT lisansı var. Portal kaynaklarında iki beta da MIT. Yıl ve copyright biçimi farklı. Portal kökünde ayrı `LICENSE` bulunmadı. Paket açıklamaları `pack.mcmeta`, README ve platform metinlerine dağılmış.
- `data/ketkets/advancement/main.json`, kayıtlı 16 projenin 14’ünde aynı JSON içeriğinin iki biçimlendirme varyantıyla taşınıyor. EasyCoords ve Expanded Villager Trades’ta yok. Bu, portal README’sindeki ihtiyaca göre kopyalama ifadesiyle uyumlu. `docs/repo-creation-checklist.md` ise dosyayı koşulsuz kontrol maddesi olarak listeliyor.
- Portal ve proje checkout’larındaki tüm kayıtlı paketlerin mevcut format aralığı `min_format: [121, 0]` ve `max_format: [129, 0]`. Açıklamalar bunu Java 26.3–26.4 olarak sunuyor. `upload/26.3/` altındaki 21 ZIP `[121, 0]–[121, 0]`, `upload/26.4/` altındaki 20 ZIP `[121, 0]–[129, 0]`. `upload/26.2/` altındaki 12 pakette farklı alt sınırlar ve bir `[107.1]` üst sınır yazımı var. Bunlar metadata beyanları. `.test/26.4/check-list.md` işaretlenen oyun senaryolarını kaydediyor, tarih ve test eden alanları boş.

### Sürüm, arşiv ve platform akışı

| Hat | Gözlenen mevcut akış | Kanıt |
|---|---|---|
| Sürüm kaydı | Ürün sürümü load mesajında, Git tag’ında, ZIP/JAR ve eş yayın notu adlarında tutuluyor. Minecraft sürümü pack format aralığından, açıklamadan, hazırlık klasöründen ve platform etiketinden okunabiliyor. Repolarda ayrı sürüm manifesti veya `CHANGELOG*` bulunmadı. 26.2, 26.3 ve 26.4 hazırlık dizinlerinde sırasıyla 12/1, 21/8 ve 20/20 ZIP/not dosyası var. Eski not eksikleri için aracın klasör ve genel not geri dönüşü mevcut. | `upload/26.{2,3,4}/`, `upload/uploadmodrinth.ps1:457–530`, proje `load.mcfunction` dosyaları |
| Git ve release | Düzenli örüntü `release/minecraft-26.4-vX` dalı ve `vX` tag’ı. Yerel geçiş checkout’larında eski tag ile daha yeni release commit’i yaygın. Bazı projelerde ilk import kısa geçmişe sahip, FurniCraft ve Player Shops’ta eski `datapack` etiketi de var. Kamuya açık örneklerde release notu içinde farklı başlık biçimleri ve ZIP asset kaydı görülüyor. | `R/*/.git` yerel ref’leri, [FurniCraft Releases](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases), [Player Shops Releases](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases) |
| ZIP hazırlama | `upload/updateplan.md` Windows yollarını `/` ile normalleştiren .NET `ZipFile` örneği ve `<önek>-v<sürüm>.zip` biçimi belgeliyor. Güncel 20 ZIP kökte `pack.mcmeta`, `pack.png`, `LICENSE` ve `data/` taşıyor. 26.2–26.4 hazırlık arşivlerinde ters eğik çizgili girdi gözlenmedi. ZIP’ler bir hazırlık girdisi olarak bekleniyor, PowerShell yayın aracı kaynak klasörden datapack ZIP’i üretmiyor. | `upload/updateplan.md:67–99`, `upload/26.4/`, `upload/uploadmodrinth.ps1:457–530` |
| Yerel yayın | PowerShell, `projects.json` önekiyle ZIP buluyor, varsayılan olarak proje başına en yüksek sürümü seçiyor. `-Backfill` eski dosyaları da alıyor. Format aralığını yerel sürüm tablosuyla eşliyor. Hedef seçimi ve önizleme var. GitHub’da mevcut tag’e asset güncelleme veya release açma, Modrinth sürüm arama/yükleme, CurseForge’da SHA-1 ve yerel makbuzla tekrar kontrolü, Discord’da CLI duyurusu var. | `upload/uploadmodrinth.ps1`, `upload/uploadmodrinth.md`, `upload/.curseforge/`, `discordbot/src/{announce-cli,announcements}.js` |
| GitHub Actions | 11 checkout’un `release.yml` dosyası `v*` tag push’ında `contents: write` ile aynı merkezi `datapack-release-v2.yml` commit’ini çağırıyor. Önek ve Modrinth kimlik bilgisi referansı geçiriliyor. Stackraft’ta eski `origin/automation/release-integration` ref’i var, denetlenen HEAD ve `origin/main` ağaçlarında workflow görülmedi. Merkezi dosyanın ZIP kuralları ve CurseForge/Discord kapsamı doğrulanamadı. | `R/*/.github/workflows/release.yml`, örnek `R/datapack-furnicraft/.github/workflows/release.yml` |
| Modrinth mod paketi | PowerShell’de `New-ModPackage` ve `-PackageOnly` var. ZIP, loader metadata ve wrapper sınıflarıyla JAR olarak paketleniyor. Fabric, Forge, Quilt ve NeoForge hedefleri kodda geçiyor. Başarılı Modrinth yüklemesinin ardından geçici JAR siliniyor. 26.4’te `.mod-packages/` dizini boş bulundu. Tek başına loader metadata dosyası runtime uyumluluğu kanıtlamaz. | `upload/uploadmodrinth.ps1:250–373, 788–824`, `upload/26.4/.mod-packages/` |
| CurseForge mod pilotu | Dört proje: Better Cauldron, Better Hanging Signs, Expanded Villager Trades ve SilkFortune Switch. `build_curseforge_mods.py` Modrinth JAR’larını girdi alıp `mr_` → `cf_` dönüşümü, metadata ve wrapper ad/kimlik değişimi, bağlantı düzeltmesi ve Cauldron’a özgü tarif çıkarımı yapıyor. `publish_curseforge_pilot.py` ayrı mod proje eşlemeleri ve yerel dosya kimliği makbuzları kullanıyor. 26.3 ve 26.4 için dörder CurseForge JAR’ı arşivde mevcut. Builder’ın görülen girdileri ve çıktı yolu 26.3’e sabit. 26.4 JAR’larının üretim komutu doğrulanamadı. | `docs/mod-packaging-strategy.md`, `upload/{build_curseforge_mods,publish_curseforge_pilot}.py`, `.jar_versions/curseforge/`, `upload/.curseforge-mods/` |
| Diğer kanallar | Discord duyurusu yerel yayın aracının parçası. Planet Minecraft ve kişisel site organizasyon profilinde bağlantı olarak yer alıyor. Bu iki kanala otomatik dağıtım yapılandırması incelenen kaynakta görülmedi. Platform sayfası oluşturma ve kimlik kaydı yerel kılavuzlarda insan adımı. | `README.md`, `upload/{createproject,uploadmodrinth}.md`, [GitHub organizasyon profili](https://github.com/Ketket-s-Datapacks) |

### README, marka, medya ve AI talimatları

- 12 proje README’si Quick Links, About, Installation, Release Flow ve Support sırasını paylaşıyor. Crops, Mobs Can Sit on Cushions, Wolf Backpack ve Expanded Villager Trades özel README kullanıyor. Sonuncusunun tanım, dengeleme ve gösterim belgeleri `TRADE_CATALOG.md`, `TRADE_SHOWCASE.md` ve portaldaki `TRADE_DESIGN_REPORT.md` arasında bölünüyor. Portalın paket klasörlerinde yalnızca üç kök README var. Bağımsız checkout’larda 16’sında da var.
- 16 projenin portal ve bağımsız checkout `pack.png` dosyaları bayt düzeyinde eşleşiyor. Paylaşılan medya kökü `.media/<depo-adı>/`, proje bazında `banners/`, `gif/`, `icons/`, `screenshots/`, `thumbnails/` alt dizinlerini kullanıyor. Tam kapsama sahip projeler yanında yalnızca `gif/` veya `icons/` içerenler var. `datapack-other/` ortak varlıklar için ayrılmış. `.media/.gitattributes` MP4’leri Git LFS’e bağlıyor. Crops ve Mobs README’lerinde hareketli görsel için `.media/main` ham bağlantısı var. `.media/README.md` listeye Expanded Villager Trades medya dizinini henüz almamış.
- FurniCraft için `.github/prompts/add-furniture.prompt.md` ve `add-furniture-variant.prompt.md` ile ayrıntılı `docs/furniture-development.md` mevcut. Kullanıcıdan model, görsel, craft ve özel davranış girdisi alıyor. Loot, modifier, dispatch, koordinat, kaldırma ve test noktalarını yönlendiriyor. Bunlar portal çalışma ağacında var. 26.4 geçişindeki bağımsız FurniCraft HEAD’inde aynı istemler ve rehber görülmedi. İncelenen datapack kaynaklarında ortak `AGENTS.md`, `CLAUDE.md` veya Copilot talimat dosyası bulunmadı.

## 6. Tutarsızlıklar ve teknik borçlar

| Öncelik | Bulgu ve etkisi | Kanıt |
|---|---|---|
| Yüksek | **Birden fazla yayın kaynağı.** Portal çalışma ağacı ile bağımsız checkout arasında Displaycases’te 5 yalnızca portal ve 3 içerik farkı, FurniCraft’ta 4 yalnızca portal, 12 yalnızca checkout ve 5 içerik farkı, Player Shops’ta 6 yalnızca portal, 11 yalnızca checkout ve 3 içerik farkı var. Sayımlar `data/` için. Eski iç checkout’larda ayrıca `v7.8` ve `v4.10` tag’ları bulunuyor. Bunlar `R/` kopyalarında yok. | `Displaycases/`, `FurniCraft/`, `Player Shops/`, karşılık gelen `R/` ağaçları ve `upload/26.4/` |
| Yüksek | **İki yayın yolu aynı asset’i hedefleyebilir.** Actions tag push’ına bağlı, PowerShell aynı `vX` release’ine `--clobber` ile yükleyebiliyor. PowerShell mevcut olmayan bir tag için `gh release create` çağrısında açık hedef commit vermiyor. Hazır ZIP’in içeriği farklı bir çalışma ağacından geldiyse tag ve asset arasında soy bağı kaybolabilir. | `upload/uploadmodrinth.ps1:831–853`, `R/*/.github/workflows/release.yml` |
| Yüksek | **Paketleme seçeneğinin yayın yan etkisi var.** `-PackageOnly` adı ve kılavuzu yalnızca mod paketi üretimini çağrıştırıyor. Kodda bu kip GitHub, CurseForge ve Discord’u kapatıyor, ancak `+mod` eksikse Modrinth’e yükleyen çağrıya ulaşıyor ve JAR’ı siliyor. Otomasyonda bu seçenek çevrimdışı build adımı olarak kullanılırsa yayın tetiklenebilir. | `upload/uploadmodrinth.md`, `upload/uploadmodrinth.ps1:538–541, 788–824` |
| Yüksek | **Oyun durumu için ortak isimler.** `ket.bool` dört pakette, `ket.ID` Graves ve Quick Shulker Boxes’ta yaratılıyor. Graves kaldırılırken `ket.ID` siliniyor. Aynı dünyada kullanım etkisi statik koddan olası, çalıştırılarak doğrulanmadı. Genel entity tag’ları ve `minecraft:` veya açık namespace’siz storage adları da birlikte kurulum testi gerektiriyor. | Dört paketin `function/load.mcfunction` dosyaları, `Graves/data/grave_ketket/function/uninstall.mcfunction` |
| Yüksek | **Dağıtım içeriğinin sınırı değişiyor.** 20 güncel ZIP’ten 16’sında `data/` dışında yalnızca metadata, ikon ve lisans var. Üç ZIP README veya ticaret belgeleri taşıyor. FurniCraft v7.7 ek olarak `.github/prompts/`, `docs/furniture-development.md` ve `docs/prototypes/oak-stool/` içeriyor. 20 paketin load sürümü kendi dosya adıyla uyumlu. Her projenin en yeni ZIP’indeki `data/`, portal kaynağıyla eşleşiyor. | `upload/26.4/`, özellikle `furnicraft-v7.7.zip` ve `furnicraft-v7.8.zip` |
| Orta | **Slug ve görünen ad çift kaynaklı.** Better Hanging Signs, EasyCoords, Graves, Quick Shulker Boxes, Stackraft ve TotemRefill load URL’sindeki slug ile merkezi kayıt farklı. Alias veya yeniden yönlendirme ilişkileri doğrulanmadı. Araçta load bağlantısı merkezi Modrinth slug’ını geçersiz kılabiliyor. Portal, Crops ve Mobs için `Pending` gösterirken `projects.json` ikisine de slug atıyor. | `projects.json`, portal `README.md`, altı projenin `load.mcfunction` dosyası, `upload/uploadmodrinth.ps1:501–511` |
| Orta | **Uyumluluk ve yayın notu güncelliği.** Mobs ve Expanded Villager Trades kök README’leri 26.3 dönemi sürümünü anlatıyor. `pack.mcmeta` güncel, beta paketlerin açıklaması ise 26.3’te kalmış. PowerShell’in 26.1–26.4 sabit tablosu formatın major değerini kullanıyor. Minor sınır ve yeni Minecraft sürümleri için açık veri gerekir. | `Mobs Can Sit on Cushions/README.md`, `Expanded Villager Trades/README.md`, beta `pack.mcmeta` dosyaları, `upload/uploadmodrinth.ps1:156–178` |
| Orta | **Yinelenen ve eski arşivler.** `versions/` altında 115 ZIP, paket kaynak köklerinde 10 adet 26.1 ZIP’i var. İki bayt-eş kopya çifti doğrulandı: `versions/furnicraft v4.1.zip` ve `versions/furnicraft versions/furnicraft v4.1.zip`, ayrıca `versions/player shops/ketkets player shops v0.1.zip` ve `versions/player shops/ketkets-player-shops-v0-1.zip`. İsimlerde boşluk, alt çizgi, imla farkı ve farklı sürüm önekleri var. Portalın `*.zip` ignore kuralına rağmen eski ZIP’ler Git’te izleniyor. | `versions/`, örnek `Player Shops/playershops-26.1.zip`, kök `.gitignore` ve `git ls-files` |
| Orta | **Ortak kaynak kopyaları.** FurniCraft ve Player Shops portal kaynaklarındaki `ketket_placement:cleanup_detectors` aynı dosya içeriğine sahip. Aynı ID iki pakette taşınıyor. Ortak advancement’ta yapısal eşitlik var, biçim farklı. Bir kopyanın değişmesi beraber yükleme sırasında hangi tanımın etkin olacağını etkileyebilir. | Her iki paketin `data/ketket_placement/function/cleanup_detectors.mcfunction` dosyası, `data/ketkets/advancement/main.json` |
| Orta | **Kaldırma ve geçiş davranışı proje bazlı.** Yalnızca yedi yayın projesinde kök `uninstall` var. Kalıcı oturum veya entity kullanan Quick Shulker Boxes, Wolf ve Mobs’ta bu giriş görülmedi. Üç yerleştirme paketinde eski eşya dönüşümü özel trigger ve koda bağlı. Graves `load` içinde `ket.death_grave` iki kez ekleniyor. | §3–4, `Graves/data/grave_ketket/function/load.mcfunction`, `upload/26.4/{displaycases-v0.9,furnicraft-v7.8,playershops-v4.10}.notes.md` |
| Orta | **AI bağlamı ve dosya navigasyonu.** Portal taraması kaynak, iki iç Git geçmişi, 16 geçiş checkout’u, test/fixture dünyaları, eski arşivler ve LFS varlıklarını birlikte görebiliyor. FurniCraft’ta 624 etkin veri dosyasına ek olarak örnek ve model varyantları var. Trade tasarım raporu 1.100 satırı aşıyor. Aynı dosyanın hangi kopyasının etkin olduğunu çıkarma ve büyük medya/binary taraması zaman ve bağlam harcıyor. | `.migration-26.3/{github-26.4,frame-rollout}/`, `versions/`, `.media/`, `FurniCraft/docs/prototypes/`, `TRADE_DESIGN_REPORT.md` |

**Varsayımlar ve doğrulanmamış etkiler.** GitHub Actions’ın proje workflow’larında verilen merkezi çağrıdan fazlasını yaptığı, farklı slug’ların aynı Modrinth projesine çözüldüğü, makbuzların tüm sürümleri kapsadığı veya beta paketlerin 26.4’te çalıştığı varsayılmadı. Scoreboard, tag ve vanilla loot çatışmalarının oyun etkisi, mevcut komut ve kaynaklara dayalı risk değerlendirmesidir.

## 7. Otomasyon fırsatları

| Fırsat | Mevcut giriş ve uygun otomasyon sınırı | İnsan kararı |
|---|---|---|
| Yayın öncesi doğrulama | Git commit, tag, load sürümü, ZIP ve not adını, pack formatlarını, hedef proje kimliğini ve artifact SHA-256’yı çapraz doğrula. ZIP kökü, referanslar, istenmeyen girdiler ve çıktı türü tek kontrolden geçebilir. | Hedef commit, sürüm artışının anlamı, desteklenen Java sürümleri ve beta statüsü. |
| Tek paketten çok kanala yayın | Eldeki Actions çağrısını ve yerel özellikleri envantere al. Aynı doğrulanmış ZIP için hedef başına sonuç, makbuz ve yeniden deneme kararı kaydet. Discord’u doğrulanmış yayın sonucuna bağla. | Hedefler, yayın yetkisi, kısmi başarının kabulü ve tekrar yayım politikası. |
| Bağımsız proje üretimi | `projects.json` ve checklist’ten bir proje kaydı, pack metadata, uygun README, MIT başlığı, ikon konumu, load tag’ı ve isteğe bağlı Actions çağrısı üretilebilir. Tick, advancement kökü ve uninstall proje ihtiyacına göre etkinleştirilebilir. | Ad, namespace, platform kaydı, sahiplik, görünürlük ve seçilecek oyun davranışı. |
| Datapack-to-mod | ZIP girdisini ve wrapper kaynağını sabitle. Her loader için metadata/ID/class tutarlılığını, paket içi farkları ve örnek sunucuda çalışmayı kontrol et. Cauldron’a özgü filtre satırı gibi istisnaları proje kaydıyla ilişkilendir. | Hangi projede mod sunulacağı, loader destek matrisi ve mod ile datapack yayın ilişkisi. |
| Oyun ve içerik denetimi | `.test/` senaryolarını sürüm ve proje bazında kaydet. Trade katalog satırı ↔ JSON ↔ tag, FurniCraft loot ↔ modifier ↔ yerleştirme ve vitrin/shop dönüşüm zincirleri için yapısal kontrol otomatikleşebilir. | Ticaret dengesi, model/görsel, item iadesi ve birlikte kurulumun oyun içi kabulü. |
| Dokümantasyon ve medya | Sürüm/uyumluluk ve platform bağlantılarını aynı manifestten türet. `.media` için depo adına göre görsel yolları ve bağlantı geçerliliğini kontrol et. | Proje açıklaması, oynanış iddiaları, görsel ve video seçimi, platforma özgü metin. |
| AI bağlamı | Bir proje kaydı, etkin kaynak kökü, kısa çalışma notu ve doğrudan iş akışı yolları ilk okuma seti olabilir. Arşiv, LFS, geçmiş, fixture dünyası, uzun tasarım belgeleri ve diğer checkout’ları konu gerektirdiğinde aç. | Değişikliğin referans senaryosu, gerekiyorsa eski sürüm ve model/ekonomi tasarım kararı. |

## 8. Standardizasyon önerileri

1. **Proje kimliklerini bir kayıtla ilişkilendir.** Mevcut `projects.json`’ı başlangıç kanıtı kabul et. Görünen ad, kaynak sahipliği, namespace, legacy alias, ZIP öneki ve platform başına datapack/mod kimliği için ayrı alanlar tanımla. Yayından önce uyuşmazlığı görünür kıl. Mevcut dünya kimliklerini sürüm sözleşmesine dahil et.
2. **Her yayın için bir commit ve bir artifact belirle.** Portal kaynaklarının rolü karara bağlandıktan sonra tag, sürüm, kaynak commit’i, uyumluluk ve SHA-256 eşini kaydet. ZIP girdileri için `data/`, `pack.mcmeta`, `pack.png`, `LICENSE` açık temel liste olarak değerlendirilsin. Kullanıcı belgelerinin dahil edilmesi proje politikası olsun. Prototip ve AI istemlerini geliştirme girdisi olarak tanımla.
3. **Sürüm, uyumluluk ve notları birlikte doğrula.** Ürün sürümü ile Minecraft uyumluluğu için ayrı alanlar kullan. Major/minor çiftini koru. Readme, load ve platform sürüm metnini açık bir kaynakla eşleştir. `v0.6`, `v4.10`, `v1.0.2` gibi mevcut tarihsel tag’ları aynen yorumla.
4. **Oyun mimarisi için bir yaşam döngüsü sözleşmesi kur.** Load, tick, schedule, kalıcı durum, oyuncu ayarı, güncelleme ve kaldırma davranışını proje bazında belgeleyen kısa bir bölüm yeterli. Mevcut objective, tag, storage, trigger ve item kimlikleri için migrasyon testi gerektiren sınırları belirle.
5. **Merkezi workflow’un mevcut davranışını temel al.** Kod ve çalışma izinleri erişildiğinde Actions ve PowerShell kapsamını karşılaştır. GitHub ve Modrinth yayın sahipliğini tekilleştir, CurseForge ve Discord için doğrulanabilen ek adımları bağla. Aynı tag veya artifact için paralel iki yayıncıyı önle.
6. **Medya ve AI talimatlarını paketten bağımsız bağla.** `.media` için dosya adı, tür ve link sahipliğini bir kayıtla göster. Proje geliştiricisine kısa giriş ve görev bazlı referanslar sun. FurniCraft rehberi ve trade belgeleri ayrıntılı kaynak olarak bağlantıda kalabilir.

## 9. Standardizasyona geçiş riskleri

| Risk | Geçişte doğrulanması gereken davranış |
|---|---|
| Eski dünyada entity, item veya oturum kaybı | FurniCraft, Player Shops ve Displaycases’te eski head/frame dönüşümleri, adet ve görünen ad, sahiplik, stok, vitrin iadesi ve detektör temizliği. Wolf ve Quick Shulker’da açık oturumla güncelleme ve içerik iadesi. |
| Ortak dünya durumu veya vanilla veri çakışması | Graves ile Quick Shulker Boxes beraber kurulu iken kaldırma ve reload. TotemRefill ve Player Shops ile objective ortak kullanımı. `ketkets:main`, `ketket_placement:cleanup_detectors`, Crops loot tablosu ve Villager Trades tag sırası. |
| Gereğinden geniş uyumluluk ilanı | 26.3 ve 26.4’te temiz dünya ile güncellenmiş dünya, reload ve yeniden başlatma, registry ve log kontrolü. Ticaret testinde mevcut teklif ile yeni seviye teklifini ayır. Her mod loader’ını ayrı sınama. |
| Geri alınamayan kanal uyuşmazlığı | Git tag’i, commit, artifact hash’i ve platform sürüm kimliği eşliğini önceden doğrula. Kısmi yükleme sonrası yalnızca eksik hedefi yeniden dene. Duyuru ve release asset değiştirme sırası karara bağlansın. |
| Dokümantasyon ve medya bağlantılarının kırılması | README, load mesajı, yayın sayfası, Discord ve raw medya bağlantılarının mevcut kullanıcı adreslerine gitmesi. Git LFS’in CI ve içerik işlerinde ihtiyaç duyulan dosyaları sağlaması. |
| Paket temizliğinde tarihsel referans kaybı | `versions/`, eski ZIP/JAR ve `.migration-26.3` çıktılarından hangilerinin migrasyon, fixture veya yayın kanıtı olarak saklanacağını belirle. Dosya temizliği ancak sahiplik ve saklama kararı sonrasında değerlendirilsin. |

## 10. Karar verilmesi gereken konular

1. Oyun sunucusundaki portal kopyası ile bağımsız depolar arasındaki kaynak sahipliği nasıl tanımlanacak? Üç ayrışan yerleştirme projesi hangi commit veya içerik setinden başlayacak?
2. GitHub ve Modrinth yayınında Actions mı, yerel araç mı yetkili olacak? CurseForge mod/datapack ve Discord adımları nereye bağlanacak?
3. Paket sürümü, Minecraft sürümü, release branch/tag, platform sürümü ve changelog için hangi alanlar zorunlu olacak? Tarihsel sürümlerle geriye dönük eşleme nasıl yapılacak?
4. ZIP’in zorunlu ve isteğe bağlı dosyaları hangileri? README ve ticaret katalogları paket içi kullanıcı belgesi sayılacak mı? Eski ZIP/JAR’lar hangi depoda ve ne kadar süre tutulacak?
5. `ketkets:main` ve `ketket_placement` proje içinde kopya mı kalacak, sürümü izlenen ortak kaynaktan mı üretilecek? Birlikte kurulumda dünya durumunu etkileyen legacy kimlikler için nasıl kabul testi uygulanacak?
6. Beta paketler hangi kayıt ve test statüsünü kullanacak? Mod pilotu hangi projelere ve loader’lara genişletilecek? 26.4 CurseForge JAR’larının üretim izi hangi kayıtla tamamlanacak?
7. README, medya ve AI talimatlarının hangi bölümleri merkezi olacak? Proje başına hangi iş akışı ve oyun referansları zorunlu olacak?
8. Merkezi `.github` kodu, branch protection ve platform release geçmişi için hangi salt okunur erişim sağlanabilecek? Tam yayın envanteri doğrulaması bu erişimle tamamlanabilir.
