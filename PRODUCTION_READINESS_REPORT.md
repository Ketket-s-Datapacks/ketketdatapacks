# Ketket’s Datapacks — Phase 1.5 Production Readiness

10 Aralık 2026

## Durum

Wolf Backpack, ayrı bir yerel daldaki doğrulama workflow’u ve sonraki sürümün yerel provasıyla pilot geçiş onayına hazır. Canlı yayın için pilot workflow’un uzak varsayılan dalda doğrulanması, registry sahipliğinin onayla atanması ve gerçek sürüm commit/tag zincirinin kurulması gerekiyor. Uzak push, public release, platform yüklemesi ve Discord duyurusu yapılmadı. Ana Minecraft sunucusu, dünya verisi ve tarihsel arşivler korundu.

## Git ve Actions geçişi

16 yerel `main` dalı GitHub API’den alınan uzak `main` ile karşılaştırıldı. Uzak commit’lerin tamamı yerel `origin/main` referanslarıyla da eşleşti. Çalışma ağaçları denetim başında temizdi. 11 etkin `.github/workflows/release.yml` dosyası ürün tag’i ile kuruluşun sabitlenmiş ortak workflow’unu çağırıyor. Ortak workflow ZIP oluşturuyor ve GitHub Release ile Modrinth’e yazıyor. [Mevcut ortak workflow](https://github.com/Ketket-s-Datapacks/.github/blob/4076fa696c6b6e579253d17ac28c517eccf9acc8/.github/workflows/datapack-release-v2.yml)

| Proje | Yerel main | Uzak main | İleri / geri | Uzak Actions | Geçiş |
| --- | --- | --- | --- | --- | --- |
| Better Cauldron | `c32d9138` | `c32d9138` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Better Hanging Signs | `f296c842` | `f296c842` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Crops Drop XP | `dd785c2c` | `dd785c2c` | 0 / 0 | Workflow yok | Doğrulama workflow’u ekle |
| Mannequins | `f8851b05` | `f8851b05` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Display Cases | `51ea1573` | `f5367b6d` | 1 / 0 | Yayın aktif | Yerel commit’i incele, workflow’u değiştir |
| Easy Coords | `e08296a2` | `e08296a2` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Expanded Villager Trades | `4e1823c4` | `4e1823c4` | 0 / 0 | Workflow yok | Doğrulama workflow’u ekle |
| FurniCraft | `ba2db768` | `52e91dfd` | 2 / 0 | Yayın aktif | Yerel commit’leri incele, workflow’u değiştir |
| Graves | `5af16dc7` | `5af16dc7` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Mobs Sit Cushions | `d21653c4` | `d21653c4` | 0 / 0 | Workflow yok | Doğrulama workflow’u ekle |
| Player Shops | `cd471199` | `20b451e0` | 1 / 0 | Yayın aktif | Yerel commit’i incele, workflow’u değiştir |
| Quick Shulker Boxes | `3840542f` | `3840542f` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Silk Fortune Switch | `e4f87291` | `e4f87291` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Stackraft | `db7e29ae` | `db7e29ae` | 0 / 0 | Workflow yok | Doğrulama workflow’u ekle |
| Totem Refill | `1964f20a` | `1964f20a` | 0 / 0 | Yayın aktif | Eski workflow’u değiştir |
| Wolf Backpack | `a13b2347` | `a13b2347` | 0 / 0 | Workflow yok | Pilot commit `1df278d0` hazır |

Uzakta bulunmayan proje commit’leri Display Cases `51ea157` (v0.9), FurniCraft `2eb47c4` (v7.8) ve `ba2db76` (geliştirme istemleri ve prototip), Player Shops `cd47119` (v4.10). Bu commit’ler workflow değişikliklerinden ayrı inceleme gerektirir.

Wolf pilotu `phase-1.5/wolf-backpack-verification` dalında `.github/workflows/verify.yml` dosyasını ekliyor. Worktree `.local/wolf-readiness-pilot` içinde. Workflow `main` push, pull request ve manuel doğrulamada çalışıyor. `contents: read` ile yalnız izlenen JSON ve `pack.mcmeta` dosyalarını denetliyor. Checkout kimlik bilgileri saklanmıyor. Python adımı pilot ağacında yerelde geçti. Şablon `docs/examples/datapack-verification.yml` ile Publisher’ın pinlediği SHA-256 eşleşiyor.

Geçiş her projede yapılandırılmış GitHub, Modrinth ve CurseForge hedeflerini kapsar. 11 projede GitHub/Modrinth `actions` kayıtları uzak geçiş bitene kadar geçerli. Diğer beş projede eksik sahiplik yazmayı engelliyor. Önce eski yayın workflow’u kaldırılır ve kuyrukta veya çalışır durumda yayın işleri ile diğer yayıncılar kontrol edilir. Doğrulama şablonu uzak varsayılan dalda birleştikten sonra ilgili hedefler `projects.json → publish_owners` içinde `local` yapılır. Yeni ürün tag’i doğrulama workflow’unu taşıyan commit’e bağlanır. Tarihsel tag’lara işlem uygulanmaz. Bu fazda registry sahipliği ve uzak workflow’lar değiştirilmedi.

### Portal push planı

Portal `main` `e398ab35`, uzak `main` `667bafe2`. Yerel üç commit ileride. `0e845f3` sürüm senkronizasyonu, `ed726ce` geçmiş birleşimi ve `e398ab3` standardizasyon commit’idir. Sonuncu commit, eski gömülü kaynakları ve binary yollarını portal ağacından kaldırıyor. Bağımsız depolar ve portalın tarihsel Git kayıtları korunuyor. Registry, otomasyon, rapor ve rehberler çalışma ağacında ayrıca incelenmeli.

1. Onay sonrası gerçek uzak başı tekrar karşılaştır. Üç yerel commit’i review dalında gözden geçir. İleri sarma koşulunu kaybettiysen farkı incele.
2. Otomasyon değişikliklerini açık dosya listesiyle ayrı commit et. `.local`, medya checkout değişiklikleri, arşivler, paketler ve gizli yapılandırmalar staged listeye girmemeli.
3. Yalnız açık review dalı ref’ini gönder. PR farkı, test ve bağımsız kaynak eşleşmesi geçtikten sonra birleştir. Force push ve toplu tag push kullanma. Wolf sahipliğini, Wolf’un uzak workflow doğrulamasından sonra ayrı değişiklik olarak birleştir.

## Yetkili bağlantılar

| Hizmet | Salt okunur doğrulama | Canlı kabul |
| --- | --- | --- |
| GitHub | Mevcut `gh` oturumu ve Publisher GET ile kimlik doğrulandı. Wolf depo erişimi push/admin bildiriyor. `v1.1` tag’i ve v1.0/v1.1 public release’lerinin birer asset’i görüldü. Wolf ve Expanded’in varsayılan dalı ile tarihsel tag’larında workflow riski bulunmadı. | Yeni branch, tag, release ve asset yazımı onaya bağlı. |
| Modrinth | Mevcut PAT ile `GET /user` ve iki pilot proje kimliği geçti. Hesap ikisinde de kabul edilmiş Owner. Expanded mod varyantları aynı Modrinth proje kimliğine gidiyor. | Token’ın gerçek upload kapsamı salt okunur yanıttan kesinleşmedi. |
| CurseForge | Core anahtarı iki datapack ve Expanded’in ayrı mod projesini okudu. Authors token Publisher hostunda sürüm GET’ini geçti. Token’sız kontrol 401 döndürdü. Wolf’un 26.3 ve 26.4 etiket ID’leri 17045 ve 17552. | Projeye özel upload ve moderasyon canlı kabulde değerlendirilecek. |
| Discord | Mevcut bot ile sunucu, duyuru kanalı ve mesaj geçmişi okundu. View Channel, Read Message History, Send Messages, Embed Links ve Attach Files izinleri mevcut. | Duyuru gönderimi canlı onaya bağlı. |

Legacy Portal `upload/.env.local` dosyasındaki `MODRINTH_TOKEN`, `CURSEFORGE_API_KEY` ve `CFC_PAT` yalnız ilgili GET işlemlerinin süreç belleğinde kullanıldı. GitHub için mevcut `gh` oturumu, Discord için botun mevcut `.env` dosyası kullanıldı. Yeni token üretilmedi. Workflow’ların `MODRINTH_TOKEN` adı okunabildi. Kuruluş secret listeleme izni HTTP 403 döndürdü. Token değerleri Git’e, rapora ve sonuç kayıtlarına yazılmadı.

Windows Python GitHub issuer zincirini ilk denemede kuramadı. Schannel’in doğruladığı issuer zinciri ve Windows güven deposundaki USERTrust ECC kökü, Git tarafından yok sayılan `.local/github-issuer-chain.pem` dosyasına alındı. Oturumda `SSL_CERT_FILE` bu dosyaya yönlendirildiğinde Publisher’ın doğrulanmış HTTPS GET çağrıları çalıştı. TLS doğrulaması açık kaldı. Canlı oturumda aynı güven zinciri doğrulanmalı.

Publisher çağrılarından önce eski kurulumun gerekli anahtarları yalnız yeni PowerShell sürecine aktarılabilir. Aşağıdaki komutlar değerleri ekrana yazmaz. Eski dosya ve işletim sistemi tarafından doğrulanmış issuer bundle aynı makinede mevcut olmalıdır.

```powershell
$legacy = (Resolve-Path '../../Archives/Legacy Portal/upload/.env.local').Path
foreach ($line in Get-Content -LiteralPath $legacy) {
  if ($line -match '^\s*(?:export\s+)?(MODRINTH_TOKEN|CURSEFORGE_API_KEY|CFC_PAT|CURSEFORGE_UPLOAD_TOKEN)\s*=\s*(.+?)\s*$') {
    $name = $Matches[1]
    if (-not [Environment]::GetEnvironmentVariable($name, 'Process')) {
      $value = $Matches[2].Trim([char[]]@(34, 39))
      [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
  }
}
$env:SSL_CERT_FILE = (Resolve-Path '.local/github-issuer-chain.pem').Path
```

## Wolf Backpack ilk datapack yayını

Tarihsel `v1.1` yerelde ve uzakta `3780f207` commit’ini gösteriyor. Phase 1.4 kabul ZIP’i daha sonraki PR merge commit’inden (`a13b2347`) üretildi. Git tree ID’leri aynı, commit ID’leri farklı. Release Core’un yerel statik build kuralları aynı ağacı kabul etti. Publisher exact tag/commit zincirinde yazmayı engelledi. Gelecek tag, sonradan oluşan bir merge commit’ine otomatik taşınmadan, build’e verilen onaylı commit’i gösterir.

Yalnız `.local/wolf-production-rehearsal` altındaki bağımsız klonda v1.2 metadata hazırlandı ve `8c8068d8` release commit’ine aynı klonda v1.2 tag’i kondu. `resume --ref`, statik ZIP doğrulaması ve tekrar resume geçti. ZIP SHA-256 `35305495a3cb4a4cf6eec963c373a67fe69130c522d803c81cbecb54b5b0d2f0`. Üç hedef donduruldu. Tekrar resume hash ve zaman damgasını korudu. Makbuzsuz temizleme önizlemesi ZIP’i tuttu. Gerçek kaynak deposuna yeni ürün tag’i eklenmedi.

Yalıtılmış işin son yetkili preflight’ında GitHub, Modrinth ve CurseForge v1.2 hedefleri boş çıktı. Üç satırda da tek engel `remote_tag_missing` idi. Bu sonuç rehearsal içindeki yerel sahiplik atamasına dayanır. Gerçek portal için pilot workflow’un uzak varsayılan dalda geçmesi ve sahiplik onayı hâlâ gerekli. Preflight artık eksik uzak tag’i, başka commit’e bağlanan bir tag’den ve bağlantı hatasından ayrı raporluyor. Tarihsel 1.1 platform artifact’leri korundu.


Mevcut Wolf Backpack v1.1 dosyaları GitHub, Modrinth ve CurseForge’dan kimlik bilgisi iletilmeden yeniden indirildi. Boyutlar ile platformların sunduğu GitHub SHA-256, Modrinth SHA-512 ve CurseForge SHA-1 değerleri eşleşti. Doğrulanmış GitHub indirme CDN’inin issuer zinciri de yerel güven bundle’ına eklendi. Bu kontrol, henüz yayınlanmamış v1.2 için gereken birebir uzak SHA-256 makbuzunun yerini tutmaz.

## Expanded Villager Trades runtime kabulü

Phase 1.4 JAR’ları kendi SHA-256 değerleriyle, `.local/phase-1.5-runtime` altında loopback adresinde çalışan ayrı Minecraft sunucuları ve boş dünyalarla sınandı. Başlangıç, doğru oyun sürümü, ilgili mod datapack’inin etkin listede bulunması, load function çağrısı ve registry hatası kontrol edildi. Java probu vanilla `getOffers()` işlemini sınama sunucusunun kendi thread’inde tetikledi. Yeni çiftçide 24 şeker kamışı karşılığında 1 zümrüt, 16 kullanım ve 2 XP ile özel teklifin oluşması arandı. Katılımcı istemcide takas tamamlama ve bütün mesleklerin testi bu smoke testin kapsamı dışındadır.

Aşağıdaki 6 desteklenen çift her iki platform JAR’ında geçti. Toplam 12 sunucu denemesi ve 8 ayrı SHA-256 kimliği var. `run.json` içinde her JAR’ın `runtime_acceptance.sha256`, `tested` ve `references` alanları dolu. Tam hash’ler, her denemenin `evidence.json` ve konsol yolları [yerel kabul dosyasında](.local/phase-1.5-runtime/acceptance.json).

| Loader | Minecraft | Loader sürümü | Modrinth | CurseForge |
| --- | --- | --- | --- | --- |
| Fabric | 26.3 | 0.20.1 | Geçti · `ab088a36fc3c` | Geçti · `b03507938c83` |
| Fabric | 26.4 | 0.20.1 | Geçti · `ab088a36fc3c` | Geçti · `b03507938c83` |
| Forge | 26.3 | 66.1.11 | Geçti · `33fd95f8d3b9` | Geçti · `b222cd3240f8` |
| Forge | 26.4 | — | Kapsam dışı | Kapsam dışı |
| NeoForge | 26.3 | 26.3.0.119 | Geçti · `33fd95f8d3b9` | Geçti · `b222cd3240f8` |
| NeoForge | 26.4 | 26.4.0.4-beta | Geçti · `8e6c685caa72` | Geçti · `e2032159d035` |
| Quilt | 26.3 | 0.30.2 | Geçti · `405dcc73f84e` | Geçti · `281efb0e9415` |
| Quilt | 26.4 | — | Kapsam dışı | Kapsam dışı |

Son matris Temurin 25.0.5.1+2 ile çalıştı. Quilt Loader 0.30.2 ilk Java 27 EA denemesinde sürüm metnini işleyemedi. Test, Mojang manifestinin belirttiği ana Java sürümüne alındı. Forge kurulumunun launcher shim’i sınama dizinine kopyalandı. NeoForge kaynakları `mod_data` altında topluyor. Bu loader’da mod kimliği loader envanterinde, veri işlevi ve özel teklif oyun çıktısında doğrulandı. Wrapper veya oyun kaynağı değişmedi. 26.4 NeoForge sonucu tabloda görülen beta binary’sine özgü. Gelecekteki sürümün değişen JAR hash’i yeni test gerektirecek.

Kurulum dosyaları portalın `.local/phase-1.5-runtime` kökünde. Fabric için `fabric-server-<minecraft>.jar`, `vanilla-<minecraft>.jar` ve `fabric-api-<minecraft>.jar` kullanıldı. Forge/NeoForge kurulumları ayrı loader-sürüm dizininde `--installServer` ile yapıldı. Quilt kurulumu kendi dizininde `install server 26.3 0.30.2 --download-server --install-dir=.` ile yapıldı. Mojang JAR ve Fabric API dosyaları sağlayıcı hash’leriyle karşılaştırıldı. [Mojang sürüm manifesti](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json) · [Fabric](https://fabricmc.net/use/server/) · [Forge 26.3](https://files.minecraftforge.net/net/minecraftforge/forge/index_26.3.html) · [NeoForge](https://docs.neoforged.net/user/docs/server/) · [Quilt](https://wiki.quiltmc.org/install/server/)

```powershell
python -B tools/runtime_acceptance.py RUN_ID --platform modrinth --loader fabric --minecraft 26.3 --java JAVA_EXE --accept-eula
```

## Son inceleme ve düzeltmeler

- Bir önceki işin belirsiz platform yazımı, aynı proje ve sürümde yeni bir iş açarak tekrar edilebiliyordu. Yeni iş, ilgili hedefin ilk işte uzlaştırılmasını ister. Uzak durum doğrulanmışsa mevcut makbuzla devam edilebilir. Benzer şekilde belirsiz bir Discord gönderimi, ikinci bir işten yeni mesaj başlatmayı engelliyor.
- Tamamlanmış temizleme tekrar çağrıldığında artık uzak indirme yapmadan `done` dönüyor. Yarım kalan temizlikte uzak dosya ve hash kanıtı zorunlu.
- Yarıda kalmış hazırlama için `next_action`, tamamlanmış metadata commit’ine ilerlemek yerine hazırlama hatasının incelenmesini istiyor.
- Mevcut Publisher kimlik, scope, commit, tag ve hash zincirini doğruluyor. Discord belirsiz sonucu kanal geçmişiyle uzlaştırıyor. Bekleyen moderasyon, duyuru ve temizliği engelliyor. YAML geçişi ile gerçek ürün tag’i bağımsız onay noktaları olarak kaldı.
- Başarıyla yayınlanmamış paketler tutuluyor. Runtime kanıtı ve konsol logları ayrı dizinlerde. Test ortamı dosyaları Git kapsamı dışında.

Test sonucu `python -B -m unittest discover -s tools/tests -v` ile 40/40. Önceki 39 test korundu. Yeni test ikinci işin belirsiz platform yazımını tekrar başlatamadığını doğruluyor. Var olan orkestrasyon testi ikinci işin belirsiz Discord gönderimini devralamadığını ve tamamlanan temizliğin idempotent olduğunu da doğruluyor. Wolf workflow doğrulaması, izole v1.2 provası ve 12 loader denemesi ayrıca geçti. Publisher, sekiz JAR için hash’e bağlı runtime kanıtını kabul etti.

## İlk gerçek Wolf Backpack yayını

Bu sıra yalnız açık geçiş ve yayın onaylarından sonra uygulanır. Önce Wolf pilot dalını tek ref olarak review’a gönder, doğrulamayı izle ve birleştir. Ardından Wolf’un üç yayın hedefini registry’de `local` yap. Kullanıcı onaylı notes ile hazırlamaya başla.

```powershell
python tools/ketket.py release wolf-backpack --type datapack --dry-run --json
python tools/ketket.py release wolf-backpack --type datapack --bump --notes-file APPROVED_NOTES.md --json
```

Kaynak depoda `release.md` ve `data/wolf_pack/function/load.mcfunction` farkını onayla, commit et ve aynı SHA’yı işe bağla. Yetkili oturumda preflight ile varsayılan dalı incele. Yeni ürün tag’i bu kontrolde henüz yoksa beklenen engel olarak görünür. Kaynak commit yetkili uzak dala alındıktan sonra, kullanıcı tag push’u onaylarsa yalnız yeni tag’i gönder.

```powershell
python tools/ketket.py resume RUN_ID --ref APPROVED_COMMIT --json
python tools/ketket.py resume RUN_ID --preflight --json
git -C ../datapack-wolf-backpack tag vVERSION APPROVED_COMMIT
git -C ../datapack-wolf-backpack rev-parse "refs/tags/vVERSION^{commit}"
git -C ../datapack-wolf-backpack push origin refs/tags/vVERSION:refs/tags/vVERSION
git -C ../datapack-wolf-backpack ls-remote origin refs/tags/vVERSION
python tools/ketket.py resume RUN_ID --preflight --json
```

Preflight engelleri çözüldüğünde ve gerçek yayın ile duyuru açıkça onaylandığında aynı iş ID’siyle devam et. CurseForge moderasyonunda aynı iş ID’sini kullan. Public makbuzlar ve Discord sonucu tamamlanınca önizlemeyi kontrol et.

```powershell
python tools/ketket.py resume RUN_ID --authorize RUN_ID --announce --json
python tools/ketket.py status RUN_ID --json
python tools/ketket.py clean RUN_ID --json
python tools/ketket.py clean RUN_ID --apply --json
```
