# Ketket’s Datapacks — Phase 1.3 Publisher

10 Aralık 2026 · Yerel uygulama, mock kabul ve salt okunur platform incelemesi

## Sonuç

Publisher, Release Core ve Mod Builder ile aynı Python CLI, registry ve `run.json` sözleşmesini kullanıyor. Dört mod pilotu ve Wolf Backpack için 23 hedef/artifact çifti dry-run ile kontrol edildi. Canlı yayın, upload, remote tag, push veya mevcut asset değişikliği gerçekleştirilmedi.

## CLI ve uygulama

Komutları portal kökünden çalıştır.

```powershell
python tools/ketket.py preflight <run-id> --public-read --json
python tools/ketket.py publish <run-id> --target all --dry-run --public-read --json
python tools/ketket.py publish <run-id> --target modrinth --type mod --artifact <jar-name> --dry-run --json
python tools/ketket.py resume <run-id> --dry-run --json
python tools/ketket.py status <run-id> --json
```

`--target` hedefi, `--type datapack|mod|all` türü ve `--artifact` kesin dosya adını seçer. `preflight` ve `--dry-run` yalnızca GET taşıması kullanır. `--public-read` kimlik bilgisi göndermeden CurseForge açık metadata aynasını kullanır. Yetkili canlı taşıma bu aynayı kabul etmez. Gelecekte canlı işlem ancak `--authorize <run-id>` ve tüm hedef kontrolleri geçtikten sonra çalışır. `resume` yalnızca o işte kayda alınmış hedefleri ele alır.

[Publisher](tools/publisher.py) yerel doğrulama, hedef seçimi, engeller ve makbuzlar için ortak katmandır. [Platform uyarlayıcıları](tools/publish_platforms.py) standart kütüphaneyle HTTPS ve multipart kullanır. Kaynak ZIP içerik ve hash’i yeniden doğrulanır. JAR için aynı kaynak ZIP’e, sabit wrapper’a ve registry kimliğine bağlı provenance yeniden üretilir. Başka bir pipeline veya ikinci registry eklenmedi.

## Platform sözleşmeleri

