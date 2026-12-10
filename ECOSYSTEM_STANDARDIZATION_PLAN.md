# Ketket’s Datapacks — Phase 0.2 geçiş planı

10 Aralık 2026 · İnceleme ve planlama · Referans [Phase 0.1 denetimi](DATAPACK_ECOSYSTEM_AUDIT.md)

## 1. Hedef ve yaklaşım

Her aktif datapack kendi GitHub deposundan geliştirilecek. Portal proje kimliklerini ve ortak araçları tutacak. Tek bir yerel komut satırı aracı seçilen proje ve commit’ten paket üretecek, açık bir yayın komutuyla hedeflere gönderecek ve sonucu kaydedecek. Yerel web arayüzü daha sonra aynı komutları çağırabilecek.

İlk geçişte öncelik kaynakların uzlaştırılması, mevcut oyun davranışının belgelenmesi ve build ile yayının ayrılmasıdır. Sırf standardizasyon için yeni public sürüm açılmayacak. Bu belge dosya taşıma, yayın, Git değişikliği veya uygulama yetkisi vermez.

## 2. Klasörler, depolar ve kaynak sahipliği

```text
Ketket Workspace/
├─ Datapacks/
│  ├─ ketketdatapacks/                  # Portal, registry, ortak CLI ve belgeler
│  │  ├─ AGENTS.md
│  │  ├─ projects.json
│  │  ├─ docs/
│  │  ├─ tools/
│  │  └─ .local/                       # Git dışı iş kayıtları ve geçici çıktılar
│  ├─ datapack-furnicraft/              # Bağımsız geliştirme checkout’u
│  ├─ datapack-player-shops/
│  └─ datapack-*/                      # Etkin registry’deki diğer bağımsız depolar
├─ Beta Projects/                      # Ayrı yerel çalışma alanı
│  ├─ Better Lectern/
│  └─ Custom NPC Shops/
└─ Archives/                           # Seyrek kullanılan tarihsel kanıt ve girdiler
   ├─ release-assets/
   └─ migrations/
```

- **Depolar kardeş dizinler.** `Datapacks/` çalışma alanı kökü Git deposu olmayacak. Geliştirici bir projeyi kendi Git checkout’unda açabilecek veya tek VS Code çalışma alanından portalı ve etkin projeleri seçebilecek. Portal dizininde ikinci bir `data/` kopyası tutulmayacak. Bir aktif checkout eksikse CLI açık hata verecek, eski portal veya migration kopyasına düşmeyecek.
- **Sunucu dizini test ve kurulum hedefidir.** `serverdp/world/datapacks/` canlı geliştirme checkout’u rolünden adım adım çıkarılacak. Geliştirici test için seçili kaynağın temiz bir kopyasını veya build çıktısını bir test dünyasına kurabilecek. Aynı paketin eski klasörü ve yeni ZIP’i aynı test dünyasında etkin bırakılmayacak. Üretim dünyası, yedeği ve geri dönüş paketi ayrı tutulacak.
- **Portal rolü.** `projects.json`, ekosistem belgeleri ve ortak release aracı portala ait. `.media` kendi Git deposu olarak devam eder. Portal bağlantısı korunabilir ve alt modül varsayılan geliştirme çalışma alanında indirilmeden bırakılabilir. Medya gerektiğinde ayrı açılır.
- **Kopyaları temizleme sırası.** Tüm mevcut ref’ler, yerel değişiklikler ve proje bazlı içerik farkları listelenir. Gerekli commit/tag/branch geçmişi ve izlenmeyen kaynak farkları doğrulanmış bir yerel kopyada korunur. Seçilen bağımsız checkout’ta kaynak doğrulanıp test edilince eski iç checkout ve `.migration-26.3/github-26.4/` arşive alınabilir. Portaldaki yinelenen kaynak yolları daha sonraki normal Git değişikliğiyle indeksten ve çalışma alanından çıkarılır. Geçmiş commit’ler, public tag’lar ve release’ler yeniden yazılmaz.

### Beta projeleri ayırma

1. `Better Lectern/` ve `Custom NPC Shops/` kaynaklarını ayrı `Beta Projects/` çalışma alanına kopyala. Dosya listesi ve hash kontrolüyle kopyanın tamlığını doğrula. Gerekiyorsa geçmişteki commit’lere portal üzerinden erişimi belgele.
2. Ayrı alandaki beta kaynaklarını aktif VS Code çalışma alanından, aktif registry’den, toplu sürüm seçiminden ve yayın komutlarından çıkar. CLI yalnızca registry’deki projeleri kabul etsin. Beta için GitHub deposu veya remote oluşturma.
3. Portalın mevcut indeksinde izlenen beta yollarını daha sonraki geçiş değişikliğinde normal bir Git işlemiyle izleme kapsamından çıkar. `.gitignore` yalnızca yeni izlenmeyen kopyaları önler. Beta dosyaları geçmiş portal commit’lerinde kalabilir. Geçmişteki public görünürlüğü normal bir ileri yönlü commit geriye dönük değiştiremez. Geçmişi yeniden yazma bu planın dışındadır.
4. Canlı test dünyası veya eski portal checkout’u üzerinde beta klasörlerinin bulunup bulunmadığını kurulum envanteriyle kontrol et. Beta kopyalarını yalnızca ayrı beta testinde açıkça seç.

## 3. Merkezi proje registry

`projects.json` kimlik ve açık istisna kaydı olarak kalır. Alanları ihtiyaç çıktıkça genişlet. Makineye özel çalışma alanı ve test dünyası yolları Git dışında kalır. Önerilen kayıt, örnek olarak şu biçimi kullanır. Modrinth kimliği yer tutucudur.

```json
{
  "projects": {
    "better-cauldrons": {
      "name": "Better Cauldrons",
      "namespace": "ketket_bcauldron",
      "artifact_prefix": "bcauldron",
      "publish": {
        "github": true,
        "modrinth": "<doğrulanmış proje ID>",
        "curseforge": 1849369
      },
      "mod": {
        "loaders": ["fabric", "forge", "quilt", "neoforge"],
        "modrinth": true,
        "curseforge": 1862390
      }
    }
  }
}
```

| Alan | Kullanım |
|---|---|
| Proje slug’ı ve `name` | Registry anahtarı kararlı CLI kimliği, `name` görünen addır. `Ketket-s-Datapacks/datapack-<slug>` ve checkout adı türetilir. Yalnızca gerçek bir istisnada `repository` yazılır. |
| `namespace` | Ana oyun namespace’i açık yazılır. Kilitli sözleşmedir. Göreli kaynak kökü varsayılan olarak checkout köküdür. `source_path` yalnızca istisnada kullanılır. |
| `artifact_prefix` | Varsayılan slug. Tarihsel `bcauldron`, `hsings`, `undyingrefill` gibi farklı önekler açık yazılır. ZIP/JAR desenleri ortak araçta üretilir. |
| `publish` | Yalnızca seçilen hedefler. GitHub depo kimliği türetilir. Modrinth için slug eşanlamları yerine API ile doğrulanan kararlı proje ID’si kullanılır. CurseForge değeri datapack kimliğidir. Yok olan hedef sessizce otomatik eklenmez. |
| `mod` | JAR gereken projelerde açılır. Onaylı loader’lar ile mod hedeflerine özgü kimlik/ayar tutulur. `mod.curseforge` mod proje ID’sidir. `mod.modrinth` aynı Modrinth projeye gönderilecek türü açar, ayrı mod projesi gerekirse doğrulanmış ID alabilir. Ortak wrapper sürümü araç tanımında bir kez sabitlenir. |
| `discord` | Ortak duyuru şablonu ve kanal ayarı mevcut botta kalır. Registry alanı yalnızca devre dışı bırakma veya proje kimliği eşlemesi gibi istisna varsa gerekir. Botun kullandığı proje kimliği mümkünse registry slug’ından türetilir. |

Ürün sürümü, Minecraft sürümü, platform dosya/mesaj ID’leri ve gizli bilgiler proje registry’sine konmaz. Discord kataloğu ve kullanıcıya dönük proje bağlantıları ortak kimlikten beslenebilir. Portal README’si kullanıcıya dönük bağlantıları registry’deki eşlemelerden alır. Yanlış eşleşme yayın için durdurucu hatadır.

Phase 0.1’deki altı farklı Modrinth slug’ı için API sonucu bu aşamada doğrulandı. `projects.json` içindeki `ketkets-` önekli eski slug’lar 404 döndürdü. Load mesajlarındaki aşağıdaki değerler mevcut API kimliklerine çözüldü.

