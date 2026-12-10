# Ketket’s Datapacks — Phase 2.2 Deploy Manager

10 Aralık 2026

## Durum

Deploy Manager mevcut Python CLI ve proje registry’sine eklendi. Çalışma ağacı veya yerel Git ref’inden seçilen runtime dosyaları, ürün sürümü veya release artifact’i üretmeden test dünyasına aktarılabilir. Ana sunucuda yapılan bu faz işlemleri salt okunur envanter ve plan önizlemesiyle sınırlı kaldı.

## Sunucu ve yerel ayar

| Öğe | Gözlem |
| --- | --- |
| Sunucu kökü | `C:/Users/Efe/Desktop/serverdp` |
| Aktif dünya | `server.properties` içinde `level-name=world` |
| Datapacks | `serverdp/world/datapacks` altında 18 klasör ve 0 ZIP |
| Aktif eşlemeler | 16 kayıt, paketlerin birincil namespace’leriyle mevcut klasör adlarına eşlendi. Mevcut hedefler Deploy Manager kaydı olmadan `unmanaged` görünüyor. |
| Beta | Better Lectern ve Custom NPC Shops registry dışında. Envanterde görünüyor ve deploy hedefi olarak seçilemiyor. |
| Başlangıç ve konsol | `run.bat`, Java `-jar` ile etkileşimli konsol başlatıyor. Bu fazda ayrı bir çalışan `server.jar` süreci görülmedi. |
| Reload | `enable-rcon=false`. Parola yapılandırılmamış. Ana sunucu için otomatik reload kapalı. |

Tek profil, Git tarafından yok sayılan `.local/deploy.json` dosyasındadır. Profil mutlak `server_root`, `world`, `reload` ve isteğe bağlı slug → klasör `targets` eşlemesi içerir. Profil dizinleri gerçek yollar üzerinden denetlenir ve `world` değeri `server.properties` ile eşleşir. Ortam ayarı Git’e eklenmedi. Sunucu ayarları, portlar, parola ve dünya dosyaları yerinde korundu.

## CLI

Portal kökünden çalıştır. Mutasyon komutlarının varsayılanı önizlemedir. Ana sunucudaki gerçek işlem için kullanıcı onayını al ve aynı komuta `--apply --authorize DIGEST` ekle.

```powershell
python tools/ketket.py deploy status --all --json
python tools/ketket.py deploy install wolf-backpack --json
python tools/ketket.py deploy adopt wolf-backpack --json
python tools/ketket.py deploy update wolf-backpack --json
python tools/ketket.py deploy update wolf-backpack --ref v1.1 --json
python tools/ketket.py deploy update --all --dry-run --json
python tools/ketket.py deploy rollback wolf-backpack --json
python tools/ketket.py deploy recover wolf-backpack --json
python tools/ketket.py deploy reload --json
```

`install` boş hedefte yeni yönetilen klasör oluşturur. `adopt` mevcut, güvenli runtime klasörünü ayrı onayla kayda alır ve paket dosyalarını yeniden yazmaz. Yabancı içerik, bağlantı, hash sapması veya aynı namespace’i taşıyan diğer klasör veya ZIP işlemi engeller. ZIP’ler envantere girer. Yeni kurulum biçimi klasördür. Toplu güncellemede her proje ayrı sonuç verir. Dosya ekleme, değiştirme, kaldırma ve aynı kalma sayıları, engeller ve `next_action` makine çıktısında yer alır.

## Kaynak ve dosya geçişi

`tools/deploy_manager.py`, aktif repo’yu çözümlemek için mevcut registry ve Git doğrulamasını kullanır. Çalışma ağacından commit edilmemiş runtime okunabilir. `--ref` yalnız belirtilen commit ağacını okur ve çalışma ağacındaki değişikliklere bakmaz. Release Core runtime allowlist’i iki kaynak türünde de kullanılır. Geliştirme script’leri ayrıca elenir. Kök `pack.mcmeta`, kayıtlı namespace, path ve JSON denetimleri statiktir. Ürün sürüm belgesi, yeni Git commit’i ve yayın yoktur.

`tools/deploy_store.py`, sunucu kökünün Git dışındaki `.ketket-deploy` dizininde hazırlık alanı ve SHA-256 kayıtlarını tutar. Aktif paketin dışında dosyalar hazırlanır ve doğrulanır. Değişmeyen runtime dosyaları mümkünse hardlink ile yeniden yazılmadan taşınır. Dosya sisteminin izin vermediği durumda zaman damgası korunarak kopyalanır. Kaldırılan dosyalar yeni ağaçta yer almaz. Önceki kurulum için bağımsız snapshot alınır.

Mutation sırasında sunucu düzeyinde Deploy Manager kilidi ve Minecraft dünya dosyasındaki mevcut `session.lock` byte-range kilidi tutulur. Çalışan Minecraft kurulumuna swap yapılmaz. Taşımalar aynı dosya sisteminde yapılır. Windows’ta dolu iki klasörün taşınması iki işlem olduğundan süreç zorla kapanırsa hedef kısa süreyle görünmeyebilir. Transfer boyunca yarım bir klasör görünmez. Kalıcı journal sayesinde yakalanabilen hata eski hedefi geri getirir. Süreç kapanmasında `deploy recover` aynı hedef ve hash’lerle geçişi tamamlar veya önceki durumu geri getirir. `recover` çalıştırılana kadar ilgili paketin yeni mutasyonu engellenir.