| Platform | Uygulanan davranış |
|---|---|
| GitHub | Yalnız ZIP. Yerel ve uzak mevcut `v<version>` etiketi tam commit’e eşleşir. Tag oluşturulmaz. Yalnızca bu artifact’e ait doğrulanabilir bir taslak oluşturma, ZIP ekleme ve taslağı yayınlama yolu vardır. Başka bir taslak veya mevcut public release’te eksik/farklı asset işlemi durdurur. Uzak dosya SHA-256 digest ve boyutla doğrulanır. [GitHub Releases API](https://docs.github.com/en/rest/releases/releases) |
| Modrinth | Registry’deki tek proje ID’si kullanılır. ZIP `datapack`, JAR kendi loader listesi ve `+mod` platform sürümüyle gider. Aynı ürün sürümündeki açık loader/Minecraft varyantları ayrı JAR adı ve `+mod.<matris-kimliği>` alır. Mevcut sürüm proje, loader, ortak Minecraft listesi, bağımlılık, primary SHA-512 ve boyutla uzlaştırılır. [Modrinth API](https://docs.modrinth.com/api/operations/createversion/) |
| CurseForge | ZIP ve JAR ayrı proje ID’lerine, ayrıca ayrı doğrulanmış proje sınıfına gider. Minecraft ve loader etiketleri resmi version-type ve Authors API listesinden çözümlenir. Mevcut file kaydı SHA-1 ve boyutla eşleştirilir. Upload kabulü dosya ID’siyle kaydedilir. İnceleme/işleme evresi `pending_moderation` olarak kalır. Yayın doğrulaması için onay/yayın durumu, kullanılabilir dosya, aynı kategori, tutarlı loader/Minecraft listesi ve aynı zorunlu bağımlılıklar gerekir. [CurseForge Upload API](https://support.curseforge.com/support/solutions/articles/9000197321-curseforge-api), [CurseForge dosya durumları](https://docs.curseforge.com/rest-api/) |

JAR yayın metadata’sı doğrudan `publication_minecraft` ortak kümesini kullanır. Dört loader içeren mevcut pilot JAR’da bu küme 26.3’tür. Örneğin 26.4 için `build-mod <run-id> --platform all --loader neoforge --minecraft 26.4 --json` ayrı bir varyant ekler. Fabric/Quilt Fabric API’ye bağımlı olduğundan bunları Forge/NeoForge ile aynı platform sürümünde zorunlu ortak bağımlılık olarak ilan etmek engellenir. `--loader` ile ayrı JAR varyantları seçilir. Tüm payload’lar kararlı `release` türünü ve commit’teki `release.md` notlarını kullanır.

## Kimlik bilgisi, durum ve tekrar deneme

GitHub için `GH_TOKEN`, `GITHUB_TOKEN` veya GitHub CLI oturumu, Modrinth için `MODRINTH_TOKEN`, CurseForge için resmi okuma anahtarı `CURSEFORGE_API_KEY` ve Authors yazma token’ı `CURSEFORGE_UPLOAD_TOKEN` ya da `CFC_PAT` kullanılır. Eski yerel .env dosyaları otomatik okunmaz. Gizli değerler yalnız ilgili HTTP başlığına gider. İstek/yanıt gövdeleri, token’lar ve ham platform hataları iş kayıtlarına yazılmaz. API yönlendirmeleri izlenmez.

`run.json.publications` platform ve artifact dosya adıyla anahtarlanır. Makbuzda platform proje ID’si, artifact ve SHA-256, ürün/variant sürümü ve commit, platform sürüm/dosya ID’leri, public URL, yayın ve doğrulama durumu, deneme sayısı, UTC zamanı ve sınırlı hata kodları bulunur. CurseForge dosya kimliği, version ID yerine ayrı alanda saklanır. Aynı iş ve aynı proje/sürüm için yerel kilitler kullanılır.

- `uploading` niyeti uzak yazmadan önce atomik kaydedilir. Başarılı uzak dosya, eşleşen hash ile doğrulandığında yeniden yüklenmez.
- Sonuç belirsizse `unknown` kalır. `resume` önce uzak kayıtları kontrol eder. Geçici görünmezlik yeni POST için yeterli kanıt değildir. İlk yazmanın gerçekleşmediği kesinleşmeden tekrar yükleme yapılmaz.
- Kesin reddedilmiş hedef tekrar denenebilir. Diğer başarılı hedeflerin makbuzları korunur. CurseForge moderasyon beklerken dosya ID’si korunur ve public URL verilmez.

## Tek yayıncı geçişi

16 proje için registry’de hedef sahipliği açık. Mevcut release workflow’u bulunan 11 projenin GitHub ve Modrinth sahipliği `actions`, kalan kayıtlar `manual`. Bu fazda hiçbir hedef `local` yapılmadı. [Doğrulama workflow taslağı](docs/examples/datapack-verification.yml) aktif Actions yolunun dışında duruyor. Publisher, yetkiye ek olarak uzak default branch ve yayınlanan tag’deki etkin workflow’ları denetler. İnceleme dışı workflow veya doğrulanamayan uzak durum yazmayı engeller.

Canlı geçiş proje bazında yapılmalı. Önce çalışan/yayımlayan Actions işleri gözden geçirilir ve yayın tetikleyicisi kapatılır. Ardından doğrulama workflow’u incelenip uygun repoya alınır. Var olan public tag değiştirilmez. Sıradaki etiket için yeni workflow ve uzak tag/commit ilişkisi salt okunur doğrulanır. Ancak bundan sonra seçili hedef `local` olarak atanabilir. Canlı değişiklik ve ilk gerçek yayın ayrı yetkilendirme adımlarıdır.

## Kabul sonuçları

Dört mod pilotu ve Wolf Backpack üzerinde anonim salt okunur dry-run yapıldı. Toplam 23 hedef/artifact çifti değerlendirildi. Beş `run.json` dosyasının SHA-256’sı dry-run öncesi ve sonrası eşleşti. Plan sonuçları `.local/phase-1.3-dry-runs.json` içinde.

| Proje | Çift | Uzak gözlem |
|---|---:|---|
| `better-cauldrons` | 5 | 1 eşleşen sürüm yok, 3 uyuşmadı, 1 doğrulanamadı |
| `better-hanging-signs` | 5 | 1 eşleşen sürüm yok, 4 uyuşmadı |
| `expanded-villager-trades` | 5 | 1 eşleşen sürüm yok, 3 uyuşmadı, 1 doğrulanamadı |
| `silk-fortune-switch` | 5 | 1 eşleşen sürüm yok, 4 uyuşmadı |
| `wolf-backpack` | 3 | 2 uyuşmadı, 1 doğrulanamadı |

`conflict` bir tag, sürüm, içerik hash’i veya platform metadata uyuşmazlığını gösterir. `unknown` ulaşım veya yetki nedeniyle doğrulanamamış uzak durumdur. `absent` yalnızca sorgulanan hedefteki gözlemdir ve yazma yetkisi vermez. Özellikle yeni paketlenmiş pilot JAR’ın tarihsel aynı numaralı sürümden farklı olması halinde Publisher eski sürümü değiştirmez.

Tarihsel FurniCraft v7.8 ZIP’i ayrıca arşivden okunarak her platformda tekrar eşleştirildi. Bu kontrol yeni üretilen artifact’lerden bağımsızdır.

| Platform | Okunan kayıt | Hash |
|---|---|---|
| GitHub | [v7.8 asset 856979040](https://api.github.com/repos/Ketket-s-Datapacks/datapack-furnicraft/releases/assets/856979040) | SHA-256 eşleşti |
| Modrinth | [PIEajLd4, listed](https://api.modrinth.com/v2/version/PIEajLd4) | SHA-512 eşleşti |
| CurseForge | [10171865, approved](https://api.curse.tools/v1/mods/1290161/files/10171865) | SHA-1 ve boyut eşleşti |

35 otomatik testin tamamı geçti. Bunlar 12 Release Core, 9 Mod Builder ve 14 Publisher testidir. Test komutu `python -B -m unittest discover -s tools/tests -v`. Önceki Release Core/Mod Builder testleriyle birlikte yeni Publisher testleri dry-run, kaynak reddi, tag/proje/tür uyuşmazlığı, aynı/farklı uzak hash, GitHub taslağı, kısmî başarı, bağlantı kaybı, duplicate engeli, moderasyon, eksik token ve gizli veri maskelemesini kapsar.

## Phase 1.4 hazırlığı

**Release Orchestration geliştirmesine hazır.** Orkestrasyon hazır CLI kontrollerini, platform makbuzlarını ve `resume` durumlarını kullanabilir. Canlı yayın için henüz üç koşul açık. Repo/hedef başına Actions sahiplik geçişi, yayına yetkili kimlik bilgilerinin doğrulanması ve mod artifact’inin SHA-256’sına bağlı yükleyici test kanıtı gerekli. Runtime onayı, yerel artifact kaydında `runtime_status: passed` ile `runtime_acceptance` altında `sha256`, `reference` ve loader başına `tested` Minecraft listesinin birlikte belgelenmesini gerektirir. Bu çalışmada loader testi veya canlı API yazma testi yapılmadı. Sunucu, dünya, arşivler, public tag’lar ve etkin Actions dosyaları korunuyor.
