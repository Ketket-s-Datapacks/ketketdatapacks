# Development Center nihai kabul raporu

11 Aralık 2026 · Faz 3.3

## Durum

Dört Manager günlük yerel kullanım için hazır. Uçtan uca kabul, yeni bir beta projeden gerçek izole Minecraft runtime testine, sahte yayın/duyuruya ve hash kontrollü temizliğe kadar yürütüldü. Ana test dünyasındaki 16 aktif paket yönetilen duruma alındı. Bu fazda public ürün yayını oluşturulmadı.

İlk gerçek yayın, bir sonraki ürün değişikliğiyle hazırlanabilir. Hedef kimlikleri, sahibi, bağlantısı, commit/tag ilişkisi, artifact SHA-256 değerleri ve varsa JAR’ın loader/Minecraft kabul matrisi seçilen run için yeniden doğrulanır. Gerçek platform yazması ve Discord açık kullanıcı onayı gerektirir.

## Windows başlatıcısı

Masaüstündeki **Ketket Datapacks Development Center** kısayolu, marka ikonuyla oluşturuldu. Portal içindeki `Development Center.cmd` de çift tıklamayla çalışır. Başlatıcı Python 3.11 veya üzerini bulur, portalı kendi yolundan çözümler ve loopback Studio hazır olunca varsayılan tarayıcıya yeni tek kullanımlık bağlantı verir. Aynı portalın mevcut örneği yeniden kullanılır.

`Development Center.cmd stop` kontrollü kapatır. Çalışan veya sıradaki işler varsa kapatma reddedilir. `Development Center.cmd shortcut` kısayolu oluşturabilir. Terminalden `python tools/ketket.py studio` da kullanılabilir. Başlatma hataları terminalde, yönetilen örneğin son başlatma kaydı `.local/studio-launch.log` dosyasındadır. Launcher oturum anahtarını bu loga yazmaz.

## Mimari ve Manager yetenekleri

| Bileşen | Nihai kapsam |
| --- | --- |
| Git Manager | Portal ve proje durumu, seçili dosya commit’i, fetch/sync, kapsamlı push/PR, CI kontrolü, exact-head merge/auto-merge |
| Deploy Manager | Yönetilen ve yönetilmeyen kurulumlar, önizlemeli install/adopt/update/rollback/recover, dünya kilidi ve yapılandırılmış yerel reload |
| Release Manager | Dondurulmuş hedef kümesi, Git’e bağlı metadata ve tag, ZIP/JAR, statik ve runtime kanıt, preflight, aynı run ile uzlaştırma ve hash doğrulamalı temizleme |
| Project Generator | Şablon, dry-run, yerel beta kayıt ve deploy, aktivasyon, private GitHub hazırlığı |
| Development Center | Python loopback HTTP, HTML/CSS/Vanilla JS, mevcut CLI iş mantığı ve oturuma bağlı önizlemeler. Launcher aynı HTTP sunucusunu kullanır. |

Release hedefi tekrarlanabilir. Örneğin `--target github --target modrinth`, `--target modrinth --target curseforge` ve tek hedef ayrı geçerli seçimlerdir. `all` tek başına veya varsayılan olarak kullanılır. Registry’de yapılandırılmamış hedefler ya da geçersiz artifact türü reddedilir. Resume, duyuru ve temizlik işte sabitlenen aynı artifact/hedef kümesini kullanır.

Dashboard sık kullanılan işlemlere bağlanır. Git ve Deploy tablolarında arama, proje ikonları, toplu seçim ve durum göstergeleri bulunur. Projects detayından Manager’a geçerken seçili proje korunur.

[Dashboard](docs/screenshots/development-center-final-dashboard.png) · [Git Manager](docs/screenshots/development-center-final-git.png) · [Deploy Manager](docs/screenshots/development-center-final-deploy.png) · [Project Generator](docs/screenshots/development-center-final-project.png) · [Release ve runtime](docs/screenshots/development-center-final-release.png)

## CLI ve AI kullanımı

