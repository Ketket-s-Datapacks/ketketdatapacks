# Development Center Manager UI raporu

11 Aralık 2026 · Faz 3.2

## Kullanım

Portal kökünde `python tools/ketket.py studio` çalıştır ve terminaldeki tek kullanımlık loopback bağlantısını aç. Studio, mevcut Python CLI ile aynı Git, Deploy, Release ve Project Generator bileşenlerini kullanır. Ekran metinleri İngilizcedir. Project detayındaki Manager bağlantıları seçili projeyi korur.

## Dört Manager ekranı

| Ekran | İşlemler ve kanıt |
| --- | --- |
| Git Manager | Yerel branch, ahead/behind, değişen yollar, açık PR, CI, merge uygunluğu ve engeller. Seçili fetch/sync, sync all, dosya seçerek commit, branch push, PR oluşturma, çoklu merge ve native auto-merge. Merge listesi her PR’ın tam head SHA’sı ve base dalıyla bağlanır. Bekleyen CI için native auto-merge, yalnız mevcut Git Manager bunu güvenli gördüğünde etkinleşir. Aynı SHA’yı yeniden denemek için kullanıcı yeni önizleme açar. |
| Deploy Manager | Dünya, sunucu, aktif/beta ve yönetilen/yönetilmeyen kurulumlar, son kaynak/hedef, rollback durumu. Install, adopt, update, seçili ve tüm güncellemeler, rollback, journal recover ve yapılandırılmışsa reload. Önizleme eklenen, değişen ve kaldırılan dosya sayılarını verir. Git kaynakları sunucunun çözdüğü commit SHA’larına bağlanır. Rollback paket dosyalarını geri alır. Oyun içi veri için ayrıca dünya yedeği gerekir. |
| Release Manager | Sürüm, bump, Minecraft, notlar, datapack/JAR, hedef ve loader seçimi. Plan, metadata hazırlama, exact Git commit üzerinden build, run ID ile yerel resume, statik verify, ürün tag’ı, preflight, yayın/resume, isteğe bağlı Discord ve doğrulanmış artifact temizliği. Artifact SHA-256 ve runtime kanıtı; hedef başına pending, moderasyon, verified, failed ve belirsiz durumlar görünür. |
| Project Generator | Ad, slug, namespace, açıklama, sürüm, Minecraft, lisans, tag, geliştirme durumu ve mod tercihi. Mevcut Generator varsayılanlarından öneri ve dosya ağacı; oluşturma, validate, register, beta deploy, activate, private GitHub deposu, ilk push ve koruma. Eksik hedefler `unconfigured` gösterilir. |

[Git Manager](docs/screenshots/development-center-manager-git.png) · [Deploy Manager](docs/screenshots/development-center-manager-deploy.png) · [Release Manager](docs/screenshots/development-center-manager-release.png) · [Project Generator](docs/screenshots/development-center-manager-generator.png)

## CLI bağlantısı ve güvenlik

`tools/studio/commands.py` kapalı JSON işlemlerini CLI argüman listelerine dönüştürür. İnceleme kapsamı `tools/studio/operations.py` tarafından iş kuyruğunda tutulur. Git batch listesi, PR açıklaması, proje ayarları ve release notları sunucunun oluşturduğu geçici dosyalardan okunur. HTTP ile dosya yolu, serbest shell komutu, keyfi Git ref veya CLI bayrağı kabul edilmez. Commit yolları Git Manager’ın izinli checkout dosyalarıdır. Genel Git komutu çalıştırma rotası yoktur.

Foundation’ın tek kullanımlık açılış anahtarı, aynı oturum, tam Host/Origin eşleşmesi ve CSRF başlığı korunur. Rutin işlemde kapsamı gösteren düğme onayı yeterlidir. Push, merge, adoption, rollback, reload, platform yayını ve temizlik gibi işlemlerde arayüz ayrıca işlem ifadesini ister. Önizleme beş dakika geçerlidir ve bir kez kullanılabilir. Uygulamadan önce CLI önizlemesi ve varsa run içeriği yeniden okunur. Değişen SHA, hedef, dosya içeriği veya işlem kapsamı onayı geçersiz kılar. Mevcut Manager digest ve run ID kontrolleri uygulama sırasında ayrıca çalışır.

