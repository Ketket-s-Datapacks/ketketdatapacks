# Ketket's Datapacks Development Center — Foundation raporu

11 Aralık 2026 · Faz 3.1

## Başlatma

Portal kökünde aşağıdaki komutu çalıştır. Terminalin verdiği tek kullanımlık bağlantıyı tarayıcıda aç.

```powershell
python tools/ketket.py studio
```

Sunucu varsayılan olarak `127.0.0.1:8765` adresini dinler. `--port 8870` ile port seçilebilir, `--port 0` uygun bir port ayırır. Dolu portta süreç anlaşılır bir hatayla çıkar. `Ctrl+C` sunucuyu kapatır.

## Mimari

| Yol | Sorumluluk |
| --- | --- |
| `tools/ketket.py` | Mevcut CLI’a `studio` girişini ekler. Diğer komutların JSON sözleşmesi sürer. |
| `tools/studio/server.py` | Python standart kütüphanesiyle loopback HTTP, statik dosyalar, oturum ve API rotaları |
| `tools/studio/operations.py` | İzinli işlemleri sabit CLI argümanlarına çevirir. CLI sonucu, iş kuyruğu, önizleme ve onay |
| `tools/studio/inventory.py` | Registry, Git Manager, Deploy Manager ve yerel yayın kayıtlarından okunabilir görünümler |
| `tools/studio/static/` | İngilizce HTML, CSS ve Vanilla JavaScript. Dark/light tema, dar ekran düzeni, yerel marka ve paket ikonları |
| `tools/tests/test_studio.py` | İzole çalışma alanı, sahte CLI ve gerçek loopback HTTP ile güvenlik ve davranış kabulü |

Dashboard ve Projects aynı kısa ömürlü yerel snapshot’ı kullanır. Aktif sürüm ve uyumluluk, Release Core ile Git `HEAD` üzerinden okunur. Generator kayıtları ve eski beta kaynakları doğrudan `Beta Projects/` altında listelenir. Eski beta kimliği veya sürümü kanıtlanamıyorsa ekran bilinmiyor gösterir. Mod durumu registry profilinin yapılandırılmasını, yayın kuyruğundaki runtime ise ilgili artifact kaydını gösterir.

Açılışta Git Manager `git status --all --local` ve Deploy Manager `deploy status --all` kullanılır. `Check GitHub` isteğe bağlı olarak canlı Git Manager sorgusunu sıraya alır. Sunucu son sonucu, gözlem zamanı ve PR verisi alınabilen depo sayısıyla bellekte tutar. Studio yeniden başladığında PR verisi yeniden bilinmiyor görünür. Kullanıcı seçimi olmadan GitHub, Modrinth veya CurseForge hesabı sorgulanmaz.

## API ve CLI bağlantısı

| Rota / işlem | Davranış |
| --- | --- |
| `POST /api/session`, `GET /api/session` | Tek kullanımlık başlangıç anahtarını oturuma çevirir veya mevcut oturuma CSRF değeri döndürür. |
| `GET /api/dashboard`, `GET /api/projects` | Salt okunur veri. Klasör yolları URL parametresi olarak alınmaz. |
| `POST /api/jobs` · `git.refresh` | `git status --all` ile açık uzak kontrol |
| `POST /api/jobs` · `project.validate`, `release.status` | Doğrulanan slug veya run ID ile mevcut CLI okuması |
| `POST /api/jobs` · `project.activate` | Yerel aktivasyon önizlemesi. Kayıtlı beta proje detayında kullanılabilir. |
| `POST /api/jobs` · `deploy.update` | Tek proje veya tek `all` kapsamı için Deploy Manager önizlemesi. Deploy ekranında uygulama düğmesi bu fazda yoktur. |
| `GET /api/jobs/ID`, `POST /api/confirm` | İş durumu ve oturuma ait tek kullanımlık onay. Kullanıcı onaylamadan yazma argümanı üretilmez. |

HTTP isteği komut metni, dosya yolu, serbest ref, CLI flag veya yetki özeti gönderemez. İzinli işlemler `shell=False` argv ile mevcut CLI’a aktarılır. İşler sırada, çalışıyor, onay bekliyor, engelli ve başarısız durumlarını ayırt eder. Exit code, CLI engelleri ve `next_action` korunur. Yayın kayıtlarında moderasyon ve belirsiz platform sonucu, ZIP doğrulaması ve runtime kabulü ayrı gösterilir. Bir yazma çağrısı zaman aşımına uğrarsa sonucu belirsiz işaretlenir. İş durumu bellekte tutulur, kalıcı kanıt için mevcut yayın ve kurulum kayıtları kullanılır.

## Güvenlik ve onay