[Ketket CLI hızlı başvuru](docs/ketket-cli.md), `AGENTS.md` üzerinden erişilir. Komut örnekleri, önizleme, digest, `ok`, `error.code`, `blockers` ve `next_action` sözleşmelerini kapsar.

```powershell
python tools/ketket.py git status --all --local --json
python tools/ketket.py deploy status --all --json
python tools/ketket.py project create --name "Example" --minecraft 26.4 --dry-run --json
python tools/ketket.py release SLUG --bump --target github --target modrinth --dry-run --json
python tools/ketket.py runtime RUN_ID --artifact FILE.jar --loader fabric --minecraft 26.3 --dry-run --json
```

## Runtime kabulü

`runtime` komutu ve Studio’daki **Isolated runtime acceptance** aynı Manager’ı kullanır. Kayıtlı JAR, SHA-256, Java ve kurulu loader girdileri, Minecraft sürümü ve artifact matrisi önizlenir. Gerçek çalıştırma açık EULA kabulü ve yetki özeti gerektirir. Mevcut `runtime_acceptance.py` ve `runtime_upgrade.py` araçları kullanılır. EVT için mevcut villager denetimi ve hazırlanan tarihsel JAR akışı korunur. Yeni genel JAR’larda loader açılışı, paket görünürlüğü, namespace load fonksiyonu, registry hataları ve temiz sunucu kapanışı denetlenir.

Başarılı doğrulama yalnız test edilen loader/Minecraft hücresine ve o JAR’ın SHA-256 değerine bağlanır. Tüm ilan edilen hücreler tamamlanmadan JAR’ın toplam kabulü `passed` olmaz. Yeni normal runtime oturumlarında kanıt JSON’u ve loglar saklanır, geçici instance kaldırılır. Tarihsel upgrade kanıtı kendi ayrılmış dizininde tutulur.

Bu kabulde Minecraft 26.3 ve Fabric 0.20.1 gerçek Java süreciyle izole fixture üzerinde geçti. Diğer kombinasyonlar bu fazda yeniden sınanmadı. Yerel kanıt `.local/phase-3.3-e2e-evidence/`, özet `.local/phase-3.3-e2e-result.json` içindedir.

## Ana test dünyası

13 uygun kurulum için güncel adoption önizlemesi alındı. Diğer üç kurulumdaki beş belge kullanıcı onayıyla önce özel arşive kopyalandı ve SHA-256 ile doğrulandı. Ardından yalnız bu beş özgün belge kurulum klasörlerinden arşivdeki ayrı `originals/` dizinine taşındı. Arşiv `Archives/Server Adoption 20261211-021430/` içindedir. `MANIFEST.json` yolları ve özetleri içerir.

**16/16 aktif kurulum yönetiliyor.** Önce ve sonra 16 runtime özetinin tamamı eşleşti. Better Lectern ve Custom NPC Shops beta kurulumları yerinde. Dünya verisi, oyuncu verisi, entity NBT ve scoreboard üzerinde işlem yapılmadı. Sunucu dünya kilidi kullanıldı. Reload elle yapılabilir. RCON kapalı kaldı. Gerekirse önce ayrı bir test örneğinde loopback erişimi, dış RCON portunu engelleyen firewall kuralı ve güçlü yerel parola doğrulanır. Ana sunucuda ayar değişikliği ayrı onay ister.

## GitHub ve güvenlik

