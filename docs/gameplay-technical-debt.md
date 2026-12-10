# Oyun davranışı ve teknik borç

- Graves ve Quick Shulker Boxes `ket.ID` kullanıyor. Graves kaldırılırken bunu siliyor. Graves, Player Shops, Quick Shulker Boxes ve TotemRefill `ket.bool` kullanıyor.
- FurniCraft ve Player Shops `ketket_placement:cleanup_detectors` kaynağını paylaşıyor. Ortak `ketkets:main` advancement birden fazla pakette tanımlı.
- Displaycases, FurniCraft ve Player Shops eski head/frame öğelerinin dönüşüm yollarını koruyor. Stok, sahiplik, görünüm ve eşya iadesi yükseltme senaryolarına dahil.
- Crops vanilla loot tabloları, Expanded Villager Trades vanilla meslek tag’ları üzerinde değişiklik yapıyor. Birlikte yükleme sırası ayrı test konusu.
- Phase 0.3 herhangi bir oyun kimliğini veya runtime davranışını değiştirmiyor. Bu maddeler ayrı geliştirme işlerinde, eski dünya fixture’larıyla doğrulanabilir.
