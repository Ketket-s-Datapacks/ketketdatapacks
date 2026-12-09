# Ketket Datapacks çalışma alanı

- Aktif projeler `projects.json` içindedir. Yetkili kaynak portalın yanındaki `<repository_prefix><slug>/` bağımsız Git deposudur. Varsa `repository` ve `source_path` istisnalarını uygula.
- Sunucunun `world/datapacks/` alanı test ve kurulum hedefidir. `Beta Projects/`, `Archives/`, `.media/`, `.git/`, eski migration checkout’ları ve binary paketler varsayılan arama kapsamı dışında.
- Bir görevde önce registry kaydını ve seçilen projenin README’sini aç. FurniCraft içerik çalışmasında `docs/furniture-development.md`, ticaret çalışmasında Expanded Villager Trades kataloğu yeterli başlangıçtır.
- Mimari için portal README ve standardizasyon raporuna, davranış riski için `docs/gameplay-technical-debt.md` dosyasına bak. Dünya kimliklerini ve kullanıcıya açık trigger’ları kendiliğinden değiştirme.
- Push, public release, platform upload, Discord duyurusu ve kalıcı arşiv temizliği için açık kullanıcı yetkisi gerekir. Mevcut tag tetikleyicilerinin yayına yol açabileceğini dikkate al.