- [Project Generator PR #11](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/11) birleşmişti. [Foundation PR #12](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/12) ve [Manager UI PR #13](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/13) ayrı kapsamlarla, kullanıcı onayı ve exact-head CI sonrasında sırayla birleşti.
- Manager UI birleşmesinden sonra kanonik portal `main` ve `origin/main` birlikte `8dc10f1` noktasına getirildi. Yerel dosyalar ve uzlaştırma dalları korundu. Önceki kanonik referans `phase-3.3/canonical-before-update` dalında saklandı. [Uzak main CI](https://github.com/Ketket-s-Datapacks/ketketdatapacks/actions/runs/48670759037).
- Sıkı `verify`, admin uygulaması, force-push ve silme yasağı doğrulandı. Onaylı ekran işlemleri kapsamı yeniden okur ve stale SHA/digest durumunda durur. Host, Origin, CSRF, loopback oturumu ve CLI allowlist sınırları korunur. Launcher’ın ayrı kontrol anahtarı yalnız Git dışındaki yerel durumda bulunur. Açılışta platforma otomatik sorgu yapılmaz.

## Uçtan uca kabul

1. Launcher tek Studio örneğini yeniden kullandı ve yeni oturum bağlantısı verdi.
2. Tarayıcıda beta oluşturuldu ve kaydedildi. Runtime kaynak değişikliği izole test dünyasına deploy edildi, doğrulandı ve geri alındı.
3. Proje aktifleştirildi ve açık dosya seçimli Git commit’i oluşturuldu. Yerel bare remote ve mock GitHub üzerinde push/PR çalıştı. Başarısız CI merge’i engelledi, başarılı CI exact-head merge’e izin verdi.
4. GitHub ve Modrinth ile sınırlandırılan release hazırlandı. ZIP ve Fabric JAR statik doğrulamadan geçti. İzole gerçek Minecraft testi aynı JAR’ın SHA-256 değerine bağlandı.
5. Sahte platformlara yayınlandı. Discord mock duyurusu bir kez gönderildi. Aynı run yeniden yürütülünce yükleme veya duyuru tekrarlanmadı. Eşleşen uzak kopya kanıtı sonrasında yalnız takip edilen ZIP/JAR temizlendi.

Testlerden biri Windows’un sistem satır sonu ayarı yüzünden yeni Git checkout’unun temiz görünümünü bozabildiğini ortaya çıkardı. Yeni Generator checkout’larında Git satır sonu davranışı sabitlendi. Mevcut proje dosyaları yeniden biçimlendirilmedi.

### Kapanış doğrulaması

Tam otomatik paket ayrı inceleme çalışma ağacında yeniden çalıştırıldı. Toplam **90 test**, **90 başarılı**, **0 başarısız**, **0 atlanan**. Python unittest paketi başarılı çıkış koduyla tamamlandı. Kapanışta uygulama kodu değiştirilmedi.

Kanonik portal verileriyle Dashboard, Git Manager, Deploy Manager, Project Generator ve Release Manager ekranları 1440 piksel ve 390 piksel genişlikte geçti. Git ve deploy filtreleri, açık runtime seçenekleri ve tema geçişi çalıştı. Tarayıcıda JavaScript hatası veya açılışta dış istek görülmedi. Kayıtlı ekran görüntüleri yukarıdadır.

Masaüstü kısayolunun hedefi ve çalışma dizini kanonik portalla, ikon yolu yerel marka ikonuyla eşleşti. Display Cases, FurniCraft ve Player Shops uzlaştırma dalları korundu.

## Kalan operasyonel koşullar

Arşivde korunan önceki yapılandırma ayrı bir işlemde ve yalnız GET istekleriyle yeniden doğrulandı. Modrinth hesap erişimi ve iki pilot projede Owner üyeliği, CurseForge Core proje okumaları ve CurseForge Authors erişimi geçti. Yeni token oluşturulmadı. Canlı upload kapsamı bu okumalarla doğrulanmış sayılmaz.

Operasyonel kapanışta mevcut Modrinth ve CurseForge değerleri Git dışında kalan, Windows kullanıcı hesabına bağlı DPAPI korumalı yerel depoya alındı. Studio ve CLI aynı depodan salt okunur bağlantı kontrolünü geçti. Tarayıcı API yanıtlarında değerlerin bulunmadığı doğrulandı. Bu bağlantı düzenlemesinden sonra 34 ilgili otomatik test geçti. İlk gerçek yayında seçilen run için `preflight` ve mevcut yayın onayı hâlâ gereklidir. Bir sonraki gerçek ürün güncellemesinde hedef, commit/tag ilişkisi, artifact özeti ve varsa JAR runtime matrisi onaya sunulur. Canlı ürün yayını veya gerçek Discord duyurusu yapılmadı. RCON ayarları ve mevcut dünyalar korundu.
