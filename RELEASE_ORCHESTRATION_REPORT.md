# Ketket’s Datapacks — Phase 1.4 Release Orchestration

10 Aralık 2026

## Mimari ve iş kaydı

`tools/ketket.py` mevcut Release Core, Mod Builder ve Publisher’ı tek CLI üzerinden sunar. `tools/release_flow.py` bu bileşenleri çağırır ve `.local/runs/<run-id>/run.json` içindeki `orchestration` alanını günceller. Portal registry’si `projects.json` ve mevcut platform makbuzları kullanılır. CLI, agent ve ilerideki yerel arayüz için aynı JSON sözleşmesi geçerlidir. Düşük seviyeli `plan`, `prepare`, `build`, `verify`, `build-mod`, `preflight` ve `publish` komutları kendi akışlarında kullanılabilir.

Orkestrasyon proje ve Git durumunu çözer, hedefleri ve sürümü belirler, mevcut metadata hazırlayıcısını çağırır ve inceleme için durur. Açık `resume --ref` çağrısı, hazırlama tabanından türeyen commit’in beklenen sürüm satırını, onaylanan notları ve Minecraft kapsamını içerdiğini doğrular. Commit’in dosya farkı yalnızca hazırlanmış release metadata dosyalarını kapsayabilir. Paketleme bu commit’ten ZIP’i ve isteğe bağlı JAR’ları oluşturur, ardından statik doğrulama çalışır. Preflight, yetkilendirilmiş yayın, istenirse Discord ve temizleme sonraki aşamalardır.

`orchestration.stages` her aşama için `pending`, `completed`, `failed` veya `blocked` durumunu ve hata kodlarını döndürür. `status` iş kimliğini, ürünü, sürümü, commit’i, artifact listesini ve hash’lerini, makbuzları, preflight bulgularını, `blockers` ile `next_action` alanını verir. İlk sürüm hazırlama komutu değişiklikleri kaydettiğinde commit onayı için çıkış kodu 1 ile birlikte iş kaydını döndürür. Hazırlama öncesi `HEAD`, not girdisi ve kaynak metadata yeniden kontrol edilir.

## CLI kullanımı

Aşağıdaki örnekler portal kökünden çalıştırılır. `RUN_ID` ile `COMMIT` yer tutucudur. `--minecraft` ve `--loader` tekrarlanabilir. `--target` GitHub, Modrinth, CurseForge veya `all` kabul eder. `--type` `datapack`, `mod` veya `all` kabul eder.

```powershell
python tools/ketket.py release expanded-villager-trades --dry-run --json
python tools/ketket.py release expanded-villager-trades --version 1.0.2 --notes-file notes.md --minecraft 26.4 --target modrinth --type mod --loader fabric --json
python tools/ketket.py release wolf-backpack --bump --notes-file notes.md --type datapack --json
python tools/ketket.py resume RUN_ID --ref COMMIT --json
python tools/ketket.py resume RUN_ID --dry-run --json
python tools/ketket.py status RUN_ID --json
python tools/ketket.py resume RUN_ID --preflight --public-read --json
python tools/ketket.py clean RUN_ID --json
```

Mevcut bir commit’ten yerel build için `release <slug> --ref <commit> --json` kullanılır. `release --dry-run` planı çevrimdışı hesaplar. `resume --dry-run` yalnızca mevcut iş kaydını okur. `resume --preflight` GET tabanlı platform sonuçlarını iş kaydına ekler. Canlı yayın komutu `python tools/ketket.py resume RUN_ID --authorize RUN_ID --json` biçimindedir. Discord istenirse aynı çağrıya `--announce` eklenir. Yetki her canlı resume çağrısında tekrar açıkça verilir. Git commit, tag ve push kullanıcı denetiminde kalır. Yerel ve uzaktaki ürün tag’i, Actions tanımları, hedef sahipliği, kaynak notu ve runtime kabulü mevcut Publisher denetimlerinden geçer.

## Mod varyantları

`tools/release_flow.py`, `tools/wrappers/datapack-v1.json` içindeki Phase 1.2 loader/Minecraft matrisini seçilen proje, sürümler ve platform profilleriyle kesiştirir. Platformda tek bir JAR’ın Minecraft ve loader etiketleri bütün kombinasyonları temsil ettiğinden her JAR yalnızca tamamen desteklenen bir kombinasyon kümesini kapsar. Planlayıcı çakışmasız kapsam için grup başına minimum varyant sayısını hesaplar. Fabric ve Quilt’in Fabric API bağımlılığı Forge ve NeoForge’a yayılmaz. Wrapper SHA-256’sı, varyant adları, platform proje kimlikleri ve gerekli artifact hedefleri iş oluşturulurken sabitlenir. Runtime kanıtı gereken JAR’ları Publisher engellemeye devam eder.

Expanded Villager Trades için Modrinth ve CurseForge’da ayrı ayrı şu dört varyant üretildi.

| Loader kapsamı | Minecraft Java |
| --- | --- |
| Fabric | 26.3, 26.4 |
| Quilt | 26.3 |
| Forge ve NeoForge | 26.3 |
| NeoForge | 26.4 |

## Discord ve kesinti yönetimi

