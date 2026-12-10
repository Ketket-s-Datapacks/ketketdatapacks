# Ketket’s Datapacks — Phase 1.2 Mod Builder

10 Aralık 2026 · Yerel uygulama ve statik kabul

## Sonuç

Dört pilotun her biri için doğrulanmış Phase 1.1 ZIP’inden Modrinth ve CurseForge JAR’ı üretildi. Sekiz JAR’ın tümü doğrulandı. Ayrı release işlerinde yapılan sekiz tekrar ilk çıktılarla bayt düzeyinde eşleşti. Source ZIP dosyalarının tamamı JAR içinde aynı baytlarla korundu.

## Mimari ve komutlar

[Mevcut CLI](tools/ketket.py), [ZIP ve iş kayıtlarını](tools/release_zip.py) yeniden kullanır. [Mod Builder](tools/release_mod.py) doğrulanmış ZIP’in SHA-256 değerini ve Git içeriğini tekrar kontrol eder. [Wrapper modülü](tools/mod_wrapper.py) iki platformun metadata’sını ve NeoForge giriş sınıfını üretir. Python 3.11 ve yerel Git yeterlidir. JDK yalnızca kabuldeki bağımsız `javap` kontrolünde kullanıldı.

```powershell
python tools/ketket.py build-mod <run-id> --platform modrinth --json
python tools/ketket.py build-mod <run-id> --platform curseforge --json
python tools/ketket.py build-mod <run-id> --platform all --json
python tools/ketket.py verify <run-id> --json
python tools/ketket.py status <run-id> --json
```

`--platform all` registry’de etkin mod hedeflerini kullanır. `--loader` ve `--minecraft` tekrar edilebilir. Örneğin `--loader fabric --minecraft 26.4` yalnızca ilgili profili üretir. Açıkça seçilen desteklenmeyen çift hata verir. Varsayılan build her yapılandırılmış loader için doğrulanmış ZIP’in sürümleri ile loader matrisinin kesişimini kullanır. Mod ID’si tarihsel kanıtla kayda alınmamış projede her iki profil de engellenir.

Mevcut ZIP komutları ve üst düzey `run.json` alanları korunur. `artifacts` listesi ZIP ile mod varyantlarını aynı işte gösterir. Mod girdilerinde platform ve proje kimliği, mod ID’si, dosya/byte/SHA-256, kaynak ZIP SHA-256, commit, ürün sürümü, wrapper sürümü/hash’i, loader-Minecraft matrisi ve doğrulama bilgileri bulunur. Phase 1.1 kayıtları aynı klasörlerde okunur ve ilk Mod Builder işleminde liste eklenir. Aynı profili tekrar istemek mevcut dosyayı ve hash’i doğrular. Eksik, değiştirilmiş ya da kayıtsız bir hedef JAR varsa yeni dosyayla üzerine yazılmaz.

## Yeniden kullanım, wrapper ve lisans

Arşivdeki `New-ModPackage` ve `build_curseforge_mods.py` referansından dört loader için metadata dosya yapıları, tarihsel `mr_` / `cf_` ID’leri, platform bağlantı düzeni ve kaynak ZIP kopyalama deseni korundu. Phase 1.1’in sıralı ZIP girdileri, sabit zaman damgası, sabit dosya modu ve deflate ayarları JAR’da da kullanıldı. Tarihsel araçlar çalıştırılmadı.

Dört tarihsel Modrinth JAR’ı ve CurseForge karşılıkları okunarak karşılaştırıldı. Arşivdeki üçüncü taraf Modrinth sınıfları ve CDN sınıfı için yeniden dağıtım izni doğrulanamadı. Mevcut `LICENSE` dosyaları datapack lisanslarıydı. Bu sınıflar yeni build girdisi olarak kabul edilmiyor. Eski Better Cauldron JAR’ındaki dokuz `stack_*` tarifi, kaynak ZIP’te olmadığı için yeni JAR’larda da bulunmuyor. JAR builder’ın tarif ayıklama filtresi yoktur.