- Yalnız IPv4 loopback dinlenir. İstek `Host`’u başlatılan adres ve portla eşleşir. POST, tam aynı `Origin` ve geçerli CSRF başlığı ister. Oturum çerezi `HttpOnly` ve `SameSite=Strict` kullanır. Başlatma anahtarı URL fragment’ında kalır ve ilk kullanımda tüketilir.
- JSON istekleri boyut ve şekil denetiminden geçer. Sabit UI varlıkları ve registry’den çözümlenen PNG ikonları sunulur. Ham CLI stderr, ortam değişkenleri ve kimlik bilgileri tarayıcıya gönderilmez. Yanıtlarda kimlik bilgisi alanları ve tanınan gizli değerler maskelenir.
- Yazma önizlemesi tam kapsamı gösterir. Onay düğmesi, terminalde görülen kodu gerektirir. Kod ve kapsam oturuma bağlıdır, bir kez kullanılır ve beş dakika geçerlidir. Uygulamadan hemen önce aynı CLI önizlemesi tekrarlanır. SHA, hedef veya başka kapsam alanı değişmişse işlem engellenir. Manager kendi digest ve eşzamanlı değişiklik kontrollerini ayrıca uygular.
- Git push/merge, release yayınlama, temizleme ve ana sunucu adoption işlemleri Studio API’sinde sunulmaz. Mevcut yetki sözleşmeleri CLI’da devam eder. Mevcut ana dünyada yazma, reload veya adoption uygulanmadı.

## Ekranlar ve kabul

**Dashboard** yerel proje sayıları, Git durumları, PR/verify görünümü, test sunucusu, kurulum sayıları, bekleyen release işleri ve son işlemleri gösterir. Yalnız build almış geçmiş kayıtlar tabloda bulunabilir. Orkestrasyon veya yayın kanıtı bulunan işler bekleyen yayın işine sayılır.

**Projects** aktif ve beta filtreleri, metin araması ve proje detayını sunar. Detayda ikon, slug, namespace, ürün sürümü, Minecraft, Git, deploy, mod durumu ve Manager geçişleri vardır. GitHub ve Modrinth bağlantıları kayıtlı kimliklerden gelir. CurseForge için doğrulanmış yerel yayın kanıtı varsa doğrudan proje sayfası, yoksa yapılandırılmış proje adına göre arama bağlantısı gösterilir. Eksik platform kimliği `unconfigured` görünür.

[Dashboard ekran görüntüsü](docs/screenshots/development-center-dashboard.png) · [Projects ekran görüntüsü](docs/screenshots/development-center-projects.png)

Gerçek çalışma alanı kabulünde **16 aktif proje, 2 yerel beta ve 18 yönetilmeyen kurulum** okundu. Deploy Manager’ın yerel bağlantı yoklaması sunucu durumunu `unknown` döndürdü. Tarayıcı kabulünde Dashboard, proje listesi, beta filtresi, proje detayı, light tema ve dar ekran sınandı. İlk yüklemede tarayıcı istekleri loopback ile sınırlı kaldı.

## Önceki fazların kapanışı

- Deploy Manager PR #10, `a05d6b7`. [PR #10](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/10).
- Project Generator PR #11, `c5fc8cb`. İlk PR hedefi Deploy Manager dalıdır. Ayrı PR diff’leri, kullanıcı onayıyla Git Manager üzerinden açıldı. [PR #11](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/11).
- Portalın sıkı `verify` kontrolü, admin uygulaması, force-push ve silme yasağı, sıfır bağımsız reviewer ve auto-merge ayarı salt okunur sorgu ile doğrulandı. [Portal CI](https://github.com/Ketket-s-Datapacks/ketketdatapacks/actions/runs/48653577130).
- Display Cases, FurniCraft ve Player Shops uzlaştırma dalları ile kanonik yerel çalışma ağacındaki mevcut değişiklikler korundu. Studio ayrı yerel inceleme dalında hazırlandı.

## Otomatik testler ve Faz 3.2

Studio testleri loopback, port çakışması, kaynak görünümleri, allowlist, Host/Origin/CSRF, yetkisiz yazma, değişen kapsam, toplu onay, gizli bilgi maskeleme ve uzun/başarısız iş durumlarını kapsar. Tam test ve GitHub kabul sonuçları bu bölümde kaydedilir.

Git Manager, Deploy Manager, Release Manager ve New Project sayfaları temel navigasyon sağlar. Bir sonraki fazda ilgili kontroller, mevcut operasyon allowlist’i ve terminal onayı üzerinden kademeli olarak genişletilebilir. Activity ve Settings yerel kanıt ile tema seçimini gösterir.