`tools/release_delivery.py` mevcut botun `src/announce-cli.js` girişini ve `src/announcements.js` şablonunu kullanır. Bot proje adı ve ikonunu mevcut katalog üzerinden çözer. Duyuru, commit’teki sürüm notlarını, doğrulanmış Minecraft sürümlerini ve yeniden kontrol edilen public sürüm bağlantılarını içerir. CurseForge moderasyonu public doğrulama sayılmaz. `KETKET_DISCORD_BOT` ile bot dizini açıkça verilebilir. Varsayılan dizin bu çalışma alanındaki `Desktop/discordbot` yerleşimini izler.

Başarılı ZIP ve JAR’lar SHA-256 kontrolünden sonra yeniden kullanılır. Publisher kaydedilmiş platform kimliklerini ve makbuzları eşleştirir. Ağ hatasından sonra belirsiz yazma işlemleri kendiliğinden tekrar gönderilmez. Discord gönderimi öncesi durum kaydedilir. Sonuç belirsizse sonraki yetkili resume yalnızca kanal geçmişinde eşleşen mesajı arar. Aynı proje/sürüm için farklı içerikli bir mesaj varsa manuel uzlaştırma gerekir. Sonuç bulunduğunda mesaj ID’si ve URL iş kaydına işlenir. Yarıda kalmış metadata hazırlaması için çalışma ağacı incelenir ve yalnızca beklenen metadata farkına sahip bir commit bağlanabilir. Başarılı bir build’in dosyası değişmişse iş engellenir ve kayıtlı hash’e sahip kopyanın geri getirilmesi gerekir.

## Temizleme

`clean RUN_ID --json` yalnızca önizleme yapar. `clean RUN_ID --apply --json` dondurulmuş bütün hedefler public doğrulandığında ve istenen duyuru sonuçlandığında silme aşamasına geçebilir. Her zorunlu uzak dosyanın platform kimliği yeniden kontrol edilir. Yetkili CDN adresinden kimlik bilgisi iletilmeden indirilen baytların boyutu ve SHA-256’sı yerel kayıtla karşılaştırılır. Bir hedef eksikse veya hash farklıysa dosyalar tutulur. Yalnızca iş dizinindeki kayıtlı ZIP/JAR adları silinir. Sadece mod hedefleyen işin uzak kopyası bulunmayan ara ZIP’i, makbuzlar, commit ve hash kayıtları, tarihsel arşivler ve diğer dosyalar korunur. Kesintiden sonra temizleme aynı listeyle ve yeni uzak doğrulamayla sürdürülebilir.

## Test sonuçları

`python -B -m unittest discover -s tools/tests -v` başarılı. Önceki 35 test ve dört yeni orkestrasyon testi ile toplam 39 test geçti. Yeni fixture’lar çevrimdışı planı, yazmasız dry-run’ı, sürüm hazırlamayı, açık commit onayını, build ve resume’u, tam loader kapsamını, değiştirilmiş artifact’i, açık yayın yetkisini, kısmi yayını, CurseForge moderasyonunu, Discord kayıp yanıtını ve hash doğrulamalı temizlemeyi kapsar. Sahte HTTP indirmesinde farklı baytlar reddedildi ve doğru kopya kabul edildi. Bot için `npm run check`, gerçek CLI ile çevrimdışı embed önizlemesi ve sahte kanal geçmişiyle mükerrer duyuru denetimi geçti.

## Kabul ve kalan engeller

| Proje ve iş | Yerel build ve resume | Salt okunur preflight |
| --- | --- | --- |
| Expanded Villager Trades 1.0.1 · `expanded-villager-trades-v1.0.1-4e1823c43964-6a5ee4cb` | 1 ZIP, 8 JAR, 11 hedef. Statik doğrulama geçti, resume dosya hash ve zaman damgalarını korudu. | Engellendi. JAR’larda runtime kanıtı eksik. Uzak tag ve Actions doğrulanamadı. Bazı mevcut platform kayıtlarında kimlik veya artifact eşleşmesi sağlanamadı. |
| Wolf Backpack 1.1 · `wolf-backpack-v1.1-a13b23471af2-8a1de703` | 1 ZIP, 3 hedef. Statik doğrulama geçti, resume dosya hash ve zaman damgalarını korudu. | Engellendi. Yerel ürün tag’i seçilen commit ile eşleşmiyor. Uzak tag ve Actions doğrulanamadı. Modrinth ve CurseForge mevcut kayıtlarıyla eşleşme sağlanamadı. |

İki kabul işi de var olan commit’lerle çalıştırıldı. Her iki public preflight’ta onaylı commit notları ve yerel Publisher sahiplik ataması eksik çıktı. Public okuma modu kimlik bilgilerini kullanmadığı için bu çalışma kimlik bilgilerinin gerçek durumunu doğrulamadı. Uzak tag ve Actions hakkındaki sonuçlar erişilebilir kanıtın sınırını gösterir. Her iki temizleme önizlemesi gerekli makbuzlar oluşmadığı için yerel paketleri tuttu. Discord şablonu Node CLI’nin çevrimdışı önizlemesinde yalnızca verilen doğrulanmış bağlantı ve Minecraft alanıyla çalıştı.

Phase 1.5 için hedef sahipliği ve Actions geçişi, yetkili ağ üzerinden tam preflight, onaylı notes/commit/tag zinciri, hash’e bağlı mod runtime kanıtı ve canlı Discord ile public indirme/temizleme kabulü bekliyor. Bu fazda uzak yayın, upload, Discord gönderimi veya Git push yapılmadı. Aktif workflow’lar, oyun kaynakları, sunucu dünyası ve tarihsel arşivlere dokunulmadı.
