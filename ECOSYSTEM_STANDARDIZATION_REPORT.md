# Ketket’s Datapacks — Phase 0.3 uygulama raporu

10 Aralık 2026 · Yerel çalışma alanı standardizasyonu

## Sonuç

16 bağımsız proje checkout’u ve merkezi portal ayrı kardeş dizinlere alındı. Sunucu kurulumundan 1277 runtime dosyası referans alındı. Her proje yolu ve içerik eşleşmesi doğrulandı. Karşılaştırma metin dosyalarında Windows satır sonlarını eşitledi. Sunucu paketlerinin mevcut runtime dosyaları ayrıca ham SHA-256 ile değişmemiş olarak doğrulandı.

## Çalışma alanı

```text
Ketket Workspace/
├─ Datapacks/
│  ├─ ketketdatapacks/                 portal, registry, belgeler, .media
│  └─ datapack-*/                     16 bağımsız depo
├─ Beta Projects/                      iki yerel kaynak ve ayrı VS Code alanı
└─ Archives/                           geri dönüş kanıtı ve tarihsel dosyalar
   ├─ Legacy Portal/                   eski yayın aracı, registry ve portal girdileri
   ├─ migrations/                      eski checkout’lar ve fixture çıktıları
   └─ release-assets/                  ZIP/JAR arşivleri ve eski sunucu paketleri
```

Masaüstündeki `datapacks.code-workspace` yalnızca portal ve 16 aktif checkout’u açıyor. Sunucu `world/datapacks/` kurulum ve test hedefi olarak kaldı. `.media` yeni portal altında kendi Git deposu ve mevcut gitlink ile taşındı. Önceden izlenmeyen medya dosyalarının listesi de taşımadan sonra eşleşti.

## Aktif kaynak ve Git envanteri

Her satır `Datapacks/<depo>` altındaki `main` checkout’udur. Sürüm etiketi mevcut public tag’dir. Önceki checkout ucu `backup/phase-0.3-before` dalında saklandı.

| Depo | Yerel kaynak başlangıcı | Önceki HEAD | Release tag ve commit | Runtime dosyası |
|---|---|---|---|---:|
| `datapack-better-cauldrons` | `c32d913` | `cb91c0c` | `v0.6` · `cb91c0c` | 12 |
| `datapack-better-hanging-signs` | `f296c84` | `970e264` | `v6.5` · `970e264` | 22 |
| `datapack-crops-drop-xp` | `dd785c2` | `fa5f1ed` | `v1.0.2` · `fa5f1ed` | 21 |
| `datapack-display-cases` | `51ea157` | `945d4fc` | `v0.9` · `51ea157` | 37 |
| `datapack-easy-coords` | `e08296a` | `b9527b9` | `v1.5` · `b9527b9` | 19 |
| `datapack-expanded-villager-trades` | `4e1823c` | `4e1823c` | `v1.0.1` · `4e1823c` | 120 |
| `datapack-furnicraft` | `2eb47c4` | `402e346` | `v7.8` · `2eb47c4` | 627 |
| `datapack-graves` | `5af16dc` | `196b65b` | `v2.6` · `196b65b` | 58 |
| `datapack-mannequins` | `f8851b0` | `3ae1181` | `v1.5` · `3ae1181` | 38 |
| `datapack-mobs-sit-cushions` | `d21653c` | `69f79c6` | `v1.0.1` · `69f79c6` | 25 |
| `datapack-player-shops` | `cd47119` | `e7cb09e` | `v4.10` · `cd47119` | 127 |
| `datapack-quick-shulker-boxes` | `3840542` | `685f706` | `v1.5` · `685f706` | 27 |
| `datapack-silk-fortune-switch` | `e4f8729` | `397ee9d` | `v1.6` · `397ee9d` | 22 |
| `datapack-stackraft` | `db7e29a` | `2a5d2c8` | `v2.5` · `2a5d2c8` | 40 |
| `datapack-totem-refill` | `1964f20` | `87edbed` | `v1.5` · `87edbed` | 15 |
| `datapack-wolf-backpack` | `a13b234` | `3780f20` | `v1.1` · `3780f20` | 67 |

FurniCraft v7.8, Player Shops v4.10 ve Displaycases v0.9 yerel `main` dalları mevcut release commit’lerine ileri sarmalı olarak uzlaştırıldı. Diğer projelerde aynı runtime içeriğini taşıyan `origin/main` kullanıldı veya release commit’i korundu. FurniCraft geliştirme rehberi eşleşti. İki AI istemi ve oak-stool prototipi ayrı geliştirme dosyaları olarak korundu. Actions workflow dosyaları düzenlenmedi.

Portalın önceki yerel `0e845f3` ve `origin/main` `667bafe` commit’leri farklı geçmişe ve aynı Git ağacına sahip. Bu iki referans korunur. Portal dönüşümü yerel ve ileri yönlüdür. İlk hâlin branch/tag ve dirty/untracked envanteri `Archives/phase-0.3-before.json`, release uzlaştırması `Archives/phase-0.3-sources.json` içinde.