`/api/managers/*`, `/api/refs/:project`, `/api/activity` ve `/api/settings` görünüm verisi sunar. `/api/jobs` ve `/api/confirm` oturuma bağlı iş kuyruğunu kullanır. Seçilen Git ve deploy kapsamları mevcut Manager kilitleri ve kontrolleriyle işlenir. Ürün tag işlemi, doğrulanmış ZIP’e ve tam kaynak SHA’ya bağlanır. Uzak push sadece eşleşen ürün tag’ı, onaylı yerel yayın sahipliği, GitHub’daki commit ve doğrulama amaçlı workflow kanıtıyla ilerleyebilir.

Activity, gezinti sırasında iş durumunu korur ve aynı bekleyen isteği tek işe bağlar. Ağ kesilince arayüz yeni bir yazma isteği göndermez. Uzak işlem sonucu teyit edilemediyse belirsiz görünür. Studio yeniden açıldığında mevcut kalıcı Git, release ve deploy kayıtları yeniden okunur. Settings yapılandırma durumunu gösterir. Yetkili platform okumaları yalnız “Check connection” düğmesiyle çalışır. Yanıtlara kimlik bilgisi değeri veya CLI stderr alınmaz.

## Kabul

- Gerçek tarayıcıda kanonik portal verileriyle dört Manager ekranı, Wolf Backpack proje bağlamı ve Settings açıldı. Görüntüler yerel veriyle alındı.
- Geçici çalışma alanında Generator önerisi, beta dosya önizlemesi, terminal kodu gerektirmeyen onay, oluşturma, kayıt ve izole dünyaya kurulum geçti. Fixture dünya verisinin baytları korundu.
- Otomatik kapsamda CLI argüman eşlemesi, tek kullanımlık ve değişen kapsam onayı, toplu merge, başarısız CI, tarayıcı iş tekrarlarının birleştirilmesi, bağlantı maskeleme, yayın runtime engeli, moderasyon ve tag bütünlüğü var. Önceki dünya kilidi, resume, artifact ve yayın testleri korunur.
- Tam test paketi sonucu bu bölümde kaydedilir.

## Önceki PR’lar

- Deploy Manager PR #10, `a05d6b7` head’iyle onaylı Git Manager merge üzerinden `eb8284e` commit’inde birleşti. [PR #10](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/10).
- Project Generator PR #11 onayla `main` hedefli olarak güncellendi. Sıkı branch protection nedeniyle GitHub yeni tabanın önde olduğunu bildirdi. Dosya ağacı `c5fc8cb` ile birebir aynı olan `6dbec76` güncellemesi ayrı yerel çalışma ağacında hazırlandı ve push ile koşullu merge için ayrıca onaya sunuldu. [PR #11](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/11).
- Foundation PR #12, `ce4f4f8` head’iyle Project Generator dalına karşı açıldı. Foundation kapsamıyla sınırlı PR’ın ilk `verify` kontrolü başarılı. Merge için ayrı onay gerekir. [PR #12](https://github.com/Ketket-s-Datapacks/ketketdatapacks/pull/12).
- Kullanıcının yerel checkout’ları ve uzlaştırma dalları korundu. Faz 3.2 değişiklikleri ayrı yerel inceleme dalındadır.

## Kalan operasyonel noktalar ve Faz 3.3

Canlı yayın, dış depo kurma, ana dünya adoption ve reload işlemlerinin gerçek kabulü ilgili kullanıcı onayı ve hedef kanıtı ister. Bu fazın tarayıcı kabulünde bütün yazma işlemleri geçici workspace ve izole test dünyasıyla sınırlı kaldı. Platform yayınları mock/adaptör testlerinde sınandı. JAR runtime kanıtı, mevcut Release Manager’ın SHA-256’ya bağlı kabul kuralına tabidir.

Mevcut Release Manager hedefler için tek platform veya tüm yapılandırılmış platformlara izin verir. Özel iki platform kombinasyonları ile yeni runtime test altyapısı bu fazın kapsamı dışında. UI’daki native auto-merge, GitHub koruması ve sabit head koşullarına tabidir. Kullanıcının tekrar başlatması gereken run işlemleri Activity ve Release Manager üzerinden görülebilir. Foundation merge sırası korunduktan sonra Faz 3.3 bu ekranları gerçek iş akışlarıyla genişletebilir.