| Proje | Doğrulanan Modrinth kaydı |
|---|---|
| Better Hanging Signs | [better-hanging-signs · l6VVh2KR](https://api.modrinth.com/v2/project/l6VVh2KR) |
| EasyCoords | [easycoords · EFw0rm5u](https://api.modrinth.com/v2/project/EFw0rm5u) |
| Graves | [ketket-graves · bYcfmIoG](https://api.modrinth.com/v2/project/bYcfmIoG) |
| Quick Shulker Boxes | [quick-shulker-boxes · Xb1R3gX5](https://api.modrinth.com/v2/project/Xb1R3gX5) |
| Stackraft | [stackraft · F0Oybff4](https://api.modrinth.com/v2/project/F0Oybff4) |
| TotemRefill | [undyingrefill · 7kMZ5YJj](https://api.modrinth.com/v2/project/7kMZ5YJj) |

## 4. Sürüm ve uyumluluk sözleşmesi

Proje kökünde hazırlanan tek `release.md` dosyası ürün sürümü, hedeflenen Minecraft sürümleri ve yayın notlarını taşır. Önerilen örnek `version: "7.9"`, `minecraft: ["26.3", "26.4"]` ve ardından Markdown not metnidir. Dosya yayın commit’ine girer. Her etiket o yayının dosyasını geçmişte saklar. Örnek sürüm yalnızca biçim gösterimidir.

| Bilgi | Yetkili kaynak ve senkronizasyon |
|---|---|
| Ürün sürümü ve not | `release.md`. Sürüm segmentleri dize olarak korunur. `4.10` ile `4.1` ayrıdır. İki ve üç segmentli tarihsel numaralar kabul edilir. Otomatik artırma bir öneri üretir, geliştirici seçilen numarayı teyit eder. |
| Minecraft uyumluluğu | `release.md` içindeki açık ve test edilmiş Minecraft sürüm listesi. Platform sürüm etiketleri aynı listeden türetilir. Geniş bir aralıktan ara sürümlerin desteklendiği otomatik olarak ilan edilmez. |
| Pack format aralığı | `pack.mcmeta` çalışma zamanı kaynağıdır. CLI test edilen sürümler ile major/minor çiftlerini sürüm eşleme tablosuna göre doğrular. Yeni Minecraft eşlemesi bilinmiyorsa açık hata verir. Paket açıklamasındaki kullanıcıya yönelik aralık da kontrol edilir. |
| Load mesajı | Hazırlama aşamasında araç yalnızca açıkça tanımlanan sürüm ve gerekirse proje URL’si alanını günceller. Build mevcut commit’te beklenen değeri doğrular. Oyun komutları, objective, trigger ve mesajın davranışa bağlı bölümleri korunur. |
| Git tag ve dosya adı | `v<version>` etiketi ve `<prefix>-v<version>.zip` adı türetilir. JAR’lar platform/variant ayıran isim taşır. Tag varsa hedef commit birebir eşleşir. Yayınlanmış tag’ler ve tarihsel sıra korunur. |
| Platform metadata | Ürün sürümü, açıklama ve hedef Minecraft listesi release kaydından alınır. Registry proje/ürün türünü belirler. Sonuçta gerçek platform dosya ID’si, URL ve hash kaydedilir. |

Hazırlama onaylanan değişiklikleri insanın incelemesine sunar. Build, git referansını çözerek yalnızca seçilen commit’e ait dosyaları okur. İzlenmeyen veya commit edilmemiş bir değişikliğin pakete girmesi bekleniyorsa bu fark önce açık bir kaynak uzlaştırma adımına gider. Geriye dönük kayıtlar eski ZIP, tag, changelog veya platform kanıtıyla belgelenir. Kanıt yetersizse tarihsel commit veya sürüm eşleşmesi açık bırakılır.

## 5. Paketleme ve çıktı yaşam döngüsü

### ZIP ve JAR üretimi

- **ZIP kökü.** `data/` ve `pack.mcmeta` gerekir. `pack.png` ve `LICENSE` projede varsa dahil edilir. On altı aktif projede bunlar mevcut. Denetlenen kaynaklarda bu liste dışında zorunlu bir runtime girdisi bulunmadı. Yeni runtime kök girdisi gerekirse adı ve amacı proje bazında kayda girer. README, ticaret kataloğu, AI promptları, prototip, test, Git ve migration dosyaları ZIP dışında kalır.
- **ZIP mekanizması.** Merkezi workflow’da çalışan Python ZIP adımını ortak çevrimdışı builder’a ayırmak en kısa yol. Adım Git allowlist’i, sıralı girdileri, sabit arşiv metadata’sını ve hash hesabını zaten içeriyor. `upload/updateplan.md` içindeki .NET örneği tarihsel referans olarak kalabilir. Kök paket yapısı, duplicate yol, yanlış klasör, beklenmeyen girdi ve dosya hash’i doğrulanır. ZIP hash’i yayın niyetiyle birlikte sabitlenir.
- **JAR mekanizması.** Tek builder doğrulanmış ZIP’i ve sabitlenmiş, yerel wrapper girdisini alır. Platform profilleri mod ID’si, loader metadata, güncelleme bağlantısı, ikon ve varsa doğrulanmış wrapper ikamesini belirler. Ortak kod ZIP girdilerini kopyalama, metadata üretme ve çıktı doğrulamasını kapsar. Modrinth `mr_` ve CurseForge `cf_` kimlikleri kendi loader ve class girdilerinde tutarlı kalır. Tek ZIP’ten farklı JAR varyantları çıkabilir. İkili ikameler sabit wrapper sürümüne ve sınanan class dosyalarına bağlı tutulur.
- **Dört pilot kabul örneğidir.** Better Cauldron, Better Hanging Signs, Expanded Villager Trades ve SilkFortune Switch’in 26.3 orijinal ve CurseForge JAR’ları metadata ile class kıyası için kullanılır. Better Cauldron’un eski Modrinth wrapper girdisindeki dokuz Stackraft tarifi eski girdi uyumsuzluğu olarak kayda alınır. Yeni builder doğrulanmış Better Cauldron ZIP’inden başladığında böyle bir tarif eklenmesi paket doğrulama hatası sayılır. Eski arşiv için uygulanan tarif filtresi yalnızca açıkça seçilen tarihsel işte çalışır. `.jar_versions/curseforge/26.4/` çıktıları için üretim izi ayrıca korunur.
- **Build işleminin sınırı.** Build yerel girdilerle çalışır ve yerel paket ile doğrulama raporu üretir. Yayın kimlik bilgisi kullanmaz. Wrapper kurulum veya güncellemesi ayrı bir hazırlık işlemi olur. Mevcut `-PackageOnly` yerel build olarak yeniden kullanılmaz. Kod yeni `+mod` sürümü için Modrinth’e gönderebiliyor. [PowerShell aracı](upload/uploadmodrinth.ps1#L788), [pilot builder](upload/build_curseforge_mods.py), [mevcut strateji](docs/mod-packaging-strategy.md).

### İş kayıtları ve temizleme

Bir iş, `<project>/<version>/<release-commit>` ile tanımlanır. Yerel iş klasöründe ZIP/JAR, `release.md` anlık kopyası ve `run.json` bulunur. `run.json` minimum olarak commit, ürün sürümü, Minecraft listesi, variant, dosya adı/boyut/SHA-256, hedef başına durum ve platform kimliği, Discord mesaj kimliği, araç sürümü ve zaman bilgisi tutar. İkinci bir proje registry’si oluşturulmaz. Kimlik bilgileri ve API tam yanıtları kayda yazılmaz.

| İş durumu | Artifact ve kayıt politikası |
|---|---|
| Build veya doğrulama başarısız | İncelemeye yetecek hata ve özet kayıt kalır. Yayınlanmamış kısmi çıktı upload girdisi olarak kabul edilmez. |
| Doğrulandı, yayın bekliyor | Hash’i sabitlenmiş dosyalar ve hedef listesi iş klasöründe durur. |
| Bazı hedefler başarılı | Başarılı hedeflerin dosya ID’si ve doğrulanmış hash’i kalır. İlk ZIP/JAR yeniden oluşturulmadan aynı dosya eksik hedefe gider. |
| Zorunlu hedefler başarılı | Platformdaki dosya/hash veya doğrulanmış makbuz kaydedilir. Discord başarısızsa yalnızca duyuru tekrar denenir. Uzakta yeniden erişilebilirliği doğrulanan dosya, küçük kayıt saklanarak temizleme adımına uygun hale gelir. |
| Bilinen eşleşme yok veya tarihsel girdi | `Archives/` altında sakla ve gerekçeyi envantere ekle. Başarılı yeni yayınların temizleme kuralı bu sınıfa uygulanmaz. |

İlk sürümde açık `clean` komutu yeterli. Komut iş durumu ve dosya hash’ini kontrol ederek yalnızca işin geçici dosyalarını temizler. Aktif iş ve geçmiş makbuzlar korunur. Kaynak arşivi veya migration dizini bu komutun hedef alanı dışındadır.

## 6. Yayın akışı ve araçların yeniden kullanımı

Windows’taki mevcut çalışma alışkanlığına uygun olarak portalda tek PowerShell giriş noktası ve çevrimdışı Python paketleme aracı yeterli. Gelecekteki komut adları aşağıdaki sözleşmeyi gösterir.

| Komut | Sorumluluk |
|---|---|
| `ketket list --json` | Registry’den etkin projeleri ve kaynak konumlarını döndürür. |
| `ketket plan <slug> --ref <commit> --json` | Proje, sürüm/not, commit, hedefler ve beklenen dosyaları gösterir. Taslak sürüm veya not hazırlanırsa insan onayına açılır. Platforma yazmaz. |
| `ketket build <slug> --ref <commit> --json` | ZIP, gerekiyorsa JAR ve doğrulama girdilerini çevrimdışı üretir. |
| `ketket verify <run-id> --json` | Metadata, test kanıtı, dosya hash’i, hedef kimliği ve tag/commit eşleşmesini kontrol eder. Yayın oluşturmaz. |
| `ketket publish <run-id> --json` | Açıkça seçilen, doğrulanmış artifact’leri GitHub, Modrinth ve CurseForge’a gönderir. Her hedefin sonucunu ayrı kaydeder. |
| `ketket resume <run-id> --json` | Başarısı doğrulanmamış hedefleri mevcut dosya ve hash ile uzlaştırır. Duyuru bekliyorsa yalnızca onu da sürdürebilir. |
| `ketket status <run-id> --json` / `ketket clean <run-id> --json` | Kayıt durumunu okur veya tamamlanan geçici build dosyalarını açık istekle temizler. |

**Çakışmayı önleyen kural.** Her repo/target için bir yazıcı belirlenir. Öneri ilk geçişte ortak yerel publisher’ın doğrulanmış iş kaydından yayın yapması, Actions’ın ise doğrulama rolüne alınmasıdır. Mevcut `v*` workflow çağrıları yayın yapabilir kabul edilerek aynı repo için yeni publisher GitHub veya Modrinth’e yazmadan önce eski tetikleyicinin durumu doğrulanır ve o projede tek yazıcıya geçilir. Yerel araçta aynı iş için tek süreç kilidi ve durum dosyası yeterli. Uzakta aynı tag/dosya adı ve aynı hash varsa mevcut dosya kayda alınır. Hash farklıysa süreç durur. Başka bir tag veya asset üzerinde varsayılan yeniden yazma uygulanmaz. Ağ yanıtı kaybolduğunda yeniden POST öncesi uzaktaki kimlik ve hash sorgulanır. GitHub release oluşturmak için mevcut tag veya açık commit hedefi gerekir.

**Duyuru.** Plan, yayın için zorunlu ve seçilmemiş hedefleri önceden kaydeder. Seçilen zorunlu hedefler tamamlanınca mevcut Discord CLI aynı proje/sürüm anahtarıyla çağrılır. Başarılı mesajın ID’si kaydedilir. Discord yanlışlıkla kısmi yayını tam yayın diye ilan etmez. Duyuru başarısızlığı platform yüklemesini tekrar tetiklemez.

| Mevcut bileşen | Geçiş kararı ve çözdüğü sorun |
|---|---|
| `upload/uploadmodrinth.ps1` | Modrinth ve CurseForge istekleri, sürüm/metadata ayrıştırma, mevcut dosya araması, CurseForge hash/makbuzu, GitHub `gh` entegrasyonu ve hedef filtreleri korunabilir. ZIP adından sürüm seçimi yeni release kaydına bağlanır. `--clobber`, commit’i belirsiz release oluşturma ve build/yayın karışımı açık sözleşmeye uyarlanır. |
| `upload/build_curseforge_mods.py` | Offline ZIP/JAR kopyalama, loader metadata dönüşümü ve wrapper kimliği mantığı ortak builder’a alınabilir. Gömülü dört girdi adı registry ve doğrulanmış wrapper eşlemesiyle değiştirilir. |
| `upload/publish_curseforge_pilot.py` | Ayrı mod proje kimlikleri ve kabul edilen dosya ID’sini hemen kaydetme davranışı ortak CurseForge yayın yoluna alınır. Pilot script geçiş kanıtı olarak kalır. |
| `discordbot/src/announce-cli.js` | Mevcut önizleme, şablon ve duyuru davranışı korunur. Ortak araç yalnızca üretilecek payload ve iş durumunu sağlar. |
| Proje `.github/workflows/release.yml` ve merkezi workflow | Phase 0.1’de erişilemeyen sabit sürüm bu aşamada GitHub Contents API’den okundu. `git ls-files` allowlist’iyle deterministik ZIP, tag ile load sürümü kontrolü, GitHub release yükleme ve digest karşılaştırması mevcut. Modrinth adımı token varsa yükler ve SHA-512/uyumluluk doğrular. Format tablosu 121/26.3’te biter. CurseForge, mod JAR ve Discord adımı bu dosyada bulunmuyor. ZIP ve uzaktaki hash doğrulaması korunabilir. Yayın adımları geçişte tek yazıcıya bağlanır. [Sabit workflow](https://github.com/Ketket-s-Datapacks/.github/blob/4076fa696c6b6e579253d17ac28c517eccf9acc8/.github/workflows/datapack-release-v2.yml). |
| Registry, `release.md` ve `run.json` | Registry kimlik tekrarını azaltır. Release kaydı etiket ve ZIP’e dağılmış niyeti sabitler. İş kaydı kısmi yayımlarda doğrulanmış dosyayı yeniden üretmeden devam etmeyi sağlar. |

## 7. AI ve gelecekteki yerel arayüz

- Portalın kısa `AGENTS.md` dosyasında etkin registry, kaynak çözümleme, komut listesi, yayın yetki sınırı ve görev dokümanı yolları bulunur. Bağımsız projeye özgü talimat yalnızca oyuna özgü iş akışı gerektiğinde eklenir. FurniCraft mevcut istemleri ve rehberi, Expanded Villager Trades katalog eşlemesini gerekli görevlerde kullanır.
- Yayın görevi için varsayılan okuma alanı `AGENTS.md`, seçilen registry kaydı, proje `release.md`, `pack.mcmeta` ve `status/plan --json` çıktısıdır. CLI doğrulaması gereken load yolu veya hata veren girdiyi doğrudan döndürür. Agent normal bir release için tüm `data/` ağacını okumaz. Oyun değişikliğinde yalnızca ilgili namespace ve doğrulama senaryolarına geçer.
- `.git`, iş çıktıları, arşivler, `.migration-26.3`, büyük medya/LFS, fixture dünyaları, beta kaynakları ve diğer projeler varsayılan tarama alanı dışında kalır. CLI proje slug’ı ile kesin kaynak yolu seçer. Eski dosyalar, dokümantasyon ve medya yalnızca görev açıkça gerektirdiğinde okunur.
- `--json` çıktısı sabit alanlar ve hata kodları döndürür. Örnek alanlar `schema_version`, `status`, `run_id`, `project`, `commit`, `artifacts`, `targets` ve `errors`. İnsan logları ayrı akışa gider. Yerel web arayüzü CLI’yi argüman dizisiyle çağırır, JSON’u okur ve durum gösterir. Sürüm, paketleme, yeniden deneme ve yayın kuralları tek yerde kalır. İlk faz için bir sunucu, veritabanı veya ayrı API katmanı gerekmez.

## 8. Mevcut arşivlerin doğrulanması ve saklama kararı

### Yeniden temin kanıtı

191 yerel ZIP/JAR yolu, 189 ayrı SHA-256 içeriği bulundu. GitHub’da portal ve 16 proje için release asset’leri ve SHA-256 digest’leri, Modrinth’te aynı 16 proje ve kullanıcının açık proje listesi için yayın SHA-512/SHA-1 değerleri, CurseForge’da 16 datapack ve dört mod projesi için açık dosya listesi üzerinden hash’ler karşılaştırıldı. CurseForge listesi anahtarsız CurseTools üzerinden okundu. Üç eski GitHub asset’inin digest’i bulunmadığından dosyalar bellekte indirilip karşılaştırıldı. GitHub ve Modrinth’te FurniCraft v7.8, CurseForge CDN’de Displaycases v0.9 ve Better Cauldron 26.3 mod JAR’ı da indirilip hash ile doğrulandı. Diğer eşleşmeler platform metadata’sına dayanıyor. Dosya bazlı kimlikler [Ek A](#ek-a--dosya-bazında-platform-eşleşmeleri) içinde.

Kaynaklar [GitHub Releases API örneği](https://api.github.com/repos/Ketket-s-Datapacks/datapack-furnicraft/releases), [Modrinth sürüm API örneği](https://api.modrinth.com/v2/project/7OgRKPcG/version), [CurseForge dosya metadata örneği](https://api.curse.tools/v1/cf/mods/1862390/files/10151881), [CurseForge CDN örneği](https://edge.forgecdn.net/files/10151/881/cf_bcauldron-v0.5.jar).

| Yerel grup | Dosya | En az bir platformda eş hash | GitHub | Modrinth | CurseForge |
|---|---:|---:|---:|---:|---:|
| Paket köklerindeki 26.1 ZIP’leri | 10 | 10 | 0 | 10 | 0 |
| `upload/26.2/` | 12 | 12 | 12 | 12 | 4 |
| `upload/26.3/` | 21 | 21 | 19 | 19 | 18 |
| `upload/26.4/` | 20 | 19 | 19 | 19 | 19 |
| `versions/` | 115 | 64 | 2 | 63 | 9 |
| `.jar_versions/` kökündeki Modrinth JAR’ları | 4 | 4 | 0 | 4 | 0 |
| `.jar_versions/curseforge/26.3/` | 4 | 4 | 0 | 0 | 4 |
| `.jar_versions/curseforge/26.4/` | 4 | 0 | 0 | 0 | 0 |
| `.migration-26.3/oak-stool-pilot/oak-probe.jar` | 1 | 0 | 0 | 0 | 0 |
| **Toplam** | **191** | **134** | **52** | **127** | **54** |

Bir dosya birden fazla platformda sayılabilir. GitHub’ın otomatik kaynak ZIP’leri, Git ağacını ve release ZIP’ini temsil eden farklı çıktılar oldukları için release asset eşleşmesi sayılmadı. Dosya adı veya ürün sürümü hash yerine kullanılmadı. Örneğin Modrinth’te `silkfortuneswitch-v1.5.zip` aynı adla farklı baytlar taşıyor. Yereldeki dosya CurseForge 10014997 ile eşleşiyor. 26.4 Modrinth JAR eşdeğeri varsa bile `cf_` varyantıyla birebir ikame sayılmaz.

### Sakla, taşı veya temizlik adayı olarak işaretle

| Karar | Dosyalar ve gerekçe |
|---|---|
| **Korunacak aktif kaynak** | 16 projenin bağımsız Git geçmişi, ref/tag’ları, etkin kaynak ve proje rehberleri. `projects.json`, portal dokümantasyonu, yayın notları ve makbuzlar önce yeni alanlarına aktarılır. |
| **Yerel beta alanına taşınacak** | `Better Lectern/` ve `Custom NPC Shops/`. Bu iki paketin `pack.mcmeta` dosyası güncel public portal Contents API’de de bulunuyor. Gelecekte ileri yönlü kapsam çıkarma mevcut Git geçmişini değiştirmeyecek. |
| **Zorunlu saklama, uzak eşleşme bulunmadı** | `upload/26.4/displaycases-v0.7.zip` ve notu, dört `.jar_versions/curseforge/26.4/` JAR’ı, `oak-probe.jar` ve `versions/` altındaki Ek A’da işaretli 51 yol. Aranan listelerdeki eşleşme yokluğu tüm geçmiş veya özel platformlarda dosyanın bulunmadığını kanıtlamaz. Bu dosyalar `Archives/` altında korunur. |
| **Migrasyon referansı olarak saklanacak** | `.migration-26.3/` içindeki `frame-rollout`, `oak-stool-pilot`, `street-lamp`, probe kaynakları ve ilgili test sonuçları. Eski yerleştirme item’ları ve yükseltme dünyaları için seçilen önceki ZIP’ler hash ile kayda alınır. Başlangıç fixture seti olarak FurniCraft v7.6, Player Shops v4.8, Displaycases v0.6 ve bunların 26.4 ara çıktıları v7.7, v4.9, v0.8 değerlendirilsin. Arşivde eşleşen ZIP’ler geri indirilebilir, dünya fixture’ları ve üretilmemiş prototipler ayrı korunur. |
| **Paketleme referansı olarak saklanacak** | Dört orijinal Modrinth JAR, dört 26.3 CurseForge pilot JAR ve 26.4 pilot çıktıları. Hash eşleşen pilotlar builder kabul testinden sonra doğrulanmış indirme kaydıyla temsil edilebilir. Test için gerekli kaynak wrapper ve dönüşüm bilgisi saklanır. |
| **Temizlik adayı** | 134 hash eşleşen yol, ancak migrasyon fixture’ı, tekrar denenecek hedef girdisi veya tek aktif çalışan kopya olarak gerekenler hariç. Önce platform kimliği, dosya adı ve hash kayda girer. Kalan yerel kopya bilinen hash ile yeniden indirilebilir olmalı. Aynı SHA-256’yı taşıyan iki yerel yol tek kopyaya indirilebilir, dosya adları envanterde tutulur. |
| **Aktif AI bağlamından çıkarılacak** | Tüm eski binary arşivler, migration checkout’ları, test dünyaları, LFS medyası ve eski yerel makbuz tarihçesi. Bunların saklama/erişim kararı dosyaların varsayılan tarama görünürlüğünden bağımsızdır. |

İnceleme datapack ekosistemine ait portal çalışma alanındaki arşivleri kapsıyor. Minecraft sunucu JAR’ları, sunucu kütüphaneleri ve çalışma alanı dışındaki kişisel indirilen dosyalar bu temizlik envanterine dahil edilmedi. Bu aşamada arşivlerin hiçbirinde değişiklik yapılmadı.

## 9. Proje bazında geçiş ve oyun kabulü

Üç ayrışan pakette güncel GitHub `main`, en yeni yayın tag’i ve portal çalışma ağacı ayrı karşılaştırıldı. `data/`, `pack.mcmeta`, `pack.png` ve `LICENSE` içeriği her üç projede de son yayın tag’i ile portal arasında Git blob düzeyinde eşleşiyor. Karşılaştırma Windows satır sonu farkını kabul ediyor. Bu nedenle portal kodunu tekrar kopyalamak yerine son release commit’inin mevcut `main` geçmişine alınması planlanabilir. Dokümantasyon, test fixture’ları ve bu taramanın dışında kalan izlenmeyen dosyalar ayrı kıyaslanır.

| Proje | Başlangıç ve özel doğrulama |
|---|---|
| FurniCraft | `main` `52e91df`, `v7.8` `2eb47c4`. Release commit’ini içeren normal PR/merge planla. `docs/furniture-development.md`, iki `.github/prompts/` ve oak-stool prototipini amaçlarına göre koru, paket dışı tut. `fc.convert`, `getcatalog`, eski head/bench, model pivotu, blocker/remover ve iade testlerini kaydet. [Yayın tag’i](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/tree/v7.8). |
| Player Shops | `main` `20b451e`, `v4.10` `cd47119`. Release commit’ini içeren normal PR/merge planla. `ps.convert`, eski shop case, sahiplik ID’si, satış/fiyat/stok, kırma sonrası iade ve ortak detektör temizliğini sınayacak fixture’ı koru. [Yayın tag’i](https://github.com/Ketket-s-Datapacks/datapack-player-shops/tree/v4.10). |
| Displaycases | `main` `f5367b6`, `v0.9` `51ea157`. Release commit’ini içeren normal PR/merge planla. v0.7 ZIP ve notu elde tut. `dc.convert`, eski glow frame, renk/görünüm ve iç eşya iadesini test et. [Yayın tag’i](https://github.com/Ketket-s-Datapacks/datapack-display-cases/tree/v0.9). |
| Better Cauldron | v0.6 datapack ve pilot JAR farkını kontrol et. Yıkama, kanıtlanmış tarif kapsamı ve uygun olmayan eşyaya dokunulmaması için senaryo sakla. |
| Better Hanging Signs | Marka/Modrinth ID farkını registry’de doğrula. Tabela balmumu, etkileşim ve iade testine loader pilotunu ekle. |
| Crops Drop Experience | Modrinth ID’si mevcut, portalın eski `Pending` görünümü güncellenecek. Tam olgun ürün, olgunlaşmamış ürün ve vanilla loot kullanan paketlerle davranış test edilir. |
| Custom NPC / Mannequins | Asıl proje kimliğini `datapack-mannequins` ve `ketket_npc` ile eşleştir. Poz/ekipman, etkileşim ve kaldırma testi. Beta Shop paketinden doğan ortak `ket.npc` riski ayrıca kayda girer. |
| EasyCoords | API kimliği `EFw0rm5u` ile slug farkını kapat. Koordinat ve ölüm konumu, paylaşma, renk ve timer trigger’larını koru. |
| Expanded Villager Trades | README’deki eski 26.3 sürüm açıklamasını yetkili sürüm bilgisine bağla. Katalog ↔ trade ↔ meslek/seviye tag eşleşmesini ve yeni/eski villager tekliflerini test et. Mod pilotu korunur. |
| Graves | Dünya ayarı, mezar envanteri, XP ve koruma testleri. `ket.ID` ve `ket.bool` borç olarak kaydedilir. |
| Mobs Can Sit on Cushions | `mob_cushions` kimliği, load schedule ve minder toggle davranışı korunur. Eski README ve portal `Pending` bilgisi uzlaştırılır. |
| Quick Shulker Boxes | Açık/kapanan kutu oturumu, eşya iadesi ve Graves ile beraber kurulum. Doğrulanmış Modrinth ID’si registry’de kullanılır. |
| SilkFortune Switch | 26.3 v1.5 aynı adlı ZIP farkını eski yayın kaydına yaz. Silk/Fortune değişimi ve diğer eşya bileşenlerinin korunmasını pilot JAR’da da sınayacak senaryo. |
| Stackraft | Eski `automation/release-integration` ref’i bir yayın tetikleyicisi kanıtı sayılmaz. Tarif adedi ve `legacy/unpack` sınanır. |
| TotemRefill | Tarihsel `undyingrefill` dosya öneki korunur. Envanter/şulker kaynağı, tüketim ve ortak objective kapsamı test edilir. |
| Wolf Pack / Wolf Backpack | Repo, görünen ad ve eski klasör adı tek registry kaydıyla eşlenir. Oturum kapatma, kurt/çanta ayrılması ve eşya iadesi test edilir. |

Diğer 13 projenin portal ve yerel 26.4 checkout `data/` eşleşmesi Phase 0.1’de doğrulanmıştı. Nihai checkout taşınmadan önce uzak commit/ref’i ile yeniden kontrol edilir. Oyunda namespace, scoreboard, tag, storage, item kimliği, trigger veya tarif ID’si değiştirilmez. `ket.ID` silinmesi, `ket.bool` paylaşımı, `ketket_placement` ve `ketkets:main` tanım çakışmaları ayrı oyun teknik borcu olarak kalır.

## 10. Fazlar, doğrulama ve açık kararlar

| Faz | Sıra ve çıkış ölçütü |
|---|---|
| **1. Referansları güvenceye al** | Çalışma ağacı, izlenmeyen dosyalar, Git ref’leri, platform dosya ID’leri ve fixture’ları kaydet. Beta kopyasının hash’ini ve üç yayın tag’inin kaynak eşliğini doğrula. Silme işlemi yok. |
| **2. Kaynak sahipliğini düzelt** | Beta çalışma alanını ayır. Üç projede release commit’ini normal merge ile ana dala al veya gerekiyorsa incelemeli bir uzlaştırma yap. Diğer projeleri tek checkout’a bağla. Her proje için geri dönüş ref’i ve önceki artifact’i kaydet. Bundan sonra portal kopyalarını ve iç içe checkout’ları aktif görünümden çıkar. |
| **3. Registry ve çevrimdışı build** | Mevcut kayıtları doğrulanmış platform ID’leriyle aktar. Release kaydı biçimi ve iki segmentli tarihsel sürümleri sınayan örnekler belirle. Build’de salt allowlist, tekrarlanabilir hash, offline çalışma ve staging artefaktı doğrula. |
| **4. Pilot doğrulama** | Basit bir ZIP örneği ve dört mod pilotu üzerinde build biçimi, wrapper ID’leri, loader metadata, artifact farkı, sürüm ve kaynak commit ilişkisini doğrula. 26.3 ve 26.4’te temiz ve yükseltilmiş test dünyası kullan. Var olan public sürümlere dokunmadan dosya ve tarihsel makbuzlar ile dry-run/sahte hedef denemeleri yap. |
| **5. Yayın sahipliği ve yeniden deneme** | Önce seçilen repoda tek yazıcıyı etkinleştir. Hedef çakışması, yanlış tag, yanlış ID, kısmi hata, bağlantı kesilmesi ve Discord hata senaryoları aynı artifact ile test edilir. İlk gerçek yazma yalnızca kullanıcı yeni bir normal yayın istediğinde. Sonuçlar doğrulandıktan sonra diğer projelerde kademeli uygula. |
| **6. Arşiv ve AI çalışma alanı** | Bilinen hash ile yeniden indirme örneğini doğrula ve iş kayıtları tamamlanınca temizliği uygula. Eşleşmesiz ve saklama gerekçesi olan dosyaların arşive erişimini kontrol et. Basit release görevinde agent’ın repo çapında veri taraması yapmadığını gözle. Yerel arayüz ancak JSON komut sözleşmesi oturduğunda eklenebilir. |

### Geçiş riskleri ve durdurma koşulları

- **Yanlış commit veya ref kaybı.** Üç kritik projenin son tag’i ve geçiş öncesi `main` commit’i karşılaştırılır. Beklenmeyen kaynak farkı varsa eski checkout arşive alınmadan önce inceleme yapılır.
- **Oyun durumunun bozulması.** Yükseltme testi eski dünyadan, kaldırma testi ayrı fixture’dan çalışır. Yerleştirme, satış, mezar ve açık envanter oturumları denetlenir. Korunması gereken davranışta fark varsa paket taşıma ve yayına geçiş durur.
- **İki yayıncı veya yanlış uyumluluk.** Mevcut tag workflow’u ile yerel araç aynı işe yazabiliyorsa yayın durur. Merkezi workflow’un test edilen sabit sürümü 26.4’ü tanımıyor. Yeni doğrulamada 26.4 tabloda veya test kanıtında eksikse destek ilan edilmez. Canlı Actions izinleri veya açık secret durumu bu denetimde doğrulanmadı.
- **Yanlış artifact temizliği.** Uzak dosya adı aynı olsa da hash farklı olabilir. Eksik hedefi olan işin artifact’i ve eşleşmesi olmayan tarihsel dosya kalır. Arşivden örnek geri yükleme ile birlikte kayıt ve hash kontrolü yapılır.

### Karar bekleyen noktalar

1. Kardeş checkout’ların fiziksel konumu ve test dünyasına kurulum yöntemi. Öneri bağımsız çalışma alanı ve tek kullanımlık test kopyası.
2. Yayın sahibi. Öneri ilk geçişte tek yerel publisher ve Actions doğrulaması. Başka bir düzen seçilecekse eski yolu kapatma ve makbuz sahipliği tanımlanmalı.
3. Eski dünyalardan hangi fixture’ların ve hangi tarihsel ZIP/JAR’ların kalıcı saklanacağı. Öneri üç yerleştirme projesinin eski/yeni çifti ve dört mod pilotu ile başlamak.
4. Duyuru için hangi hedeflerin zorunlu olduğu ve hangi durumda kısmi yayının bekletileceği. Öneri seçilen tüm zorunlu hedeflerden doğrulanmış sonuç.
5. Registry’de Modrinth `+mod` aynı proje ile mi, ayrı bir mod projesiyle mi eşlenecek? CurseForge datapack ve mod ID’leri ayrı kalır. Loader desteği yalnız test edilmiş projelerde açılır.
6. Geçmişte public portala girmiş beta kopyalarının görünürlüğü. İleri yönlü kapsam kaldırma bu planın parçası. Mevcut tarihsel Git geçmişi ayrı bir karar olmadan korunur.

## Ek A — Dosya bazında platform eşleşmeleri

Bağlantılar yerel dosyayla hash’i eşleşen platform kaydına gider. GitHub sütunu varsa release asset’ini, Modrinth sütunu sürümün dosya metadata’sını, CurseForge sütunu proje ve dosya ID’sini gösterir. `Sakla`, sorgulanan platform listelerinde aynı hash bulunmadığını belirtir. `—`, o platformda eşleşme kaydedilmediğini belirtir. Bu tablo silme listesi değildir.

| Yerel yol | GitHub | Modrinth | CurseForge | Sonuç |
|---|---|---|---|---|
| `.jar_versions/bcauldron-v0.5+mod.jar` | — | [iA5QS8ZL](https://api.modrinth.com/v2/version/iA5QS8ZL) | — | Hash eşleşti |
| `.jar_versions/better-hanging-signs-6.4.jar` | — | [AvFCRiiM](https://api.modrinth.com/v2/version/AvFCRiiM) | — | Hash eşleşti |
| `.jar_versions/curseforge/26.3/cf_bcauldron-v0.5.jar` | — | — | [10151881](https://api.curse.tools/v1/cf/mods/1862390/files/10151881) | Hash eşleşti |
| `.jar_versions/curseforge/26.3/cf_better-hanging-signs-6.4.jar` | — | — | [10151883](https://api.curse.tools/v1/cf/mods/1862392/files/10151883) | Hash eşleşti |
| `.jar_versions/curseforge/26.3/cf_expanded-villager-trades-v1.0.0.jar` | — | — | [10151884](https://api.curse.tools/v1/cf/mods/1862394/files/10151884) | Hash eşleşti |
| `.jar_versions/curseforge/26.3/cf_silk-fortune-switch-1.5.jar` | — | — | [10151885](https://api.curse.tools/v1/cf/mods/1862401/files/10151885) | Hash eşleşti |
| `.jar_versions/curseforge/26.4/cf_bcauldron-v0.6.jar` | — | — | — | Sakla |
| `.jar_versions/curseforge/26.4/cf_better-hanging-signs-6.5.jar` | — | — | — | Sakla |
| `.jar_versions/curseforge/26.4/cf_expanded-villager-trades-v1.0.1.jar` | — | — | — | Sakla |
| `.jar_versions/curseforge/26.4/cf_silk-fortune-switch-1.6.jar` | — | — | — | Sakla |
| `.jar_versions/expanded-villager-trades-v1.0.0+mod.jar` | — | [G5cH1HRZ](https://api.modrinth.com/v2/version/G5cH1HRZ) | — | Hash eşleşti |
| `.jar_versions/ketkets-silk-fortune-switch-1.5.jar` | — | [YlpwVNzj](https://api.modrinth.com/v2/version/YlpwVNzj) | — | Hash eşleşti |
| `.migration-26.3/oak-stool-pilot/oak-probe.jar` | — | — | — | Sakla |
| `Better Cauldron/bcauldron-26.1.zip` | — | [1qDKs9li](https://api.modrinth.com/v2/version/1qDKs9li) | — | Hash eşleşti |
| `Better Hanging Signs/hsings-26.1.zip` | — | [L4r70hxE](https://api.modrinth.com/v2/version/L4r70hxE) | — | Hash eşleşti |
| `Custom NPC/mannequins-26.1.zip` | — | [YngUZ8It](https://api.modrinth.com/v2/version/YngUZ8It) | — | Hash eşleşti |
| `Displaycases/displaycases-26.1.zip` | — | [vGEKO2Kz](https://api.modrinth.com/v2/version/vGEKO2Kz) | — | Hash eşleşti |
| `EasyCoords/easycoords-26.1.zip` | — | [955XqdWU](https://api.modrinth.com/v2/version/955XqdWU) | — | Hash eşleşti |
| `Graves/graves-26.1.zip` | — | [P2cbPJnR](https://api.modrinth.com/v2/version/P2cbPJnR) | — | Hash eşleşti |
| `Player Shops/playershops-26.1.zip` | — | [m17S8QWT](https://api.modrinth.com/v2/version/m17S8QWT) | — | Hash eşleşti |
| `Quick Shulker Boxes/qshulkerboxes-26.1.zip` | — | [Qw0KvWfu](https://api.modrinth.com/v2/version/Qw0KvWfu) | — | Hash eşleşti |
| `SilkFortune Switch/silkfortuneswitch-26.1.zip` | — | [u8yxrv69](https://api.modrinth.com/v2/version/u8yxrv69) | — | Hash eşleşti |
| `TotemRefill/undyingrefill-26.1.zip` | — | [LuZXOR8V](https://api.modrinth.com/v2/version/LuZXOR8V) | — | Hash eşleşti |
| `upload/26.2/bcauldron-v0.4.zip` | [472445640](https://github.com/Ketket-s-Datapacks/datapack-better-cauldrons/releases/download/v0.4/bcauldron-v0.4.zip) | [XPWL76E4](https://api.modrinth.com/v2/version/XPWL76E4) | — | Hash eşleşti |
| `upload/26.2/displaycases-v0.4.zip` | [472445653](https://github.com/Ketket-s-Datapacks/datapack-display-cases/releases/download/v0.4/displaycases-v0.4.zip) | [Daccq9zD](https://api.modrinth.com/v2/version/Daccq9zD) | — | Hash eşleşti |
| `upload/26.2/easycoords-v1.3.zip` | [472445668](https://github.com/Ketket-s-Datapacks/datapack-easy-coords/releases/download/v1.3/easycoords-v1.3.zip) | [5Xp3D67e](https://api.modrinth.com/v2/version/5Xp3D67e) | — | Hash eşleşti |
| `upload/26.2/furnicraft-v7.4.zip` | [472445693](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases/download/v7.4/furnicraft-v7.4.zip) | [WofCEP9C](https://api.modrinth.com/v2/version/WofCEP9C) | [8374064](https://api.curse.tools/v1/cf/mods/1290161/files/8374064) | Hash eşleşti |
| `upload/26.2/graves-v2.4.zip` | [472445707](https://github.com/Ketket-s-Datapacks/datapack-graves/releases/download/v2.4/graves-v2.4.zip) | [KL6JT1nQ](https://api.modrinth.com/v2/version/KL6JT1nQ) | — | Hash eşleşti |
| `upload/26.2/hsings-v6.3.zip` | [472445716](https://github.com/Ketket-s-Datapacks/datapack-better-hanging-signs/releases/download/v6.3/hsings-v6.3.zip) | [scNDVcls](https://api.modrinth.com/v2/version/scNDVcls) | [8374564](https://api.curse.tools/v1/cf/mods/1413781/files/8374564) | Hash eşleşti |
| `upload/26.2/mannequins-v1.3.zip` | [472445734](https://github.com/Ketket-s-Datapacks/datapack-mannequins/releases/download/v1.3/mannequins-v1.3.zip) | [7SWLkNX5](https://api.modrinth.com/v2/version/7SWLkNX5) | — | Hash eşleşti |
| `upload/26.2/playershops-v4.6.zip` | [472445748](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases/download/v4.6/playershops-v4.6.zip) | [6EILA1ly](https://api.modrinth.com/v2/version/6EILA1ly) | [10014112](https://api.curse.tools/v1/cf/mods/1294176/files/10014112) | Hash eşleşti |
| `upload/26.2/qshulkerboxes-v1.3.zip` | [472445771](https://github.com/Ketket-s-Datapacks/datapack-quick-shulker-boxes/releases/download/v1.3/qshulkerboxes-v1.3.zip) | [Vj0K6umY](https://api.modrinth.com/v2/version/Vj0K6umY) | [8374557](https://api.curse.tools/v1/cf/mods/1315785/files/8374557) | Hash eşleşti |
| `upload/26.2/silkfortuneswitch-v1.3.zip` | [472445801](https://github.com/Ketket-s-Datapacks/datapack-silk-fortune-switch/releases/download/v1.3/silkfortuneswitch-v1.3.zip) | [fX70gxtr](https://api.modrinth.com/v2/version/fX70gxtr) | — | Hash eşleşti |
| `upload/26.2/stackraft-v2.3.zip` | [472445820](https://github.com/Ketket-s-Datapacks/datapack-stackraft/releases/download/v2.3/stackraft-v2.3.zip) | [H2A6Efmn](https://api.modrinth.com/v2/version/H2A6Efmn) | — | Hash eşleşti |
| `upload/26.2/undyingrefill-v1.3.zip` | [472445833](https://github.com/Ketket-s-Datapacks/datapack-totem-refill/releases/download/v1.3/undyingrefill-v1.3.zip) | [rxPLNsHm](https://api.modrinth.com/v2/version/rxPLNsHm) | — | Hash eşleşti |
| `upload/26.3/bcauldron-v0.5.zip` | [814671168](https://github.com/Ketket-s-Datapacks/datapack-better-cauldrons/releases/download/v0.5/bcauldron-v0.5.zip) | [JLeApGyj](https://api.modrinth.com/v2/version/JLeApGyj) | [10014988](https://api.curse.tools/v1/cf/mods/1849369/files/10014988) | Hash eşleşti |
| `upload/26.3/crops-drop-experience-v1.0.0.zip` | — | [gBa3YN7D](https://api.modrinth.com/v2/version/gBa3YN7D) | — | Hash eşleşti |
| `upload/26.3/crops-drop-experience-v1.0.1.zip` | [828358785](https://github.com/Ketket-s-Datapacks/datapack-crops-drop-xp/releases/download/v1.0.1/crops-drop-experience-v1.0.1.zip) | — | [10014990](https://api.curse.tools/v1/cf/mods/1849397/files/10014990) | Hash eşleşti |
| `upload/26.3/displaycases-v0.5.zip` | [814681079](https://github.com/Ketket-s-Datapacks/datapack-display-cases/releases/download/v0.5/displaycases-v0.5.zip) | [QUiPebBk](https://api.modrinth.com/v2/version/QUiPebBk) | — | Hash eşleşti |
| `upload/26.3/displaycases-v0.6.zip` | [814681355](https://github.com/Ketket-s-Datapacks/datapack-display-cases/releases/download/v0.6/displaycases-v0.6.zip) | [x2Ybp5nC](https://api.modrinth.com/v2/version/x2Ybp5nC) | [10014992](https://api.curse.tools/v1/cf/mods/1849328/files/10014992) | Hash eşleşti |
| `upload/26.3/easycoords-v1.4.zip` | [814672009](https://github.com/Ketket-s-Datapacks/datapack-easy-coords/releases/download/v1.4/easycoords-v1.4.zip) | [EauV7vZz](https://api.modrinth.com/v2/version/EauV7vZz) | [10014993](https://api.curse.tools/v1/cf/mods/1849333/files/10014993) | Hash eşleşti |
| `upload/26.3/expanded-villager-trades-v1.0.0.zip` | [841314983](https://github.com/Ketket-s-Datapacks/datapack-expanded-villager-trades/releases/download/v1.0.0/expanded-villager-trades-v1.0.0.zip) | [Sa0LqAlW](https://api.modrinth.com/v2/version/Sa0LqAlW) | [10086796](https://api.curse.tools/v1/cf/mods/1856076/files/10086796) | Hash eşleşti |
| `upload/26.3/furnicraft-v7.5.zip` | [814675931](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases/download/v7.5/furnicraft-v7.5.zip) | [VIFou4W9](https://api.modrinth.com/v2/version/VIFou4W9) | [8980304](https://api.curse.tools/v1/cf/mods/1290161/files/8980304) | Hash eşleşti |
| `upload/26.3/furnicraft-v7.6.zip` | [814676251](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases/download/v7.6/furnicraft-v7.6.zip) | [C68DUZ13](https://api.modrinth.com/v2/version/C68DUZ13) | [10014114](https://api.curse.tools/v1/cf/mods/1290161/files/10014114) | Hash eşleşti |
| `upload/26.3/graves-v2.5.zip` | [814672185](https://github.com/Ketket-s-Datapacks/datapack-graves/releases/download/v2.5/graves-v2.5.zip) | [FXmBLARy](https://api.modrinth.com/v2/version/FXmBLARy) | [10014995](https://api.curse.tools/v1/cf/mods/1849294/files/10014995) | Hash eşleşti |
| `upload/26.3/hsings-v6.4.zip` | [814671166](https://github.com/Ketket-s-Datapacks/datapack-better-hanging-signs/releases/download/v6.4/hsings-v6.4.zip) | [kkS2y8dJ](https://api.modrinth.com/v2/version/kkS2y8dJ) | [8980299](https://api.curse.tools/v1/cf/mods/1413781/files/8980299) | Hash eşleşti |
| `upload/26.3/mannequins-v1.4.zip` | [814671187](https://github.com/Ketket-s-Datapacks/datapack-mannequins/releases/download/v1.4/mannequins-v1.4.zip) | [woAETeSd](https://api.modrinth.com/v2/version/woAETeSd) | [10014991](https://api.curse.tools/v1/cf/mods/1849349/files/10014991) | Hash eşleşti |
| `upload/26.3/mobs-on-cushions-v1.0.0.zip` | [828359020](https://github.com/Ketket-s-Datapacks/datapack-mobs-sit-cushions/releases/download/v1.0.0/mobs-on-cushions-v1.0.0.zip) | [zznE9cED](https://api.modrinth.com/v2/version/zznE9cED) | [10014996](https://api.curse.tools/v1/cf/mods/1849389/files/10014996) | Hash eşleşti |
| `upload/26.3/playershops-v4.7.zip` | [814681636](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases/download/v4.7/playershops-v4.7.zip) | [oBR8QLdW](https://api.modrinth.com/v2/version/oBR8QLdW) | [8980306](https://api.curse.tools/v1/cf/mods/1294176/files/8980306) | Hash eşleşti |
| `upload/26.3/playershops-v4.8.zip` | [814681812](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases/download/v4.8/playershops-v4.8.zip) | [Gb06C7p2](https://api.modrinth.com/v2/version/Gb06C7p2) | [10014115](https://api.curse.tools/v1/cf/mods/1294176/files/10014115) | Hash eşleşti |
| `upload/26.3/qshulkerboxes-v1.4.zip` | [814672965](https://github.com/Ketket-s-Datapacks/datapack-quick-shulker-boxes/releases/download/v1.4/qshulkerboxes-v1.4.zip) | [pUgIArhp](https://api.modrinth.com/v2/version/pUgIArhp) | [8980308](https://api.curse.tools/v1/cf/mods/1315785/files/8980308) | Hash eşleşti |
| `upload/26.3/silkfortuneswitch-v1.4.zip` | [814673737](https://github.com/Ketket-s-Datapacks/datapack-silk-fortune-switch/releases/download/v1.4/silkfortuneswitch-v1.4.zip) | [GeaeZiDx](https://api.modrinth.com/v2/version/GeaeZiDx) | — | Hash eşleşti |
| `upload/26.3/silkfortuneswitch-v1.5.zip` | — | — | [10014997](https://api.curse.tools/v1/cf/mods/1849373/files/10014997) | Hash eşleşti |
| `upload/26.3/stackraft-v2.4.zip` | [828359206](https://github.com/Ketket-s-Datapacks/datapack-stackraft/releases/download/v2.4/stackraft-v2.4.zip) | [N1dv9fyB](https://api.modrinth.com/v2/version/N1dv9fyB) | [10014998](https://api.curse.tools/v1/cf/mods/1849352/files/10014998) | Hash eşleşti |
| `upload/26.3/undyingrefill-v1.4.zip` | [814673748](https://github.com/Ketket-s-Datapacks/datapack-totem-refill/releases/download/v1.4/undyingrefill-v1.4.zip) | [xRjDkFzg](https://api.modrinth.com/v2/version/xRjDkFzg) | [10014999](https://api.curse.tools/v1/cf/mods/1849338/files/10014999) | Hash eşleşti |
| `upload/26.3/wolf-backpack-v1.0.zip` | [793064456](https://github.com/Ketket-s-Datapacks/datapack-wolf-backpack/releases/download/v1.0/wolf-backpack-v1.0.zip) | [qnrauUpo](https://api.modrinth.com/v2/version/qnrauUpo) | [10015000](https://api.curse.tools/v1/cf/mods/1849383/files/10015000) | Hash eşleşti |
| `upload/26.4/bcauldron-v0.6.zip` | [856203591](https://github.com/Ketket-s-Datapacks/datapack-better-cauldrons/releases/download/v0.6/bcauldron-v0.6.zip) | [pf2zgNRG](https://api.modrinth.com/v2/version/pf2zgNRG) | [10167897](https://api.curse.tools/v1/cf/mods/1849369/files/10167897) | Hash eşleşti |
| `upload/26.4/crops-drop-experience-v1.0.2.zip` | [856204072](https://github.com/Ketket-s-Datapacks/datapack-crops-drop-xp/releases/download/v1.0.2/crops-drop-experience-v1.0.2.zip) | [hG3pFHFT](https://api.modrinth.com/v2/version/hG3pFHFT) | [10167900](https://api.curse.tools/v1/cf/mods/1849397/files/10167900) | Hash eşleşti |
| `upload/26.4/displaycases-v0.7.zip` | — | — | — | Sakla |
| `upload/26.4/displaycases-v0.8.zip` | [856204668](https://github.com/Ketket-s-Datapacks/datapack-display-cases/releases/download/v0.8/displaycases-v0.8.zip) | [KcPiDWH1](https://api.modrinth.com/v2/version/KcPiDWH1) | [10167903](https://api.curse.tools/v1/cf/mods/1849328/files/10167903) | Hash eşleşti |
| `upload/26.4/displaycases-v0.9.zip` | [856979784](https://github.com/Ketket-s-Datapacks/datapack-display-cases/releases/download/v0.9/displaycases-v0.9.zip) | [SURqOgFs](https://api.modrinth.com/v2/version/SURqOgFs) | [10171864](https://api.curse.tools/v1/cf/mods/1849328/files/10171864) | Hash eşleşti |
| `upload/26.4/easycoords-v1.5.zip` | [856204943](https://github.com/Ketket-s-Datapacks/datapack-easy-coords/releases/download/v1.5/easycoords-v1.5.zip) | [5XfciGiR](https://api.modrinth.com/v2/version/5XfciGiR) | [10167904](https://api.curse.tools/v1/cf/mods/1849333/files/10167904) | Hash eşleşti |
| `upload/26.4/expanded-villager-trades-v1.0.1.zip` | [856205247](https://github.com/Ketket-s-Datapacks/datapack-expanded-villager-trades/releases/download/v1.0.1/expanded-villager-trades-v1.0.1.zip) | [owARaxMf](https://api.modrinth.com/v2/version/owARaxMf) | [10167905](https://api.curse.tools/v1/cf/mods/1856076/files/10167905) | Hash eşleşti |
| `upload/26.4/furnicraft-v7.7.zip` | [856205519](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases/download/v7.7/furnicraft-v7.7.zip) | [tMQWXQS1](https://api.modrinth.com/v2/version/tMQWXQS1) | [10167906](https://api.curse.tools/v1/cf/mods/1290161/files/10167906) | Hash eşleşti |
| `upload/26.4/furnicraft-v7.8.zip` | [856979040](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases/download/v7.8/furnicraft-v7.8.zip) | [PIEajLd4](https://api.modrinth.com/v2/version/PIEajLd4) | [10171865](https://api.curse.tools/v1/cf/mods/1290161/files/10171865) | Hash eşleşti |
| `upload/26.4/graves-v2.6.zip` | [856205756](https://github.com/Ketket-s-Datapacks/datapack-graves/releases/download/v2.6/graves-v2.6.zip) | [jGKj9xPa](https://api.modrinth.com/v2/version/jGKj9xPa) | [10167908](https://api.curse.tools/v1/cf/mods/1849294/files/10167908) | Hash eşleşti |
| `upload/26.4/hsings-v6.5.zip` | [856203825](https://github.com/Ketket-s-Datapacks/datapack-better-hanging-signs/releases/download/v6.5/hsings-v6.5.zip) | [vNqqXY6Z](https://api.modrinth.com/v2/version/vNqqXY6Z) | [10167899](https://api.curse.tools/v1/cf/mods/1413781/files/10167899) | Hash eşleşti |
| `upload/26.4/mannequins-v1.5.zip` | [856204344](https://github.com/Ketket-s-Datapacks/datapack-mannequins/releases/download/v1.5/mannequins-v1.5.zip) | [1hnJOZVA](https://api.modrinth.com/v2/version/1hnJOZVA) | [10167902](https://api.curse.tools/v1/cf/mods/1849349/files/10167902) | Hash eşleşti |
| `upload/26.4/mobs-on-cushions-v1.0.1.zip` | [856206025](https://github.com/Ketket-s-Datapacks/datapack-mobs-sit-cushions/releases/download/v1.0.1/mobs-on-cushions-v1.0.1.zip) | [AbraRGlu](https://api.modrinth.com/v2/version/AbraRGlu) | [10167910](https://api.curse.tools/v1/cf/mods/1849389/files/10167910) | Hash eşleşti |
| `upload/26.4/playershops-v4.10.zip` | [856980413](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases/download/v4.10/playershops-v4.10.zip) | [bbjSM3Du](https://api.modrinth.com/v2/version/bbjSM3Du) | [10171866](https://api.curse.tools/v1/cf/mods/1294176/files/10171866) | Hash eşleşti |
| `upload/26.4/playershops-v4.9.zip` | [856206285](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases/download/v4.9/playershops-v4.9.zip) | [Bpd3yddy](https://api.modrinth.com/v2/version/Bpd3yddy) | [10167912](https://api.curse.tools/v1/cf/mods/1294176/files/10167912) | Hash eşleşti |
| `upload/26.4/qshulkerboxes-v1.5.zip` | [856206519](https://github.com/Ketket-s-Datapacks/datapack-quick-shulker-boxes/releases/download/v1.5/qshulkerboxes-v1.5.zip) | [bVkZV70Y](https://api.modrinth.com/v2/version/bVkZV70Y) | [10167915](https://api.curse.tools/v1/cf/mods/1315785/files/10167915) | Hash eşleşti |
| `upload/26.4/silkfortuneswitch-v1.6.zip` | [856206837](https://github.com/Ketket-s-Datapacks/datapack-silk-fortune-switch/releases/download/v1.6/silkfortuneswitch-v1.6.zip) | [LqgQz3kC](https://api.modrinth.com/v2/version/LqgQz3kC) | [10167916](https://api.curse.tools/v1/cf/mods/1849373/files/10167916) | Hash eşleşti |
| `upload/26.4/stackraft-v2.5.zip` | [856207081](https://github.com/Ketket-s-Datapacks/datapack-stackraft/releases/download/v2.5/stackraft-v2.5.zip) | [oDL3yagl](https://api.modrinth.com/v2/version/oDL3yagl) | [10167919](https://api.curse.tools/v1/cf/mods/1849352/files/10167919) | Hash eşleşti |
| `upload/26.4/undyingrefill-v1.5.zip` | [856207410](https://github.com/Ketket-s-Datapacks/datapack-totem-refill/releases/download/v1.5/undyingrefill-v1.5.zip) | [qUs46jML](https://api.modrinth.com/v2/version/qUs46jML) | [10167920](https://api.curse.tools/v1/cf/mods/1849338/files/10167920) | Hash eşleşti |
| `upload/26.4/wolf-backpack-v1.1.zip` | [856207952](https://github.com/Ketket-s-Datapacks/datapack-wolf-backpack/releases/download/v1.1/wolf-backpack-v1.1.zip) | [EhJrZUMv](https://api.modrinth.com/v2/version/EhJrZUMv) | [10167921](https://api.curse.tools/v1/cf/mods/1849383/files/10167921) | Hash eşleşti |
| `versions/better hanging sign versions/better hanging signs v3.45.zip` | — | [o7WnNYQv](https://api.modrinth.com/v2/version/o7WnNYQv) | — | Hash eşleşti |
| `versions/better hanging sign versions/Better Hanging Signs v3.zip` | — | [gqJ3sofu](https://api.modrinth.com/v2/version/gqJ3sofu) | — | Hash eşleşti |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v0.3.zip` | — | — | — | Sakla |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v0.5.zip` | — | — | — | Sakla |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v0.8.zip` | — | [S7GlrQuw](https://api.modrinth.com/v2/version/S7GlrQuw) | — | Hash eşleşti |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v1.0.zip` | — | — | — | Sakla |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v1.2.zip` | — | [8rHsjhPa](https://api.modrinth.com/v2/version/8rHsjhPa) | — | Hash eşleşti |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v1.5.zip` | — | [R58dmAOx](https://api.modrinth.com/v2/version/R58dmAOx) | — | Hash eşleşti |
| `versions/better hanging sign versions/Ketket's Better Hanging Signs v2.0.zip` | — | [uwuAF7kc](https://api.modrinth.com/v2/version/uwuAF7kc) | — | Hash eşleşti |
| `versions/better hanging sign versions/ketket's better hanging signs v4.1.zip` | — | [H7BVcORY](https://api.modrinth.com/v2/version/H7BVcORY) | — | Hash eşleşti |
| `versions/better hanging sign versions/ketket's better hanging signs v4.zip` | — | [2DpgSVGo](https://api.modrinth.com/v2/version/2DpgSVGo) | — | Hash eşleşti |
| `versions/better-cauldrons-v0.1.zip` | — | [xl1bPmie](https://api.modrinth.com/v2/version/xl1bPmie) | — | Hash eşleşti |
| `versions/better-hanging-signs-v5.zip` | — | [nx66M9Gc](https://api.modrinth.com/v2/version/nx66M9Gc) | — | Hash eşleşti |
| `versions/bhangingsigns-v5.2.zip` | — | [iXXpYb2q](https://api.modrinth.com/v2/version/iXXpYb2q) | — | Hash eşleşti |
| `versions/bhangingsigns-v5.3.zip` | — | [ZmNy7wLp](https://api.modrinth.com/v2/version/ZmNy7wLp) | — | Hash eşleşti |
| `versions/bhangingsigns-v5.4.zip` | — | [VrTgD88v](https://api.modrinth.com/v2/version/VrTgD88v) | [7380921](https://api.curse.tools/v1/cf/mods/1413781/files/7380921) | Hash eşleşti |
| `versions/chair versions/ketket's chairs v0.35.zip` | — | — | — | Sakla |
| `versions/chair versions/ketket's chairs v0.5.zip` | — | — | — | Sakla |
| `versions/chair versions/ketket's chairs v0.55.zip` | — | — | — | Sakla |
| `versions/chair versions/Ketket's Chairs v0.6.zip` | — | — | — | Sakla |
| `versions/chair versions/ketket's chairs v1.0.zip` | — | — | — | Sakla |
| `versions/chair versions/Ketket's Chairs v1.5.zip` | — | — | — | Sakla |
| `versions/chair versions/ketkets Chairs v1.1.zip` | — | — | — | Sakla |
| `versions/compass versions/Ketket's Better Compasses v0.1.zip` | — | — | — | Sakla |
| `versions/compass versions/Ketket's Better Compasses v0.5.zip` | — | — | — | Sakla |
| `versions/compass versions/Ketket's Better Compasses v0.6.zip` | — | — | — | Sakla |
| `versions/compass versions/Ketket's Better Compasses v1.zip` | — | — | — | Sakla |
| `versions/displaycases-v0.1.zip` | — | [sZT5utZe](https://api.modrinth.com/v2/version/sZT5utZe) | — | Hash eşleşti |
| `versions/furnicraft v4.1.zip` | — | [jkr9ICTS](https://api.modrinth.com/v2/version/jkr9ICTS) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v0.1.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/Furnicraft v0.2.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/furnicraft v0.3.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/furnicraft v0.4.zip` | — | [G2noYbFf](https://api.modrinth.com/v2/version/G2noYbFf) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v0.5.zip` | — | [dHl9dMr2](https://api.modrinth.com/v2/version/dHl9dMr2) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v1.1.zip` | — | [bYlwc9mu](https://api.modrinth.com/v2/version/bYlwc9mu) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v1.5.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/furnicraft v1.zip` | — | [MipO9nFG](https://api.modrinth.com/v2/version/MipO9nFG) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v2.1.zip` | — | [eaVf0DFe](https://api.modrinth.com/v2/version/eaVf0DFe) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v2.2.zip` | — | [p3KqX4Iu](https://api.modrinth.com/v2/version/p3KqX4Iu) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v2.25.zip` | — | [QY2rZSnJ](https://api.modrinth.com/v2/version/QY2rZSnJ) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v2.3.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/furnicraft v2.5.zip` | — | [oFFjHJSt](https://api.modrinth.com/v2/version/oFFjHJSt) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v2.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/furnicraft v4.0.zip` | — | — | — | Sakla |
| `versions/furnicraft versions/furnicraft v4.1.zip` | — | [jkr9ICTS](https://api.modrinth.com/v2/version/jkr9ICTS) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft v4.3.zip` | — | [4poE4sij](https://api.modrinth.com/v2/version/4poE4sij) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft-v4.2.zip` | — | [JWWiv880](https://api.modrinth.com/v2/version/JWWiv880) | — | Hash eşleşti |
| `versions/furnicraft versions/furnicraft-v4.4.zip` | [199955601](https://github.com/Ketket-s-Datapacks/datapack-furnicraft/releases/download/datapack/furnicraft-v4.4.zip) | [L9hw09ov](https://api.modrinth.com/v2/version/L9hw09ov) | [6672291](https://api.curse.tools/v1/cf/mods/1290161/files/6672291) | Hash eşleşti |
| `versions/furnicraft versions/furnicraftv5.5.zip` | — | [92twwbx4](https://api.modrinth.com/v2/version/92twwbx4) | [6694419](https://api.curse.tools/v1/cf/mods/1290161/files/6694419) | Hash eşleşti |
| `versions/furnicraft-v5.6.zip` | — | [ZkipIgRy](https://api.modrinth.com/v2/version/ZkipIgRy) | — | Hash eşleşti |
| `versions/furnicraft-v5.7.zip` | — | — | [6809930](https://api.curse.tools/v1/cf/mods/1290161/files/6809930) | Hash eşleşti |
| `versions/furnicraft-v5.8.zip` | — | [FMdENXuI](https://api.modrinth.com/v2/version/FMdENXuI) | — | Hash eşleşti |
| `versions/furnicraft-v6.0.zip` | — | — | — | Sakla |
| `versions/furnicraft-v6.1.zip` | — | [YMlT2yBO](https://api.modrinth.com/v2/version/YMlT2yBO) | — | Hash eşleşti |
| `versions/furnicraft-v6.2.zip` | — | [d2853BAL](https://api.modrinth.com/v2/version/d2853BAL) | [7099993](https://api.curse.tools/v1/cf/mods/1290161/files/7099993) | Hash eşleşti |
| `versions/furnicraft-v7.1.zip` | — | [pY096ej5](https://api.modrinth.com/v2/version/pY096ej5) | [7380905](https://api.curse.tools/v1/cf/mods/1290161/files/7380905) | Hash eşleşti |
| `versions/furniraft-v6.0.zip` | — | [W8xtotmv](https://api.modrinth.com/v2/version/W8xtotmv) | — | Hash eşleşti |
| `versions/graves versions/ketket graves v0.5.zip` | — | — | — | Sakla |
| `versions/graves versions/Ketket's Graves v0.1.zip` | — | — | — | Sakla |
| `versions/graves versions/ketkets graves v0.3.zip` | — | — | — | Sakla |
| `versions/graves versions/ketkets graves v0.8.zip` | — | — | — | Sakla |
| `versions/graves versions/ketkets graves v1.zip` | — | — | — | Sakla |
| `versions/graves-1.1.zip` | — | [fStp5XeY](https://api.modrinth.com/v2/version/fStp5XeY) | — | Hash eşleşti |
| `versions/graves-2.1.zip` | — | [Ok0sie4C](https://api.modrinth.com/v2/version/Ok0sie4C) | — | Hash eşleşti |
| `versions/graves-v1.2.zip` | — | — | — | Sakla |
| `versions/graves-v1.4.zip` | — | [txDKhFdK](https://api.modrinth.com/v2/version/txDKhFdK) | — | Hash eşleşti |
| `versions/graves_v1.3.zip` | — | [Y1Br3HxH](https://api.modrinth.com/v2/version/Y1Br3HxH) | — | Hash eşleşti |
| `versions/ketket-easycoords -v0.1.zip` | — | [1prFcWXl](https://api.modrinth.com/v2/version/1prFcWXl) | — | Hash eşleşti |
| `versions/ketkets-mannequins-v0.1.zip` | — | [U3AVxfmD](https://api.modrinth.com/v2/version/U3AVxfmD) | — | Hash eşleşti |
| `versions/ketkets-stackraft-v0.1.zip` | — | [OQPKINCX](https://api.modrinth.com/v2/version/OQPKINCX) | — | Hash eşleşti |
| `versions/mailbox versions/Ketket's Mailbox v0.1.zip` | — | — | — | Sakla |
| `versions/mailbox versions/Ketket's Mailbox v0.2.zip` | — | — | — | Sakla |
| `versions/mailbox versions/Ketket's Mailbox v0.3.zip` | — | — | — | Sakla |
| `versions/mailbox versions/Ketket's Mailbox v0.5.zip` | — | — | — | Sakla |
| `versions/mailbox versions/ketket's mailbox v0.6.zip` | — | — | — | Sakla |
| `versions/mailbox versions/Ketket's mailbox v1.zip` | — | — | — | Sakla |
| `versions/mailbox versions/ketkets's mailbox v1.1.zip` | — | — | — | Sakla |
| `versions/player shops/ketket playershops.zip` | — | — | — | Sakla |
| `versions/player shops/ketkets player shops v0.1.zip` | — | — | — | Sakla |
| `versions/player shops/ketkets player shops v0.2.zip` | — | [w1LHMWrt](https://api.modrinth.com/v2/version/w1LHMWrt) | — | Hash eşleşti |
| `versions/player shops/ketkets player shops v0.5.zip` | — | [r90WTEjC](https://api.modrinth.com/v2/version/r90WTEjC) | — | Hash eşleşti |
| `versions/player shops/ketkets-player-shops v1.zip` | [151185806](https://github.com/Ketket-s-Datapacks/datapack-player-shops/releases/download/datapack/ketkets-player-shops.v1.zip) | [3ERC6kpI](https://api.modrinth.com/v2/version/3ERC6kpI) | — | Hash eşleşti |
| `versions/player shops/ketkets-player-shops-v0-1.zip` | — | — | — | Sakla |
| `versions/player shops/playershops-3.0.zip` | — | [rVmxnrfU](https://api.modrinth.com/v2/version/rVmxnrfU) | — | Hash eşleşti |
| `versions/player shops/playershops-3.1.zip` | — | [5osDO8bl](https://api.modrinth.com/v2/version/5osDO8bl) | [6694992](https://api.curse.tools/v1/cf/mods/1294176/files/6694992) | Hash eşleşti |
| `versions/player-shops-v4.2.zip` | — | [BNTOlLoi](https://api.modrinth.com/v2/version/BNTOlLoi) | — | Hash eşleşti |
| `versions/playershops-3.3.zip` | — | [ZxxUqT9q](https://api.modrinth.com/v2/version/ZxxUqT9q) | — | Hash eşleşti |
| `versions/playershops-v2.1.zip` | — | [VrfkcOn2](https://api.modrinth.com/v2/version/VrfkcOn2) | — | Hash eşleşti |
| `versions/playershops-v3.2.zip` | — | [c4rZqaKV](https://api.modrinth.com/v2/version/c4rZqaKV) | — | Hash eşleşti |
| `versions/playershops-v4.0.zip` | — | [89NQzj6Y](https://api.modrinth.com/v2/version/89NQzj6Y) | [7357379](https://api.curse.tools/v1/cf/mods/1294176/files/7357379) | Hash eşleşti |
| `versions/playershops-v4.1.zip` | — | [OGHGYeHE](https://api.modrinth.com/v2/version/OGHGYeHE) | — | Hash eşleşti |
| `versions/qshulkerboxes-v0.6.zip` | — | [Ru6b1ESx](https://api.modrinth.com/v2/version/Ru6b1ESx) | — | Hash eşleşti |
| `versions/quickshulkerboxes-v0.7.zip` | — | [ust9uUUn](https://api.modrinth.com/v2/version/ust9uUUn) | [7357368](https://api.curse.tools/v1/cf/mods/1315785/files/7357368) | Hash eşleşti |
| `versions/showcase versions/Ketket's Showcase v0.6.zip` | — | — | — | Sakla |
| `versions/showcase versions/Ketket's Showcases v0.65.zip` | — | — | — | Sakla |
| `versions/showcase versions/Ketket's Showcases v0.7.zip` | — | [tXMOHepo](https://api.modrinth.com/v2/version/tXMOHepo) | — | Hash eşleşti |
| `versions/showcase versions/Ketket's Showcases v0.75.zip` | — | — | — | Sakla |
| `versions/showcase versions/Ketket's Showcases v1.5.zip` | — | — | — | Sakla |
| `versions/showcase versions/ketket-s-showcases-v1-2.zip` | — | [4NbciAZ8](https://api.modrinth.com/v2/version/4NbciAZ8) | — | Hash eşleşti |
| `versions/showcase versions/ketkets showcases v2.zip` | — | — | — | Sakla |
| `versions/stackraft-v1.1.zip` | — | [zCYrVcu7](https://api.modrinth.com/v2/version/zCYrVcu7) | — | Hash eşleşti |
| `versions/tables version/Ketket's Tables 0.15.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v.5.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v0.1.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v0.2.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v0.3.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v1.0.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v1.2.zip` | — | — | — | Sakla |
| `versions/tables version/Ketket's Tables v1.5.zip` | — | — | — | Sakla |
| `versions/totem versions/undyingrefill-v0.1.zip` | — | [TNKKjlzX](https://api.modrinth.com/v2/version/TNKKjlzX) | — | Hash eşleşti |
| `versions/totem versions/undyingrefill-v0.2.zip` | — | [JcaqTZy2](https://api.modrinth.com/v2/version/JcaqTZy2) | — | Hash eşleşti |
| `versions/totem versions/undyingrefill-v0.3.zip` | — | [gWpMwbVh](https://api.modrinth.com/v2/version/gWpMwbVh) | — | Hash eşleşti |
| `versions/totem versions/undyingrefill-v0.4.zip` | — | [BKlVbfDl](https://api.modrinth.com/v2/version/BKlVbfDl) | — | Hash eşleşti |
| `versions/totem versions/undyingrefill-v0.5.zip` | — | [8IpVVnVe](https://api.modrinth.com/v2/version/8IpVVnVe) | — | Hash eşleşti |
| `versions/totem versions/undyingrefill-v0.6.zip` | — | [vDcNVr4v](https://api.modrinth.com/v2/version/vDcNVr4v) | — | Hash eşleşti |
