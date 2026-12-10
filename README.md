# Ketket’s Datapacks

Ketket’s Datapacks proje dizini, geliştirme rehberleri ve ortak araçlar için portal. Aktif Minecraft kaynakları [organizasyondaki bağımsız datapack depolarında](https://github.com/Ketket-s-Datapacks) tutulur.

## Kaynağı bul

[projects.json](projects.json) etkin yayın projelerinin kaydıdır. Her anahtar proje slug’ıdır. Depo adı varsayılan olarak `repository_prefix + slug`, checkout konumu portalın yanındaki aynı adlı dizindir. `repository` veya `source_path` varsa istisna olarak uygulanır. `source_path` portal köküne göre çözümlenir. `artifact_prefix` yazılmadıysa slug kullanılır. `publish` proje hedeflerini, `publish_defaults` ortak hedefleri, `mod_defaults` mevcut Modrinth mod varyantı ve loader tercihlerini tanımlar. Projeye özgü `mod.curseforge` kimliği datapack kimliğinden ayrıdır.

VS Code için masaüstündeki `datapacks.code-workspace` etkin portal ve proje depolarını açar. Minecraft sunucusundaki `world/datapacks` bir test ve kurulum hedefidir. Beta kaynakları ayrı yerel çalışma alanındadır.

## Rehberler

- [Kısa çalışma talimatları](AGENTS.md)
- [Depo açma kontrol listesi](docs/repo-creation-checklist.md)
- [Workspace geçiş raporu](ECOSYSTEM_STANDARDIZATION_REPORT.md)
- [Oyun davranışı ve teknik borç](docs/gameplay-technical-debt.md)
- [Datapack-to-mod stratejisi](docs/mod-packaging-strategy.md)

Ortak tanıtım varlıkları [bağımsız medya deposunda](https://github.com/Ketket-s-Datapacks/.media) bulunur. Portalın medya bağlantısı `.gitmodules` altında kayıtlıdır. MP4 dosyalarını yalnız medya işi gerektiğinde Git LFS ile aç.

Bu aşamada var olan GitHub Actions yayın yapılandırmaları yürürlükte. Planlanan yerel publisher geliştirildiğinde kanal sahipliği ayrı bir geçişte ele alınacak.
