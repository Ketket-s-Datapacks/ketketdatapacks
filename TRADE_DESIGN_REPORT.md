# Better Villager Trades — Araştırma ve ticaret tasarımı

## 1. Executive Summary

Minecraft Java Edition 26.3, Better Villager Trades için yeterli bir JSON altyapısı sunuyor. Önerilen V1, kendi namespace'inde yeni teklif tanımları ve seçilmiş vanilla `villager_trade` tag'larına eklemelerle çalışır. Meslek başına ekranın doğal sınırını korur, yeni kombinasyonlar üretir ve köylü taraması, tick fonksiyonu veya NBT müdahalesi gerektirmez.

En düşük maliyetli tasarım, önce boş seçim kapasitesi olan seviyeleri kullanmak, sonra temel teklifleri seyrekleştirmeden birkaç dolu havuzu genişletmektir. Farmer'ın Novice havuzunda Carrot ve Potato alımları zaten rastgeledir. Tarımsal çeşitliliği artırmak için ilk ek adayı Apprentice seviyesine koymak Novice dağılımını korur. Butcher için Expert seviyesinde başlangıç adayı **8 Egg → 1 emerald, 6 kullanım, 15 köylü XP**. Dünyanızdaki **4 Egg → 1 emerald** tercihi düşük stoklu bir seçenek olarak ayrıca değerlendirildi.

**İnceleme kapsamı.** Birincil kaynak yerel `../../versions/26.3/server-26.3.jar`. JAR içindeki `version.json` sürümü stable 26.3, dünya verisini 5023 ve data pack formatını 121.0 olarak bildiriyor. SHA-256 `a362163eec5d1612d520772bc16e5b39c09e3b234fdc045f56bf544284ee8ae6`. Vanilla tabloları 65 meslek-seviye setinden tag'lar iç içe çözülerek çıkarıldı. Seçim, fiyat ve yaşam döngüsü aynı JAR'ın sınıf bytecode'u üzerinden incelendi. Canlı dünya deneyi bu çalışmanın kapsamı dışındaydı.

## 2. Technical Architecture

### Registry ve kaynak önceliği

| Kaynak | 26.3 davranışı |
|---|---|
| `data/<namespace>/villager_trade/<id>.json` | Bir teklif şablonu. Benzersiz ID'ler birlikte yüklenir. Aynı registry ID'sinde yüksek öncelikli dosya girdinin tamamını değiştirir. |
| `data/<namespace>/tags/villager_trade/<id>.json` | Bir aday kümesi. `values` tekil teklifleri veya iç içe tag'ları gösterebilir. Aynı tag ID'si paket sırasıyla birleştirilir. `replace: true` o ana kadar biriken alt öncelikli girdileri temizler. Aynı teklif ID'si tag'da ağırlık oluşturmaz. |
| `data/<namespace>/trade_set/<id>.json` | `trades` için bir ID, ID listesi ya da tek bir tag referansı, `amount`, opsiyonel `allow_duplicates` ve `random_sequence`. Aynı set ID'sinde yüksek öncelikli tanımın tamamı geçerlidir. Paketler set alanlarını birleştirmez. |
| Meslek/seviye bağlantısı | `VillagerProfession.getTrades(level)` yerleşik meslek için sabit bir set anahtarı döndürür. `Villager.updateTrades` o seviyede bu tek seti çağırır. Özel namespace altında ikinci set tanımlamak vanilla köylüsüne kendiliğinden bağlantı kurmaz. |

