# VideoTurko Studio: arayüz yenileme + modüler yapı, devir listesi

Başlangıç: 2026-12-20, istek sahibi Buse. Bu dosya, iş yarıda kalırsa başka bir ajanın kaldığı yerden devam edebilmesi için tutulur. Her adım bitince bu dosyadaki işareti güncelleyin.

İşaretler: `[x]` bitti, `[~]` sürüyor ya da yarım kalmış olabilir, `[ ]` başlanmadı.

> **Durum 2026-12-20 03:10:** Bölüm 2 ve 3 bitti. Açık kalanlar yalnız bölüm 4'teki kullanıcı kararları ve küçük bir görünüm artığı (`style.css` parçalarında 130 `!important`). Dosya haritası ve kurallar: `studio/MODULLER.md`. Commit yapılmadı; commit edilirken yeni klasörler (`studio/js/`, `studio/css/`, `studio/partials/`, `studio/sunucu/`, `studio/MODULLER.md`, `studio/series_refs.js`, `tests/_studio_kaynak.py`, `tests/test_index_partials.py`) mutlaka eklenmeli, yoksa sayfa başka kopyada açılmaz.

## 0. Önce bunları okuyun (devralan ajan için)

- İstek: "Arayüzü komple elden geçir. Hiçbir çalışan özelliği yok etme, çalışmayan/atıl özellikleri sil, modellere ait eklenmemiş özellik varsa ekle, daha minimalist ve anlaşılır yap. İşleri alt ajanlara böl. Aynı zamanda tam modüler yapıya taşı, şişkin dosya kalmasın."
- Kurallar: `AGENTS.md` (kalite ayarları sabit: 6 adım, cfg 1, karosuz VAE; lisansı kullanıcı adına kabul etme).
- **Commit YOK.** Çalışma ağacında kullanıcının commit edilmemiş başka değişiklikleri var. `git stash`, `reset` ya da `checkout` kullanmayın.
- **Yedek** (değişiklikler başlamadan önceki hâl):
  - Klasör: önceki oturumun geçici çalışma klasöründe (`%LOCALAPPDATA%\Temp\claude\...\scratchpad\yedek_studio\`; geçicidir, silinmiş olabilir).
  - İçinde `studio/`, `tests/`, `sablonlar.json` (= `girdi/sablonlar.json`) ve `queue.json` (= `runs/queue.json`) var.
  - Bir şey bozulursa dosyayı bu yedekle karşılaştırın (`diff`).
- **Korunacaklar:**
  - Onay uyarısı: `photoConsentWarning`, Qwen referans kutusu.
  - Negatif istemlerdeki yerleşik çıplaklık bloğu:
    - `REALVIS_NEGATIVE` ve `QWEN_NEGATIVE`;
    - `NEGATIVE_PROMPT_ENGINES` (kullanıcı metni hep bloğun **arkasına** eklenir);
    - dizi storyboard Qwen yolu (`series_routes.py`).
  - KAPI semantiği: çıkış 5 = "KAPI UYARISI, karar kullanıcınındır". Bu bir başarı değildir.
- **Stüdyo:** `http://127.0.0.1:7860`.
  - Yeniden başlatmadan önce `GET /api/status` içindeki `active_job` ve `active_film_id` değerlerine bakın. İkisi de `None` ise `POST /api/restart`.
  - Buse 2026-12-20'de bu iş için yeniden başlatmaya izin verdi.
  - Statik dosyalar (html/js/css) sayfa yenilenince gelir (Ctrl+F5, ya da `?v=` sürüm etiketini artırın). Python değişiklikleri yeniden başlatma ister.
- **Test kuralı:**
  - `tests/test_studio_backend.py` gerçek `runs/` ve `girdi/` klasörlerine yazar. Yalnız `VT_ROOT` geçici bir köke ayarlanmışken çalıştırın.
  - pytest kurulu değil; `python -B -m unittest tests.<modul>` kullanın.

## 1. Bitenler

- [x] **Denetim (salt okunur).** Envanter ve bulgular aşağıda, bölüm 6'da özetlendi.
- [x] **Arka uç yeni özellikleri** (`studio/server.py`, `studio/series_routes.py`, `mcp/videoturko_studio_mcp.py`):
  - [x] Video hız profili: `profile` = `yuksek832`, `yuksek896` ya da `uzun260`.
    - `/api/generate`, dry-run ve `/api/queue/add` bu alanı kabul ediyor; kuyruk işçisi de aktarıyor.
    - `uret.ps1 -Profil` ile çalışır. Profil verilmezse komut satırı byte byte eskisiyle aynıdır.
  - [x] `/api/status` içine yeni anahtarlar: `profiles` (`{available, reason, list}`), `photo_engines` (`[{id, label, ready}]`), `photo_engine_params` (motor başına hangi alanların kullanıldığı). Bu makinede motor stock_cuda12 olduğu için `profiles.available=false`.
  - [x] Qwen 2509/2511 artık her zaman `--negative-prompt QWEN_NEGATIVE` alıyor; kullanıcının negatifi bunun arkasına ekleniyor.
  - [x] `flow_shift` ayarı (0.5-12, varsayılan 3), yalnız Qwen için.
  - [x] Yeni test: `tests/test_studio_profiles_negative.py`, 34 test, geçti.
- [x] Stüdyo bu değişikliklerle yeniden başlatıldı; `/api/status` yeni anahtarları döndürüyor.

## 2. Sürenler (yarıda kalırsa buradan devam)

> 2026-12-20 devralma kontrolü (kodda grep ile doğrulandı): ön yüz maddeleri yapılmış, [x] işaretlendi. Kalan: satır içi `style=` (194, çoğu JS'in aç/kapa yaptığı `display:none`), `!important` 137 (HEAD'de 117). `node --check` ve id betiği temiz (app.js'deki 436 id'nin hepsi index.html'de). Tarayıcı doğrulaması henüz yapılmadı.

- [x] **Ön yüz sadeleştirme.** Dosyalar: `studio/index.html`, `app.js`, `style.css`, `photo_advanced.js`, `media_editor.js`, `clipboard_upload.js`. Mini Dizi bölümü HARİÇ.
  - Kontrol: `diff` ile yedekle karşılaştırın. Aşağıdaki maddelerin her birini sayfada doğrulayın.
  - [x] Galeri araması (`gallerySearchInput`) ve yenile düğmesi (`btnRefreshGallery`) bağlanacak. Önceden dinleyicileri yoktu.
  - [x] Ölü `terminalStreamFill` referansı ve yetim CSS'ler silinecek: `.terminal-stream-*`, `.stream-glow-pip`, `.sb-clip-play-overlay`, `.sb-picker-preview-btn`, `.film-turbo-toggle-group`, `.turbo-label`, `.film-step-progress-*`, `.auto-film-title-row`, `.film-approval-toggle-group`, `.fps-hint`, `.mode-sub`. Silmeden önce grep ile, dinamik oluşturulan sınıf adları da dahil, gerçekten kullanılmadıklarını doğrulayın.
  - [x] EndImg tavanı hatası:
    - `app.js` içinde `maxCap = endImgPath ? 175 : 192` kullanılıyor ve 175'in üstünde `end_img` sessizce atılıyor.
    - Bunun yerine `/api/status` içindeki `max_frames.end_img_large_gpu`, `end_img_small_gpu` ve `init_img` kullanılacak; sınır aşılınca kullanıcıya söylenecek.
  - [x] `gate_ready=false` iken Üret düğmesinin yanında `gate_message` uyarısı gösterilecek (yoksa çıkış 6 olur).
  - [x] Tekrarlar tek yere toplanacak:
    - İlerleme çubukları 3 yerde (HUD, terminal yükleyici HUD'u, film kokpiti): canlı izlemede tek çift kalsın.
    - Telemetri 3 yerde: başlık ile tek kompakt şerit kalsın.
    - FPS modalı ile iyileştirme modalı birleşip tek "İyileştir" modalı olsun. `/api/fps_boost` ve `/api/enhance_video` çağrıları korunsun.
  - [x] Oto Film kokpitindeki süs öğeleri (sanal zaman çizelgesi, SMPTE, spektrum) silinecek. Gerçek durum, onay, tekrar, erken birleştirme ve log kalacak.
  - [x] Motora göre sol sütun. `photo_engine_params` okunacak; alan yoksa JS içindeki yedek tablo kullanılacak.
    - Z-Image: başlangıç görseli ve güç ayarı var, negatif yok.
    - Qwen 2509/2511: 4 referans, negatif istem ve flow-shift var. Güç ayarı ve ayrı başlangıç görseli alanı gizlenir.
    - RealVisXL: başlangıç görseli, güç, negatif istem ve SDXL boyut ön ayarları (1024x1024, 1152x896, 896x1152, 1344x768, 768x1344) var.
    - MiniMax H3 tek kare: yalnız başlangıç görseli ve yön seçimi. Toplu üretim, VRAM, karo, çözünürlük ve gelişmiş ayarlar gizlenir.
    - Kurulu olmayan motor seçilemez, yanında "(kurulu değil)" yazar.
    - Eskimiş "Z-Image" etiketleri düzeltilecek: istem başlığı, `photoRulesSummary`, güç ipucu, `modePhotoSubDesc`.
    - Motor seçimi `localStorage`'da hatırlanacak.
  - [x] Qwen ve RealVis için negatif istem kutusu eklenecek, yanında "yerleşik çıplaklık bloğu her zaman eklenir" notu olacak. Qwen için flow-shift alanı eklenecek. `photo_advanced.js` bu alanları Qwen için de göndermeli.
  - [x] "Hız profili" seçimi yalnız `profiles.available` true iken görünecek. Seçilince boyut ve kare sayısı profile kilitlenir; başlangıç/son görsel ve tek süreç kapanır; istekte `profile` alanı gönderilir.
  - [x] Kapalı bir "Gelişmiş" `<details>` bölümü eklenecek, açık/kapalı durumu hatırlanacak. İçine taşınacaklar: 4 zaman dilimi, FPS seçimi, turbo/tek süreç, özel boyut, tohum kilidi, VRAM, VAE karo, toplu üretim, fotoğraf gelişmiş ayarları, korku ön ayarları, şablon kaydetme.
  - [x] Ses kartı katlanabilir olacak; bütün kontroller korunacak.
  - [x] İstem yardım modalı (`promptGuideModal`) katlanabilir bölümlere ayrılacak; kurallar kaybolmayacak.
  - [x] Daha sakin görünüm (2026-12-20: tek vurgu rengi yeşil, gradyan 37→2, renkli parıltılar ~110→37, satır içi `style=` 194→131 (kalanlar JS'in aç/kapa yaptıkları), üst şerit tek sakin durum kutusu; `!important` 130 kaldı): daha az parıltı, gradyan ve `!important`. Satır içi `style=` blokları CSS'e taşınacak. `series.css`'in kullandığı CSS değişkenleri ve sınıf adları korunacak.
  - [x] Doğrulama:
    - `node --check` ile JS sözdizimi kontrolü.
    - `app.js` içinde başvurulan her id'nin `index.html`'de bulunduğunu doğrulayan bir betik.
    - Sayfa açıldığında konsolda hata olmamalı.
- [x] **server.py'yi modüllere bölme.** (2026-12-20: `server.py` 5529→710 satır; kod `studio/sunucu/` altında 18 modülde, en büyüğü 471 satır. Taşınan kod paylaşılan her ada `srv.AD` ile ulaşır; `server.py` her modülün `srv` değişkenini kendisine bağlar ve taşınan adları yeniden dışa verir, böylece `mock.patch.object(srv, ...)` yamaları çalışmaya devam eder. Eski ve yeni sunucu VM'de yan yana 58 istekte aynı durum kodu ve JSON şekli verdi.) Saf yeniden düzenleme: davranış, uç noktalar ve JSON şekilleri değişmez.
  - Hedef: her modül en fazla 600-800 satır. `python studio/server.py` giriş noktası korunacak. `import studio.server as srv` ile testlerin kullandığı bütün adlar erişilebilir kalacak.
  - Dikkat: testler `mock.patch.object(srv, "ROOT")` gibi yamalar kullanıyor. Taşınan kod bu değerleri yamanın ulaştığı tek bir ortak modülden okumalı. Gerekirse yalnız testlerin yama hedefi değiştirilir, assert'ler değiştirilmez.
  - Kabul ölçütü: bölmeden önce ve sonra aynı testler geçmeli. `test_studio_backend` yalnız geçici `VT_ROOT` ile çalıştırılır.

## 3. Bekleyenler

- [x] **Ön yüzü modüllere bölme.** (2026-12-20: `app.js` 61 satırlık açılış dosyası + `studio/js/` 28 dosya; `style.css` 30 satırlık `@import` dizini + `studio/css/` 27 dosya; `index.html` 454 satır + `studio/partials/` 26 dosya. 500 satırı aşan tek dosya `js/23_oto_film.js` (1514 satır, tek `initAutoFilm` fonksiyonu). Tarayıcıda önce/sonra hesaplanmış stil ve dry-run istek gövdeleri birebir aynı çıktı.) Sadeleştirme bittikten sonra yapılacak; iki ajan aynı dosyaya aynı anda dokunmasın.
  - `app.js` (~8400 satır) küçük modüllere bölünecek, örneğin `studio/js/` altında: `state.js` (state ve el önbelleği), `api.js`, `status-telemetry.js`, `generate-video.js`, `photo-engines.js`, `prompt-tools.js`, `audio-hub.js`, `monitor-player.js`, `gallery.js`, `auto-film.js`, `montage.js`, `queue-drawer.js`, `modals/*.js`, `boot.js`.
    - Sıralı klasik `<script>` ile paylaşılan global'ler en güvenli yol (mevcut kod global `state` ve `el` kullanıyor).
    - ES modüllerine geçilecekse sıra ve global erişim yeniden doğrulanmalı.
  - `style.css` (~6400 satır), `studio/css/` altında bölümlere ayrılacak: tokens, base, layout, controls, panels, monitor, gallery, film, modals, responsive.
  - `index.html` (~3200 satır): modallar `studio/partials/*.html` dosyalarına taşınacak.
    - Sunucu `index.html`'i sunarken `<!-- include partials/x.html -->` satırlarını birleştirmeli. Böylece DOM yükleme anında hazır olur; `app.js` öğeleri açılışta önbelleğe alıyor.
    - Alternatif: JS ile yükleme. Ama o durumda açılışta önbelleğe alınan öğeler bozulur.
  - Testler `index.html`'i ham hâliyle okuyor (`tests/test_series_backend.py` test_05: id'ler ve `?v=` dizgileri). Testler birleştirilmiş HTML'i okuyacak şekilde güncellenmeli ya da kontrol edilen id'ler `index.html`'de bırakılmalı.
  - Hedef: her dosya en fazla ~500 satır. Var olan satır sınırı testleri de bu yönde.
- [x] **Mini Dizi bölümü** (`series*.js`, `series.css` ve `index.html` içindeki Mini Dizi kısmı):
  - [x] `series.js` 560 satır ve test sınırı 500 (`test_series_backend` test_05 şu an kırık). Dosya modüllere bölünecek.
  - [x] Dizi Qwen referans kutusuna 4. slot eklenecek (arka uç 4 referans kabul ediyor) ve onay uyarısı eklenecek (şu an yok).
  - [x] Çift storyboard motoru seçimi (`seriesMetaEngine` ve `seriesStoryboardDrawModel`) tek seçime indirilecek.
  - [x] Boş durum düğmeleri (`*Empty`) ile araç çubuğu düğmelerindeki tekrar sadeleştirilecek.
- [x] **Test ve doğrulama:** (2026-12-20, Linux VM'de geçici kökle: bölmeden önceki ile aynı sonuç, ek olarak `test_series_backend`, `test_otomatik_film_ai` ve yeni `test_index_partials` (16 test) geçiyor. Kalan hatalar ortamdan: VM'de PowerShell ve modeller yok, `test_studio_backend`'in HTTP testleri `VT_ROOT` ile gerçek kök yolunu karşılaştırıyor.)
  - [x] Geçici kök ile `test_studio_backend`. Ayrıca `test_studio_profiles_negative`, `test_foto_modelleri_backend`, `test_qwen_edit_backend`, `test_series_backend`, `test_series_kare_sil`, `test_kuyruk`, `test_series_manager`, `test_otomatik_film_ai`, `test_prompt_enhance` ve `test_musetalk_mcp`. Live testler atlanır.
  - [x] Stüdyo yeniden başlatılır (önce `active_job` kontrol edilir). Sayfa tarayıcıda açılır:
    - Konsolda hata olmamalı.
    - Her sekme, alt mod ve modal açılmalı.
    - Motor değiştirince doğru alanlar görünmeli.
    - Dry-run (`btnDryRun`) GPU kullanmaz, denemek serbesttir.
  - [x] Gerçek üretim işi **başlatılmaz**. Kullanıcı isterse kendisi başlatır.

## 4. Kullanıcının karar vereceği konular (sormadan yapmayın)

- [x] `studio/takip_30s.html` ve `studio/takip_402.html`: kullanıcı "gereksiz dosyaları sil" dedi, 2026-12-20'de silindi. Aynı anda `runs/` kökündeki 7 test videosu (`test_*.avi/mp4`) de silindi.
- AGENTS.md'deki "kalite sabit" kuralıyla çelişen ama bugün var olan seçenekler. Değiştirilmediler:
  - Varsayılan tohum rastgele (kuralda 42).
  - Üretim sırasında 30/60 FPS seçimi.
  - 226 ve 243 kare seçenekleri.
- [x] `docs/` silinmesi kasıtlı (kullanıcı 2026-12-20'de doğruladı). İstem rehberindeki ölü `docs/ISTEM_YAZIMI.md` notu kaldırıldı. Açık: `mcp/videoturko_studio_mcp.py` (explain_error -> `docs/hata_imzalari.json`, 5 `videoturko://docs/*` kaynağı) ve `docs/` okuyan 7 test (`test_agents_hizli`, `test_agents_senaryo`, `test_belge_komut`, `test_cmd_baslaticilar`, `test_hata_imzalari`, `test_kart_secimi`, `test_tani`) hâlâ silinen dosyalara bakıyor; temizlik kullanıcıya önerildi.
- PhotoMaker v2 gibi yeni modeller sorulmadan indirilmez.

### Bölme sırasında bulunan eski hatalar

- [x] `/api/fps_boost` film yolu (`film_id`): kod tanımsız `FILM_DIR` adını kullandığı için istek bağlantıyı düşürüyordu (Oto Film çıktısında "Akıcılaştır"). `studio/sunucu/rota_sonislem.py` içinde `srv.FILM_JOBS_DIR` yapıldı. VM'de doğrulandı: olmayan film 400, videosu olmayan film 404 JSON dönüyor.
- [ ] `resolve_media_path` içinde `return`'den sonra erişilemeyen `tmp_file` satırı var. Zararsız, silinmedi.

## 5. Devralma adımları

1. `git status` ve `git diff --stat studio/ tests/ mcp/` komutlarını çalıştırın, sonra yedekle karşılaştırın.
2. Bu dosyada `[~]` olan maddelerin her birini kodda kontrol edin; bitenleri `[x]` yapın.
3. Sözdizimi kontrolü: `python -m py_compile studio/*.py` ve `node --check studio/*.js`.
4. Bölüm 3'ü sırayla yapın: önce ön yüz modülleri, sonra Mini Dizi, sonra testler.
5. Bitince Buse'ye Türkçe, kısa bir özet verin. Commit etmeyin; commit kararını kullanıcıya bırakın.

## 6. Denetim özeti (referans)

- **Yapı:** sol sütunda 13 kart. Sağda 3 sekme: Canlı İzleme, Geçmiş Galerisi, Kurgu & Montaj. Kurgu & Montaj'ın 3 alt modu var: Oto Film, Manuel montaj, Mini Dizi. Toplam 17 modal.
- **Arayüzün kullanmadığı ama MCP'nin kullandığı uç noktalar** (silmeyin): `/api/restart`, `/api/film/list`, `/api/audio/status`, `/api/prompt/status`, `GET /api/series/<id>`.
- **Bilinen çiftler:**
  - LLM sansürlü/sansürsüz seçimi 3 yerde (prompt modalı, film yazarı, dizi).
  - Tek süreç ve onay anahtarları 3 yerde.
  - Ses üretimi 2 yerde (hızlı ses paneli ve medya düzenleyici).
  - İptal 3 yerde (`btnCancel`, `btnCancelAllJobs`, `btnAutoFilmCancel`).
- **Arayüzü olmayan MCP özellikleri:** MuseTalk dudak senkronu, `check_seams`, `check_last_frame`, `diagnose`, `explain_error`. Arayüze eklemek ayrı bir iş olarak önerilebilir.

### docs/ temizliği (2026-12-20, kullanıcı onayıyla)

- [x] `docs/hata_imzalari.json` git geçmişinden `scripts/hata_imzalari.json` olarak geri alındı (hata kodu tablosu, doküman değil). `scripts/tani.ps1`, MCP `explain_error` ve `test_agents_hizli`/`test_hata_imzalari`/`test_tani` yeni yolu kullanıyor.
- [x] MCP'den 5 `videoturko://docs/*` kaynağı kaldırıldı (`agents-quick` kaldı). `tests/test_belge_komut.py` silindi. Testlerde silinen `docs/` dosyalarını arayan kontroller kaldırıldı ya da geçici örnek istem dosyasına çevrildi.
- [ ] AÇIK (kullanıcı kararı): `scripts/kur.ps1:366` ve `scripts/modelleri_indir.ps1:23` model lisans metnini `docs/LISANS_KABUL.txt` dosyasından okuyup kullanıcıya gösteriyor; dosya silindiği için lisans onay adımı çalışmaz. `scripts/hiz_kos3.ps1` `docs/ornek_istem_R0.txt` kullanıyor. Öneri: `LISANS_KABUL.txt` (ve `LISANS_UYARISI.md`) geri alınsın.
- [ ] AÇIK: `llms.txt`, `AGENTS.md`, `AGENTS_HIZLI.md`, betik çıktı metinleri ve `README*` hâlâ silinen `docs/` dosyalarını anıyor. `test_agents_hizli` 2 test hâlâ kırmızı: `llms.txt` ölü bağlantıları ve `AGENTS.md` 32 KiB sınırı (çalışma ağacındaki CRLF yüzünden 32927 bayt; HEAD'de 32736, bu ayrı ve önceden vardı).
- Not: Windows'a özgü testler (PowerShell/cmd) Linux VM'de atlanıyor; bu testlerde yaptığım düzenlemeler Windows'ta çalıştırılmadı. Windows'ta `python -m unittest discover -s tests` çalıştırın.

> **2026-12-20 04:10 NOT:** Kullanıcı isteğiyle yerel `.git` klasörü silindi (yedek alınmadı). Yukarıdaki "git geçmişinden geri al" önerileri artık bu klasörde geçersiz; silinen `docs/` dosyaları yalnızca uzak depodan (GitHub) kurtarılabilir. Yedek de yok: `ARAYUZ_YENILEME_TODO.md` içindeki `scratchpad\yedek_studio` kopyası geçici olabilir.

> **2026-12-20 04:25 (Windows'ta tam test sonrası):** `kur.ps1` lisans metni dosyası yoksa çökmüyor: `modeller.json` içindeki resmî lisans adresini gösteriyor, onayı yine kullanıcıdan istiyor (hiçbir lisans kullanıcı adına kabul edilmez). Kurulum sonu örnek komutu `docs\ornek_istem_R0.txt` yerine kullanıcının kendi `istem_ilk.txt` dosyasını gösteriyor (`AGENTS_HIZLI.md` ve ilgili testler aynı şekilde güncellendi). `llms.txt`'ten silinen `docs/` bağlantıları çıkarıldı. `test_foto_modelleri_backend` `python -I` için `sys.path` ayarı aldı. Windows'ta `discover -s tests`: 423 test, kalan kırıklar yalnız: `AGENTS.md` 32 KiB sınırı (Windows'ta CRLF ile 32927 bayt, önceden vardı) ve canlı GPU testleri (`test_prompt_enhance_live`, `test_series_live`; Stüdyo + Qwen ister, normal koşuda atlanmalı). Not: `scripts/hiz_kos3.ps1` varsayılan istemi hâlâ silinen `docs\ornek_istem_R0.txt`; betik çıktı metinleri silinen `docs\*.md` dosyalarını anabilir.

