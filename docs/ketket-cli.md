# Ketket CLI hızlı başvuru

Komutları portal kökünden çalıştır. Genel kullanım `python tools/ketket.py COMMAND --json`. JSON zarfı `ok`, `result` ve hata durumunda `error.code` içerir. `result.next_action` mevcut işin önerdiği sonraki adımı, `result.blockers` uygulamadan önce çözülmesi gereken engelleri bildirir. Yetki özeti aynı işleme, repo/ref ve gözden geçirilen dosya kapsamına aittir. Önizleme değişirse yeniden onay al.

| İş | Komut |
| --- | --- |
| Proje ve mevcut durum | `list`, `info SLUG`, `project validate SLUG`, `git status --all --local`, `deploy status --all` |
| Yeni beta | `project create --name "Example" --minecraft 26.4 --dry-run`. Aynı komutu `--dry-run` olmadan çalıştır, sonra `project register SLUG` kullan. Aktivasyon için `project activate SLUG` ile önizle. |
| Git güncellemesi | `git sync --all --dry-run`. Yalnız fetch için `--fetch-only`; seçili depolar için `--select SLUG` tekrarlanabilir. İncelenen kapsamı `--apply --authorize DIGEST` ile uygula. |
| Commit, push, PR ve merge | `git commit SLUG --branch BRANCH --file PATH --message MESSAGE`; `git push SLUG --branch BRANCH`; `git pr SLUG --head BRANCH --base main --title TITLE`; `git merge SLUG --number N --head FULL_SHA --base main`. Her komut önce önizleme verir. Onaylanan kapsam `--apply --authorize DIGEST` ile uygulanır. Uzak yazma için açık kullanıcı onayı gerekir. |
| Test dünyası | `deploy install SLUG`, `deploy update SLUG --ref FULL_SHA`, `deploy adopt SLUG`, `deploy rollback SLUG`. Önizlemeyi kontrol ettikten sonra `--apply --authorize DIGEST` kullan. Ana dünya yazmaları ve reload ayrı açık onay gerektirir. |
| Release planı | `release SLUG --bump --target github --target modrinth --dry-run`. `--target` tekrarlanabilir. Tüm hedefler için parametreyi atla. Hazırlama için onaylı not dosyasını `--notes-file PATH` ile ver ve `--dry-run` kaldır. |
| Build ve kayıt | O işin önerdiği metadata dosyalarını Git Manager ile commit et. `resume RUN_ID --ref FULL_SHA`, `verify RUN_ID`, `status RUN_ID`. |
| Runtime | `runtime RUN_ID --artifact FILE.jar --loader fabric --minecraft 26.3 --dry-run`. Hazır izole profilde `--apply --authorize DIGEST --accept-eula` kullan. EULA her yeni test çalıştırması için açık kabul gerektirir. EVT tarihsel testi için `--historical-version 1.0.1` eklenebilir. |
| Tag ve yayın | `release-tag RUN_ID` veya `release-tag RUN_ID --push` önizlemesi, ardından onaylı `--apply --authorize DIGEST`. `preflight RUN_ID` salt okunur. Gerçek yayın için tam proje/sürüm/commit/tag/hash/hedef kapsamını onaylat ve `resume RUN_ID --authorize RUN_ID` çalıştır. Discord isteğini yalnız ayrı açık onayla `--announce` olarak ekle. |
| Uzlaştırma ve temizleme | Kesinti sonrası `status RUN_ID` ve `preflight RUN_ID`; aynı run üzerinden yetkili `resume`. `clean RUN_ID` önizler. `--apply`, doğrulanmış public kopya kanıtı ve ayrı kullanıcı yetkisiyle kullanılır. |

Windows’ta `Development Center.cmd` çift tıklamayla Studio’yu açar. `Development Center.cmd stop` bekleyen işler bittiğinde kontrollü kapatır. `Development Center.cmd shortcut` marka ikonlu masaüstü kısayolu oluşturur.