`VillagerTrade` codec'inde `wants` ve `gives` zorunlu, `additional_wants` isteğe bağlıdır. Girdilerin `count` varsayılanı 1. `max_uses`, `xp`, `reputation_discount` varsayılanları sırasıyla 4, 1 ve 0.0. İlk ikisi ve girdi adetleri satır içi integer provider, multiplier satır içi float provider alır. `merchant_predicate` teklif oluşturulurken bağlamı sınar. `given_item_modifier` 26.3'te tekil alan adıdır ve satır içi modifier veya zincir kullanır. `double_trade_price_enchantments` büyülü kitap fiyatına uygulanabilir. [Mojang 26.3 sürüm notları](https://feedback.minecraft.net/hc/en-us/articles/48913133328013-Minecraft-Java-Edition-26-3) · [Mojang data-driven trades tanıtımı](https://www.minecraft.net/en-us/article/minecraft-26-1-snapshot-1)

Kaynak önceliği `ResourceManagerRegistryLoadTask` ve `FallbackResourceManager`, tag birleşimi `TagLoader`, şema `VillagerTrade`, `TradeCost` ve `TradeSet` bytecode'uyla doğrulandı. V1 için önerilen bağlama, yeni ID'leri `better_villager_trades` altında tanımlayıp ilgili `minecraft:<profession>/level_<n>` tag'ına `replace: false` ile bağlamaktır. Armorer, Toolsmith ve Weaponsmith'in ortak `common_smith` tag'ını genişletmek üç mesleği de etkileyebileceği için mesleğe özgü teklif doğrudan hedef mesleğin tag'ına bağlanmalı.

### Seçim ve olasılık

`AbstractVillager.addOffersFromTradeSet`, köylüyü ve konumunu trade bağlamına koyar, setin `amount` değerini hesaplar ve aday listesinden rastgele seçim yapar. Vanilla meslek setlerinin tamamında `random_sequence` adı set başına tanımlıdır ve `allow_duplicates` varsayılanı `false` kalır. Algoritma eşit olasılıkla bir ID seçip listeden çıkarır. Predicate başarısızsa veya modifier boş sonuç üretirse aday elenir ve oyun listedeki diğer adayları denemeye devam eder. Hedef kadar başarılı teklif veya adayların tükenmesi seçimi bitirir. Farklı ID'ler aynı eşyayı sunabilir.

Her zaman üretilebilen N aday ve hedef k için tek adayın görülme olasılığı `min(k,N)/N`. En az bir yeni adayın çıkma olasılığı, r yeni ID ve N eski ID varsa `1 − C(N,k)/C(N+r,k)` (tüm adaylar geçerliyken). Birden çok garantili teklif, ancak geçerli adayların tamamı hedefe sığıyorsa korunur. Harita araması veya enchantment filtresi başarısız olabilen seviyelerde bu hesap sabit bir geçerli aday kümesi içindir. Biyom nüfusu, oyuncunun köylüleri nereden getirdiği ve harita üretim başarısı bilinmeden sunucu geneli yüzdesi çıkarılamaz.

| Örnek | Vanilla | Genişleme |
|---|---:|---:|
| Farmer Novice, tek Carrot veya Potato alımı | 2/5 = %40 | Dört yeni adayla 2/9 = %22,2. V1 bu seviyeye dokunmaz. |
| Farmer Apprentice, Pumpkin alımı | 2/3 = %66,7 | V1 Cocoa ile 2/4 = %50. Sugar Cane de eklenirse 2/5 = %40. |
| Librarian Novice, herhangi bir Enchanted Book şablonu | 2/3 = %66,7 | İki yeni adayla 2/5 = %40. Tek bir büyünün şansı ayrıca büyü seçimine bağlı. |
| Fisherman Expert, Tropical Fish alımı | 1/1 = %100 | Tek Glow Ink alımı eklenirse ikisi de %100. Kelp de aynı seviyeye eklenirse ikisi dahil her aday 2/3. |
| Butcher Expert, Dried Kelp Block alımı | 1/1 = %100 | Tek Egg adayıyla %100. Üç koşulsuz Egg rengiyle 2/4 = %50. |
| Mason Journeyman, tek vanilla aday | 2/7 = %28,6 | İki yeni taş alımıyla 2/9 = %22,2 ve en az biri %41,7 olasılıkla görünür. |

### A, B ve C yaklaşımları

| Yaklaşım | Vanilla uyumu, çeşitlilik ve teklif sayısı | Erişim ve olasılık | Uyumluluk, karmaşıklık ve performans |
|---|---|---|---|
| **A. Vanilla tag'ına ekleme** | Vanilla seçimini ve seviye başına hedefi kullanır. Alan varsa görünen sayı 1'den 2'ye çıkabilir. Dolu havuzda kombinasyonlar değişir. | Bütün adaylar aynı çekilişte. Önemli veya garantili teklifleri korumak için uygun seviyeler seçilmeli. | Birleşen tag'lar ve benzersiz ID'lerle en az çakışma. Her üretimde mevcut aday listesi kopyalanır ve denemeler yapılır. Küçük genişlemenin sürekli tick maliyeti yok. |
| **B. Bağımsız alt havuzlar** | Örneğin bir vanilla ve bir yeni teklif kotası istenebilir. 26.3 codec'i seviye başına bir set ve bir aday kümesi kullanır. İç içe tag'lar tek kümeye açılır. | Vanilla ve yeni dallara ayrı kotalar, ağırlık veya bağımsız çekiliş elde edilemez. Aynı setin `amount` değerini artırmak toplamı yükseltir ve tüm adaylar için şansı değiştirir. | Set override yalnızca tek kümenin boyutunu değiştirebilir ve son yüklenen paket kazanır. Gerçek çoklu kota mevcut beş yerleşik seviyede bu trade şemasıyla elde edilemez. |
| **C. Tematik adaylar ve koşullar** | Aynı tag'da benzer adaylar doğal kombinasyonlar oluşturur. Sabit `villager/variant` koşulları, gerekirse bir aday grubunu köylü tipine göre sınırlar. | Ayrık varyant gruplarıyla bir seviyede en fazla bir tematik aday geçerli olabilir. Boş kapasitede bu hem vanilla garantiyi hem tematik ayrımı korur. `random_chance` her değerlendirmede çalışır ve seviyeler arasında kalıcı profil oluşturmaz. | Tag eklemesiyle uygulanabilir. Her koşul ve varyant için örnek doğrulama gerekir. Harita araması gibi pahalı modifier'lar ayrıca değerlendirilir. |

Öneri **A**, yalnız iki Shepherd rengi için **C** ile birlikte. Birbirini dışlayan koşulların faydası katalogda açıkça görülebiliyor. Boş slotu olan tier'larda önce tek aday denenmeli. Dolu tier'larda yeni aday sayısı ve önemli vanilla teklifin görülme oranı birlikte izlenmeli. `amount` veya set override V1 için gerekli değildir.

## 3. Vanilla Trade Analysis

Girdi ve çıktı köylünün bakış açısından verildi. **E** emerald, **XP** işlem başına köylü XP, **PM** şablondaki `reputation_discount`. Fiyatlar talep ve oyuncu indirimi öncesidir. ID'ler `minecraft:<meslek>/<seviye>/<ID>` yoluna göre kısaltıldı. Ortak smith ID'leri tam yoluyla gösterildi. Bir satır bir adaydır.

**Rastgele sonuç anahtarı**

- **Enchant equip**. `#minecraft:on_traded_equipment` → `#minecraft:non_treasure` içinden ekipmana uygun büyüler. Uniform 5–19 enchant gücü emerald tabanına eklenir. Enchantment üretilemezse aday elenir.
- **Enchant book**. `#minecraft:tradeable` içinden rastgele büyü ve büyü seviyesi L seçilir. Emerald fiyatı `2 + U[0, 4+10L] + 3L`, `#minecraft:double_trade_price` kapsamındaki treasure büyüsünde bu değer ikiyle çarpılır ve 64'e sınırlanır. Book sabit ikinci girdidir. Etiket non-treasure büyülerle birlikte Binding Curse, Vanishing Curse, Frost Walker ve Mending içerir. Mending için taban 10–38 E + Book. Uygun treasure olmayan büyülerde seviye başına aralıklar I için 5–19, II için 8–32, III için 11–45, IV için 14–58, V için 17–64 E. Treasure etiketine giren adaylarda aralık, gerçekten mevcut büyü seviyesine göre iki katı ve 64 sınırıyla hesaplanır.
- **Map**. `exploration_map` ilgili structure tag'ını 100 arama yarıçapıyla arar. `map_id` oluşmazsa teklif elenir. Tablo harita eşya ID'sini, varsa köylü tipi koşulunu gösterir. Bu koşul köylünün mevcut biyomundan ayrı olan kalıcı `villager/variant` değeridir.
- **Dye**. Deri ekipmanda `1 + Binomial(2,0.75)` boya çekilişi kullanılır. Çıktıda `dyed_color` yoksa aday elenir.
- **Stew**. Altı etkiden birini çeker. Night Vision 5 sn, Jump Boost 8 sn, Weakness 7 sn, Blindness 6 sn, Poison 14 sn veya anlık Saturation için veride 7 tick.
- **Potion**. Tipped Arrow için aşağıdaki `#minecraft:tradeable` potion listesi kullanılır. Seçilen etki o teklifin çıktısına kaydedilir.

### Armorer

#### 1. Novice

Havuz 5 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `minecraft:smith/1/coal_emerald` | 15 coal | 1 E | 16 | 2 | 0.05 | - |
| `emerald_iron_leggings` | 7 E | 1 iron_leggings | 12 | 1 | 0.2 | - |
| `emerald_iron_boots` | 4 E | 1 iron_boots | 12 | 1 | 0.2 | - |
| `emerald_iron_helmet` | 5 E | 1 iron_helmet | 12 | 1 | 0.2 | - |
| `emerald_iron_chestplate` | 9 E | 1 iron_chestplate | 12 | 1 | 0.2 | - |

#### 2. Apprentice

Havuz 4 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `minecraft:smith/2/iron_ingot_emerald` | 4 iron_ingot | 1 E | 12 | 10 | 0.05 | - |
| `minecraft:smith/2/emerald_bell` | 36 E | 1 bell | 12 | 5 | 0.2 | - |
| `emerald_chainmail_boots` | 1 E | 1 chainmail_boots | 12 | 5 | 0.2 | - |
| `emerald_chainmail_leggings` | 3 E | 1 chainmail_leggings | 12 | 5 | 0.2 | - |

#### 3. Journeyman

Havuz 5 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `lava_bucket_emerald` | 1 lava_bucket | 1 E | 12 | 20 | 0.05 | - |
| `emerald_chainmail_helmet` | 1 E | 1 chainmail_helmet | 12 | 10 | 0.2 | - |
| `emerald_chainmail_chestplate` | 4 E | 1 chainmail_chestplate | 12 | 10 | 0.2 | - |
| `emerald_shield` | 5 E | 1 shield | 12 | 10 | 0.2 | - |
| `diamond_emerald` | 1 diamond | 1 E | 12 | 20 | 0.05 | - |

#### 4. Expert

Havuz 2 ID, hedef 2, üst sınır 2 teklif. Enchant filtresi kalan teklif sayısını azaltabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_enchanted_diamond_leggings` | 19-33 E | 1 diamond_leggings | 3 | 15 | 0.2 | Enchant equip (taban 14 + 5-19) |
| `emerald_enchanted_diamond_boots` | 13-27 E | 1 diamond_boots | 3 | 15 | 0.2 | Enchant equip (taban 8 + 5-19) |

#### 5. Master

Havuz 2 ID, hedef 2, üst sınır 2 teklif. Enchant filtresi kalan teklif sayısını azaltabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_enchanted_diamond_helmet` | 13-27 E | 1 diamond_helmet | 3 | 30 | 0.2 | Enchant equip (taban 8 + 5-19) |
| `emerald_enchanted_diamond_chestplate` | 21-35 E | 1 diamond_chestplate | 3 | 30 | 0.2 | Enchant equip (taban 16 + 5-19) |

### Butcher

#### 1. Novice

Havuz 4 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `chicken_emerald` | 14 chicken | 1 E | 16 | 2 | 0.05 | - |
| `porkchop_emerald` | 7 porkchop | 1 E | 16 | 2 | 0.05 | - |
| `rabbit_emerald` | 4 rabbit | 1 E | 16 | 2 | 0.05 | - |
| `emerald_rabbit_stew` | 1 E | 1 rabbit_stew | 12 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `coal_emerald` | 15 coal | 1 E | 16 | 2 | 0.05 | - |
| `emerald_cooked_porkchop` | 1 E | 5 cooked_porkchop | 16 | 5 | 0.05 | - |
| `emerald_cooked_chicken` | 1 E | 8 cooked_chicken | 16 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `mutton_emerald` | 7 mutton | 1 E | 16 | 20 | 0.05 | - |
| `beef_emerald` | 10 beef | 1 E | 16 | 20 | 0.05 | - |

#### 4. Expert

Havuz 1 ID, hedef 2, üst sınır 1 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `dried_kelp_block_emerald` | 10 dried_kelp_block | 1 E | 12 | 30 | 0.05 | - |

#### 5. Master

Havuz 1 ID, hedef 2, üst sınır 1 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `sweet_berries_emerald` | 10 sweet_berries | 1 E | 12 | 30 | 0.05 | - |

### Cartographer

#### 1. Novice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `paper_emerald` | 24 paper | 1 E | 12 | 2 | 0.05 | - |
| `emerald_map` | 7 E | 1 map | 12 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 8 ID, hedef 2, üst sınır 2 teklif. Haritalar elenirse bir teklif kalabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `glass_pane_emerald` | 11 glass_pane | 1 E | 12 | 10 | 0.05 | - |
| `emerald_and_compass_village_taiga_map` | 8 E + 1 compass | 1 taiga_village_map | 12 | 5 | 0.2 | Map (#on_taiga_village_maps) / swamp, snow, plains |
| `emerald_and_compass_explorer_swamp_map` | 8 E + 1 compass | 1 swamp_hut_map | 12 | 5 | 0.2 | Map (#on_swamp_hut_maps) / taiga, snow, jungle |
| `emerald_and_compass_village_snowy_map` | 8 E + 1 compass | 1 snowy_village_map | 12 | 5 | 0.2 | Map (#on_snowy_village_maps) / taiga, swamp |
| `emerald_and_compass_village_savanna_map` | 8 E + 1 compass | 1 savanna_village_map | 12 | 5 | 0.2 | Map (#on_savanna_village_maps) / plains, jungle, desert |
| `emerald_and_compass_village_plains_map` | 8 E + 1 compass | 1 plains_village_map | 12 | 5 | 0.2 | Map (#on_plains_village_maps) / taiga, snow, savanna, desert |
| `emerald_and_compass_explorer_jungle_map` | 8 E + 1 compass | 1 jungle_pyramid_map | 12 | 5 | 0.2 | Map (#on_jungle_pyramid_maps) / swamp, savanna, desert |
| `emerald_and_compass_village_desert_map` | 8 E + 1 compass | 1 desert_village_map | 12 | 5 | 0.2 | Map (#on_desert_village_maps) / savanna, jungle |

#### 3. Journeyman

Havuz 3 ID, hedef 2, üst sınır 2 teklif. Haritalar elenirse bir teklif kalabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `compass_emerald` | 1 compass | 1 E | 12 | 20 | 0.05 | - |
| `emerald_and_compass_ocean_monument_map` | 13 E + 1 compass | 1 ocean_monument_map | 12 | 10 | 0.2 | Map (#on_ocean_monument_maps) |
| `emerald_and_compass_buried_trial_chambers_map` | 12 E + 1 compass | 1 buried_trial_chambers_map | 12 | 10 | 0.2 | Map (#on_buried_trial_chambers_maps) |

#### 4. Expert

Havuz 16 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_item_frame` | 7 E | 1 item_frame | 12 | 15 | 0.05 | - |
| `emerald_white_banner` | 2 E | 1 white_banner | 12 | 15 | 0.05 | snow, plains |
| `emerald_orange_banner` | 2 E | 1 orange_banner | 12 | 15 | 0.05 | savanna, desert |
| `emerald_magenta_banner` | 2 E | 1 magenta_banner | 12 | 15 | 0.05 | savanna |
| `emerald_blue_banner` | 2 E | 1 blue_banner | 12 | 15 | 0.05 | snow, taiga |
| `emerald_light_blue_banner` | 2 E | 1 light_blue_banner | 12 | 15 | 0.05 | snow, swamp |
| `emerald_yellow_banner` | 2 E | 1 yellow_banner | 12 | 15 | 0.05 | plains, jungle |
| `emerald_lime_banner` | 2 E | 1 lime_banner | 12 | 15 | 0.05 | desert, taiga |
| `emerald_pink_banner` | 2 E | 1 pink_banner | 12 | 15 | 0.05 | taiga, plains |
| `emerald_gray_banner` | 2 E | 1 gray_banner | 12 | 15 | 0.05 | desert |
| `emerald_cyan_banner` | 2 E | 1 cyan_banner | 12 | 15 | 0.05 | desert, snow |
| `emerald_purple_banner` | 2 E | 1 purple_banner | 12 | 15 | 0.05 | taiga, swamp |
| `emerald_brown_banner` | 2 E | 1 brown_banner | 12 | 15 | 0.05 | plains, jungle |
| `emerald_green_banner` | 2 E | 1 green_banner | 12 | 15 | 0.05 | desert, savanna, jungle |
| `emerald_red_banner` | 2 E | 1 red_banner | 12 | 15 | 0.05 | snow, savanna |
| `emerald_black_banner` | 2 E | 1 black_banner | 12 | 15 | 0.05 | swamp |

#### 5. Master

Havuz 2 ID, hedef 2, üst sınır 2 teklif. Haritalar elenirse bir teklif kalabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_globe_banner_pattern` | 8 E | 1 globe_banner_pattern | 12 | 30 | 0.05 | - |
| `emerald_and_compass_woodland_mansion_map` | 14 E + 1 compass | 1 woodland_mansion_map | 12 | 30 | 0.2 | Map (#on_woodland_mansion_maps) |

### Cleric

#### 1. Novice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `rotten_flesh_emerald` | 32 rotten_flesh | 1 E | 16 | 2 | 0.05 | - |
| `emerald_redstone` | 1 E | 2 redstone | 12 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `gold_ingot_emerald` | 3 gold_ingot | 1 E | 12 | 10 | 0.05 | - |
| `emerald_lapis_lazuli` | 1 E | 1 lapis_lazuli | 12 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `rabbit_foot_emerald` | 2 rabbit_foot | 1 E | 12 | 20 | 0.05 | - |
| `emerald_glowstone` | 4 E | 1 glowstone | 12 | 10 | 0.05 | - |

#### 4. Expert

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `turtle_scute_emerald` | 4 turtle_scute | 1 E | 12 | 30 | 0.05 | - |
| `glass_bottle_emerald` | 9 glass_bottle | 1 E | 12 | 30 | 0.05 | - |
| `emerald_ender_pearl` | 5 E | 1 ender_pearl | 12 | 15 | 0.05 | - |

#### 5. Master

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `nether_wart_emerald` | 22 nether_wart | 1 E | 12 | 30 | 0.05 | - |
| `emerald_experience_bottle` | 3 E | 1 experience_bottle | 12 | 30 | 0.05 | - |

### Farmer

#### 1. Novice

Havuz 5 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `wheat_emerald` | 20 wheat | 1 E | 16 | 2 | 0.05 | - |
| `potato_emerald` | 26 potato | 1 E | 16 | 2 | 0.05 | - |
| `carrot_emerald` | 22 carrot | 1 E | 16 | 2 | 0.05 | - |
| `beetroot_emerald` | 15 beetroot | 1 E | 16 | 2 | 0.05 | - |
| `emerald_bread` | 1 E | 6 bread | 16 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `pumpkin_emerald` | 6 pumpkin | 1 E | 12 | 10 | 0.05 | - |
| `emerald_pumpkin_pie` | 1 E | 4 pumpkin_pie | 12 | 5 | 0.05 | - |
| `emerald_apple` | 1 E | 4 apple | 16 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_cookie` | 3 E | 18 cookie | 12 | 10 | 0.05 | - |
| `melon_emerald` | 4 melon | 1 E | 12 | 20 | 0.05 | - |

#### 4. Expert

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_cake` | 3 E | 1 cake | 12 | 15 | 0.05 | - |
| `emerald_suspicious_stew` | 1 E | 1 suspicious_stew | 12 | 15 | 0.05 | Stew |

#### 5. Master

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_golden_carrot` | 3 E | 3 golden_carrot | 12 | 30 | 0.05 | - |
| `emerald_glistening_melon_slice` | 4 E | 3 glistering_melon_slice | 12 | 30 | 0.05 | - |

### Fisherman

#### 1. Novice

Havuz 4 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `string_emerald` | 20 string | 1 E | 16 | 2 | 0.05 | - |
| `coal_emerald` | 10 coal | 1 E | 16 | 2 | 0.05 | - |
| `raw_cod_and_emerald_cooked_cod` | 6 cod + 1 E | 6 cooked_cod | 16 | 1 | 0.05 | - |
| `emerald_cod_bucket` | 3 E | 1 cod_bucket | 16 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `cod_emerald` | 15 cod | 1 E | 16 | 10 | 0.05 | - |
| `salmon_and_emerald_cooked_salmon` | 6 salmon + 1 E | 6 cooked_salmon | 16 | 5 | 0.05 | - |
| `emerald_campfire` | 2 E | 1 campfire | 12 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 2 ID, hedef 2, üst sınır 2 teklif. Enchant filtresi kalan teklif sayısını azaltabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `salmon_emerald` | 13 salmon | 1 E | 16 | 20 | 0.05 | - |
| `emerald_enchanted_fishing_rod` | 8-22 E | 1 fishing_rod | 3 | 10 | 0.2 | Enchant equip (taban 3 + 5-19) |

#### 4. Expert

Havuz 1 ID, hedef 2, üst sınır 1 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `tropical_fish_emerald` | 6 tropical_fish | 1 E | 12 | 30 | 0.05 | - |

#### 5. Master

Havuz 6 ID, hedef 2, üst sınır 2 teklif. Her tipte Pufferfish ve bir uygun Boat seçilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `pufferfish_emerald` | 4 pufferfish | 1 E | 12 | 30 | 0.05 | - |
| `oak_boat_emerald` | 1 oak_boat | 1 E | 12 | 30 | 0.05 | plains |
| `spruce_boat_emerald` | 1 spruce_boat | 1 E | 12 | 30 | 0.05 | taiga, snow |
| `jungle_boat_emerald` | 1 jungle_boat | 1 E | 12 | 30 | 0.05 | desert, jungle |
| `acacia_boat_emerald` | 1 acacia_boat | 1 E | 12 | 30 | 0.05 | savanna |
| `dark_oak_boat_emerald` | 1 dark_oak_boat | 1 E | 12 | 30 | 0.05 | swamp |

### Fletcher

#### 1. Novice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `stick_emerald` | 32 stick | 1 E | 16 | 2 | 0.05 | - |
| `emerald_arrow` | 1 E | 16 arrow | 12 | 1 | 0.05 | - |
| `gravel_and_emerald_flint` | 10 gravel + 1 E | 10 flint | 12 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `flint_emerald` | 26 flint | 1 E | 12 | 10 | 0.05 | - |
| `emerald_bow` | 2 E | 1 bow | 12 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `string_emerald` | 14 string | 1 E | 16 | 20 | 0.05 | - |
| `emerald_crossbow` | 3 E | 1 crossbow | 12 | 10 | 0.05 | - |

#### 4. Expert

Havuz 2 ID, hedef 2, üst sınır 2 teklif. Enchant filtresi kalan teklif sayısını azaltabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `feather_emerald` | 24 feather | 1 E | 16 | 30 | 0.05 | - |
| `emerald_enchanted_bow` | 7-21 E | 1 bow | 3 | 15 | 0.05 | Enchant equip (taban 2 + 5-19) |

#### 5. Master

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `tripwire_hook_emerald` | 8 tripwire_hook | 1 E | 12 | 30 | 0.05 | - |
| `emerald_enchanted_crossbow` | 8-22 E | 1 crossbow | 3 | 15 | 0.05 | Enchant equip (taban 3 + 5-19) |
| `arrow_and_emerald_tipped_arrow` | 2 E + 5 arrow | 5 tipped_arrow | 12 | 30 | 0.05 | Potion |

### Leatherworker

#### 1. Novice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `leather_emerald` | 6 leather | 1 E | 16 | 2 | 0.05 | - |
| `emerald_dyed_leather_leggings` | 3 E | 1 leather_leggings | 12 | 1 | 0.2 | Dye |
| `emerald_dyed_leather_chestplate` | 7 E | 1 leather_chestplate | 12 | 1 | 0.2 | Dye |

#### 2. Apprentice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `flint_emerald` | 26 flint | 1 E | 12 | 10 | 0.05 | - |
| `emerald_dyed_leather_helmet` | 5 E | 1 leather_helmet | 12 | 5 | 0.2 | Dye |
| `emerald_dyed_leather_boots` | 4 E | 1 leather_boots | 12 | 5 | 0.2 | Dye |

#### 3. Journeyman

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `rabbit_hide_emerald` | 9 rabbit_hide | 1 E | 12 | 20 | 0.05 | - |
| `emerald_dyed_leather_chestplate` | 7 E | 1 leather_chestplate | 12 | 1 | 0.2 | Dye |

#### 4. Expert

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `turtle_scute_emerald` | 4 turtle_scute | 1 E | 12 | 30 | 0.05 | - |
| `emerald_dyed_leather_horse_armor` | 6 E | 1 leather_horse_armor | 12 | 15 | 0.2 | Dye |

#### 5. Master

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_saddle` | 6 E | 1 saddle | 12 | 30 | 0.2 | - |
| `emerald_dyed_leather_helmet` | 5 E | 1 leather_helmet | 12 | 5 | 0.2 | Dye |

### Librarian

#### 1. Novice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `paper_emerald` | 24 paper | 1 E | 16 | 2 | 0.05 | - |
| `emerald_and_book_enchanted_book` | 5-64 E + 1 book | 1 enchanted_book | 12 | 1 | 0.2 | Enchant book (taban 0 + modifier) |
| `emerald_bookshelf` | 9 E | 1 bookshelf | 12 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `book_emerald` | 4 book | 1 E | 12 | 10 | 0.05 | - |
| `emerald_and_book_enchanted_book` | 5-64 E + 1 book | 1 enchanted_book | 12 | 5 | 0.2 | Enchant book (taban 0 + modifier) |
| `emerald_lantern` | 1 E | 1 lantern | 12 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `ink_sac_emerald` | 5 ink_sac | 1 E | 12 | 20 | 0.05 | - |
| `emerald_and_book_enchanted_book` | 5-64 E + 1 book | 1 enchanted_book | 12 | 10 | 0.2 | Enchant book (taban 0 + modifier) |
| `emerald_glass` | 1 E | 4 glass | 12 | 10 | 0.05 | - |

#### 4. Expert

Havuz 4 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `writable_book_emerald` | 2 writable_book | 1 E | 12 | 30 | 0.05 | - |
| `emerald_book_and_enchanted_book` | 5-64 E + 1 book | 1 enchanted_book | 12 | 15 | 0.2 | Enchant book (taban 0 + modifier) |
| `emerald_clock` | 5 E | 1 clock | 12 | 15 | 0.05 | - |
| `emerald_compass` | 4 E | 1 compass | 12 | 15 | 0.05 | - |

#### 5. Master

Havuz 2 ID, hedef 3, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_yellow_candle` | 3 E | 1 yellow_candle | 12 | 30 | 0.05 | - |
| `emerald_red_candle` | 3 E | 1 red_candle | 12 | 30 | 0.05 | - |

### Mason

#### 1. Novice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `clay_ball_emerald` | 10 clay_ball | 1 E | 16 | 2 | 0.05 | - |
| `emerald_brick` | 1 E | 10 brick | 16 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `stone_emerald` | 20 stone | 1 E | 16 | 10 | 0.05 | - |
| `emerald_chiseled_stone_bricks` | 1 E | 4 chiseled_stone_bricks | 16 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 7 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `granite_emerald` | 16 granite | 1 E | 16 | 20 | 0.05 | - |
| `andesite_emerald` | 16 andesite | 1 E | 16 | 20 | 0.05 | - |
| `diorite_emerald` | 16 diorite | 1 E | 16 | 20 | 0.05 | - |
| `emerald_dripstone_block` | 1 E | 4 dripstone_block | 16 | 10 | 0.05 | - |
| `emerald_polished_andesite` | 1 E | 4 polished_andesite | 16 | 10 | 0.05 | - |
| `emerald_polished_diorite` | 1 E | 4 polished_diorite | 16 | 10 | 0.05 | - |
| `emerald_polished_granite` | 1 E | 4 polished_granite | 16 | 10 | 0.05 | - |

#### 4. Expert

Havuz 33 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `quartz_emerald` | 12 quartz | 1 E | 12 | 30 | 0.05 | - |
| `emerald_white_terracotta` | 1 E | 1 white_terracotta | 12 | 15 | 0.05 | - |
| `emerald_orange_terracotta` | 1 E | 1 orange_terracotta | 12 | 15 | 0.05 | - |
| `emerald_magenta_terracotta` | 1 E | 1 magenta_terracotta | 12 | 15 | 0.05 | - |
| `emerald_light_blue_terracotta` | 1 E | 1 light_blue_terracotta | 12 | 15 | 0.05 | - |
| `emerald_yellow_terracotta` | 1 E | 1 yellow_terracotta | 12 | 15 | 0.05 | - |
| `emerald_lime_terracotta` | 1 E | 1 lime_terracotta | 12 | 15 | 0.05 | - |
| `emerald_pink_terracotta` | 1 E | 1 pink_terracotta | 12 | 15 | 0.05 | - |
| `emerald_gray_terracotta` | 1 E | 1 gray_terracotta | 12 | 15 | 0.05 | - |
| `emerald_light_gray_terracotta` | 1 E | 1 light_gray_terracotta | 12 | 15 | 0.05 | - |
| `emerald_cyan_terracotta` | 1 E | 1 cyan_terracotta | 12 | 15 | 0.05 | - |
| `emerald_purple_terracotta` | 1 E | 1 purple_terracotta | 12 | 15 | 0.05 | - |
| `emerald_blue_terracotta` | 1 E | 1 blue_terracotta | 12 | 15 | 0.05 | - |
| `emerald_brown_terracotta` | 1 E | 1 brown_terracotta | 12 | 15 | 0.05 | - |
| `emerald_green_terracotta` | 1 E | 1 green_terracotta | 12 | 15 | 0.05 | - |
| `emerald_red_terracotta` | 1 E | 1 red_terracotta | 12 | 15 | 0.05 | - |
| `emerald_black_terracotta` | 1 E | 1 black_terracotta | 12 | 15 | 0.05 | - |
| `emerald_white_glazed_terracotta` | 1 E | 1 white_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_orange_glazed_terracotta` | 1 E | 1 orange_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_magenta_glazed_terracotta` | 1 E | 1 magenta_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_light_blue_glazed_terracotta` | 1 E | 1 light_blue_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_yellow_glazed_terracotta` | 1 E | 1 yellow_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_lime_glazed_terracotta` | 1 E | 1 lime_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_pink_glazed_terracotta` | 1 E | 1 pink_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_gray_glazed_terracotta` | 1 E | 1 gray_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_light_gray_glazed_terracotta` | 1 E | 1 light_gray_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_cyan_glazed_terracotta` | 1 E | 1 cyan_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_purple_glazed_terracotta` | 1 E | 1 purple_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_blue_glazed_terracotta` | 1 E | 1 blue_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_brown_glazed_terracotta` | 1 E | 1 brown_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_green_glazed_terracotta` | 1 E | 1 green_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_red_glazed_terracotta` | 1 E | 1 red_glazed_terracotta | 12 | 15 | 0.05 | - |
| `emerald_black_glazed_terracotta` | 1 E | 1 black_glazed_terracotta | 12 | 15 | 0.05 | - |

#### 5. Master

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_quartz_pillar` | 1 E | 1 quartz_pillar | 12 | 30 | 0.05 | - |
| `emerald_quartz_block` | 1 E | 1 quartz_block | 12 | 30 | 0.05 | - |

### Shepherd

#### 1. Novice

Havuz 5 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `white_wool_emerald` | 18 white_wool | 1 E | 16 | 2 | 0.05 | - |
| `brown_wool_emerald` | 18 brown_wool | 1 E | 16 | 2 | 0.05 | - |
| `gray_wool_emerald` | 18 gray_wool | 1 E | 16 | 2 | 0.05 | - |
| `black_wool_emerald` | 18 black_wool | 1 E | 16 | 2 | 0.05 | - |
| `emerald_shears` | 2 E | 1 shears | 12 | 1 | 0.05 | - |

#### 2. Apprentice

Havuz 37 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `white_dye_emerald` | 12 white_dye | 1 E | 16 | 10 | 0.05 | - |
| `gray_dye_emerald` | 12 gray_dye | 1 E | 16 | 10 | 0.05 | - |
| `black_dye_emerald` | 12 black_dye | 1 E | 16 | 10 | 0.05 | - |
| `light_blue_dye_emerald` | 12 light_blue_dye | 1 E | 16 | 10 | 0.05 | - |
| `lime_dye_emerald` | 12 lime_dye | 1 E | 16 | 10 | 0.05 | - |
| `emerald_white_wool` | 1 E | 1 white_wool | 16 | 5 | 0.05 | - |
| `emerald_orange_wool` | 1 E | 1 orange_wool | 16 | 5 | 0.05 | - |
| `emerald_magenta_wool` | 1 E | 1 magenta_wool | 16 | 5 | 0.05 | - |
| `emerald_light_blue_wool` | 1 E | 1 light_blue_wool | 16 | 5 | 0.05 | - |
| `emerald_yellow_wool` | 1 E | 1 yellow_wool | 16 | 5 | 0.05 | - |
| `emerald_lime_wool` | 1 E | 1 lime_wool | 16 | 5 | 0.05 | - |
| `emerald_pink_wool` | 1 E | 1 pink_wool | 16 | 5 | 0.05 | - |
| `emerald_gray_wool` | 1 E | 1 gray_wool | 16 | 5 | 0.05 | - |
| `emerald_light_gray_wool` | 1 E | 1 light_gray_wool | 16 | 5 | 0.05 | - |
| `emerald_cyan_wool` | 1 E | 1 cyan_wool | 16 | 5 | 0.05 | - |
| `emerald_purple_wool` | 1 E | 1 purple_wool | 16 | 5 | 0.05 | - |
| `emerald_blue_wool` | 1 E | 1 blue_wool | 16 | 5 | 0.05 | - |
| `emerald_brown_wool` | 1 E | 1 brown_wool | 16 | 5 | 0.05 | - |
| `emerald_green_wool` | 1 E | 1 green_wool | 16 | 5 | 0.05 | - |
| `emerald_red_wool` | 1 E | 1 red_wool | 16 | 5 | 0.05 | - |
| `emerald_black_wool` | 1 E | 1 black_wool | 16 | 5 | 0.05 | - |
| `emerald_white_carpet` | 1 E | 4 white_carpet | 16 | 5 | 0.05 | - |
| `emerald_orange_carpet` | 1 E | 4 orange_carpet | 16 | 5 | 0.05 | - |
| `emerald_magenta_carpet` | 1 E | 4 magenta_carpet | 16 | 5 | 0.05 | - |
| `emerald_light_blue_carpet` | 1 E | 4 light_blue_carpet | 16 | 5 | 0.05 | - |
| `emerald_yellow_carpet` | 1 E | 4 yellow_carpet | 16 | 5 | 0.05 | - |
| `emerald_lime_carpet` | 1 E | 4 lime_carpet | 16 | 5 | 0.05 | - |
| `emerald_pink_carpet` | 1 E | 4 pink_carpet | 16 | 5 | 0.05 | - |
| `emerald_gray_carpet` | 1 E | 4 gray_carpet | 16 | 5 | 0.05 | - |
| `emerald_light_gray_carpet` | 1 E | 4 light_gray_carpet | 16 | 5 | 0.05 | - |
| `emerald_cyan_carpet` | 1 E | 4 cyan_carpet | 16 | 5 | 0.05 | - |
| `emerald_purple_carpet` | 1 E | 4 purple_carpet | 16 | 5 | 0.05 | - |
| `emerald_blue_carpet` | 1 E | 4 blue_carpet | 16 | 5 | 0.05 | - |
| `emerald_brown_carpet` | 1 E | 4 brown_carpet | 16 | 5 | 0.05 | - |
| `emerald_green_carpet` | 1 E | 4 green_carpet | 16 | 5 | 0.05 | - |
| `emerald_red_carpet` | 1 E | 4 red_carpet | 16 | 5 | 0.05 | - |
| `emerald_black_carpet` | 1 E | 4 black_carpet | 16 | 5 | 0.05 | - |

#### 3. Journeyman

Havuz 21 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `yellow_dye_emerald` | 12 yellow_dye | 1 E | 16 | 20 | 0.05 | - |
| `light_gray_dye_emerald` | 12 light_gray_dye | 1 E | 16 | 20 | 0.05 | - |
| `orange_dye_emerald` | 12 orange_dye | 1 E | 16 | 20 | 0.05 | - |
| `red_dye_emerald` | 12 red_dye | 1 E | 16 | 20 | 0.05 | - |
| `pink_dye_emerald` | 12 pink_dye | 1 E | 16 | 20 | 0.05 | - |
| `emerald_white_bed` | 3 E | 1 white_bed | 12 | 10 | 0.05 | - |
| `emerald_orange_bed` | 3 E | 1 orange_bed | 12 | 10 | 0.05 | - |
| `emerald_magenta_bed` | 3 E | 1 magenta_bed | 12 | 10 | 0.05 | - |
| `emerald_light_blue_bed` | 3 E | 1 light_blue_bed | 12 | 10 | 0.05 | - |
| `emerald_yellow_bed` | 3 E | 1 yellow_bed | 12 | 10 | 0.05 | - |
| `emerald_lime_bed` | 3 E | 1 lime_bed | 12 | 10 | 0.05 | - |
| `emerald_pink_bed` | 3 E | 1 pink_bed | 12 | 10 | 0.05 | - |
| `emerald_gray_bed` | 3 E | 1 gray_bed | 12 | 10 | 0.05 | - |
| `emerald_light_gray_bed` | 3 E | 1 light_gray_bed | 12 | 10 | 0.05 | - |
| `emerald_cyan_bed` | 3 E | 1 cyan_bed | 12 | 10 | 0.05 | - |
| `emerald_purple_bed` | 3 E | 1 purple_bed | 12 | 10 | 0.05 | - |
| `emerald_blue_bed` | 3 E | 1 blue_bed | 12 | 10 | 0.05 | - |
| `emerald_brown_bed` | 3 E | 1 brown_bed | 12 | 10 | 0.05 | - |
| `emerald_green_bed` | 3 E | 1 green_bed | 12 | 10 | 0.05 | - |
| `emerald_red_bed` | 3 E | 1 red_bed | 12 | 10 | 0.05 | - |
| `emerald_black_bed` | 3 E | 1 black_bed | 12 | 10 | 0.05 | - |

#### 4. Expert

Havuz 22 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `brown_dye_emerald` | 12 brown_dye | 1 E | 16 | 30 | 0.05 | - |
| `purple_dye_emerald` | 12 purple_dye | 1 E | 16 | 30 | 0.05 | - |
| `blue_dye_emerald` | 12 blue_dye | 1 E | 16 | 30 | 0.05 | - |
| `green_dye_emerald` | 12 green_dye | 1 E | 16 | 30 | 0.05 | - |
| `magenta_dye_emerald` | 12 magenta_dye | 1 E | 16 | 30 | 0.05 | - |
| `cyan_dye_emerald` | 12 cyan_dye | 1 E | 16 | 30 | 0.05 | - |
| `emerald_white_banner` | 3 E | 1 white_banner | 12 | 15 | 0.05 | - |
| `emerald_orange_banner` | 3 E | 1 orange_banner | 12 | 15 | 0.05 | - |
| `emerald_magenta_banner` | 3 E | 1 magenta_banner | 12 | 15 | 0.05 | - |
| `emerald_light_blue_banner` | 3 E | 1 light_blue_banner | 12 | 15 | 0.05 | - |
| `emerald_yellow_banner` | 3 E | 1 yellow_banner | 12 | 15 | 0.05 | - |
| `emerald_lime_banner` | 3 E | 1 lime_banner | 12 | 15 | 0.05 | - |
| `emerald_pink_banner` | 3 E | 1 pink_banner | 12 | 15 | 0.05 | - |
| `emerald_gray_banner` | 3 E | 1 gray_banner | 12 | 15 | 0.05 | - |
| `emerald_light_gray_banner` | 3 E | 1 light_gray_banner | 12 | 15 | 0.05 | - |
| `emerald_cyan_banner` | 3 E | 1 cyan_banner | 12 | 15 | 0.05 | - |
| `emerald_purple_banner` | 3 E | 1 purple_banner | 12 | 15 | 0.05 | - |
| `emerald_blue_banner` | 3 E | 1 blue_banner | 12 | 15 | 0.05 | - |
| `emerald_brown_banner` | 3 E | 1 brown_banner | 12 | 15 | 0.05 | - |
| `emerald_green_banner` | 3 E | 1 green_banner | 12 | 15 | 0.05 | - |
| `emerald_red_banner` | 3 E | 1 red_banner | 12 | 15 | 0.05 | - |
| `emerald_black_banner` | 3 E | 1 black_banner | 12 | 15 | 0.05 | - |

#### 5. Master

Havuz 1 ID, hedef 2, üst sınır 1 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_painting` | 2 E | 3 painting | 12 | 30 | 0.05 | - |

### Toolsmith

#### 1. Novice

Havuz 5 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `minecraft:smith/1/coal_emerald` | 15 coal | 1 E | 16 | 2 | 0.05 | - |
| `emerald_stone_axe` | 1 E | 1 stone_axe | 12 | 1 | 0.2 | - |
| `emerald_stone_shovel` | 1 E | 1 stone_shovel | 12 | 1 | 0.2 | - |
| `emerald_stone_pickaxe` | 1 E | 1 stone_pickaxe | 12 | 1 | 0.2 | - |
| `emerald_stone_hoe` | 1 E | 1 stone_hoe | 12 | 1 | 0.2 | - |

#### 2. Apprentice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `minecraft:smith/2/iron_ingot_emerald` | 4 iron_ingot | 1 E | 12 | 10 | 0.05 | - |
| `minecraft:smith/2/emerald_bell` | 36 E | 1 bell | 12 | 5 | 0.2 | - |

#### 3. Journeyman

Havuz 5 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `flint_emerald` | 30 flint | 1 E | 12 | 20 | 0.05 | - |
| `emerald_enchanted_iron_axe` | 6-20 E | 1 iron_axe | 3 | 10 | 0.2 | Enchant equip (taban 1 + 5-19) |
| `emerald_enchanted_iron_shovel` | 7-21 E | 1 iron_shovel | 3 | 10 | 0.2 | Enchant equip (taban 2 + 5-19) |
| `emerald_enchanted_iron_pickaxe` | 8-22 E | 1 iron_pickaxe | 3 | 10 | 0.2 | Enchant equip (taban 3 + 5-19) |
| `emerald_diamond_hoe` | 4 E | 1 diamond_hoe | 3 | 10 | 0.2 | - |

#### 4. Expert

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_enchanted_diamond_axe` | 17-31 E | 1 diamond_axe | 3 | 15 | 0.2 | Enchant equip (taban 12 + 5-19) |
| `emerald_enchanted_diamond_shovel` | 10-24 E | 1 diamond_shovel | 3 | 15 | 0.2 | Enchant equip (taban 5 + 5-19) |
| `diamond_emerald` | 1 diamond | 1 E | 12 | 30 | 0.05 | - |

#### 5. Master

Havuz 1 ID, hedef 2, üst sınır 1 teklif. Enchant filtresi kalan teklif sayısını azaltabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_enchanted_diamond_pickaxe` | 18-32 E | 1 diamond_pickaxe | 3 | 30 | 0.2 | Enchant equip (taban 13 + 5-19) |

### Weaponsmith

#### 1. Novice

Havuz 3 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `minecraft:smith/1/coal_emerald` | 15 coal | 1 E | 16 | 2 | 0.05 | - |
| `emerald_iron_axe` | 3 E | 1 iron_axe | 12 | 1 | 0.2 | - |
| `emerald_enchanted_iron_sword` | 7-21 E | 1 iron_sword | 12 | 1 | 0.2 | Enchant equip (taban 2 + 5-19) |

#### 2. Apprentice

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `minecraft:smith/2/iron_ingot_emerald` | 4 iron_ingot | 1 E | 12 | 10 | 0.05 | - |
| `minecraft:smith/2/emerald_bell` | 36 E | 1 bell | 12 | 5 | 0.2 | - |

#### 3. Journeyman

Havuz 1 ID, hedef 2, üst sınır 1 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `flint_emerald` | 24 flint | 1 E | 12 | 20 | 0.05 | - |

#### 4. Expert

Havuz 2 ID, hedef 2, üst sınır 2 teklif.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_enchanted_diamond_axe` | 17-31 E | 1 diamond_axe | 3 | 15 | 0.2 | Enchant equip (taban 12 + 5-19) |
| `diamond_emerald` | 1 diamond | 1 E | 12 | 30 | 0.05 | - |

#### 5. Master

Havuz 1 ID, hedef 2, üst sınır 1 teklif. Enchant filtresi kalan teklif sayısını azaltabilir.

| Aday ID | Buys | Sells | Max Uses | Villager XP | PM | Koşul / sonuç |
|---|---|---|---:|---:|---:|---|
| `emerald_enchanted_diamond_sword` | 13-27 E | 1 diamond_sword | 3 | 30 | 0.2 | Enchant equip (taban 8 + 5-19) |


### Havuz özeti ve garantiler

297 meslek-seviye aday üyeliği, 291 farklı trade ID'sinden oluşur. Ortak smith girdileri üç ilgili meslekte ayrı üyelik olarak sayıldı. Set hedefi tüm seviyelerde 2, tek istisna Librarian Master için 3. Tablo sırası Novice → Master. İkinci sütun koşullar öncesi ID sayısını, üçüncü sütun envanterde görülen normal adetleri gösterir. Enchantment elenmesi ilgili satırlardaki sayıyı ayrıca azaltabilir.

| Meslek | Aday | Görünen teklif | Master toplam üst sınırı |
|---|---|---|---:|
| Armorer | 5 / 4 / 5 / 2 / 2 | 2 / 2 / 2 / 2 / 2 | 10 |
| Butcher | 4 / 3 / 2 / 1 / 1 | 2 / 2 / 2 / 1 / 1 | 8 |
| Cartographer | 2 / 8 / 3 / 16 / 2 | 2 / 1–2 / 1–2 / 2 / 1–2 | 10 |
| Cleric | 2 / 2 / 2 / 3 / 2 | 2 / 2 / 2 / 2 / 2 | 10 |
| Farmer | 5 / 3 / 2 / 2 / 2 | 2 / 2 / 2 / 2 / 2 | 10 |
| Fisherman | 4 / 3 / 2 / 1 / 6 | 2 / 2 / 2 / 1 / 2 | 9 |
| Fletcher | 3 / 2 / 2 / 2 / 3 | 2 / 2 / 2 / 2 / 2 | 10 |
| Leatherworker | 3 / 3 / 2 / 2 / 2 | 2 / 2 / 2 / 2 / 2 | 10 |
| Librarian | 3 / 3 / 3 / 4 / 2 | 2 / 2 / 2 / 2 / 2 | 10 |
| Mason | 2 / 2 / 7 / 33 / 2 | 2 / 2 / 2 / 2 / 2 | 10 |
| Shepherd | 5 / 37 / 21 / 22 / 1 | 2 / 2 / 2 / 2 / 1 | 9 |
| Toolsmith | 5 / 2 / 5 / 3 / 1 | 2 / 2 / 2 / 2 / 1 | 9 |
| Weaponsmith | 3 / 2 / 1 / 2 / 1 | 2 / 2 / 1 / 2 / 1 | 8 |

- Aday sayısı hedefe eşit veya daha az olan seviyelerde her geçerli satır garantilidir. Üstünde kalan koşulsuz havuzlarda seçilen satırlar rastgeledir. Armorer 4–5, Fisherman 3, Fletcher 4, Toolsmith 5 ve Weaponsmith 5'teki ekipman garantisi enchantment üretimine bağlıdır. Bu başarısızlık Fisherman 3 ve Fletcher 4'te sırasıyla Salmon ve Feather alımının garantisini etkilemez.
- Cartographer Apprentice'te Plains tipi, Glass Pane alımı dahil 3 uygun aday görür. Diğer tiplerin her birinde 4 uygun aday vardır. Tüm uygun haritalar üretildiğinde tek bir adayın şansı sırasıyla 2/3 ve 1/2. Elenebilen haritaların yerine başka uygun aday denenir. Journeyman'da üçü de geçerliyse her aday 2/3. Expert'te Plains/Desert/Jungle/Savanna/Snow/Swamp/Taiga için sırasıyla 5/6/4/5/6/4/5 aday geçerlidir ve iki teklif çıkar. Master'da Globe Banner Pattern garantili, Mansion Map aramanın başarısına bağlıdır. 26.3'ün başka harita eşya ID'lerine sahip olması, bu 65 set üzerinden sunuldukları anlamına gelmez.
- Fisherman Master'da 6 ham ID, tip başına iki geçerli teklife iner. Pufferfish her tipte alınır. Plains → Oak, Taiga/Snow → Spruce, Desert/Jungle → Jungle, Savanna → Acacia, Swamp → Dark Oak Boat. Bu seviyeye koşulsuz bir aday eklemek iki vanilla garantisini de 2/3'e düşürür.
- Vanilla Librarian Master'ın 3 hedefini sadece iki mum doldurur. Varsayılan sistemde Mending dahil rastgele kitaplar 1–4. seviyelerde aynı enchantment tag'ından gelir ve `villager/variant` koşulu taşımaz. Book şablonunun üretilebildiği durumda seviyelere göre görülme oranları 2/3, 2/3, 2/3, 1/2.
- Vanilla Tipped Arrow adayında 41 potion ID'si vardır. Normal ve güçlendirilmiş/uzatılmış sürümler ayrı adaylardır. ID listesi `wind_charged, oozing, infested, weaving, night_vision, long_night_vision, invisibility, long_invisibility, fire_resistance, long_fire_resistance, leaping, long_leaping, strong_leaping, slowness, long_slowness, strong_slowness, turtle_master, long_turtle_master, strong_turtle_master, swiftness, long_swiftness, strong_swiftness, water_breathing, long_water_breathing, healing, strong_healing, harming, strong_harming, poison, long_poison, strong_poison, regeneration, long_regeneration, strong_regeneration, strength, long_strength, strong_strength, weakness, long_weakness, slow_falling, long_slow_falling`.

**Villager Trade Rebalance deneyi.** JAR içindeki `data/minecraft/datapacks/trade_rebalance/` paketi `minecraft:trade_rebalance` feature'ını ister. Armorer ve Librarian'ın beş seviyesindeki tag'larda `replace: true` kullanır. Biyom bazlı Armor ve tematik Librarian kitapları bu katmanda bulunur. Örneğin Swamp Master Mending ve iki mum için yeterli hedefe sahiptir. Bölüm 3'ün seçimleri JAR'ın temel `data/minecraft/` katmanından çıkarıldı. Cartographer tip/harita koşulları ve Fisherman tekne tipleri zaten o temel katmandadır.

## 4. Proposed Trade Catalog

**Buys** oyuncunun verdiği, **Sells** oyuncunun aldığı miktardır. **E** emerald. Seviyeler 1 Novice, 2 Apprentice, 3 Journeyman, 4 Expert, 5 Master. Fiyatlar ve diğer sayılar deneme değerleridir. A1–A5 mevcut meslek tag'ının ilgili seviyesine additive aday demektir. Birden fazla aday aynı seviyeye kabul edilirse ortak havuzda yarışır. ID sabit tasarım referansıdır.

### Armorer

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| AR-01 | 3 | 8 E | 1 Iron Horse Armor | 3 | 8 | 0.05 | A3 | Yapı ganimetinden gelen dayanıklı binek ekipmanı için geç erişim. Shield ve Chainmail ile yarıştığı için küçük stok ve ileriki sürüm. |

### Butcher

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| BU-01 | 4 | 8 Egg | 1 E | 6 | 15 | 0.05 | A4 / V1 koşulsuz | Otomatik tavuk kümesinin artığını değerlendirir. L4'te Dried Kelp Block ile birlikte çıkar. |
| BU-02 | 4 | 8 Brown Egg | 1 E | 6 | 15 | 0.05 | A4 / renk paketi / Desert, Savanna, Jungle | Sıcak tavuk çıktısına eşdeğer değer verir. Renk paketiyle BU-01 yalnız Plains, Swamp için geçerli olur. |
| BU-03 | 4 | 8 Blue Egg | 1 E | 6 | 15 | 0.05 | A4 / renk paketi / Snow, Taiga | Soğuk tavuk çıktısına eşdeğer değer. BU-02 ile aynı geçerli renk kotasını paylaşır. |
| BU-04 | 2 | 2 E | 5 Cooked Beef | 6 | 3 | 0.05 | A2 | Steak verimli bir hazır gıda. Vanilla pişmiş etleri seyrekleştirir ve hayvancılık alternatifinin değerini azaltır. |
| BU-05 | 5 | 1 E | 4 Cooked Mutton | 6 | 10 | 0.05 | A5 | Koyun temalı, orta stoklu hazır gıda. Sweet Berries alımının yanındaki boş kapasiteyi doldurur. |
| BU-06 | 5 | 2 E | 3 Cooked Rabbit | 4 | 10 | 0.05 | A5 / BU-05'e alternatif | Daha az elde edilen et için tema uyumu. BU-05 ile koşulsuz birleşirse Sweet Berries alımının garantisi kaybolur. |

### Cartographer

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| CA-01 | 4 | 3 E | 1 Glow Item Frame | 6 | 8 | 0.05 | A4 | Harita duvarı için, yenilenebilir Glow Ink ve Item Frame üzerinden yapılan dekorasyon. Harita seviyelerini etkilemez. |
| CA-02 | 4 | 5 E | 1 Spyglass | 4 | 8 | 0.05 | A4 | Sefer aracı. Copper ve Amethyst tarifinin geode keşfine verdiği teşviki bir miktar azaltır. |

### Cleric

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| CL-01 | 4 | 12 Spider Eye | 1 E | 6 | 15 | 0.05 | A4 | Mob/spawner artığına değer. Poison ve Fermented Spider Eye üretimine rakip bir kullanım. |
| CL-02 | 3 | 24 Bone | 1 E | 6 | 10 | 0.05 | A3 | Skeleton farm yan çıktısı. Bone Meal ve köpek evcilleştirme mevcut kullanım sağlıyor. Rabbit's Foot ve Glowstone garantisini bozar. |
| CL-03 | 4 | 4 Phantom Membrane | 1 E | 4 | 15 | 0.05 | A4 | Slow Falling ve Elytra onarımıyla yarışan dar bir alıcı. İnsomnia üzerinden stok doldurmayı teşvik etme riski var. |
| CL-04 | 4 | 4 E | 1 Magma Cream | 4 | 8 | 0.05 | A4 | Fire Resistance hammaddesi. Magma Cube ve Blaze Powder + Slime Ball rotalarına alternatif. Nether'a giriş öncesi Fire Resistance kolaylaşabileceği için ertelensin. |

### Farmer

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| FA-01 | 2 | 32 Sugar Cane | 1 E | 8 | 6 | 0.05 | A2 | Otomatik hasat edilebilir. 24 Paper alımlarının yanında ikinci hızlı satış rotası oluşturduğu için Cocoa ile aynı anda açılmasın. |
| FA-02 | 2 | 24 Cocoa Beans | 1 E | 8 | 6 | 0.05 | A2 | Jungle kökenli, yenilenebilir. Cookie ve Brown Dye'a ek pazar açar. Elle dikim girdi olmaya devam eder. |
| FA-03 | 4 | 6 Honey Bottle | 1 E | 4 | 12 | 0.05 | A4 | Arıcılık otomasyonu için küçük çıkış. Honey Block, Sugar ve şişe maliyetiyle yarışır. |
| FA-04 | 2 | 2 E | 4 Carrot | 4 | 3 | 0.05 | A2 | Köy veya zombiden ilk ürün arayışına ücretli alternatif. Aynı mesleğin Novice alımıyla geri satış hesabı yapılmalı. |
| FA-05 | 2 | 2 E | 4 Potato | 4 | 3 | 0.05 | A2 | İlk ekim için küçük miktar. Novice Potato alımının yanında 4 Baked Potato alan Wandering Trader da fiyat tabanını etkiler. |
| FA-06 | 3 | 32 Cactus | 1 E | 6 | 10 | 0.05 | A3 | Tam otomatik büyüyen, esasen boya ve kompost girdisi. Melon ve Cookie garantisini değiştirir. |

### Fisherman

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| FI-01 | 4 | 48 Kelp | 1 E | 6 | 12 | 0.05 | A4 / FI-02'ye alternatif | Seri otomatik üretim. Dried Kelp Block üzerinden zaten Butcher çıkışı var. Ham rota işleme maliyetini kaldırır. |
| FI-02 | 4 | 8 Glow Ink Sac | 1 E | 6 | 15 | 0.05 | A4 | Yenilenebilir Glow Squid çıktısına alıcı. Tabela ve Glow Item Frame el işi kullanımını korur. |
| FI-03 | 2 | 4 E | 1 Bucket of Salmon | 4 | 4 | 0.05 | A2 | Kova ve canlı balığa ücretli erişim. Yerleştirip balığı öldürme ile elde edilen kova ve balık ayrı ayrı değerlendirilir. |

### Fletcher

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| FL-01 | 5 | 2 E + 4 Arrow | 4 Spectral Arrow | 6 | 10 | 0.05 | A5 | PvE hedef takibi için tematik yükseltme. Arrow girdi olarak kalır. Glowstone ve Piglin Bartering alternatiflerinin değeri ayrıca tartılmalı. |
| FL-02 | 4 | 3 E | 6 Firework Rocket (Flight 1, yıldızsız) | 6 | 8 | 0.05 | A4 | Crossbow ve Elytra kullanımı. Creeper farm ihtiyacını azaltabilir ve Feather/Enchanted Bow garantisini seyreltir. |

### Leatherworker

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| LE-01 | 4 | 8 Armadillo Scute | 1 E | 6 | 12 | 0.05 | A4 | Pasif toplama veya Brush ile yenilenir. Wolf Armor ve onarımın yanında yeni çıkış. |
| LE-02 | 2 | 3 E | 1 Bundle | 6 | 3 | 0.05 | A2 | Leather + String tarifine alternatif. Keşif envanteri faydası var, giriş malzemeleri düşük maliyetli. |
| LE-03 | 4 | 7 E | 1 Wolf Armor | 3 | 8 | 0.05 | A4 | Altı Armadillo Scute tarifine alternatif. Armadillo aramayı ve scute toplamayı kısmen atlatır. Onarım için scute gerekli kalır. |
| LE-04 | 2 | 2 E | 2 Lead | 6 | 3 | 0.05 | A2 | Hayvan taşımaya hazır erişim. 26.3 tarifi zaten beş String'den iki Lead ürettiği için faydası sınırlı. |

### Librarian

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| LI-01 | 5 | 2 E | 1 Chiseled Bookshelf | 6 | 10 | 0.05 | A5 | Kitap depolama ve Redstone Comparator kullanımı. İki mum aynı anda kalır ve Enchanted Book dağılımı korunur. Çıktı boş raf olmalı. |

### Mason

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| MA-01 | 3 | 64 Cobblestone | 1 E | 4 | 8 | 0.05 | A3 | Ucuz otomatik jeneratör ve madencilik artığı. Bir stack tabanı ve küçük stok bile büyük çiftliklerde çok kolay emerald sağlar. |
| MA-02 | 3 | 24 Cobbled Deepslate | 1 E | 8 | 10 | 0.05 | A3 | Derin madencilik artığına çıkış. Yapı bloğu olarak değerli ve doğal stoktan gelir. |
| MA-03 | 3 | 20 Tuff | 1 E | 8 | 10 | 0.05 | A3 | Doğal madencilik çıktısı. Tuff yapı ailesiyle mevcut kullanımını koruyacak miktar. |
| MA-04 | 4 | 3 E | 4 Calcite | 6 | 8 | 0.05 | A4 | Geode ve Stony Peaks dışında sınırlı dekorasyon erişimi. Yenilenebilirlik dengesi değişir ve tek aday olarak görülme oranı 2/34. |
| MA-05 | 4 | 3 E | 8 Gravel | 6 | 8 | 0.05 | A4 | Concrete ve Flint girdisi. Piglin Bartering ile yenilenebilir. Fletcher zinciri indirimle kâr üretebildiği için vitrinde tutulmamalı. |

### Shepherd

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| SH-01 | 5 | 2 E | 2 White Cushion | 6 | 10 | 0.05 | A5 / Plains, Taiga, Snow, Swamp | Yünden yapılan 26.3 dekorasyonu. Painting ile birlikte sunulur. |
| SH-02 | 5 | 2 E | 2 Brown Cushion | 6 | 10 | 0.05 | A5 / Desert, Savanna, Jungle | Aynı fiyat, tipler arasında renk ayrımı. Dye ile renklendirme ve Wool Slab tarifi alternatif kalır. |

### Toolsmith

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| TO-01 | 3 | 24 Copper Ingot | 1 E | 6 | 10 | 0.05 | A3 | Madencilik ve Drowned çiftliği fazlası. Isıl işlem veya çiftlik gerektirir, otomatik üretim yüksek olabilir. |
| TO-02 | 3 | 16 Amethyst Shard | 1 E | 8 | 10 | 0.05 | A3 | Geode keşfini ödüllendirir. Budding Amethyst üzerinde yenilenir, konum ve büyüme hızı arzı sınırlar. |
| TO-03 | 3 | 2 E | 1 Brush | 4 | 4 | 0.05 | A3 | Arkeolojiye ve Armadillo Scute toplamaya servis. Copper + Stick + Feather tarifi ucuz olduğu için düşük öncelik. |

### Weaponsmith

| ID | Level | Buys | Sells | Max Uses | Villager XP | Price Multiplier | Pool / Variation | Rationale |
|---|---|---|---|---:|---:|---:|---|---|
| WE-01 | 3 | 2 E | 1 Copper Sword | 4 | 5 | 0.05 | A3 | 26.3'te üretilebilen düşük kademe saha ekipmanı. Flint alımının yanına gelir, Iron ve Diamond havuzlarını korur. |

### Mevcut tekliflere ve elenen başlangıç fikirlerine ilişkin kararlar

- **Farmer Carrot/Potato alımı** zaten Novice havuzundadır. FA-04 ve FA-05 ters yönlü ayrı adaylardır. **Tohum satışı** için Wheat, Beetroot, Pumpkin ve Melon Seeds'i Wandering Trader zaten satar. Torchflower/Pitcher eklemek Sniffer keşfini, özel tohumlar ana temayı değiştirir. V1'e tohum eklenmesin.
- **Fisherman Ink Sac alımı** Librarian Journeyman'da `5 Ink Sac → 1 E` olarak mevcut. Aynı alımı başka mesleğe kopyalamak yerine FI-02 önerildi. **Nautilus Shell** Wandering Trader'da `5 E → 1`, 5 kullanım. Kalıcı stokla Conduit'in sekiz kabuk girdisini kolaylaştırmak keşif ve balıkçılık rotalarının değerini azaltır. FI-03, tematik kova alternatifi. [Nautilus Shell edinimi](https://minecraft.wiki/w/Nautilus_shell)
- **Mason Sand** satışı Wandering Trader'da `1 E → 8 Sand`, 8 kullanım. Yenilenen Mason stoğu çöl toplama ve Wandering Trader'ın rolünü değiştirir. **Cobblestone, Cobbled Deepslate ve Tuff** gerçekten yeni Mason alımlarıdır.
- **Toolsmith Shears** satışı Shepherd Novice'ta `2 E → 1 Shears`, 12 kullanım. Shepherd'ın rolü korunsun. **Cleric Glowstone** ve **Farmer Glistering Melon Slice** vanilla brewing kaynaklarına örnektir. Bunlar yeni satır olarak eklenmedi. Deneme olarak CL-04 incelendi.
- **Sugar Cane, Kelp, Honey Bottle ve Lead** değerlendirmesinde yön önemlidir. Wandering Trader Sugar Cane ve Kelp satar. FA-01 ve FI-01 bu eşyaları alır. Honey Bottle ve Lead için uygun yönde mevcut varsayılan teklif bulunmadı.


## 5. Villager Variation Examples

Örnekler §8'deki Recommended adayların birlikte açık olduğu senaryo içindir. Satırlar o seviyede **eklenen** teklifleri gösterir. Önceki seviyelerde gelenler sonraki seviyelerde de görünür. **↑** köylü alır, **↓** köylü satar, **↔** iki girdili takas. Yeni teklifler ID ile gösterildi. Haritalı örneklerde yapı bulunmuş ve enchantment örneklerinde geçerli büyü üretilmiştir. İki satırın aynı olması gereken seviyelerde ortak teklifler bilerek tekrar gösterildi.

| Meslek ve örnek | Novice | Apprentice | Journeyman | Expert | Master |
|---|---|---|---|---|---|
| Armorer A | Coal ↑, Iron Boots ↓ | Iron Ingot ↑, Bell ↓ | Lava Bucket ↑, Shield ↓ | Enchanted Diamond Leggings ↓, Boots ↓ | Enchanted Diamond Helmet ↓, Chestplate ↓ |
| Armorer B | Iron Helmet ↓, Iron Chestplate ↓ | Chainmail Boots ↓, Chainmail Leggings ↓ | Diamond ↑, Chainmail Chestplate ↓ | Enchanted Diamond Leggings ↓, Boots ↓ | Enchanted Diamond Helmet ↓, Chestplate ↓ |
| Butcher A | Chicken ↑, Porkchop ↑ | Coal ↑, Cooked Chicken ↓ | Mutton ↑, Beef ↑ | Dried Kelp Block ↑, BU-01 | Sweet Berries ↑, BU-05 |
| Butcher B | Rabbit ↑, Rabbit Stew ↓ | Cooked Porkchop ↓, Cooked Chicken ↓ | Mutton ↑, Beef ↑ | Dried Kelp Block ↑, BU-01 | Sweet Berries ↑, BU-05 |
| Cartographer A / Plains | Paper ↑, Empty Map ↓ | Glass Pane ↑, Taiga Village Map ↔ | Compass ↑, Ocean Monument Map ↔ | White Banner ↓, CA-01 | Globe Banner Pattern ↓, Woodland Mansion Map ↔ |
| Cartographer B / Swamp | Paper ↑, Empty Map ↓ | Snowy Village Map ↔, Jungle Pyramid Map ↔ | Ocean Monument Map ↔, Buried Trial Chambers Map ↔ | Black Banner ↓, Purple Banner ↓ | Globe Banner Pattern ↓, Woodland Mansion Map ↔ |
| Cleric A | Rotten Flesh ↑, Redstone ↓ | Gold Ingot ↑, Lapis Lazuli ↓ | Rabbit's Foot ↑, Glowstone ↓ | Glass Bottle ↑, Ender Pearl ↓ | Nether Wart ↑, Bottle o' Enchanting ↓ |
| Cleric B | Rotten Flesh ↑, Redstone ↓ | Gold Ingot ↑, Lapis Lazuli ↓ | Rabbit's Foot ↑, Glowstone ↓ | Turtle Scute ↑, Ender Pearl ↓ | Nether Wart ↑, Bottle o' Enchanting ↓ |
| Farmer A | Potato ↑, Bread ↓ | Pumpkin ↑, Apple ↓ | Melon ↑, Cookie ↓ | Cake ↓, Night Vision Suspicious Stew ↓ | Golden Carrot ↓, Glistering Melon Slice ↓ |
| Farmer B | Carrot ↑, Wheat ↑ | FA-02, Pumpkin Pie ↓ | Melon ↑, Cookie ↓ | Cake ↓, Saturation Suspicious Stew ↓ | Golden Carrot ↓, Glistering Melon Slice ↓ |
| Fisherman A / Plains | String ↑, Bucket of Cod ↓ | Cod ↑, Campfire ↓ | Salmon ↑, Enchanted Fishing Rod ↓ | Tropical Fish ↑, FI-02 | Pufferfish ↑, Oak Boat ↑ |
| Fisherman B / Snow | Coal ↑, Cooked Cod ↔ | Cooked Salmon ↔, Campfire ↓ | Salmon ↑, Enchanted Fishing Rod ↓ | Tropical Fish ↑, FI-02 | Pufferfish ↑, Spruce Boat ↑ |
| Fletcher A | Stick ↑, Arrow ↓ | Flint ↑, Bow ↓ | String ↑, Crossbow ↓ | Feather ↑, Enchanted Bow ↓ | Tripwire Hook ↑, Tipped Arrow of Weakness ↔ |
| Fletcher B | Arrow ↓, Flint ↔ | Flint ↑, Bow ↓ | String ↑, Crossbow ↓ | Feather ↑, Enchanted Bow ↓ | Enchanted Crossbow ↓, Tipped Arrow of Poison ↔ |
| Leatherworker A | Leather ↑, Dyed Leather Leggings ↓ | Flint ↑, LE-02 | Rabbit Hide ↑, Dyed Leather Chestplate ↓ | Turtle Scute ↑, Dyed Leather Horse Armor ↓ | Saddle ↓, Dyed Leather Helmet ↓ |
| Leatherworker B | Dyed Leather Leggings ↓, Dyed Leather Chestplate ↓ | Dyed Leather Helmet ↓, Dyed Leather Boots ↓ | Rabbit Hide ↑, Dyed Leather Chestplate ↓ | Turtle Scute ↑, Dyed Leather Horse Armor ↓ | Saddle ↓, Dyed Leather Helmet ↓ |
| Librarian A | Paper ↑, Mending Book ↔ | Book ↑, Lantern ↓ | Ink Sac ↑, Glass ↓ | Clock ↓, Compass ↓ | Yellow Candle ↓, Red Candle ↓, LI-01 |
| Librarian B | Bookshelf ↓, Paper ↑ | Lantern ↓, Efficiency II Book ↔ | Glass ↓, Unbreaking III Book ↔ | Book and Quill ↑, Clock ↓ | Yellow Candle ↓, Red Candle ↓, LI-01 |
| Mason A | Clay Ball ↑, Brick ↓ | Stone ↑, Chiseled Stone Bricks ↓ | MA-02, Granite ↑ | Quartz ↑, White Terracotta ↓ | Quartz Pillar ↓, Block of Quartz ↓ |
| Mason B | Clay Ball ↑, Brick ↓ | Stone ↑, Chiseled Stone Bricks ↓ | MA-03, Dripstone Block ↓ | Blue Glazed Terracotta ↓, Red Terracotta ↓ | Quartz Pillar ↓, Block of Quartz ↓ |
| Shepherd A / Plains | White Wool ↑, Shears ↓ | White Dye ↑, Red Carpet ↓ | Orange Dye ↑, Cyan Bed ↓ | Brown Dye ↑, White Banner ↓ | Painting ↓, SH-01 |
| Shepherd B / Savanna | Black Wool ↑, Gray Wool ↑ | Black Dye ↑, Blue Wool ↓ | Pink Dye ↑, Black Bed ↓ | Purple Dye ↑, Blue Banner ↓ | Painting ↓, SH-02 |
| Toolsmith A | Coal ↑, Stone Pickaxe ↓ | Iron Ingot ↑, Bell ↓ | TO-02, Enchanted Iron Pickaxe ↓ | Diamond ↑, Enchanted Diamond Axe ↓ | Enchanted Diamond Pickaxe ↓ |
| Toolsmith B | Stone Hoe ↓, Stone Shovel ↓ | Iron Ingot ↑, Bell ↓ | Flint ↑, Diamond Hoe ↓ | Enchanted Diamond Axe ↓, Enchanted Diamond Shovel ↓ | Enchanted Diamond Pickaxe ↓ |
| Weaponsmith A | Coal ↑, Enchanted Iron Sword ↓ | Iron Ingot ↑, Bell ↓ | Flint ↑, WE-01 | Diamond ↑, Enchanted Diamond Axe ↓ | Enchanted Diamond Sword ↓ |
| Weaponsmith B | Iron Axe ↓, Enchanted Iron Sword ↓ | Iron Ingot ↑, Bell ↓ | Flint ↑, WE-01 | Diamond ↑, Enchanted Diamond Axe ↓ | Enchanted Diamond Sword ↓ |

FA-01 ayrıca kabul edilirse Farmer C için örneğin Novice Potato + Beetroot alımları, Apprentice FA-01 + Apple satışı ve Farmer A ile aynı 3–5. seviye teklifleri mümkündür. Novice'taki Potato, Carrot, Wheat ve Beetroot zaten doğal kombinasyonlar yaratır. Expert Butcher'da renk paketi seçilirse, A'nın Plains sürümü BU-01, Savanna sürümü BU-02, Snow sürümü BU-03 alır. Üçünde de Dried Kelp Block ikinci tekliftir. V1'in koşulsuz BU-01 sürümüyle renk koşulları aynı anda kullanılmamalı.

## 6. Economic Balance Analysis

### Fiyat, talep, stok ve XP

`MerchantOffer.getModifiedCostCount` birinci girdiyi `clamp(B + max(0,floor(B × demand × PM)) + specialPriceDiff, 1, stackSize)` olarak hesaplar. Her restock talebi `2 × uses − max_uses` kadar değiştirir. İkinci girdi ve teklif çıktısı sabit kalır. `Villager.updateSpecialPrices` itibar için `−floor(reputation × PM)`, Hero of the Village için ayrıca `−max(1,floor(B × (0.30 + 0.0625 × amplifier)))` uygular. Bu yüzden PM 0.0 bile Hero indirimini kaldırmaz. Pozitif itibar ve Hero birlikte değerlendirilmelidir. Bir köylüyü tekrar tekrar zombileştirip iyileştirmek ek tedavi indirimi biriktirmez. [Mojang 1.20.2 tedavi değişikliği](https://www.minecraft.net/en-us/article/minecraft-java-edition-1-20-2) · [Minecraft Wiki ticaret ve restock](https://minecraft.wiki/w/Trading)

Vanilla fiyatlarından karşılaştırma noktaları. Farmer Novice 20 Wheat, 22 Carrot, 26 Potato veya 15 Beetroot için 1 E ve 16 kullanım. Librarian ve Cartographer 24 Paper için 1 E. Mason Journeyman 16 Andesite/Diorite/Granite için 1 E ve 16 kullanım. Vanilla Butcher Expert 10 Dried Kelp Block ve Master 10 Sweet Berries alımında 12 kullanım ve 30 XP. Vanilla fiyatlar çoğunlukla 0.05 multiplier kullanır. Enchanted ekipman ve bazı başka yüksek değerli satırlar 0.2 kullanır. Yeni katalogdaki 0.05, vanilla talep ve itibar davranışını koruyan deneme değeri.

Köylü XP eşikleri 10 / 70 / 150 / 250 kümülatif XP'dir. Yeni Novice adayı yok. Yeni Apprentice alımlarında 6 XP, satışlarda 3–4 XP önerildi. FA-02, tam stokta 48 XP verir ve Apprentice eşiğinden tek stokla Journeyman'a götürmez. BU-01 tam stokta 90 XP verir ve Expert eşiğinden tek stokla Master'a götürmez. Önceki seviyeden taşan XP veya diğer teklifler sonucu değiştirebilir. Master işlem XP'si seviyeyi ilerletmez.

### 4 Egg fiyatı ve alternatifleri

Egg, Brown Egg ve Blue Egg 16'lık stack kullanır. Renge göre tavuktan çıkar, hopper ile otomatik toplanır ve düzenli yeniden üretim için oyuncu girdisi gerekmez. Cake, Pumpkin Pie ve yeni tavuk çıkarmak başlıca vanilla kullanımlarıdır. Yaklaşık 7,5 dakika ortalama ile, sürekli yüklü 24 yetişkin tavuk teorik olarak saatte yaklaşık 192 yumurta üretir. Gerçek dünya tick hızı, yükleme ve toplama kayıpları sonucu etkiler. [Mojang tavuk varyantları](https://www.minecraft.net/en-us/article/minecraft-snapshot-25w06a) · [Minecraft Wiki yumurta üretimi](https://minecraft.wiki/w/Egg)

| Deneme | İlk dolu stok / yumurta | İlk stok + iki restock üst sınırı | İndirimsiz ilk tam restock sonrası örnek fiyat | Sonuç |
|---|---|---|---|---|
| 4 → 1 E, 12 kullanım | 12 E / 48 Egg | 36 E | 6 Egg | Aynı ham yumurta miktarından BU-01'in iki katı gelir. Talep artsa bile ilk stok güçlü. |
| 4 → 1 E, 4 kullanım | 4 E / 16 Egg | 12 E | 4 Egg | Dünyanızdaki fiyatı ve stack başına 4 işlem hissini korur. Düşük stok köylü başına geliri sınırlar. |
| 8 → 1 E, 6 kullanım | 6 E / 48 Egg | 18 E | 10 Egg | V1 başlangıç adayı. Bir stack iki işlem ve daha düşük ham ürün verimi. |
| 12 → 1 E, 6 kullanım | 6 E / 72 Egg | 18 E | 15 Egg | Büyük çiftlikler için daha sıkı. 16 stack tavanına yakın olduğundan talep hızla tavana vurabilir. |

Restock üst sınırları iş istasyonu erişimi, iki restock fırsatı ve tüm stokların tüketildiği gün varsayımına dayanır. Devam eden tam tüketimde günlük yeni arz en fazla iki stoktur. İlk hesaplarda Hero ya da itibar indirimi yoktur. Örneğin 8 Egg ve 0.05 PM ile talep 0, itibar 100 ve Hero I birlikteyken bedel `8 − 5 − 2 = 1 Egg` olur. 4 Egg de 1 alt sınırına inebilir. Çoklu köylü ölçeklenmesinde düşük stok, tek köylünün teorik kota hesabından daha önemlidir. Yüksek verimli çiftlik kasıtlı olarak mümkün kalır.

### Zincirler ve kaynak baskısı

| Zincir veya aday | Test ve tasarım etkisi |
|---|---|
| **MA-05 → Fletcher Flint** | Taban 3 E → 8 Gravel ve Fletcher 26 Flint → 1 E. Fortune III, Gravel'i Flint'e çevirebilir. İndirimle 1 E'ye 8 Gravel ve 7 Flint → 1 E örneğinde yedi parti 7 E'ye 56 Flint verir ve 8 E geri alınır. Fletcher'ın `10 Gravel + 1 E → 10 Flint` teklifi ayrı rota. Gravel ilk girdi olduğu için örneğin itibar 100 ve Hero V ile 1'e inebilir, ikinci 1 E sabit kalır. Aynı koşullarda sekiz Gravel'den sekiz kez 10 Flint üretmek, girdiler için 9 E harcayıp 7 Flint/E ile 11 E alabilir. Stok ve talep dönüşü sınırlar. MA-05 önerilmez. |
| **FA-04 / FA-05 → Novice Farmer / Wandering Trader** | Kendi yeniden satışlarında taban 2 E ile 4 ürün alıp 22/26 ürün için 1 E geri alınır. En ucuz satış 1 E ise, alıcı bedeli 4'ün altına düşerse doğrudan kâr ihtimali doğar. Potato pişirilirse bir paket Wandering Trader'ın 4 Baked Potato → 1 E girdisini doldurabilir. 1 E alım fiyatında yakıt hariç başa baş ve trader stock 2. V1 dışında tutup birleşik indirim, olgun köylü ve toplu işlem senaryoları ölçülsün. |
| **FA-01 → Paper → Cartographer/Librarian** | Bir Sugar Cane bir Paper'a eşdeğer hammaddedir. 32 Cane/E, 24 Paper/E'den ham miktarda daha zayıf, yakındaki ayrı alıcı sayısı arttığı için toplam otomatik geliri yine büyütür. Wandering Trader bir Cane'i en az 1 E girdiyle satar, bu yoldan doğrudan yeniden satış kârı çıkmaz. |
| **FA-02 → Brown Dye → Shepherd** | Bir Cocoa Beans bir Brown Dye girdisidir. Shepherd Expert Brown Dye alımı, Cocoa satışı yerine ikinci çıkıştır. Tek girdi iki kez satılamaz. Yoğun Cocoa Beans üretiminde elde edilen saatlik gelir izlenmeli. |
| **FA-03 → Glass Bottle → Cleric** | Honey Bottle alımı şişeyi de tüketen bir tekliftir. Şişeyi ayırıp Cleric'e satmak, aynı dolu şişeyi Farmer'a satmaya alternatif. Librarian Glass → Glass Bottle → Cleric zinciri zaten vanilla indirimleriyle ayrı izlenmeli. |
| **FI-01 → Butcher / FI-02 → CA-01** | 10 Dried Kelp Block, 90 ham Kelp ve kurutma adımı ister. 48 ham Kelp/E hattı net bir kolaylaştırmadır. Glow Item Frame ise Glow Ink'i tüketen bir craft çıktısıdır. Vanilla 26.3 tariflerinde Glow Item Frame'den Glow Ink geri dönüşü bulunmadı. |
| **FI-03 → Salmon** | Bir canlı balıktan en fazla bir Salmon ve bir kova alınması beklenir. Vanilla Fisherman alımı 13 Salmon/E. 4 E tabanı kendi başına döngü kurmaz. Vanillada kova doğrudan emerald alım girdisi olarak sunulmaz. Vanilla `Water Bucket → 2 E` Wandering Trader satırı dikkate alınmalı. FI-03 1 E'ye iner ve çıkan kova suyla doldurulursa trader stokları kadar +1 E elde edilebilir. Bu nedenle V1 dışında. |
| **CL-01 → Fermented Spider Eye** | Spider Eye, Brown Mushroom ve Sugar eklenerek Fermented Spider Eye yapılabilir. Wandering Trader `1 → 3 E`, stok 2 alımı zaten var. CL-01'e satmak aynı Spider Eye'ı tüketir. Yeni aday bütün ürünü emerald'a çeviren yeni bir sürekli satış noktası açacağı için mob farm ve Ender Pearl erişimi birlikte tartılmalı. |
| **TO-01 → Brush / LE-01** | Copper Ingot'u Toolsmith'e satmak ile Brush yapıp Armadillo Scute toplamak arasında seçim var. Brush satışı bu ara maliyeti azaltır. LE-01 için yenilenebilir Scute ve dispenser otomasyonu, Brush aşınmasına rağmen ölçeklenebilir. Aynı sürümde iki teklifi eklemek gereksiz hızlandırma olur. |
| **BU-04/05/06 ve CL-04** | Pişmiş etler, hayvan çiftliği ve pişirme yakıtına alternatif son üründür. Özellikle yüksek doygunluklu Steak, iyi erişim + yüksek stokla erken gıda toplama teşvikini azaltır. Magma Cream, Blaze Powder tarif girdisini atlar. Nether öncesi Fire Resistance kolaylaşır. |
| **MA-01/02/03/04** | Cobblestone otomatik üretilebilir ve çok düşük marjinal maliyetli. Cobbled Deepslate ve Tuff doğrudan satışa sonsuz makine beslemesi sağlamayan madencilik çıktılarıdır. Calcite satışı ise doğal ve sınırlı bir kaynağı yenilenebilir yapar. Düşük stok ve yüksek seviye büyük yapı projelerinde toplanan maddenin hâlâ işlevi olmasını sağlar. [Minecraft Wiki kaynak yenilenebilirliği](https://minecraft.wiki/w/Non-renewable_resource) |
| **SH-01/02, LI-01, WE-01, LE-02, CA-02 ve AR-01** | Cushion, boş Chiseled Bookshelf ve Bundle girdilerine vanilla geri dönüş yolu oluşturmaz. Copper Sword eritildiğinde en fazla küçük metal geri kazanımı beklenir ve TO-01 yanında bile verimli toplu geri satış rotası oluşturmaz. Spyglass hazır Amethyst gereksinimini, Iron Horse Armor satışa açılırsa yapı ganimeti gereksinimini azaltır. |
| **FL-01 / FL-02** | Spectral Arrow, standart Arrow'u tüketir. Takas zincirinde geri satılan Spectral Arrow vanilla rotası bulunmadı. Flight 1 Rocket satışı ise Elytra kullanımını doğrudan ucuzlatır. Aynı zamanda Crossbow cephanesidir. Üst seviye stok açılması Elytra ilerlemesini hızlandırmaz, kullanım maliyetini azaltır. |

Vanilla denetim örneği. Librarian Bookshelf (9 E) kırıldığında üç Book verir. Ayrı alıcı 4 Book → 1 E sunar. Birincisi 1 E ve ikincisi 3 veya daha az Book'a indiğinde işlem başa baş veya kârlı olabilir. LI-01 boş raf çıktısıyla bu ürünü kopyalamaz. V1 adayları arasında, yerel vanilla tarifleri ve kayıtlı merchant girdileri üzerinden doğrudan kârlı geri satış rotası saptanmadı. Canlı indirim ve üretim hızı ölçümü henüz yapılmadı.


## 7. Compatibility & Limitations

| Durum | 26.3 kodunun gösterdiği davranış |
|---|---|
| Yeni köylü veya henüz teklifler oluşturulmamış bir köylü | `AbstractVillager.getOffers` liste yoksa üretimi başlatır. İlk üretim anında etkin set kullanılır. Yeni doğmuş çocuk teklif üretmek için erişkin ve meslek sahibi olmalıdır. |
| Menüsü açılmış, henüz işlem yapılmamış Novice | İlk açılışta teklifleri oluşturulmuş olabilir. Yalnız menüyü kapatıp açmak yeniden çekiliş değildir. Normal iş bloğu kaybı ve mesleğe yeniden atanma, XP'si 0 ve seviyesi 1 olan uygun köylüde listeyi sıfırlayabilir. |
| İşlem yapılmış ve kayıtlı teklifleri olan köylü | Somut `Offers` listesi entity verisine girer ve geri yüklenir. Restock adedi ve talebi günceller. Kayıtlı girdiler, çıktı, fiyat tabanı ve max uses yeni şablona göre yeniden oluşturulmaz. |
| Mevcut köylü yeni seviyeye çıkar | `increaseMerchantCareer` yeni seviyeyi ayarlayıp `updateTrades` çağırır. Yeni seviye o sırada yüklü setten gelir ve önceki tekliflerin sonuna eklenir. Master köylünün doğal yeni seviyesinin olmaması geçişi sınırlar. |
| Paket güncellenir veya kaldırılır | Sonraki uygun üretimler o anda yüklü havuzu kullanır. Somut vanilla item'larla daha önce üretilmiş teklifler eski haliyle devam edebilir. Paket kaldırma, kayıtlı teklifleri geri alma aracı olarak düşünülmemeli. |
| `/reload` | 26.3 JAR'ında `VILLAGER_TRADE` ve `TRADE_SET` `WORLD_REGISTRIES` içinde. `MinecraftServer.reloadResources` bu iki registry'nin girdilerini yeniden yüklemek yerine mevcut registry'ler için tag hazırlığı ve `RELOADABLE_REGISTRIES` yüklemesi yapar. Yüklü ID'leri kullanan tag değişiklikleri mevcut tag bağını güncelleyebilir. Yeni ID, değişen trade tanımı veya set için sunucuyu yeniden başlatmak ya da dünyayı kapatıp yeniden açmak gerekir. Yeni gerekli ID ile ilk kurulumda `/reload` sırasında eksik tag referansı oluşabilir. |

Reload sonucu `RegistryDataLoader`, `ReloadableServerRegistries`, `MinecraftServer.reloadResources`, `TagLoader.loadTagsForExistingRegistries` ve `MappedRegistry.prepareTagReload` üzerinden çıkarıldı. Yaşam döngüsü `AbstractVillager`, `Villager` ve `ResetProfession` bytecode'una dayanır. §9'daki canlı deneyler henüz yapılmadı.

- İki additive paket aynı hedef tag'a benzersiz ID ekleyebilir. Örneğin Mason Journeyman 7 → 9 → 12 aday olursa tek bir vanilla teklifin şansı %28,6 → %22,2 → %16,7 olur. Yükleme hatası olmasa bile ekonomik ve olasılıksal çakışma vardır.
- Başka bir paket `replace: true` ile daha yüksek öncelikte aynı tag'ı silip yeniden kurabilir. Başka bir set override'ı tag referansı yerine doğrudan ID listesi kullanırsa tag eklemeleri o set tarafından okunmaz. Aynı registry ID'sini değiştiren paketlerde öncelik belirleyicidir.
- Rebalance ile ortak destek V1 kapsamına girmesin. Rebalance tag'ları Armorer ve Librarian'da yükleme sırasına göre ek teklifleri silebilir. Tam tersi öncelik deneye aday ekleyip Master kitap garantisini veya ekipman dağılımını seyreltebilir. Özellikle LI-01, varsayılan Librarian 5'in boş kapasitesine dayanır.
- V1 için ayrı world datapack, 121.0 uyumlu metadata, vanilla istemci ve vanilla item'lar yeterli. Kayıtlı teklifleri değiştirmeye çalışmak migration kapsamına girer. Oluşturulduğunda test dünyasına paketle girip ilk açılış ve seviye atlama doğrulanmalıdır.
- Öngörülen maliyet registry yüklerken az sayıda yeni JSON ve teklif üretiminde birkaç aday kontrolüdür. Satış/restock rutinleri vanilla kalır. Performans değerlendirmesi kod yoluna dayanır. Ölçüm yapılmadı.

## 8. Recommended V1 Scope

### Recommended

| ID | Karar gerekçesi |
|---|---|
| BU-01 | Expert boş kapasitesiyle yumurta alımı, mevcut Dried Kelp Block garantisi ve düşük stok. 8 ve 4 yumurta arasında karar açık. |
| BU-05 | Master boş kapasitesini, tematik ve düşük stoklu pişmiş etle kullanır. |
| CA-01 | Yeni bir dekorasyon çıktısı ve mevcut haritaların olasılıklarına dokunmayan Expert adayı. Örneğin Plains'te 2/6, Swamp'te 2/5 görülme şansı. |
| FA-02 | Jungle ürünü için yeni pazar. Novice rotasyonunu korur. Pumpkin, Pie ve Apple için 2/3 → 1/2 değişimi kabul edilmesi gereken takas. |
| FI-02 | Expert boş kapasitesiyle Glow Ink Sac için alıcı açar ve Tropical Fish alımını korur. |
| LE-02 | Apprentice'te düşük stoklu ve kullanışlı erişim. Her vanilla aday 2/3 → 1/2, Saddle garantisi korunur. |
| LI-01 | Master 3 hedefini doldurur. Mumlar ve kitapların dağılımı korunur. |
| MA-02, MA-03 | Madencilik artığına iki alternatif. Her yeni aday 2/9 ve en az birinin gelme olasılığı %41,7. |
| SH-01, SH-02 | Birlikte kabul edilirse her tipte iki Master teklifi çıkar. Painting garanti kalır ve varyant anlam kazanır. |
| TO-02 | Geode ürünü için kullanım. Journeyman'da 2/5 → 2/6. Master Pickaxe korunur. |
| WE-01 | Journeyman'da Flint'in yanına işlevsel bir seçenek. Mevcut Iron ve Diamond ekipman kademeleri korunur. |

Bu kapsamdaki tipik üst sınır 11 teklif (Librarian). Butcher 8 → 10, Fisherman 9 → 10, Shepherd 9 → 10, Weaponsmith 8 → 9. Diğer mesleklerin üst sınırı aynı. Başarı şarta bağlı vanilla tekliflerin elendiği köylülerde fiili sayı daha düşük olabilir.

### Needs Discussion

| ID | Karar gerekçesi |
|---|---|
| BU-02, BU-03 | Renklerin aynı ekonomik değeri taşıması ve Expert garantisinin korunması için BU-01 dahil ayrık tip grupları kabul edilmeli. |
| BU-04 | Cooked Porkchop ve Cooked Chicken sıklığı ile Steak'in gıda ekonomisindeki yeri. |
| CL-01, CL-03 | Ender Pearl sıklığı, mob drop geliri ve Phantom mekaniklerine verilen teşvik. Birlikte eklenirse her Cleric Expert adayının şansı 2/5. |
| FA-01, FA-03 | Tam otomasyonda Paper ve arıcılık ile kümülatif emerald üretimi. Honey Bottle teklifinin Cake ve Stew garantilerine etkisi. |
| FI-03 | Kova → Water Bucket → Wandering Trader sınırlı indirim arbitrajı ve canlı balık erişimi. İkinci girdi olarak Empty Bucket eklenmesi bu kova kazancını kaldırabilir, bu durumda oyuncuya yalnız balık hizmeti satılır. |
| LE-01, LE-03 | Scute onarım döngüsü ve tamed wolf korumasının keşif gereksinimi. V1'de ikisinin de bekletilmesi önerilir. |
| MA-04 | Calcite'i yenilenebilir yapma kararı. 2/34 görülme oranının amaca yeterli olup olmadığı. |
| TO-01 | Drowned çiftliği fazlasının ve 24 ingot tabanının ekonomiye etkisi. TO-02 ile aynı seviyede aday sayısı 7 olur. |

### Future Consideration

| ID | Karar gerekçesi |
|---|---|
| AR-01 | Binek ganimetine erişim değişikliği ve Shield havuzundaki seyrelme sonraki sürümde değerlendirilebilir. |
| BU-06 | Cooked Mutton yerine bir sonraki gıda seçeneği. İkisi bir arada ancak koruma kararıyla. |
| CA-02 | Spyglass erişimi ve geode keşfi sonraki bir yapı ve keşif güncellemesine uygun. |
| CL-04 | Nether öncesi Fire Resistance rotası ayrıca kararlaştırılmalı. |
| FA-04, FA-05, FA-06 | Ekim kolaylığı ve yeni tarım geliri ilginç. Girdi/çıktı zincirleri ile mevcut Farmer havuzları için ölçüm gerekir. |
| FL-01 | Spectral Arrow temaya uygun, fakat mevcut Master Tipped Arrow ve Crossbow dağılımı öncelikli. |
| TO-03 | Ucuz tariften dolayı erişim farkı az, arkeoloji temasıyla birlikte yeniden değerlendirilebilir. |

### Not Recommended

| ID | Karar gerekçesi |
|---|---|
| CL-02 | Kolay farm edilen Bone, güçlü mevcut kullanımlar ve garantili Cleric Journeyman tekliflerine düşük fayda. |
| FI-01 | Ham Kelp, mevcut kurutma yoluna göre seri emerald üretimini fazla kolaylaştırır. |
| FL-02 | Ucuz sürekli roket stoku Elytra kullanım maliyetini fazla azaltır ve garantili Expert çiftini seyreltir. |
| LE-04 | Vanilla Lead tarifi yeterince ucuz. Aynı tier'da Bundle daha anlamlı. |
| MA-01 | Otomatik Cobblestone'un ölçeği, amaçlanan madencilik artığı kullanımının önüne geçer. |
| MA-05 | Fletcher ve Fortune ile hesaplanabilir kârlı zincir. |

Mevcut yönde zaten sunulan Ink Sac alımı, Shears, Nautilus Shell, Sand ve yaygın Seed satışları yeni aday sayısına dahil edilmedi.

## 9. Open Design Decisions

1. **Yumurta fiyatı ve stok.** 8 Egg / 6 kullanım ile dünyanızdaki 4 Egg / 4 kullanım alternatifinden hangisi seçilecek? Hero ve iyileştirme birleşiminde 1 Egg tabanı kabul edilebilir mi, yoksa önce XP, stok veya multiplier ayarı mı denenmeli?
2. **Yumurta renkleri.** V1'de her Butcher için Egg mi, yoksa köylü tipine göre bir renk mi? Karışık türden yumurtaları aynı işlemde kabul etmek bu şemadaki tekil `wants.id` ile mümkün görünmüyor.
3. **Vanilla tekliflerine erişim.** Farmer Apprentice'de 2/3 → 1/2, Leatherworker Apprentice'de 2/3 → 1/2 ve Toolsmith Journeyman'da 2/5 → 1/3 değişimleri kabul edilecek mi? Korumak istediğimiz başka adaylar için asgari görülme oranı belirlenecek mi?
4. **V1 kapsamı.** Tüm Recommended adaylar mı açılacak, yoksa ilk deneme Butcher, Farmer, Fisherman, Mason ve boş slotlu tamamlayıcı tekliflerle mi yapılacak? Armorer, Cleric ve Fletcher için V1'de vanilla varyasyonlarıyla başlama önerisi onaylanmalı.
5. **İlerleme sınırı.** Calcite'in yenilenebilirliği, Armadillo keşfini kısmen atlatan Wolf Armor ve Nether öncesi Fire Resistance ayrı kararlar. Bunların yerel sunucu ekonomisiyle bağımsız yayımlanacak paket için aynı olması gerekmeyebilir.
6. **Uyumluluk kapsamı.** Yalnız varsayılan vanilla mı desteklenecek? Rebalance ve override kullanan paketlere özel uyumluluk, ancak karşılıklı havuz sahipliği ve yükleme sırası kararlaştırılırsa değerlendirilmeli.
7. **İlk doğrulama.** Uygulama onayından sonra temiz bir 26.3 test dünyasında mevcut/ticareti kilitli ve yeni köylüler, ilk set yüklemesi, mevcut ID ile tag-only reload ve yeni ID ile restart, Novice → Master açılışı, iş istasyonlu restock ve Hero/iyileştirme fiyatları ölçülmeli. 26 örnek kombinasyon, istatistiksel dağılım ve ekonomik koşular için başlangıç senaryosu olarak kullanılabilir.