- İlk taraf wrapper sürümü `ketket-datapack-wrapper-v1`. [Profil](tools/wrappers/datapack-v1.json) SHA-256 `5ffcf6629154d4db513f5f717c7c0e3df4a39c52093606f4dda5d8a58323f26c`.
- Özgün NeoForge sınıfı Python tarafından çevrimdışı oluşturulur. Kamuya açık loader anotasyonunu referans alır ve kurucusu oyun işlemi yapmaz. Loader veya Modrinth bytecode’u pakete kopyalanmaz. Forge, yerleşik `lowcodefml` yolunu kullanır. [Forge belgeleri](https://docs.minecraftforge.net/en/latest/gettingstarted/modfiles/), [NeoForge belgeleri](https://docs.neoforged.net/docs/gettingstarted/modfiles/).
- Wrapper bildirimi [0BSD](tools/wrappers/LICENSE) olarak pakette `META-INF/ketket-wrapper-license.txt` içinde yer alır. Bildirim SHA-256 `694ff4e7efec5dccf3ae98858864e15c84977a3c1f21ce0cc765f7ecb51e1237`. Datapack’in orijinal MIT `LICENSE` dosyası aynen korunur. Mevcut profil başka bir datapack lisansı görürse inceleme ister.

## Platform ve loader matrisi

| Profil | Kimlik | Bağlantılar |
|---|---|---|
| Modrinth | Dört pilotun mevcut `mr_` kimliği. JAR içindeki ürün sürümü örneğin `1.0.1`, platform sürüm numarası `1.0.1+mod`. | Mevcut Modrinth proje ID’si, bağımsız GitHub kaynak/issue sayfası, Forge ve NeoForge için Modrinth update JSON. |
| CurseForge | Dört pilotun mevcut `cf_` kimliği ve ayrı CurseForge mod proje ID’si. | Doğrulanan CurseForge mod sayfası ve GitHub kaynak/issue sayfası. Modrinth update JSON eklenmez. |

| Loader | 26.3 | 26.4 | JAR koşulu |
|---|---|---|---|
| Fabric | Statik kabul | Statik kabul | `fabric.mod.json`, Fabric Loader ve `fabric-resource-loader-v0`. [Fabric metadata referansı](https://docs.fabricmc.net/develop/loader/fabric-mod-json). |
| Forge | Statik kabul | Profil dışı | `META-INF/mods.toml`, `lowcodefml`, Forge 66+. 26.4 için Forge dağıtımı resmi Maven ve promosyon listelerinde görülmedi. [Forge Maven metadata](https://maven.minecraftforge.net/net/minecraftforge/forge/maven-metadata.xml). |
| NeoForge | Statik kabul | Statik kabul | `META-INF/neoforge.mods.toml`, JavaFML ve özgün `@Mod` giriş sınıfı. [NeoForge Maven metadata](https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml). |
| Quilt | Statik kabul | Profil dışı | `quilt.mod.json`, Quilt Loader ve Fabric kaynak yükleyicisi. Eski QSL/QFAPI bağımlılığı kullanılmadı. 26.4 resmi Quilt endpoint’i 404 döndürdü. [Quilt Loader metadata](https://meta.quiltmc.org/v3/versions/loader/26.3), [Quilt API durumu](https://quiltmc.org/en/about/faq/). |

Minecraft bağımlılığı her loader metadata’sında ayrı sınırlandırılır. Dört loader’ı taşıyan pilot JAR’ın tamamı için `publication_minecraft` ortak kümesi 26.3’tür. Platform sürüm listesi loader ve Minecraft kombinasyonlarını ayrı temsil edemiyorsa Publisher bu ortak kümeyi kullanmalı. Bir 26.4 ilanı için yalnız Fabric ve NeoForge seçilen ayrı bir iş gerekir.

Uygun Minecraft 26.3/26.4 loader test ortamı yerelde bulunmadı. Her pilot JAR’ın NeoForge anotasyonu bağımsız `javap` ile okundu ve doğrulandı. Bu kontrol Minecraft’ın JAR’ı yüklediğini veya oyundaki verileri çalıştırdığını kanıtlamaz. Tüm artifact’lerde `runtime_status: not_tested` aynen duruyor.

## JAR doğrulaması ve pilot sonuçları

Doğrulama JAR’ı çıkarmadan dosya setini, yolları, tekrarı, boyutu, SHA-256’yı ve runtime dosyalarının ZIP ile birebir eşleşmesini kontrol eder. JSON/TOML metadata’sından mod ID’sini, ürün sürümünü, platform bağlantılarını, loader bağımlılıklarını ve Minecraft aralığını okur. Sınıfı onaylanmış üretimin baytlarıyla, lisansı yerel bildirimle ve JAR içi provenance kaydını release işiyle karşılaştırır. Değişmiş bir mod JAR’ı ZIP’in kendi doğrulama durumunu bozmaz.

Kabul sırasında Python socket erişimi ve Git ağ protokolleri kapalıydı. İlk işler Phase 1.1 ZIP kayıtlarını yeniden kullandı. İkinci işler aynı commit’lerden yeniden ZIP ve JAR üretti. `.local/phase-1.2-acceptance.json` içinde iki iş kimliği, kaynak ZIP hash’i ve artifact ayrıntıları var.

| Pilot | Ürün sürümü | Profil | Mod ID | JAR SHA-256 | Sonuç |
|---|---|---|---|---|---|
| `better-cauldrons` | `0.6` | modrinth | `mr_ketkets_better_cauldrons` | `3f9b32fdca97fd85f353d7927ba6b46788e99c6810451dd1aa69ac19f73f1f74` | İki doğrulama ve bayt eşitliği |
| `better-cauldrons` | `0.6` | curseforge | `cf_ketkets_better_cauldrons` | `9e1cb45be23953dc40423b57f90cdc566b4134492e08f2f4f6f9a79ef5ba1973` | İki doğrulama ve bayt eşitliği |
| `better-hanging-signs` | `6.5` | modrinth | `mr_better_hangingsigns` | `b8d804b733f169caf058c6a7f808a69fa3b25a933a6a794f75bec5757119efc2` | İki doğrulama ve bayt eşitliği |
| `better-hanging-signs` | `6.5` | curseforge | `cf_better_hangingsigns` | `3464eb651ea4a68c35149b652f580785eff6282352f13e63c9bd9a4998b057a8` | İki doğrulama ve bayt eşitliği |
| `expanded-villager-trades` | `1.0.1` | modrinth | `mr_expanded_villager_trades` | `92fe8e62259fbf9e15c85966d841a42c6058397106e09e6d6d6dff4b35b9979b` | İki doğrulama ve bayt eşitliği |
| `expanded-villager-trades` | `1.0.1` | curseforge | `cf_expanded_villager_trades` | `22703d748ade1b09df5f8b28ca6bb16843d2ce85eec4e4b6c30434f876ae54e0` | İki doğrulama ve bayt eşitliği |
| `silk-fortune-switch` | `1.6` | modrinth | `mr_ketkets_silkfortuneswitch` | `525350e95e884d3cdb2d142468e21e0e7d62b46019ca11c4f1d794fd13549fa5` | İki doğrulama ve bayt eşitliği |
| `silk-fortune-switch` | `1.6` | curseforge | `cf_ketkets_silkfortuneswitch` | `53190641af4ffb3b3066ce1678886d8f8ef530cb2e4a2fe577fc35d4012cf90c` | İki doğrulama ve bayt eşitliği |

## Testler ve Phase 1.3 hazırlığı

`python -B -m unittest discover -s tools/tests -v` önceki Release Core testlerini ve yeni Mod Builder fixture’larını çalıştırır. 12 Release Core ve 8 Mod Builder testi geçti. Yeni kapsama doğrulanmamış/değiştirilmiş ZIP, kayıp/değişmiş wrapper ve bildirim, devre dışı profil/kimlik, desteklenmeyen loader-Minecraft çifti, eski kayıt uyumu, deterministik iki platform çıktısı, kimlik ve sınıf bozulması, yabancı runtime, geçersiz ve tekrarlı JAR girdisi ve dosya çakışması girer.

**Phase 1.3 Publisher geliştirmesine hazır.** Publisher, aynı run içindeki statik doğrulanmış artifact’leri, kaynak ZIP SHA-256 bağını, ayrı platform proje kimliklerini ve `publication_minecraft` alanını kullanabilir. Canlı yayın öncesinde runtime kabulü ve kanal sahipliği kontrolleri açık kalıyor. Bu çalışmada push, release, platform upload veya Discord duyurusu yapılmadı. Actions tetikleyicileri, oyun kaynakları, dünya verisi ve tarihsel arşivler değişmedi.
