# Ketket’s Datapacks — Phase 1.1 Release Core

10 Aralık 2026 · Yerel geliştirme ve doğrulama

## Sonuç

Release Core, portalın `tools/` dizininde tek Python CLI olarak hazır. 16 proje registry’den çözüldü ve mevcut Git commit’lerinden 16 ZIP statik doğrulamadan geçti. Expanded Villager Trades ve FurniCraft için ikinci build ve verify aynı SHA-256 değerini verdi. Kabul çalışması oyun deposunda release metadata’sı hazırlamadı ve oyun dosyalarını değiştirmedi.

## Mimari ve kullanım

Python 3.11 ve Git yeterli. [CLI](tools/ketket.py) komut sözleşmesini, [kaynak modülü](tools/release_source.py) registry/Git/sürüm kurallarını, [ZIP modülü](tools/release_zip.py) artifact ve yerel iş kayıtlarını yönetir. Checkout adı ve konumu registry’den çözülür. Araç Git kökünü ve GitHub `origin` kimliğini kontrol eder. Beta, arşiv ve sunucu dizinlerine otomatik geçiş yoktur.

Komutları portal kökünden çalıştır.

```powershell
python tools/ketket.py list --json
python tools/ketket.py info player-shops --json
python tools/ketket.py plan player-shops --version 4.11 --json
python tools/ketket.py prepare player-shops --version 4.11 --notes-file C:/path/to/notes.md --minecraft 26.3 --minecraft 26.4 --json
python tools/ketket.py build expanded-villager-trades --ref HEAD --json
python tools/ketket.py verify <run-id> --json
python tools/ketket.py status <run-id> --json
```

| Komut | Davranış |
|---|---|
| `list`, `info` | Etkin proje ve checkout durumunu gösterir. `info` seçili commit’in ürün sürümü, Minecraft uyumluluğu ve sürüm kanıtını da verir. |
| `plan` | Yazmadan mevcut sürümü, öneriyi, kaynak commit’i, çalışma ağacını, beklenen ZIP adını, uyumluluğu, değişiklik alanlarını, hedefleri ve engelleri gösterir. |
| `prepare` | Açık sürüm ve not dosyası ister. Temiz checkout’ta `release.md` ile load duyurusundaki sürüm metnini hazırlar. Kirli ağaçta durur. Commit ve tag kullanıcıya kalır. |
| `build` | Zorunlu `--ref` değerini tam Git commit’ine çözer ve o commit’ten ZIP üretir. İş kaydı doğrulama öncesi `pending` olur. |
| `verify`, `status` | `verify` artifact’i kaynak commit ve kayıtla karşılaştırır, sonucu `verified` veya `failed` olarak yazar. `status` yalnızca kayıt okur. |

JSON çıktısı komut, `schema_version`, `ok`, sonuç veya hata nesnesi içerir. Başarı çıkış kodu 0, işlem engeli 1, komut kullanımı hatası 2’dir. Örnek hata kodları `missing_checkout`, `wrong_checkout`, `dirty_checkout`, `version_mismatch` ve `artifact_hash_mismatch`. Ayrıntı alanları kullanıcı girdisi veya Git uzaktaki kimlik bilgilerini dökmez.

## Sürüm sözleşmesi

```markdown
---
version: "4.11"
minecraft: ["26.3", "26.4"]
---

Oyuncunun göreceği değişikliğin yayın notu.
```

Front matter iki satırlık JSON uyumlu biçim kullanır. Ürün sürümünün son tam sayı segmenti artar. Örneğin `4.9 → 4.10`, `7.8 → 7.9`, `1.0.1 → 1.0.2`. Açık sürüm de seçilebilir. Seçilen Minecraft sürümleri `pack.mcmeta` min/max format çiftinin içinde doğrulanır. `prepare` pack formatını veya oyun komutlarını değiştirmez. Açık Minecraft listesi verilmezse mevcut release uyumluluğu kullanılır.

Mevcut 16 projede tarihsel `release.md` bulunmadığından, mevcut build’lerde load duyurusu ve `pack.mcmeta`, eşleşen yerel ürün tag’iyle doğrulandı. Seçilen commit’in runtime ağacı tag ile aynı ve tag geçmişin parçası olmalıdır. Tag sonrası oyun dosyası farkı varsa önce yeni release metadata’sı hazırlanıp commit edilir ya da açıkça eski tag seçilir. FurniCraft’ın dokümantasyon commit’i bu kural altında v7.8 runtime ağacını kullanır.

## ZIP ve iş kaydı

- Varsayılan girdi `data/`, `pack.mcmeta`, varsa `pack.png` ve `LICENSE`. Proje kaydında `runtime_files` ile tam göreli dosya yolu eklenebilir. Geliştirme dosyaları, Git metadata’sı, arşivler ve çalışma ağacı değişiklikleri pakete girmez.
- Merkezi workflow’daki sıralı Git girdisi, sabit ZIP zaman damgası, dosya modu ve deflate 9 yaklaşımı yerel builder’a taşındı. Girdiler checkout dosya sistemi yerine doğrudan Git blob’larından okunur. Build kaydı kullanılan zlib sürümünü içerir.
- `verify` ZIP’i çıkarmadan SHA-256, boyut, isim, kaynak commit, kök, beklenen dosya seti, Git blob içeriği, JSON sözdizimi, pack formatı, load sürümü ve geçersiz/tekrarlanan yolları kontrol eder. Bu statik doğrulamadır.
- `.local/runs/<run-id>/run.json` proje, sürüm, Minecraft sürümleri, commit, ZIP adı ve boyutu, SHA-256, doğrulama durumu, hedefler ve hataları tutar. Doğrulanmış ZIP aynı dizindedir. Eksik ya da değişen ZIP başarısızlık durumu olarak kaydedilir. Yerel dosya veya commit seçimi hatasında iş henüz başlayamadıysa CLI doğrudan hata döndürür.

