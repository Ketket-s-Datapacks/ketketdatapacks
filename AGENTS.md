# Ketket Datapacks çalışma alanı

- Aktif projeler `projects.json` içindedir. Yetkili kaynak portalın yanındaki `<repository_prefix><slug>/` bağımsız Git deposudur. Varsa `repository` ve `source_path` istisnalarını uygula.
- Sunucunun `world/datapacks/` alanı test ve kurulum hedefidir. `Beta Projects/`, `Archives/`, `.media/`, `.git/`, eski migration checkout’ları ve binary paketler varsayılan arama kapsamı dışında.
- Bir görevde önce registry kaydını ve seçilen projenin README’sini aç. FurniCraft içerik çalışmasında `docs/furniture-development.md`, ticaret çalışmasında Expanded Villager Trades kataloğu yeterli başlangıçtır.
- Mimari için portal README ve standardizasyon raporuna, davranış riski için `docs/gameplay-technical-debt.md` dosyasına bak. Dünya kimliklerini ve kullanıcıya açık trigger’ları kendiliğinden değiştirme.
- Push, public release, platform upload, Discord duyurusu ve kalıcı arşiv temizliği için açık kullanıcı yetkisi gerekir. Mevcut tag tetikleyicilerinin yayına yol açabileceğini dikkate al.
- Release için portalda `python tools/ketket.py release <slug> --dry-run --json` ile başla. Hazırlama sonrası kapsamı onayla ve commit'i `resume <run-id> --ref <commit> --json` ile bağla. İş durumu için `status`, salt okunur platform kontrolü için `resume --preflight --public-read` kullan. Yayın ve Discord açık iş yetkisi ister. `clean` varsayılan olarak önizlemedir. [Release Orchestration raporu](RELEASE_ORCHESTRATION_REPORT.md) komutları ve faz sınırlarını içerir.
- Canlı pilot, Actions geçişi, kimlik bilgisi kurulumu ve loader kabulü için [Production Readiness raporuna](PRODUCTION_READINESS_REPORT.md) bak.
- Git için `python tools/ketket.py git status --all --json` ile başla. `git sync --all --dry-run --json` fast-forward adaylarını gösterir. Commit, push ve PR işlemlerinde önizleme kapsamını incele ve kullanıcı onayıyla `--apply --authorize DIGEST` kullan. Merge kapsamı tam PR head SHA’sını içerir.
- Test sunucusu için `python tools/ketket.py deploy status --all --json` kullan. `deploy update SLUG --json` çalışma ağacını önizler. Ana dünyada adopt, deploy, rollback veya reload için ayrı kullanıcı onayı ve önizleme özetiyle `--apply --authorize DIGEST` gerekir. [Deploy Manager raporu](DEPLOY_MANAGER_IMPLEMENTATION_REPORT.md)


- Yeni datapack için `python tools/ketket.py project create --name NAME --minecraft VERSION --json` kullan. `project validate SLUG` ve `project register SLUG` ile yerel test hazırlığını tamamla. İlk commit'te önizlemenin dosya listesini Git Manager'a açıkça ver. `project activate SLUG --json` ile aktif kayıt kapsamını incele. GitHub işlemleri ve yayın yapılandırması ayrı onay gerektirir. [Project Generator raporu](PROJECT_GENERATOR_IMPLEMENTATION_REPORT.md)
- Yerel Development Center için portalda `python tools/ketket.py studio` çalıştır ve terminaldeki tek kullanımlık loopback bağlantısını aç. Studio Dashboard varsayılan olarak yerel kanıtı okur. Uzak kontrol ve yazma yetkisi ayrı adımlardır. [Development Center raporu](DEVELOPMENT_CENTER_FOUNDATION_REPORT.md)
- Manager ekranları, Studio önizleme ve yetkilendirme davranışı için [Manager UI raporuna](DEVELOPMENT_CENTER_MANAGER_UI_REPORT.md) bak.
- Günlük Manager komutları, JSON sözleşmesi ve onay sınırları için [Ketket CLI hızlı başvuru](docs/ketket-cli.md) belgesini kullan. Windows’ta `Development Center.cmd` mevcut yerel Studio örneğini açar.
