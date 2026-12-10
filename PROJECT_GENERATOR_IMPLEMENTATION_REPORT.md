# Project Generator uygulama raporu

11 Aralık 2026 · Faz 2.3

## Durum

Project Generator, yeni bir datapack için yerel Git deposu ve statik olarak doğrulanmış bir başlangıç paketi üretir. Test kurulumu için yerel kayıt, aktif yayın registry’sine geçiş ve uzak GitHub işlemleri ayrı komutlardır. Mevcut Git Manager, Deploy Manager ve Release Core kullanılır. Araç Python standart kütüphanesi ve Git ile çalışır. Uzak adımlar mevcut GitHub CLI entegrasyonunu kullanır.

## Şablon ve parametreler

Şablon `tools/templates/datapack/` altında bulunur. Mevcut 16 aktif projedeki `data/<namespace>/function/` ve `data/minecraft/tags/function/load.json` düzenini, Release Core’un `release.md` metadata sözleşmesini ve Deploy Manager’ın runtime dosya kapsamını kullanır. `docs/examples/datapack-verification.yml` içindeki SHA-256 sabitlenmiş iş akışı yeni depoya `.github/workflows/verify.yml` olarak kopyalanır.

| Üretilen dosyalar | İşlev |
| --- | --- |
| `pack.mcmeta`, `pack.png` | Release Core eşlemesinden çözülen pack format aralığı ve değiştirilebilir 64×64 başlangıç ikonu |
| `data/minecraft/tags/function/load.json`, `data/<namespace>/function/load.mcfunction` | Yükleme etiketi ve sürüm metni. Şablonda tick, scoreboard, advancement veya örnek oyun mekaniği bulunmaz. |
| `README.md`, `release.md`, `LICENSE`, `AGENTS.md`, `.gitignore` | Uyumluluk, kurulum, yayın metadata’sı, lisans, agent talimatları ve çalışma alanı kuralları |
| `.github/workflows/verify.yml`, `.ketket-project.json` | Doğrulama CI’ı ve projeye ait yerel kimlik/kayıt bilgisi |

`--name` proje adıdır. `--slug` ve `--namespace` verilmezse ad, küçük harfli güvenli bir slug’a ve varsayılan namespace’e dönüştürülür. Açıkça verilen geçerli değerler korunur. Slug, namespace ve depo adı aktif registry ile yerel kaynaklar ve beta klasörleri karşısında denetlenir. `--minecraft` tekrarlanabilir. Şu an Release Core 26.3 ve 26.4 eşlemelerini içerir. `--description`, `--version`, `--license`, `--tag`, `--status` ve `--mod` isteğe bağlıdır. Varsayılanlar proje adından türeyen açıklama, `0.1.0`, MIT, boş etiket listesi, `development` ve kapalı mod tercihidir. `0BSD` ve `beta` da kullanılabilir. JSON yapılandırmasında alanlar `name`, `slug`, `namespace`, `description`, `version`, `minecraft`, `license`, `tags`, `status` ve `mod` adlarını kullanır.

## CLI ve proje yaşam döngüsü

Aşağıdaki komutlar portal kökünden çalıştırılır. `--apply --authorize DIGEST`, ilgili önizlemenin özeti ve kapsam onayıyla kullanılır.