## Test ve kabul

[Fixture testleri](tools/tests/test_release_core.py) Git depolarını geçici dizinlerde oluşturur. Testler sürüm artışı, yanlış ve eksik checkout, beta reddi, JSON komut çıktıları, kirli ağaç koruması, gerçek commit girdisi, hazırlama ve yeni sürüm, ZIP allowlist ve proje istisnası, hatalı JSON, metadata uyuşmazlığı, oynanmış hash, tekrarlanan/geçersiz ZIP yolları ve tag sonrası runtime farkını kapsar. Son kodla 12 testin tamamı geçti. Test komutunu portal kökünden çalıştır.

```powershell
python -B -m unittest discover -s tools/tests -v
```

16 gerçek kabul build’inde Python socket erişimi engellendi, Git ağ protokolleri kapatıldı ve her kaynak önce tam commit kimliğine çözüldü. Sonuçların makine çıktısı `.local/phase-1.1-acceptance.json` içinde. Tablo SHA-256’nın ilk 12 hanesini gösterir.

| Proje | Ürün sürümü | Commit | ZIP | SHA-256 | Doğrulama |
|---|---|---|---|---|---|
| `better-cauldrons` | `0.6` | `c32d913` | `bcauldron-v0.6.zip` | `b974f1da8674` | Geçti |
| `better-hanging-signs` | `6.5` | `f296c84` | `hsings-v6.5.zip` | `25e1d700f4c9` | Geçti |
| `crops-drop-xp` | `1.0.2` | `dd785c2` | `crops-drop-experience-v1.0.2.zip` | `95e5f815a38d` | Geçti |
| `mannequins` | `1.5` | `f8851b0` | `mannequins-v1.5.zip` | `a0dfd6c4f50d` | Geçti |
| `display-cases` | `0.9` | `51ea157` | `displaycases-v0.9.zip` | `40493a842a4d` | Geçti |
| `easy-coords` | `1.5` | `e08296a` | `easycoords-v1.5.zip` | `802c47af6e3c` | Geçti |
| `expanded-villager-trades` | `1.0.1` | `4e1823c` | `expanded-villager-trades-v1.0.1.zip` | `92bbf0c034fa` | Geçti |
| `furnicraft` | `7.8` | `ba2db76` | `furnicraft-v7.8.zip` | `34da22baa183` | Geçti |
| `graves` | `2.6` | `5af16dc` | `graves-v2.6.zip` | `5a3ea844e5d5` | Geçti |
| `mobs-sit-cushions` | `1.0.1` | `d21653c` | `mobs-on-cushions-v1.0.1.zip` | `962c70bc1a34` | Geçti |
| `player-shops` | `4.10` | `cd47119` | `playershops-v4.10.zip` | `90f1a5077236` | Geçti |
| `quick-shulker-boxes` | `1.5` | `3840542` | `qshulkerboxes-v1.5.zip` | `480900bc06ff` | Geçti |
| `silk-fortune-switch` | `1.6` | `e4f8729` | `silkfortuneswitch-v1.6.zip` | `3de2a55063e3` | Geçti |
| `stackraft` | `2.5` | `db7e29a` | `stackraft-v2.5.zip` | `606575042a08` | Geçti |
| `totem-refill` | `1.5` | `1964f20` | `undyingrefill-v1.5.zip` | `4be3c32a0f77` | Geçti |
| `wolf-backpack` | `1.1` | `a13b234` | `wolf-backpack-v1.1.zip` | `34e3d1b7ff47` | Geçti |

### Deterministik tekrar kanıtı

| Proje | İki build’de ortak tam SHA-256 | Ayrı doğrulamalar |
|---|---|---|
| `expanded-villager-trades` | `92bbf0c034fa866326ef9914cb5e43824f61293fc125827920bd7af8307d64bc` | Bayt düzeyinde eşit, iki verify başarılı |
| `furnicraft` | `34da22baa18380a68b094257123b2c4202b32f0a5837dcd692134ed080f060c5` | Bayt düzeyinde eşit, iki verify başarılı |

Tüm kabul ZIP’lerinde deflate seviye 9 ve zlib `1.2.13` kullanıldı.

## Faz 1.2 hazırlığı

**Mod Builder geliştirmesine hazır.** Sonraki adım, doğrulanmış ZIP ve `run.json` girdisini alarak ayrı mod varyantı oluşturmaktır. Şimdiki format tablosu doğrulanmış Minecraft 26.3 `121.0` ve 26.4 `129.0` çiftlerini kapsar. Başka hedef eklendiğinde tablo Minecraft sürümü ve format kanıtıyla genişletilmelidir. Gerçek loader ya da oyun uyumluluğu için canlı Minecraft testi yapılmadı. Mevcut Actions yapılandırması, public tag’ler ve sunucu dünyası değişmedi.