## Beta alanı

Better Lectern (83 dosya) ve Custom NPC Shops (10 dosya) tüm SHA-256 değerleri eşleşerek `Beta Projects/` alanına alındı. Aktif registry, VS Code alanı ve portal Git indeksinden kapsam dışı. İki proje için remote oluşturulmadı.

`level.dat` bu iki beta paketi sunucu dünyasında etkin gösteriyor. Dünya uyumluluğu için yalnızca mevcut kurulum kopyaları sunucuda korundu. Bu kopyalar etkin geliştirme çalışma alanının parçası değildir. Sunucudan kaldırma ayrı bir dünya geçişi gerektirir.

## Arşiv ve temizlik

191 ZIP/JAR yolu önceki SHA-256 kayıtlarıyla yeniden doğrulandı ve aktif alanın dışına taşındı. 120 eşleşen dosya temizlik adayı, 14 dosya pilot veya migrasyon fixture’ı, 57 dosya uzak hash eşleşmesi olmadığı için saklanıyor. Kalıcı silme yapılmadı.

Yerel `Archives/ARCHIVE_CLEANUP_CANDIDATES.md` dosya bazlı listeyi, `Archives/phase-0.3-artifacts.json` eski/yeni yol, boyut, SHA-256 ve platform kimliği bağlantılarını içeriyor. Eski PowerShell ve Python yayın araçları geçmiş registry ile birlikte arşivde duruyor. Mevcut araçların eski yayın varsayımları yeni registry için etkin yayın yolu olarak kullanılmaz.

## Registry, AI ve entegrasyon

`projects.json` slug anahtarlı. Depo ve kaynak yolu varsayılan olarak slug’dan türetiliyor. 16 doğrulanmış Modrinth proje ID’si, CurseForge datapack ID’leri ve dört ayrı CurseForge mod pilot ID’si kayıtlı. Mevcut Modrinth mod sürümlerindeki Fabric, Forge, Quilt ve NeoForge listesi ortak varsayılan oldu. Bu, oyun içinde loader testi yapıldığı anlamına gelmez.

`AGENTS.md` yetkili kaynak, iş bazlı ilk okuma, tarama dışı klasörler ve dış yayın/silme yetkisini özetliyor. Discord kataloğunun yerel registry ve ikon çözümlemesi yeni yapıya uyumlu hale getirildi. Yayın ve Discord gönderme işlemi yapılmadı. Git’e eklenecek portal dosyaları arasında arşiv/yerel gizli ayar dosyaları yok.

## Doğrulama ve gelecek adım

- 16 proje, tag geçmişi ve rollback ref’leri doğrulandı. Üç proje güncel release ref’leri üzerinden uzlaştırıldı.
- 191 arşiv dosyası ve iki beta çalışma alanı hash kontrolünden geçti. Sunucu dünya verisi ve etkin runtime dosyaları değiştirilmedi.
- Bilinen scoreboard, storage, tag ve birlikte kurulum riskleri [oyun teknik borcu](docs/gameplay-technical-debt.md) dosyasında. Bu aşamada canlı Minecraft testi yapılmadı.
- **Release Manager geliştirmesine hazır.** Proje registry’si ve etkin kaynaklar tekil ve çözümlenebilir. Mevcut Actions tetikleyicileri yürürlükte. İlk yeni publisher canlı yayına alınmadan önce tek yazıcı geçişi, offline ZIP/JAR kabul testleri ve kısmi yayın denemeleri tamamlanmalı.

## Portal geçmişi ve Discord katalog uyumluluğu

- Portalın eski yerel `main` ucu `0e845f3`, bilinen `origin/main` ucu `667bafe` idi. Git tree kimlikleri eşleşti. Birleştirme commit’i `ed726ce` her iki ucu ebeveyn olarak aldı ve birleştirmeden önceki Git tree kimliğini korudu. Portalın kaynak yollarını indeksten çıkarma işlemi bunun üzerinde yeni bir yerel commit olarak uygulandı. Public ref ve tag’lar değişmedi.
- FurniCraft istemleri ve prototipi release kaynağı üstündeki yerel `ba2db76` dokümantasyon commit’inde saklandı. `v7.8` etiketi mevcut release commit’ine işaret etmeye devam ediyor.
- Discord botundaki `src/catalog.js`, yeni `projects.json` nesnesini slug anahtarıyla okuyor. Depo adı, kaynak yolu, Modrinth ID’si ve CurseForge datapack ID’si bu kayıttan çözümleniyor. Özel `DATAPACK_ROOT` ile eski dizi biçimi destekleniyor. Masaüstündeki varsayılan katalog yeni portalı kullanıyor. Node ile katalog import edildi ve 16 proje ile 16 ikon yolu doğrulandı.