Her proje için güncel kayıt ve bir önceki başarılı kurulumun bağımsız snapshot’ı tutulur. İlk kurulumun önceki durumu yokluk olabilir. Rollback kurulum dosyalarını eski snapshot’a döndürür ve önceki durum yoksa sadece ilgili kurulum klasörünü kaldırır. Oyuncu verileri, entity NBT’si, scoreboard ve storage değerleri datapack rollback’inin kapsamı dışındadır. Bir paketin `load` işlevinin dünyada yaptığı değişiklikler ayrıca ele alınmalıdır.

## Reload

Deploy ve reload ayrı komutlardır. Birden fazla paket değişiminden sonra tek reload çağrısı kullanılabilir. Bağlayıcı yalnız yerel yapılandırma açıkça RCON seçtiğinde ve mevcut sunucu ayarları loopback ile uyumlu olduğunda sabit `reload` komutunu gönderir. Parola yerel `server.properties` üzerinden okunur. JSON ve durum kayıtlarında parola tutulmaz. Ağ yanıtı erişilebilirlik ve komut kabulü için kullanılır. Vanilla asenkron başladığını bildirdiğinde `accepted_unconfirmed` döner. Timeout, başarısız veya belirsiz reload, daha önce doğrulanmış dosya aktarımından ayrı kaydedilir. [Minecraft Java RCON protokolü](https://minecraft.wiki/w/RCON)

Ana sunucunun mevcut modunda elle reload gerekiyorsa etkileşimli Minecraft konsolu kullanılabilir. Bu fazda port açma, ayar değiştirme ve ana dünyada reload kapsam dışında kaldı.

## Doğrulama

Otomatik suite `python -B -m unittest discover -s tools/tests -v` ile 59 test içeriyor. Önceki 48 test ve 11 Deploy Manager testi geçiyor. Fixture’lar çalışma ağacı ve Git ref, ilk kurulum, seçili güncelleme, değişmeyen dosyanın atlanması, kaldırılan runtime, yönetilmeyen içerik, ZIP çakışması, traversal, symlink veya junction, scope değişimi, başarısız swap, kesinti sonrası recovery, rollback, kısmi batch ve reload hatasını kapsıyor.

Ayrı bir **Vanilla Minecraft 26.4** sunucusunda canlı dünya kilidi varken kurulum reddedildi. Sunucu durdurulduğunda Wolf Backpack kuruldu. Yeniden başlatılan süreç loopback RCON üzerinden reload komutunu kabul etti ve vanilla konsolunun etkin paket listesinde `file/wolf-backpack` görüldü. Son rollback yalnız test paketini kaldırdı. Kurulum ve rollback öncesi/sonrası `level.dat` baytları ilgili işlem boyunca aynı kaldı. Ana dünyada bu adımlardan hiçbiri uygulanmadı.

Ana sunucudaki salt okunur önizlemede 13 mevcut klasör güvenli kayıt için aday. Crops Drop XP ve Mobs Sit Cushions içindeki `README.md`, Expanded Villager Trades içindeki `README.md`, `TRADE_CATALOG.md` ve `TRADE_SHOWCASE.md` kayıt almayı engelliyor. Belgeleri koruyan ayrı bir geçiş veya mevcut dosyalara ilişkin kullanıcı kararı gerekiyor. Ana sunucu için `.ketket-deploy` dizini oluşturulmadı.

## Phase 2.1 kapanışı

Portal adayı `phase-2.2/git-manager-activation` dalı, önceki `a490d27` Git Manager adayını, portal `verify` workflow’unu ve uzak datapack `main` doğrulaması bulunan 16 projenin `local` yayın sahibi kaydını taşır. **Onay kapsamı** `701a37e45b91f30656696a8e6304022779b0095d` head’i ve uzak `main` tabanı `f07cbcd66b317499215a8064b3a9457d20d7fe90` ile sınırlıdır.

1. Git Manager ile belirtilen aday branch’i tek ref olarak gönder ve inceleme PR’ı aç.
2. Tam PR SHA’sında portal `verify` kontrolünün başarısını ve GitHub Actions kaynağını doğrula. Ardından daha önce onaylanan portal korumasını uygula. PR zorunlu, bağımsız reviewer sayısı 0, `verify` zorunlu, force-push ve silme kapalı, auto-merge açık.
3. Aynı SHA’yı Git Manager ile merge et. Uzak `main` kontrolü ve 16 owner kaydı tekrar okunsun. Yerel canonical çalışma ağacı kirliyse fetch-only kullan ve dosyalara müdahale etme.

Display Cases `0df5e7186223`, FurniCraft `b6a88753b37c` ve Player Shops `8dc0581f6d7a` uzlaştırma dalları ayrı yerel worktree’lerde incelendi. Önceden var olan yerel commit’ler ve doğrulama workflow’unu taşıyan uzak atalar bu dallarda korunuyor. Bu üç dal portal adayına dahil değildir. Yerel çalışma ağacı, ürün tag’ları ve public yayınlar korundu.

Bu aday ve kapsamlı GitHub planı açık onay bekliyor. Aday dal yerelde ve uzak portal `main` hâlâ `f07cbcd`. Portal CI, portal korumasının uygulanması, merge ve uzak registry owner kaydı onaya bağlı. Phase 2.2 Deploy Manager değişiklikleri bu portal adayının dışında.