| İşlem | Komut ve sonuç |
| --- | --- |
| Oluştur | `python tools/ketket.py project create --name "Example Pack" --minecraft 26.4 --json` yerel `Beta Projects/datapack-example-pack` deposunu oluşturur. Alternatif olarak `project create --config FILE --json` kullanılır. |
| Önizle | `project create --config FILE --dry-run --json` kimlik ve dosya listesini gösterir. Dosya, Git deposu veya uzak kaynak oluşturmaz. |
| Doğrula ve kaydet | `project validate SLUG --json` runtime, load sürümü, release metadata’sı, CI şablonu ve Git durumunu kontrol eder. `project register SLUG --json` yerel proje tanımlayıcısında kaydı açar. |
| İlk commit | `git status SLUG --local --json` ve `git commit SLUG --branch main --file PATH --message MESSAGE --json`. Üretilen her dosya için ayrı `--file` kullanılır. İlk commit için yazar bilgisi mevcut Git yapılandırmasından alınır. |
| Beta test kurulumu | `deploy install SLUG --json` ve ilgili onay özeti, yapılandırılan test dünyasında `beta-SLUG` hedefini kullanır. Beta kayıtları aktif listeye, toplu deploy’a veya Release Manager’a dahil edilmez. |
| Aktifleştir | `project activate SLUG --json` ve ilgili onay özeti. Yerel depo `Datapacks/datapack-SLUG` konumuna taşınır ve bir `projects.json` kaydı eklenir. Test dünyasında kurulu beta varsa önce onaylı `deploy rollback SLUG` akışını değerlendir. |
| ZIP | `build SLUG --ref HEAD --json`, ardından `verify RUN_ID --json`. Release Core her iki işlemde de seçilen commit’i kullanır. |
| Uzak GitHub hazırlığı | `project remote SLUG --json` ayrı yetkiyle beklenen ad altında boş, private depo kurar. `git push SLUG --branch main --bootstrap --json` yalnız boş private hedefe, kayıtlı proje kimliği ve doğrulama workflow’u bulunan ilk commit’i gönderir. |
| Koruma ve PR | GitHub Actions `verify` başarılı olunca `project protect SLUG --json` ile koruma kapsamı görülür. Onaydan sonra PR, sıkı `verify`, yöneticilere uygulama, force-push ve silme yasağı ile auto-merge doğrulanır. Sonraki değişiklikler mevcut Git Manager push ve PR akışını izler. |

JSON yanıtları slug, namespace, depo, yol, oluşturma dosya listesi, Git ve kayıt durumu, deploy ve build uygunluğu, engeller ve `next_action` içerir. Var olan klasörlerin üzerine yazılmaz. Oluşturma, aynı dosya sisteminde geçici konumda kontrol edilip tek yeniden adlandırma ile görünür olur. Yakalanan hatalar geçici konumu temizler. İşlem zorla sonlandırılırsa gizli bir geçici klasör kalabilir. Aktivasyon günlüğü aynı kapsamla kesilen yerel taşımanın incelenip sürdürülmesini sağlar.

## Platformlar ve mod kimliği

Aktif kayıt GitHub için beklenen depo kimliğini, namespace’i, etiketleri, mevcut runtime kurallarını ve `pack.png` medya yolunu içerir. Galeri yolu başlangıçta boştur. Modrinth ile CurseForge alanları `null` olarak kaydedilir, CLI bunları `unconfigured` gösterir. Yeni sahiplikler `manual` ile başlar. Aktivasyon mod tercihini saklar ve `mod: false` bırakır. Doğrulanmış platform eşlemesi, yayın sahipliği, mod profili ve runtime kabulü mevcut Release Manager kurallarına tabidir. Platform projesi açma ve bağlama ayrı açık onay gerektirir.

Yeni modlar için önerilen kök kimlik slug’daki tireler alt çizgiye çevrilerek türetilir. Sayıyla başlayanlara `pack_` eklenir. Gerekirse uzun kök, slug özetinden türetilen bir son ekle kısaltılır. Mevcut wrapper Modrinth için `mr_<stem>`, CurseForge için `cf_<stem>` üretir. Bu değerler CLI’da öneri olarak gösterilir. Onaylı mod kimliği veya platform eşlemesi yerine kullanılamaz. Tarihsel kimlikler korunmuştur.

## Önceki fazların kapanışı

- Portal Git Manager, CI ve 16 projenin yerel yayın sahipliği PR #9 ile birleştirildi. Uzak `main` commit’i `6774b6da20d56c2d3bfcf515b610fc8c4373e642`. Uzak registry’de 16 kaydın `local` sahipliği, GitHub Actions `verify` ve portal koruma ayarları doğrulandı. [Portal PR #9](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/9), [main doğrulaması](https://github.com/Ketket-s-Datapacks/ketketdatapacks/actions/runs/48653577130).
- Display Cases (`51ea157`), FurniCraft (`ba2db76`, `2eb47c4`) ve Player Shops (`cd47119`) yerel commit’leri uzlaştırma dallarının geçmişinde doğrulandı. Bu depolara yeni yazma yapılmadı.
- Deploy Manager değişiklikleri portalın uzak `main` tabanı üzerinde altı dosyalık `a05d6b7c80c53842fa49a240af84c6a69ac4ef4a` commit’inde hazır. Dal `phase-2.3/deploy-manager-review`. Push ve PR açma bu aday için kullanıcı onayı bekliyor. Project Generator kapsamı ayrı dalda hazırlanmıştır.
- Windows checkout’u iki SHA-256 sabitli wrapper dosyasını CRLF’e dönüştürebiliyordu. Temiz Deploy Manager adayında testler uzak blob baytlarıyla yeniden çalıştırıldı. Project Generator dalı her iki dosya için Git’te LF sabitler. Hash pinleri ve wrapper içeriği korunur.

## Ana sunucu için adoption ve reload planı

Salt okunur incelemede 16 hedefin 13’ü mevcut runtime fingerprint’iyle adoption önizlemesine uygun bulundu. `better-cauldrons`, `better-hanging-signs`, `mannequins`, `display-cases`, `easy-coords`, `furnicraft`, `graves`, `player-shops`, `quick-shulker-boxes`, `silk-fortune-switch`, `stackraft`, `totem-refill` ve `wolf-backpack` için onaydan sonra ayrı `deploy adopt SLUG --json` önizlemeleri alınır. Dünya kapalıyken önizleme fingerprint’i değişmemiş her hedef için ayrı `--apply --authorize DIGEST` kullanılır. Ardından yönetilen durum ve fingerprint tekrar doğrulanır.

| Bekleyen hedef | Korunacak runtime dışı dosyalar |
| --- | --- |
| `Crops Drop Experience/` | `README.md` |
| `Mobs Can Sit on Cushions/` | `README.md` |
| `Expanded Villager Trades/` | `README.md`, `TRADE_CATALOG.md`, `TRADE_SHOWCASE.md` |

Bu üç hedef için, onaydan sonra dosya yolları, boyutlar ve SHA-256 değerleri kaydedilir. Dosyalar dünya ve Git kapsamı dışındaki özel geçiş arşivine kopyalanır ve özetler karşılaştırılır. Kopyalar doğrulandıktan ve kaldırma onaylandıktan sonra yalnız listelenen belgeler kurulum klasöründen çıkarılır. Bu adımlardan sonra üç adoption önizlemesi tekrar alınır. Better Lectern ve Custom NPC Shops beta kurulumları bu kapsamın dışındadır.

Mevcut sunucuda RCON kapalıdır. Güvenli yerel seçenek, sunucu açıldıktan sonra yerel konsoldan `reload` çalıştırıp çıktıyı kontrol etmektir. Otomatik reload gerekirse önce izole test örneğinde loopback bağlantısı, benzersiz yerel parola ve RCON portuna dış erişimi engelleyen ağ kuralı doğrulanır. Ana sunucunun oyun bind adresi mevcut bağlantıları etkileyebilir. Ana sunucunun ayar değişiklikleri, adoption ve reload için kullanıcı onayı beklenir.

## Kabul ve kalan engeller

Kabul projesi geçici bir çalışma alanında oluşturuldu. Senaryolar kuru çalışmanın yazmasız kalmasını, kimlik ve yol çakışmalarını, desteklenmeyen sürümleri, kesilen oluşturma ve aktivasyon işlemlerinin temizlenmesini, başlangıç Git durumunu, izole beta kurulumunu ve geri almayı, aktifleştirme sonrası ZIP build ve SHA-256 doğrulamasını, mod dağıtımının kapalı kalmasını ve onaysız uzak depo isteğinin ağ çağrısından önce reddini kapsar. Yerel bare Git deposu boş private ilk push sözleşmesini doğrular. Kabul, Minecraft süreci başlatmadan dosya kurulumu ve statik doğrulama üzerinden yapıldı.

Gerçek GitHub depo açma ve yeni proje koruması uçtan uca denenmedi. Private branch protection için GitHub organizasyon planı, repo yönetim izni, olası organizasyon ruleset’leri ve gerçek `verify` sonucu ilk yetkili kullanımda kontrol edilmelidir. [GitHub branch protection API](https://docs.github.com/en/rest/branches/branch-protection).

Mevcut aktive edilmiş portal dışında bu fazda yeni uzak proje, ürün yayını veya platform eşlemesi oluşturulmadı. Ana dünya ve sunucu ayarlarına uygulama yapılmadı. Development Center UI kapsam dışındadır.
