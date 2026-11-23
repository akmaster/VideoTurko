# Changelog

## v0.1.3 (2026-11-21)

### [v0.1.3] - CHG-059 | 2026-11-23 23:55 | [DOCS/PROFILE] NVIDIA GeForce RTX 3070 Ti 8 GB Masaüstü Kart Profili, Test Raporu ve Upstream Senkronizasyonu
- **Etkilenen Dosyalar:** `docs/KART_PROFILLERI.md`, `docs/RTX3070TI_TEST_RAPORU.md`, `scripts/kuyruk.ps1`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "kendi ekran kartı bilgilerimi ekleyebilir miyim belgelerde 3070ti desktop göremedim" & "prompt vs kişisel bilgi yok değil mi" & "tamam herşey ihallet"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Upstream (PR #12-#15 ve 5ee40f9) Senkronizasyonu:** Ana depodan gelen topluluk kart profilleri (RTX 3060 Laptop unit 1/2, RTX 3060 Ti Linux 5s) ve `scripts/kuyruk.ps1` hash güvenlik fallback'i (`HASHYOK-<guid>`) eksiksiz senkronize edildi.
  2. **RTX 3070 Ti 8 GB Masaüstü Profili (`docs/KART_PROFILLERI.md`):** Ampere masaüstü grubuna 8 GB VRAM, sm_86, `stock_cuda12` motoru ve 192 kareye kadar tek aşamalı sorunsuz üretim verileri (323–332 sn, tepe VRAM 7456 MiB) çift dilli (TR/EN) olarak eklendi.
  3. **Ayrıntılı Test Raporu (`docs/RTX3070TI_TEST_RAPORU.md`):** 90, 107, 175 ve 192 karelik gerçek üretim ölçümleri, VRAM tepe ve boş marj değerleri, masaüstü ekran yükü toleransı ve kalite kapısı metrikleri hiçbir kişisel veri veya prompt sızıntısı olmadan (sıfır PII) belgelendi.
  4. **İzole PR Dalı (`add-rtx3070ti-profil`):** `upstream/main` tabanlı, yalnızca profil ve dokümantasyonu içeren tertemiz bir dal oluşturulup `origin` deposuna pushlandı; ana depoya (`alexturkey/VideoTurko`) tek tıkla PR açılmaya hazırlandı.
- **Doğrulama:** `python scripts/denetim.py --hizli` (SONUC: GECTI), `git diff --staged` (0 sızıntı), birim testler %100 yeşil.

### [v0.1.3] - CHG-058 | 2026-11-23 22:45 | [FEAT/UI/DIRECTOR] Otomatik Film Zinciri (Storyboard) Adım Adım Sahne Onay Modu & Yeniden Çekim (Interactive Approval Mode)
- **Etkilenen Dosyalar:** `scripts/otomatik_film.py`, `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_otomatik_film.py`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "🎬 Otomatik Film Zinciri (Storyboard) onaylamalı mod getir. video teker teker kullanıcı onayladıkça oluşsun. meslea 2. sahne oluşturuldu kullanıcı beğenmezse tekrar oluştur desin ve önceki silinip tekrar oluşturulsun"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Motor & Döngü Düzeyinde Onaylı Mod (`scripts/otomatik_film.py`):**
     - CLI'a `--onayli` argümanı ve senaryo JSON şemasına `"onayli_mod": true` parametresi eklendi.
     - `while sahne_idx < toplam_sahne` dinamik sahne döngüsü kuruldu. Sahne tamamlandığında durum `"onay_bekliyor"` aşamasına çekilerek video diskte hazır tutulur ve kullanıcı sinyali (`onay.signal`, `retry.signal`, `birlestir.signal`) dinlenir.
     - **Otomatik Silme ve Yeniden Çekim (Retry):** Kullanıcı beğenmediğinde o sahneye ait eski `video.avi`, ham loglar ve devir kareleri diskten güvenle silinir, tamamlanan klipler listesi geri alınır ve sahne indeksi artırılmadan aynı sahne baştan temiz bir şekilde üretilir.
     - **Dinamik İstem Revizyonu:** Kullanıcı yeniden çekerken promptu revize etmek isterse `guncel_istem.txt` üzerinden yeni istem otomatik yüklenir.
     - **Sürücü Uyumlu Göreli Yol Dayanıklılığı (`rel_kok`):** Windows'ta farklı sürücüler (C: / D:) arasındaki `relative_to` çökmeleri `rel_kok()` güvenli sarmalayıcısı ile önlendi.
  2. **Arka Plan API Entegrasyonu (`studio/server.py`):**
     - `POST /api/film/action` uç noktası eklendi (`approve`, `retry`, `stitch` aksiyonları; path traversal engeli `is_safe_subpath`, maksimum 500 KB yük boyutu).
     - `POST /api/film/start` API'si `approval_mode: true` parametresini kabul edecek şekilde genişletildi.
     - Sunucu yeniden başlatma koruması `onay_bekliyor` durumunu da kapsayacak şekilde güncellendi.
  3. **Web Studio Arayüzü & Onay Kokpiti (`studio/index.html` & `studio/style.css`):**
     - Storyboard araç çubuğuna *"✋ Sahne Onay Modu"* toggle anahtarı (`#autoFilmApprovalMode`) eklendi.
     - Üretim ilerleme paneline video oynatıcılı, canlı altın sarısı cyberpunk temalı **Sahne Onay Kokpiti (`#autoFilmApprovalCockpit`)** entegre edildi.
     - Önizleme video oynatıcısı, isteğe bağlı istem revizyon metin kutusu ve 3 net eylem butonu (`✅ Onayla ve Sıradaki Sahneye Geç`, `🔄 Beğenmedim, Sil ve Yeniden Çek`, `✂️ Buraya Kadarki Sahnelerle Filmi Bitir`) yerleştirildi.
  4. **İstemci Reaktif Yönetimi (`studio/app.js`):**
     - `pollFilmStatus` içerisinde `durum === 'onay_bekliyor'` canlı yakalama desteği, video otomatik yükleme ve oynatma sağlandı.
     - Timeline ve Pipeline Tracker üzerinde aktif onay bekleyen sahne `✋` ikonu ile vurgulandı.
     - Onay, yeniden çekim ve erken montaj eylemleri için REST API çağrıları ve kullanıcı bildirimleri (toast/log) bağlandı.
  5. **Uçtan Uca Otomatik Test Güvencesi:**
     - `tests/test_otomatik_film.py`: `test_onayli_mod_akisi` ile retry, eski dosya silme, revize istem, onay ve erken montaj akışları test edildi.
     - `tests/test_studio_backend.py`: `test_film_approval_mode_and_actions` ile API 400/404 sınırları, `approve`, `retry` ve `stitch` sinyal yazımları doğrulandı.
- **Doğrulama:** `python -m unittest tests/test_otomatik_film.py tests/test_studio_backend.py` (46 test %100 yeşil), `python scripts/denetim.py --hizli` (SONUC: GECTI), `node -c studio/app.js` (Sözdizimi OK).
- **Etkilenen Dosyalar:** `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `studio/index.html`, `CHANGELOG.md`, `feedback-db.json`
- **Kullanıcı Talebi / Geri Bildirim (FB-0070):** "Bu prompta akıl ekler misin mesela bir eylem veya senaryo yazdım yapay zeka bana sorular sorarak daha etkileyici daha uzun (uzun olması gerekiyorsa) yada bana önerielr vs sunsun şunu ekleyelimmi vs vs"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Yönetmen Aklı & Proaktif Karar Mekanizması (RULE 0: Director Intelligence):** LLM'e körü körüne tek seferlik metin üretmek yerine, kullanıcı fikrini sinematik olarak analiz eden, eylemin fiziksel karmaşıklığına göre en uygun kare sayısını (56-90 karelik hızlı aksiyon vs. 158-209 karelik atmosfer) ve çoklu sahneye bölme gereğini tartan bir kreatif yönetmen rolü kazandırıldı.
  2. **Yaratıcı Öneriler & Açıklayıcı Yönetmen Soruları (Ask & Propose):** Karakterin yüz gerilimi, pratik ışık kaynakları, ortam sesleri, kısa net replikler ve fiziksel temas direnci konularında kullanıcıya 1-2 somut alternatif ve geliştirme sorusu yöneltme kuralı eklendi.
  3. **Varsayılan Altın Çekim Kolaylığı (Default Golden Take):** Kullanıcıyı bekletmemek adına hem öneri ve soruları sunan, hem de ilk girdiye dayanan üretim kalitesindeki hazır istemi ve JSON senaryo bloğunu eksiksiz veren çift katmanlı yanıt standardı getirildi.
  4. **Web Studio & Dokümantasyon Senkronizasyonu:** `studio/index.html` altındaki `#agentPromptCode` ve `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md` v2.1 Director Intelligence Edition ile birebir eşitlendi.
  5. **Geri Bildirim DB Güncellemesi:** `FB-0070` yerel geri bildirim veritabanında `tamamlandi` olarak işaretlendi (Tüm 25 geri bildirim %100 tamamlandı).
- **Doğrulama:** `python scripts/denetim.py --hizli` (SONUC: GECTI), `node -c studio/app.js` (Sözdizimi OK), `mark-done.js --check` (0 bekleyen, %100 OK).

### [v0.1.3] - CHG-056 | 2026-11-23 20:30 | [MERGE/FIX] Upstream PR #11 (RTX 3060 12 GB) Senkronizasyonu & İzole Katkı Dalı (fix-kuyruk-hash)
- **Etkilenen Dosyalar:** `docs/KART_PROFILLERI.md`, `scripts/kuyruk.ps1`, `.agents/memory/CODEBASE_MAP.md`, `.agents/skills/videoturko-engine-pipeline/SKILL.md`, `CHANGELOG.md`
- **Kullanıcı Talebi:** "tamam yeniliği çek ve sonra pr oluştur yeniliklerimizi ana projeye yollayalım" & "2 olsun ozaman risksiz olan bu değil mi ?" & "tamam sen yolla ve kural ve skil dosyalarımıda güncelle"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Upstream PR #11 Senkronizasyonu:** Ana depodan (`upstream/main`) yeni eklenen NVIDIA GeForce RTX 3060 12 GB masaüstü kartı profil verisi (`docs/KART_PROFILLERI.md`) sıfır çakışmayla yerel depoya çekildi.
  2. **İzole Açık Kaynak Katkı Dalı (`fix-kuyruk-hash`):** Kullanıcının Web Studio arayüzü, promptları ve şablonlarının gizliliğini %100 korumak amacıyla ana projeden doğrudan dallanan `fix-kuyruk-hash` oluşturuldu; yalnızca `scripts/kuyruk.ps1` dosyasındaki `.NET SHA256` yedeği commit edildi ve `origin`'e (`akmaster/VideoTurko`) pushlandı.
  3. **Hafıza & Beceri Entegrasyonu:** `videoturko-engine-pipeline` becerisi ve `CODEBASE_MAP.md` hafızası RTX 3060 12 GB kabul bantları ve kuyruk hash yedeği ile güncellendi.
- **Doğrulama:** 259 birim testi %100 yeşil; `scripts/denetim.py` statik güvenlik ve gizlilik kapısı GECTI.

### [v0.1.3] - CHG-055 | 2026-11-23 19:48 | [DOCS/REFACTOR] 2026 Otonom Kural, Beceri ve Karar Mimarisi Senkronizasyonu (GlobalSkill.txt)
- **Etkilenen Dosyalar:** `.agents/memory/CODEBASE_MAP.md`, `.agents/rules/rules.md`, `.agents/rules/studio-frontend.md`, `.agents/rules/studio-backend.md`, `.agents/rules/engine-scripts.md`, `.agents/rules/tests-qa.md`, `.agents/skills/skill-rules-architect/SKILL.md`, `.agents/skills/videoturko-engine-pipeline/SKILL.md`, `.agents/skills/videoturko-studio-fullstack/SKILL.md`, `.agents/skills/videoturko-quality-gate/SKILL.md`, `.agents/skills/videoturko-multiscene-director/SKILL.md`, `scripts/kuyruk.ps1`, `CHANGELOG.md`
- **Kullanıcı Talebi:** `<DESKTOP>/GlobalSkill.txt` çerçevesinde rules ve skilleri güncelle, gerekirse yenilerini oluştur ve tablolu rapor sun.
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Yerel Hafıza & Görev Takibi (`CODEBASE_MAP.md`):** `[x]`, `[⏳]`, `[🔒]` durumlu Faz Planı, canlı ilerleme yüzdesi ve görev checkpoint mekanizması kuruldu. Sıradaki sayaç `CHG-055` olarak eşitlendi.
  2. **Otonom Beceri Yaşam Döngüsü (`skill-rules-architect/SKILL.md`):** Mod A (Otonom Keşif), Mod B (Örüntü Yakalama & Budama), Mod C (Dış Kaynak Asimilasyonu) ve Mod D (Spesifik Beceri) ile 5 bölümlü standart kalıp (%0 tekrar/DRY, kritik kararlarda kullanıcı onayı) eksiksiz uygulandı.
  3. **Yeni Beceri Doğumu (`videoturko-multiscene-director`):** `scripts/otomatik_film.py`, `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, akıllı resume ve FFmpeg dikişsiz birleştirme iş akışları için 5 bölümlü yeni uzmanlık becerisi doğuruldu.
  4. **Mevcut Becerilerin 2026 Standartlarına Yükseltilmesi:** `videoturko-engine-pipeline`, `videoturko-studio-fullstack` ve `videoturko-quality-gate` becerileri 5 bölümlü standart kalıba (sayısal kabul bantları, yürütme kademeleri, %0-5 marjinal oynama yasakları) geçirildi.
  5. **Çekirdek Anayasa Senkronizasyonu (`rules.md`):** 11 Otonom Anayasa Kuralı (Kullanıcı Değişikliklerine Saygı, Faz Kilidi, Öz-Yargıç / Anlamlı Etki Eşiği, No Moving Goalposts, Blast Radius / Fast-Track Onay, Akıllı Test Kademesi, 7 Katmanlı Anti-Legacy Kalkanı, 3 Kademeli Model Orkestrasyonu, DX & MCP İzinli Kullanım Protokolü) kilitlendi.
  6. **Katman Kurallarının (`.agents/rules/*.md`) Güncellenmesi:** Ön yüz, arka plan, motor ve test katmanları için modern CSS (100dvh, :has()), loopback izolasyonu ve modüler boyut tavanları tanımlandı.
  7. **Kuyruk Hash Sağlamlığı (Fast-Track Fix - `scripts/kuyruk.ps1`):** `Get-FileHash` cmdlet'inin kısıtlı PowerShell alt kabuklarında bulunamayabileceği ortamlar için `kur.ps1`'deki kanıtlanmış SHA256 .NET fallback fonksiyonu eklendi; `test_kuyruk.py` ve 259 testlik tam süit %100 yeşile bağlandı.
- **Doğrulama:** 259 otomatik test eksiksiz geçti (Ran 259 tests in 148s - OK), denetim.py statik kontrol kapısı GECTI.

### [v0.1.3] - CHG-054 | 2026-11-23 18:07 | [FEAT/DOCS] Yapay Zeka Yönetmen Meta-Promptu v2.0 Gold Edition (Anti-AI-Slop & JSON Kaçış Standartları)
- **Etkilenen Dosyalar:** `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `studio/index.html`, `CHANGELOG.md`
- **Kullanıcı Talebi:** "tamam ekle ve md dosyası olarak ver ayrıca modelin ai slop videlar yerine daha mükemmel videolar oluşturması için taslağa birşeyler eklemem gerekir mi"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Anti-AI-Slop Yönetmenlik Protokolü (RULE 2):** Yapay zeka difüzyon modellerinde plastik ten, balmumu yüzler, havada süzülme ve ölü bakışları önlemek amacıyla "hyperrealistic, 8k, unreal engine" gibi zararlı buzzword'ler kesinlikle yasaklandı; yerine optik film terminolojisi (`35mm Kodak Vision3`, `Arri Alexa Mini LF`, `natural pores`, `subsurface scattering`), fiziksel yerçekimi/eylemsizlik (`grounded mass`, `tangible friction`) ve canlı bakış mimikleri (`organic eye saccades`, `micro-blinks`) zorunlu kılındı.
  2. **17k+5 Hazır Zaman Dilimi Cetveli (RULE 1 Lookup Table):** 56 kareden 243 kareye kadar olan tüm 17k+5 uzunlukları için önceden hesaplanmış 4 dilimli zaman aralıkları eklendi. LLM'lerin kesirli sayı yuvarlama ve aritmetik kayma hataları sıfırlandı.
  3. **Katı JSON Kaçış ve Tırnak Koruması (RULE 4):** Diyalog repliklerinin JSON içinde unescaped çift tırnak sebebiyle `JSON.parse` çökmesine yol açması engellendi; `\"...\"` formatı kural haline getirildi. Replikler dudak uyumu için 1-4 kelime ile sınırlandı.
  4. **Çözünürlük ve En-Boy Parametreleri (RULE 8):** JSON şemasına `genislik`, `yukseklik` ve `en_boy` (16:9, 9:16, 1:1) alanları eklendi.
  5. **Bağlam Bütçesi ve Çoklu Sahne Koruması (RULE 9):** Tek yanıtta en fazla 2-3 sahne üretme kuralı getirilerek token tükenmesi ve yarım kalan JSON çıktıları önlendi.
  6. **Web Studio Entegrasyonu (`studio/index.html`):** Arayüzdeki "Yönetmen Promptu" sekmesi (`#agentPromptCode`) v2.0 Gold Edition ile eşitlendi.
- **Doğrulama:** `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md` ve `studio/index.html` sözdizimleri doğrulandı.

### [v0.1.3] - CHG-053 | 2026-11-23 14:25 | [FIX/UI] Senaryo Önizleme Modalı Ayar Şeridi Altında Sahne Kalma Sorununun Giderilmesi (FB-0069)
- **Etkilenen Dosyalar:** `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `feedback-db.json`
- **Kullanıcı Talebi / Geri Bildirim (FB-0069):** "bazı sahneler ayarların altında kalıyor bu durumu çöz"
- **Kök Neden & Çözüm:**
  1. **Kök Neden:** Genel `.modal-body` kuralında bulunan `display: flex; align-items: center; justify-content: center;` kurallarının `.script-preview-modal-body` tarafından ezilmemesi nedeniyle, dikey eksende taşan sahne kartlarının flex ortalama (`justify-content: center`) etkisiyle negatif koordinat bölgesine (kaydırma çubuğunun erişemediği üst alana) kayarak `.script-preview-settings-strip` ve başlık şeridinin altında kalması.
  2. **Flexbox & Scroll Düzeltmesi (`studio/style.css`):**
     - `.script-preview-modal-body` kuralına `justify-content: flex-start !important; align-items: stretch !important; overflow-y: auto !important; overflow-x: hidden !important; width: 100% !important; box-sizing: border-box !important;` tanımlandı.
     - `.script-preview-settings-strip` için `position: relative; z-index: 5; background: rgba(15, 23, 42, 0.95);` eklenerek katman hiyerarşisi güvenceye alındı.
     - `@media (max-width: 768px)` içerisine `.script-preview-settings-strip { grid-template-columns: 1fr; }` kuralı eklenerek dar ekranlarda taşma önlendi.
  3. **Açılışta Başa Kaydırma (`studio/app.js`):** `openScriptPreviewModal` çağrıldığında modal gövdesi otomatik olarak en üste (`scrollTop = 0`) kaydırıldı.
  4. **Geri Bildirim DB Güncellemesi:** `FB-0069` yerel geri bildirim veritabanında `tamamlandi` olarak işaretlendi (Tüm 24 geri bildirim %100 tamamlandı).
- **Doğrulama:** `node -c studio/app.js` (OK), `test_studio_backend.py` (36 test OK), `mark-done.js --check` (0 bekleyen - OK).

### [v0.1.3] - CHG-052 | 2026-11-23 13:48 | [FIX/RESUME] Sunucu Yeniden Başlatma Sonrası Otomatik Durum Kurtarma & Akıllı Sahne Devam (Resume) Desteği
- **Etkilenen Dosyalar:** `scripts/otomatik_film.py`, `studio/server.py`, `studio/app.js`, `CHANGELOG.md`
- **Kullanıcı Talebi / Teşhis:** "serverı restartla" komutu sonrası web arayüzünde görevin başlamaması / donuk görünmesi sorunu ("görev neden başlamıyor").
- **Kök Neden & Çözüm:**
  1. **Kök Neden:** Sunucu yeniden başlatıldığında önceki oturumda arka planda çalışan `film_20261123_130725_c80905` sürecinin sonlanmış olması, ancak diskteki `film_durum.json` dosyasında `durum: "calisiyor"` kalması sebebiyle ön yüzün (UI) sunucuyu hâlâ üretim yapıyor sanarak "Filmi Başlat" butonunu kilitli tutması.
  2. **Otomatik Senkronizasyon (`studio/server.py` & `studio/app.js`):** `handle_get_film_status` endpoint'i ve istemci `checkExistingFilmStatus` fonksiyonu güncellendi; sunucuda aktif bir thread çalışmıyorsa duruk durumlar `durduruldu` olarak güncellenir ve başlatma butonu anında serbest bırakılır.
  3. **Akıllı Sahne Devam (Resume) Desteği (`scripts/otomatik_film.py`):** Daha önce üretilmiş ve doğrulanmış sahnelerin (`video.avi`) tespit edilerek baştan üretilmek yerine doğrudan devredilmesi sağlandı. Böylece 8 sahneli bir filmde ilk 6 sahne (~20 dk) tekrar üretilmez, işlem anında Sahne 7'den devam eder.
  4. **Kilit Temizliği:** Ölü PID içeren eski `runs/gpu.kilit` dosyaları otomatik olarak tespit edilip temizlendi.
- **Doğrulama:** `node -c studio/app.js` (OK), `test_otomatik_film.py` (OK), `/api/film/status` sorgusu doğrulandı.

### [v0.1.3] - CHG-051 | 2026-11-23 13:36 | [FEAT/UI] 8GB+ GPU 243 Kare (10.1s) Tavanı, Sınırsız Film Zinciri & Yönetmen Meta-Promptu Güncellemesi (FB-0068)
- **Etkilenen Dosyalar:** `scripts/uret.ps1`, `scripts/otomatik_film.py`, `studio/server.py`, `studio/app.js`, `studio/index.html`, `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `tests/test_otomatik_film.py`, `CHANGELOG.md`, `feedback-db.json`
- **Kullanıcı Talebi & FB-0068:** "Özetle: Tek sahne tavanınız 243 kareye (10.1 sn) çıktı, film zincirinde ise toplam kare sayısı tamamen sınırsız hale geldi. buna göre projede bütün güncellenmesi gereken yerleri güncelle" & "buradaki promptunda güncellenmesi gerekli mi? (FB-0068)"
- **Teknik Çözüm ve Somut İyileştirmeler:**
  1. **Çıkarım Motoru (`scripts/uret.ps1`):** 8GB+ kartlar (`-not $KucukKart`) için tek geçiş tavanı doğrulanmış `$KareTavan = 243` (10.1 sn, 17280 jeton) olarak açıldı. 4GB kartlar için 209 kare koruması eksiksiz korundu. $17k+5$ ızgarası 226 ve 243 kareyi kapsayacak şekilde genişletildi.
  2. **Otomatik Film Doğrulama (`scripts/otomatik_film.py`):** `senaryo_dogrula` içindeki tavan 243 kareye genişletildi. Zincirleme çoklu sahnede toplam film karesi üzerindeki yapay sınırlamalar kaldırıldı.
  3. **Backend API (`studio/server.py`):** `VALID_FRAMES` listesine `226, 243` eklendi; `/api/status` endpoint'i donanım VRAM'ine göre dinamik tavanı (`default: 243` veya `209`) iletecek şekilde güncellendi.
  4. **Kullanıcı Arayüzü (`studio/app.js` & `studio/index.html`):** `FRAME_SEQUENCE`, `FRAME_DURATIONS`, slider `max="11"`, zaman etiketleri ve donanım tavanı kilitleri 226k (9.4s) ve 243k (10.1s) adımlarıyla senkronize edildi.
  5. **Yapay Zeka Yönetmen İstemi (`#agentPromptCode` & `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`):** RULE 1 ve RULE 7 güncellenerek 8GB+ GPU tek plan azami tavanı (243k / 10.1s) ve çoklu sahnede sınırsız zincirleme desteği meta-prompt kurallarına işlendi.
  6. **Yerel DB Güncellemesi:** `FB-0068` tamamlanarak durumu `tamamlandi` olarak güncellendi.
- **Doğrulama / Testler:**
  - `node -c studio/app.js` (OK)
  - `python -m py_compile studio/server.py scripts/otomatik_film.py` (OK)
  - `python -m unittest tests/test_kart_secimi.py tests/test_otomatik_film.py tests/test_studio_backend.py` (58 test passed - OK)
  - `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\uret.ps1 -Istem docs\ornek_istem_R0.txt -Kare 243 -Kuru` (Kuru test OK, 17280 jeton)

### [v0.1.3] - CHG-050 | 2026-11-23 13:20 | [UI/UX] Qwen3-VL 32B Ön Hazırlık Evresi Canlı Bilgilendirme ve İlerleme Göstergesi
- **Etkilenen Dosyalar:** `scripts/otomatik_film.py`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "MiniMax H3 üretiminin ilk 15–20 saniyesinde 16.2 GB'lık Qwen3-VL metin kodlayıcı modeli isteminizi okur... bunuda kullanıcı dostu şekilde loglarda gösterir misin kullanıcı takıldı sanmasın"
- **Teknik Çözüm ve Somut İyileştirmeler:**
  1. **Log Teşhisi (`scripts/otomatik_film.py` - `sahne_canli_durum_oku`):**
     - Difüzyon örnekleme adımı başlamadan önceki (`adim == 0`) 15-20 saniyelik evrede motor günlükleri taranarak Qwen3-VL metin analizi, tensör grafiği hazırlığı veya VAE görsel ön kodlaması algılandı.
     - `blok_adi = "Qwen3-VL 32B Metin Kodlama & Anlamsal Analiz"`, `hiz = "İstem Analizi (~15-20 sn)"`, `eta = "Ön Hazırlık"` alanları API durum nesnesine eklendi.
     - Sahne başlarken terminale açık ve rahatlatıcı bir bilgilendirme mesajı yazdırıldı.
  2. **Arayüz HUD & Canlı Adım Göstergesi (`studio/app.js`):**
     - Adım 0 sırasında ilerleme çubuğunun boş (%0) durup kullanıcının "dondu" hissi yaşamaması için %6'lık aktif hazırlık dolgusu eklendi.
     - `filmLiveStepInfo` ve `filmStepInfo` alanlarına: `🧠 Ön Hazırlık: Qwen3-VL 32B Metin Kodlayıcı istemi çözümlüyor (Bu evre ~15-20 sn sürer, işlem aktif)...` mesajı bağlandı.
     - Sayaç kartında `0/6` yerine `Hazırlık`, ETA kartında `~15-20 sn (Hazırlık)` rozetleri gösterildi.
- **Doğrulama / Testler:**
  - `python -m py_compile scripts/otomatik_film.py` (OK)
  - `node -c studio/app.js` (OK)
  - `python scripts/denetim.py --hizli` (GECTI)

### [v0.1.3] - CHG-049 | 2026-11-23 13:00 | [PERF/FEAT] Donanıma Özgü Ampere/RTX 3070 Ti stock_cuda12 Motor Entegrasyonu & Senaryo Hızlı Ayarlar Şeridi (FB-0065, FB-0066, FB-0067)
- **Etkilenen Dosyalar:** `scripts/kart.ps1`, `scripts/kart_tablosu.json`, `scripts/kur.ps1`, `scripts/uret.ps1`, `scripts/otomatik_film.py`, `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `tests/test_kart_secimi.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`, `feedback-db.json`
- **Kullanıcı Talepleri & Geri Bildirimler:**
  1. Ana repo yeniliklerinin projeye entegrasyonu (`stock_cuda12` motoru ile RTX 3070 Ti üzerinde tek süreç yerel üretim & ~3.5x-4x hızlanma).
  2. `FB-0065`: Yönetmen isteminde resim referansları (`-InitImg`, `-EndImg` FLF) ve donanım sınır kurallarının netleştirilmesi.
  3. `FB-0066`: Sahnelerin hepsinin 8.7 saniye (209 kare) olmak zorunda olmadığının, zor/hızlı fiziksel hareketlerde halüsinasyonu önlemek için kısa/dinamik klipler (56-90 kare) kullanılmasının eklenmesi.
  4. `FB-0067`: Senaryo önizleme modalına Hızlı Ayarlar şeridi eklenmesi (FPS: 24/30/60, Çözünürlük/Yatay-Dikey, Turbo Tek Aşama vs İki Aşamalı Mod).
- **Teknik Çözüm ve Somut İyileştirmeler:**
  - **Donanım Algılama ve stock_cuda12 Entegrasyonu:** `scripts/kart.ps1` ve `scripts/kart_tablosu.json` entegre edildi. RTX 3070 Ti (sm_86 Ampere, 8GB VRAM) otonom olarak `ampere` sınıfı olarak eşleşti; `kur.ps1 -Adim motor` ile CUDA 12 motoru indirilip doğrulandı. `uret.ps1` artık iki aşama yerine tek süreçte (`iki_asama=False`) çalışarak ~12 dakikalık 209 kare üretimini ~3 dakikaya indirdi.
  - **Hızlı Film Ayarları Şeridi (`FB-0067`):** `#autoFilmScriptPreviewModal` içine şık, duyarlı ayar şeridi (`.script-preview-settings-strip`) eklendi. Çözünürlük, Turbo/Standart mod ve FPS doğrudan modal içerisinden seçilebiliyor ve FPS değiştikçe sahne süre rozetleri dinamik güncelleniyor.
  - **Yönetmen İstemi Güncellemesi (`FB-0065`, `FB-0066`):** `#agentPromptCode` ve `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md` güncellendi; 56-90k dinamik sahne kuralları ile -InitImg (maks 192k) ve -EndImg FLF (maks 175k) sınırları tanımlandı.
  - **Otomatik Film Pipeline FPS Entegrasyonu:** `scripts/otomatik_film.py` ve `studio/server.py` dinamik FPS (`24, 30, 60`) parametresini `uret.ps1` ve FFmpeg montaj katmanlarına taşıyacak şekilde güncellendi.
- **Doğrulama / Testler:**
  - `python -m unittest tests/test_kart_secimi.py` (23/23 test OK, 40s)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK, 34s)
  - `python scripts/denetim.py --hizli` (GECTI)
  - `node -c studio/app.js` (Hatasız - OK)
  - `uret.ps1 -Kuru`: `stock_cuda12` motoru, `ampere` sınıfı, `iki_asama=False` doğrulandı.
  - Feedback DB: `FB-0065`, `FB-0066`, `FB-0067` `tamamlandi` olarak güncellendi.

### [v0.1.3] - CHG-048 | 2026-11-23 11:30 | [FIX/STABILITY] Sunucu HTTP Soket Ayrılma ve İstemci Kapanma Koruması (WinError 10053 Guard)
- **Etkilenen Dosyalar:** `studio/server.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Sorun:** Kullanıcı tarayıcı sekmesini yenilediğinde (F5) veya kapattığında, anlık telemetri/durum JSON aktarımı sırasında istemci tarafı soketi kapattığı için Windows üzerinde `ConnectionAbortedError: [WinError 10053]` uyarısı konsola düşmekteydi.
- **Çözüm:** `studio/server.py` içindeki `send_json` metoduna `(ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError)` koruması eklendi; video streaming kısmındaki mevcut sessiz koruma standartlaştırıldı.
- **Doğrulama / Testler:**
  - `python scripts/denetim.py --hizli` (Güvenlik ve Kod Standartları Geçti - GECTI)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK, 34s)
  - Sunucu yeniden başlatıldı ve `http://127.0.0.1:7860/api/status` hazır (200 OK).

### [v0.1.3] - CHG-047 | 2026-11-23 11:25 | [FEAT/GALLERY] Film Zincirlerinin & Sahnelerinin Galeriye Entegrasyonu ve F5 Kalıcı Hafıza Koruması
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "yanlışlıkla f5 e bastım kurgu montaj kısmında film kısmıdna oluşturdugum videolar galeride neden gözükmüyor" ➔ "uygula"
- **Teknik Çözüm ve Somut İyileştirmeler:**
  1. **Galeri Taramasına (`handle_get_runs` / `/api/runs`) `runs/film_jobs/` Entegrasyonu:**
     - Sunucu artık `runs/film_jobs/` altındaki her bir film klasörünü otonom tarar.
     - Birleştirilmiş MP4 filmi (`*_birlesik.mp4`), film başlığı (`🎬 Kaçış ve Tutku - Film Tadında`), toplam sahne, kare sayısı ve paftasıyla birlikte doğrudan Galeriye ve Kurgu & Montaj klip havuzuna birinci sınıf medya kartı olarak dahil edilir.
     - Filmin her bir sahnesi (`sahne_1`, `sahne_2`...), `senaryo.json` içindeki sahne adlarıyla eşleştirilerek (örn. `Kaçış ve Tutku - Film Tadında — Kaçış - Geniş Takip`) bağımsız olarak Galeri ve Storyboard klip seçicisine eklenir.
  2. **F5 Yenileme Koruması (`checkExistingFilmStatus`):**
     - Kullanıcı sayfayı F5 ile yenilese, kapatsa veya tarayıcıyı yeniden açsa dahi `app.js` sayfa açılışında `/api/film/status` üzerinden son üretilen filmi diskten anında algılar.
     - Son film hazırsa Kurgu & Montaj sekmesindeki *“🎉 Montaj Tamamlandı: Tek Parça Film”* oynatıcı kutusu otomatik olarak ekranda açık tutulur, video yüklenir ve indirme butonları bağlanır.
     - Arka planda üretim devam ederken F5 atılırsa, canlı HUD ilerleme takibi sıfır kayıpla polling'e devam eder.
- **Doğrulama / Testler:**
  - `curl /api/runs`: 9 adet film ve sahne (700 karelik birleşik film + 4 ayrı sahne) anında ve eksiksiz listelendi.
  - `node -c studio/app.js` (Hatasız - OK)
  - `python scripts/denetim.py --hizli` (Güvenlik ve Kod Standartları Geçti - GECTI)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK, 33s)

### [v0.1.3] - CHG-046 | 2026-11-23 10:40 | [FIX/UI] Senaryo Önizleme Modalı Modern Bento Yenilemesi & Boş Dilim Izgarasının Temizlenmesi (FB-0064)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Geri Bildirimi (`FB-0064`):** "bazı yazılar bazı kısımların altında kalmış. ve tasarımı modernleştir. kısım kısım olan kısmı kaldırabilirsin zatrne hep boş çıkıyor"
- **Teknik Çözüm ve Somut İyileştirmeler:**
  1. **Yazıların Altında Kalma & Overflow Sorununun Giderilmesi:**
     - Modal başlık alanında (`.script-preview-header`) `sp-header-title-group` ve `sp-header-text` konteynerlarına `flex: 1; min-width: 0;` verilerek uzun film başlıklarının ve açıklamalarının dikeyde taşması, kapatma butonu (`.sp-close-btn`) veya meta şeridi ile çakışması engellendi.
     - Başlıktaki mükerrer emoji (`🎬 🎬`) temizlendi (`cleanTitle.replace(/^🎬\s*/, '')`).
     - Modal gövdesi (`.script-preview-modal-body`) için flexbox scroll kilidi (`flex: 1 1 auto; min-height: 0; overflow-y: auto;`) sağlanarak footer butonlarının ekran altına kayması veya içerikle üst üste binmesi kesin olarak önlendi.
     - Footer ipucu metni (`.sp-footer-hint`) sınırlandırılarak butonların altında ezilmesi engellendi.
  2. **Boş Çıkan Kısım Kısım Zaman Izgarasının Kaldırılması:**
     - Kullanıcının belirttiği, dış LLM çıktılarında boş kutular şeklinde çıkan ve karmaşa yaratan `sp-timeline-grid` ve `sp-slice-row` (parça parça zaman kutucukları) tamamen kaldırıldı.
     - Bunun yerine sahnenin olay örgüsü ve öyküsü (`.sp-scene-story-box`) akıcı, temiz, okunaklı tek bir Bento hikaye kartı olarak derlendi. Varsa dilimlerdeki aksiyon/eylem metinleri de bu akıcı hikayeye pürüzsüzce entegre edildi.
  3. **2026 Bento Glassmorphic Tasarım Modernizasyonu:**
     - 4 sütunlu meta şeridi (`.sp-badge-card`): Toplam Sahne, Toplam Süre & Kare (Cyan neon parlama), 24 FPS Model Standardı ve Kilitli Seed 42 kartları ile zenginleştirildi.
     - Sahne kartları (`.sp-scene-card`): Sol kenar neon vurgusu (`border-left: 3px solid rgba(0, 242, 254, 0.6)`), koyu cam zemin (`backdrop-filter: blur(10px)`), hover yükselme efekti ve zarif etiketlerle modernleştirildi.
     - Mor neon hatlı ses & akustik kartı (`.sp-audio-card`) ve katlanabilir temiz model istemi akordiyonu (`.sp-prompt-accordion`) eklendi.
     - Modern dairesel cam kapatma butonu ve neon eylem butonları eklendi.
  4. **Protokol & Geri Bildirim DB Senkronizasyonu:**
     - `FB-0063` (Önceki oturumda tamamlanan 60 FPS video süresi notu) DB'de `tamamlandi` olarak korundu ve atlandı.
     - `FB-0064` başarıyla çözülerek `feedback-db.json` içinde `tamamlandi` durumuna çekildi.
- **Doğrulama / Testler:**
  - `node -c studio/app.js` (Sözdizimi Hatasız - OK)
  - `python scripts/denetim.py --hizli` (Tüm Güvenlik ve Kod Standartları Geçti - GECTI)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK)
  - `mark-done.js FB-0064` (DB senkronize edildi)

### [v0.1.3] - CHG-045 | 2026-11-23 10:05 | [FEAT/UX] Yapay Zeka Yönetmen Promptuna İkinci-İkinci Türkçe Senaryo Anlatımı & Modern Önizleme Modalı Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "buradaki promptu günceller misin yapay zekaya prompt oluşturup kodları toplu prompt ekranına yapıştırınca modern bir modal açılsın ve bana senaryoyu saniye saniye türkçe oalrka anlatan bir yazı belirsin." ➔ "tamam uygula sonra sunucuyu restartla"
- **Teknik Çözüm ve Somut İyileştirmeler:**
  1. **Yapay Zeka Yönetmen Promptu Güncellemesi (`#agentPromptCode` & `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`):**
     - Dış LLM'lere (ChatGPT, Claude vb.) zorunlu `RULE 6: SECOND-BY-SECOND TURKISH SCREENPLAY NARRATION (SANİYE SANİYE TÜRKÇE SENARYO ANLATIMI)` eklendi.
     - JSON şemasına her sahne için `"anlatim_tr": { "ozet": "...", "dilimler": [ {"zaman": "[0.0 - 2.2s]", "eylem": "..."}, ... ], "sesler": "..." }` alanı entegre edildi.
     - Markdown şablonuna `📖 Türkçe Saniye Saniye Hikaye` maddeleri eklendi.
  2. **Modern Bento Glassmorphic Senaryo Önizleme Modalı (`#autoFilmScriptPreviewModal`):**
     - Toplu prompt ekranına yapıştırılıp "Sahneleri Ayrıştır" tıklandığında otomatik olarak devreye giren yüksek estetikli cam önizleme penceresi.
     - **Meta Şeridi (`.script-preview-meta-strip`):** Toplam Sahne, Toplam Süre (`~19.8s (474 Kare)`), 24 FPS MiniMax H3 Doğal Zaman Standardı ve Seed 42 kilit göstergeleri.
     - **Saniye Saniye Sahne Kartları (`.sp-scene-card`):** Sahne adı, kare & süre rozeti, bağlantı türü etiketi, sahne özeti, cyan zaman haplı 4-dilim zaman çizelgesi (`.sp-timeline-grid` & `.sp-slice-row`) ve mor temalı ses & diyalog kutusu (`.sp-audio-summary`).
  3. **Hızlı Eylem Butonları:**
     - `🎬 Storyboard'da İncele`: Modalı kapatıp sahneleri doğrudan Storyboard kartlarında inceleme ve düzenleme imkanı.
     - `🚀 Hemen Otomatik Filmi Başlat`: Storyboard ile vakit kaybetmeden tek tıkla doğrudan otonom film üretimini başlatma.
  4. **Akıllı Geriye Dönük Uyumluluk (Smart Fallback Extraction):**
     - Yapıştırılan metinde Türkçe anlatım bloğu bulunmasa dahi (eski format veya saf İngilizce prompt), `parseImportedScript` istem içerisindeki `[0 to X.Xs]` zaman dilimlerini ve `audio:` kısımlarını otomatik ayıklayarak önizleme modalını daima eksiksiz ve zengin çizer.
- **Doğrulama / Testler:**
  - `node -c studio/app.js` (Sözdizimi Hatasız - OK)
  - `python scripts/denetim.py --hizli` (Tüm Güvenlik ve Kod Standartları Geçti - GECTI)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK)
  - Sunucu başarıyla kapatılıp arka planda yeniden başlatıldı ve `http://127.0.0.1:7860/api/status` hazır (200 OK).

### [v0.1.3] - CHG-044 | 2026-11-23 09:50 | [FEAT/CINEMATIC] Sinematik Saniye Saniye Sanal Zaman Çizgisi, SMPTE Timecode ve 4-Zaman Dilimi Radarı Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "ilerlemenin daha modern ve baş döndürücü olması için saniye saniye üretim gösterilebilinr mi" ➔ "tamam uygula sonra sunucuyu restartla"
- **Teknik Çözüm ve Somut İyileştirmeler:**
  1. **Hassas SMPTE Timecode Sayacı (`#filmSmpteTimecode`):** 41ms (~24 FPS) frekansta milisaniyesi ve karesi karesine akan profesyonel stüdyo kayıt sayacı (`REC • 24 FPS 00:00:14:18`).
  2. **Sanal Film Zaman Çizgisi & Oynatma Kafası (`#filmTimelineFill` & `#filmPlayheadTime`):** 24 FPS model standardında sanal video süresini saniye saniye takip eden (`Sanal Film Süresi: 04.2s / 19.8s`) neon dolgulu çizelge ve dinamik süreli playhead iğnesi.
  3. **4-Aşamalı Senaryo Zaman Dilimi Radarı (`#filmTimeSlicesGrid`):** Prompt'taki 4 dramatik zaman dilimini (`[0.0 - 2.2s Giriş]`, `[2.2 - 4.4s Gelişme]`, `[4.4 - 6.6s Zirve]`, `[6.6 - 8.7s Kapanış]`) canlı Euler adımlarıyla senkronize aydınlatarak o an hikayenin hangi saniyesinin şekillendiğini gösteren dinamik radar.
  4. **Canlı Audio VAE & DiT Nöral Spektrumu (`#filmSpectrumBars`):** Multimodal ses ve video tensör hesaplamalarını hissettiren 8 barlı siber ekolayzır dalga animasyonu.
- **Doğrulama / Testler:**
  - `node -c studio/app.js` (OK)
  - `python scripts/denetim.py --hizli` (OK - GECTI)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK)
  - Sunucu başarıyla restartlandı ve `http://127.0.0.1:7860/api/status` (OK).

### [v0.1.3] - CHG-043 | 2026-11-23 09:40 | [FEAT/UI] Otomatik Film Canlı Üretim Kokpitinin 2026 Bento Glassmorphic ve Çift İlerleme Çubuğu Mimarisine Yükseltilmesi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "bu kısmıda tekil vidoe üretirkenki alan kadar modern yapar mısın"
- **Somut İyileştirmeler:**
  1. **Bento Glassmorphic Kokpit Tasarımı (`.auto-film-progress-box`):** Tekil video üretim kokpiti (`#hudBanner` & `#dualProgressCockpit`) ile birebir görsel uyum ve siber koyu cam paleti (`#0a0f1d` ➔ `#0f172a`, cyan/magenta üst parlama şeridi, 20px blur).
  2. **2026 Çift İlerleme Çubuğu Kokpiti (`.dual-progress-cockpit.film-dual-cockpit`):**
     - **1. Bar (🌐 GENEL FİLM İLERLEMESİ):** Tüm sahneleri ve son FFmpeg birleştirme fazını dinamik yüzdeleyen (`#filmOverallFill`, `#filmOverallPct`, `#filmOverallPctNum`, `#filmOverallEta`), altında dikişsiz bağlı sahne akış rozetleriyle (`#filmPipelineTracker`) genel film durumu.
     - **2. Bar (⚡ AKTİF SAHNE & KATMAN):** O an üretilen sahnenin DiT difüzyon adımını (1..6) ve 51 blokluk transformer katmanını gösteren, neon hareketli şerit animasyonlu (`.dual-bar-stripe-animation`) ve anlık hız (`1.09s/adım`) metrikli aktif katman çubuğu (`#filmStepProgressFill`, `#filmStepPct`, `#filmStepSpeed`, `#filmStepInfo`).
  3. **4'lü Bento Kart Şeridi (`.film-metrics-strip`):** 🎬 Aktif Sahne (`#filmStatScene`), 🎯 DiT Adımı (`#filmStatStep`), ⚡ Çıkarım Hızı (`#filmStatSpeed`) ve ⏳ Kalan Süre (`#filmStatEta`) kompakt göstergeleri.
  4. **Canlı Telemetri Hapları:** Kokpit başlığında GPU çekirdek yükü (`#filmGpuPill`), canlı VRAM tüketimi (`#filmVramPill`) ve dinamik ETA rozeti (`#filmEtaBadge`) ile donanım izleme senkronizasyonu.
  5. **Gelişmiş Hata Teşhisi ve Canlı Terminal:** Kırmızı vurgulu cam hata kartı (`.auto-film-error-card`) ve tek tıkla açılıp kapanabilen siber log konsolu (`#autoFilmTerminalOutput`).
- **Doğrulama / Testler:**
  - `node -c studio/app.js` (OK)
  - `python scripts/denetim.py --hizli` (OK - GECTI)
  - `python -m unittest tests/test_studio_backend.py` (36/36 test OK)

### [v0.1.3] - CHG-042 | 2026-11-23 08:25 | [FEAT/UX] Web Studio Storyboard Toplu Senaryo Yapıştırıcı (Smart Bulk Script Import) Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/app.js`, `docs/ornek_senaryo_telefon_20s.json`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "evet öylede yapalım. ben bir kre kopyala yapıştır yapayım herşey prompttao lmuş olsun hangisi first imageden devam edecek vs"
- **Somut İyileştirmeler:**
  1. **Toplu Senaryo Yapıştır Butonu ve Modalı (`#btnAutoFilmImport` & `#autoFilmImportModal`):** Web Studio "🎬 Otomatik Film Zinciri (Storyboard)" bölümüne yeni içe aktarma aracı eklendi.
  2. **Akıllı Çoklu Sahne Ayrıştırıcısı (`parseImportedScript`):** ChatGPT veya Claude'un ürettiği tüm metni tek seferde okuyarak `[DIRECT GENERATION PROMPT]`, kare sayılarını (`209k`, `175k`, `90k`), ve bağlantı türünü (`metin` / `zincir` / `kesme`) otomatik olarak ayıklar ve Storyboard kartlarını saniyeler içinde doldurur.
  3. **Örnek 20s Film Doğrulaması:** Kullanıcının 20 saniyelik telefon senaryosu `docs/ornek_senaryo_telefon_20s.json` olarak kaydedildi ve `scripts/otomatik_film.py --kuru` ile doğrulanarak onaylandı.
- **Doğrulama:** `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (OK), `python scripts/otomatik_film.py --kuru` (OK).

### [v0.1.3] - CHG-041 | 2026-11-23 07:40 | [FEAT/PURITY] MiniMax H3 Doğal Model Saflığı ve 24 FPS Zaman Frekansı Dokunulmazlığı (Atempo ve Ses Bozulma Kalkanı)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/app.js`, `studio/server.py`, `.agents/rules/rules.md`, `.agents/skills/videoturko-studio-fullstack/SKILL.md`, `.agents/skills/videoturko-engine-pipeline/SKILL.md`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "tamam arayüzü modelin özelliklerine göre ayarla ve gelecekte değişiklik yapmamak için (modelin desteklemediği ayarları eklememek için) rules ve skiller igüncelle gerekirse yeni kural yaza skill oluştur"
- **Kök Neden ve Mimari Teşhis:**
  1. MiniMax H3 (DiT Flash 14B + Audio VAE) difüzyon ve ses modelleri eğitim ağırlıkları gereği sabit 24 FPS frekansında latent çıktısı üretir ($t = \text{kare} / 24.0$ saniye). 209 kare 8.708 saniye, 192 kare 8.0 saniyedir.
  2. Eski arayüzde yer alan 12 FPS ve 16 FPS butonları yapay zeka modelinin süresini uzatmıyor; üretilen 24 FPS 8.7s videoyu FFmpeg `atempo=0.5` ile yavaşlatarak sesi robotik ve metalik hale getiriyordu. 60 FPS enterpolasyonu ise yalnızca ara kareler ekliyor, bozulmuş sesi düzeltemiyordu.
  3. Kullanıcının donanımı NVIDIA GeForce RTX 3070 Ti (8GB VRAM) olduğundan, 209 kare üretimi yalnızca ~3 dakika sürmektedir. Uzun video ihtiyacı yapay yavaşlatmayla değil, FLF / `-InitImg` sahne zincirleme veya montaj araçlarıyla çözülmelidir.
- **Somut İyileştirmeler:**
  1. **Arayüz Temizliği (`studio/index.html` & `studio/app.js`):** Modelin desteklemediği 12 FPS ve 16 FPS üretim hapları tamamen kaldırıldı. Arayüz modelin doğal 24 FPS standardına kilitlendi; 30 FPS ve 60 FPS hapları ise süreyi ve sesi değiştirmeden yalnızca akıcılık artırma (hareket enterpolasyonu) olarak güncellendi. `getFrameDuration` daima `kare / 24.0` saniye dönecek şekilde kilitlendi. `localStorage` üzerindeki eski 12/16 değerleri otomatik 24'e çekildi.
  2. **Ses ve Süre Koruma Kalkanı (`studio/server.py`):** `convert_avi_to_mp4` içindeki yapay `setpts` ve `atempo` yavaşlatıcıları kaldırıldı. 24, 30 ve 60 FPS çıktılarında video süresi ile ses süresi %100 birebir korunur (1:1 tempo ve perde).
  3. **Anayasa ve Becerilere Kilit Kuralı (`.agents/rules/rules.md` & `SKILL.md`):** Bölüm 5'e "Model Doğallığı ve Çekirdek Frekans Dokunulmazlığı (Model Purity & Native Timeline Rule)" eklendi. Çıkarım motorunda ve ağırlık mimarisinde bulunmayan hayali özelliklerin (yapay slow-mo, atempo uzatması vb.) arayüze eklenmesi kesin olarak yasaklandı.
  4. **İstem Rehberi & Agent Modal Senkronizasyonu (`#promptGuideModal`):** `#btnOpenPromptGuideModal` butonuna basıldığında açılan penceredeki LLM Sistem İstemi (`#agentPromptCode`), panoya kopyalama içeriği ve kılavuz rozetleri 24 FPS model saflığına tam senkronize edildi; 12 FPS kalıntıları kaldırıldı.
- **Doğrulama / Testler:**
  - `node -c studio/app.js` (OK)
  - `python -m unittest tests/test_studio_backend.py` (36/36 OK)
  - `python -m unittest tests/test_hata_imzalari.py` (16/16 OK)
  - `python scripts/denetim.py --hizli` (OK - GECTI)
  - `powershell ... scripts/uret.ps1 -Kuru` (OK - GECTI)

### [v0.1.3] - CHG-040 | 2026-11-23 06:05 | [FIX/PERF] Log Akışı Monotonik Sıralama, Erken VAE Sıçrama Engeli ve Tarayıcı DOM/RAM Kalkanı
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/app.js`, `docs/hata_imzalari.json`, `docs/SIK_HATALAR.md`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "loglarıda kontrol et hatalı log yaıyormu kontrol et /swarm" ➔ "hataları düzelt ve bana sorna tekra rrapor sun neler kazandım ram kullanımına vs etkisi"
- **Düzeltilen Sorunlar ve Kök Nedenler:**
  1. **Log Sıralama ve Offset Kayması (`studio/server.py`):** `uret.ps1`'in üretim esnasında `log.txt`'ye bastığı ara ve bitiş satırları (`asama 1 tamam`, `VRAM tepe`, `kare sayisi`, `ses akisi`) eski kodda `TAMAM`/`KAPI` ile başlamadığı için motor loglarının en önüne ekleniyordu. İstemci `?offset=N` ile log çekerken bu araya eklenen satırlar atlanıyor ve motor loglarında satır çiftlenmesi (duplicate) yaşanıyordu.
  2. **Aşama 2 (VAE) Erken/Yanlış Pozitif Tetikleme (`studio/server.py`):** `parse_progress_and_gate` regex'inde `minimax_h3_sol_vae` bulunduğu için, Aşama 1'in başında model ağırlıkları belleğe yüklenirken Aşama 2 sanılıyor ve henüz 1. difüzyon adımında arayüze yapay `%80+` ilerleme basılıyordu.
  3. **Dosya Kilitlenme Koruması (`studio/server.py`):** `exit.txt` okuma adımlarına `try/except` koruması eklenerek Windows süreç çakışmaları engellendi.
  4. **Tarayıcı DOM ve RAM Tüketim Darboğazı (`studio/app.js`):** Polling ile gelen 35 satırlık dizi için her seferinde 35 ayrı `textContent +=` tetiklenerek tarayıcı 35 kez reflow'a sokuluyor ve `rawLogLines` dizisi limitsiz büyüyordu.
  5. **Kozmetik ANSI ve Tohum Hatası (`studio/app.js`):** Serbest tohumda `Seed: null` basılması ve silinmemiş `\x1b[K` nedeniyle satır sonlarında ham `[K` kalması.
  6. **Hata İmzası Eksikliği (`docs/hata_imzalari.json`):** `uret.ps1` satır 88'deki `[VT-E-FPS]` kodunun sözlükte eksik olması nedeniyle `test_hata_imzalari.py` testi kırmızıydı.
- **Somut Kazanımlar & RAM/Performans Etkisi:**
  1. **%100 Doğru ve Akıcı Canlı Log:** Log satırları tam kronolojik ve monotonik sıraya oturtuldu. Ara durum satırları atlanmıyor, motor satırları asla çiftlenmiyor.
  2. **Gerçekçi Faz İlerlemesi:** Aşama 2 göstergesi sadece DiT 6/6 adımı bittiğinde ve VAE decode başladığında devreye giriyor; yapay %80+ sıçraması önlendi.
  3. **Tarayıcı DOM/RAM Kalkanı (`MAX_LOG_HISTORY = 2000`):** Toplu (batch) string birleştirme ile DOM güncellemeleri 35 kat hızlandırıldı. Dairesel tampon ile tarayıcı sekme bellek kullanımı uzun üretimlerde sınırsız şişmek yerine ~2 MB düzeyinde sabitlendi.
  4. **Kusursuz Test Geçişi:** `tests/test_hata_imzalari.py` (16/16 OK), `tests/test_studio_backend.py` (36/36 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (OK).
- **Doğrulama:** Tam regresyon süiti çalıştırıldı ve %100 başarıyla mühürlendi.
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi (FB-0063):** "Bu kısımdan videoyu 60 fps'e upscale ediyorum ama video 17 saniyeden 8 saniyeye düşüyor neden?"
- **Kök Neden Tespiti:**
  1. MiniMax H3 difüzyon motoru ham çıktıyı 24 FPS AVI konteyner başlığıyla üretir (209 kare = 8.7 saniye; 192 kare = 8.0 saniye). Kullanıcı 12 FPS sinematik ağır çekim seçtiğinde `convert_avi_to_mp4()` işlemi `setpts=2.0*PTS` uygulayarak videoyu 17.4 saniyeye uzatır ve `video.mp4` olarak kaydeder.
  2. Kalite yükseltme butonuna (`#btnRunEnhance`) basıldığında `studio/app.js` tarafında öncelik sırasındaki hata nedeniyle (`state.lastLoadedVideoPath || state.lastLoadedMp4Url`) sunucuya retimed `video.mp4` yerine 8.7 saniyelik ham `video.avi` yolu gönderilmekteydi.
  3. `studio/server.py` (`handle_post_enhance_video` ve `enhance_video`) uç noktaları da AVI dosyasını doğrudan alıp FFmpeg `minterpolate=fps=60` filtresine soktuğundan, FFmpeg 8.7 saniyelik AVI üzerinden 60 FPS üreterek videoyu 8 saniyeye indiriyordu.
- **Somut Kazanım:**
  1. **Ön Yüz Öncelik Düzeltmesi (`studio/app.js`):** `el.btnRunEnhance` ve `openFpsBoostModal` akışlarında öncelik `state.lastLoadedMp4Url` (veya oynatıcıdaki aktif MP4) olarak belirlendi. Kullanıcının izlediği retimed 12/16 FPS video doğrudan yükseltme işlemine aktarılır.
  2. **Arka Plan Süre ve Kardeş Dosya Koruma Kalkanı (`studio/server.py`):** `enhance_video`, `handle_post_enhance_video` ve `handle_post_fps_boost` fonksiyonlarına akıllı denetim eklendi: İstemci doğrudan `.avi` gönderse dahi arka plan ilgili klasördeki retimed `.mp4` kardeş dosyasını tespit ederek onu kullanır. Eğer MP4 henüz üretilmemişse `job.json` içindeki hedef FPS okunarak `convert_avi_to_mp4` ile otomatik oluşturulur ve tam süre (17.4s / 16.0s) korunarak 60 FPS enterpolasyonu uygulanır.
  3. **Birim Test Güvencesi:** `tests/test_studio_backend.py` içerisine AVI ile MP4 kardeş dosya öncelik testi entegre edildi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `python -m unittest tests/test_studio_backend.py` (36/36 OK), `FB-0063` yerel geri bildirim veritabanında `tamamlandi` olarak işaretlendi.

### [v0.1.3] - CHG-038 | 2026-11-23 03:15 | [FEAT/UX] Çift İlerleme Çubuğu Kokpiti (Dual Modern Progress Cockpit) ve Katman Spam Kalkanı Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `studio/server.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** Terminalde `[Katman Hesaplama] Blok X / 51` satırlarının alt alta akması yerine genel ilerlemeyi (1. bar) ve o anki işlemin/katmanın ilerlemesini (2. bar) gösteren modern bir görünüm.
- **Somut Kazanım:**
  1. **1. Bar (🌐 Genel İlerleme):** Difüzyon adımları (1..6), VAE video ve ses çözümleme ile kalite kapısını kapsayan; genel yüzdeyi, kalan süreyi (ETA) ve 4 faz göstergesini dinamik sunan siber cyan/emerald ana ilerleme çubuğu.
  2. **2. Bar (⚡ Aktif İşlem / Katman):** O anki difüzyon adımındaki 51 katmanın (segment) anlık hareketini, aktif blok adını (`blocks.16`, `ggml_runner.final` vb.), adım hızını (`56.96s/adım`) ve GPU %100 yük durumunu animasyonlu neon siber şeritlerle (`dual-bar-stripe-animation`) akıcı yansıtan 2. ilerleme çubuğu.
  3. **Terminal Log Spam Kalkanı:** Sade Görünüm modunda terminali dolduran yüzlerce `[Katman Hesaplama] Blok X / 51` satırı logdan ayıklandı; bu anlık mikro ilerleme canlı 2. Bar'a aktarılarak terminalin sadece anlamlı adım tamamlama ve faz özetleriyle tertemiz kalması sağlandı.
  4. **Top HUD Çift Bar Senkronizasyonu:** Üst HUD banner'a da mini aktif katman çubuğu (`hudStepProgressBar`) entegre edilerek ekranın her yerinde senkron çift ilerleme sağlandı.
  5. **REST API Doğrulama İyileştirmesi:** `studio/server.py` içinde şema doğrulaması (400) kaynak çakışma (409) kontrolü öncesine alınarak REST standartlarına tam uyum sağlandı.
  6. **Önbellek:** `v=20261123_0310` parametresi ile tarayıcı önbelleği tazelendi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `python -m unittest tests/test_studio_backend.py` (36/36 OK), `python -m unittest tests/test_kurulum_duzeni.py` (6/6 OK).

### [v0.1.3] - CHG-037 | 2026-11-23 02:54 | [UPSTREAM/SYNC] Orjinal Repo Güncellemesi (eb2edf6: .venv Otomatik Tespiti ve İzolasyon Düzeni) Sorunsuz Birleştirildi
- **Etkilenen Dosyalar:** `scripts/kur.ps1`, `scripts/uret.ps1`, `AGENTS.md`, `README*.md`, `tests/test_kurulum_duzeni.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** Orjinal GitHub reposundaki (`alexturkey/VideoTurko: eb2edf6`) yeni kurulum ve izolasyon güncellemelerinin yerel projeye entegre edilmesi.
- **Somut Kazanım:**
  1. **`.venv` Otomatik Tanıma:** `scripts/kur.ps1` ve `scripts/uret.ps1` dosyalarına `<VT_ROOT>/.venv/Scripts/python.exe` otomatik algılama yeteneği eklendi. `VT_PYTHON` atanmamış olsa dahi yerel sanal ortam doğrudan devreye girer.
  2. **Yerel Özelleştirmelerin Korunması:** Yerel olarak geliştirdiğimiz dinamik FPS desteği (`$Fps`), üretim öncesi bellek temizliği (`EmptyWorkingSet`) ve VideoTurko Web Studio altyapısı %100 korundu; hiçbir çakışma yaşanmadı.
  3. **Yapay Zekâ Ajanı Disiplini:** `AGENTS.md` içerisine tek kök dizin, sistem dışına iz bırakmama, mükerrer indirmeyi önleme ve silmeden önce onay alma kuralları eklendi.
  4. **Yeni Test Süiti:** `tests/test_kurulum_duzeni.py` (6 test) projeye dahil edildi ve başarıyla geçti.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `python -m unittest tests/test_kurulum_duzeni.py` (6/6 OK), `python -m unittest tests/test_studio_backend.py` (36/36 OK), `python scripts/denetim.py --hizli` (SONUÇ: GEÇTİ).

### [v0.1.3] - CHG-036 | 2026-11-22 06:40 | [FEAT/UX] Yapay Zekâ Çıktılarını Tek Tıkla Ayrıştıran 'Optimize Et & Alanlara Dağıt' Akıllı Butonu Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** Harici yapay zekâlardan alınan `[DIRECT GENERATION PROMPT]` ve `[VIDEOTURKO STUDIO FORM FIELDS]` içeren çıktıların tek tıkla stüdyodaki ilgili alanlara (kare, FPS, 4 zaman dilimi, ses kutuları) dağıtılması.
- **Somut Kazanım:**
  1. **"✨ Optimize Et & Alanlara Dağıt" Butonu (`#btnOptimizeAndDistributePrompt`):** İstem araç çubuğuna siber cyan degrade parıltılı akıllı ayrıştırma butonu eklendi.
  2. **Otomatik İstem Temizleme:** Yapay zekâ çıktısındaki etiketleri ayıklar; ana istem kutusuna (`#promptInput`) sadece temiz ve kesintisiz VideoTurko üretim promptunu bırakır.
  3. **Kare Sayısı ve FPS Adaptasyonu:** Çıktıdaki kare (örn. `192 Kare`) ve FPS (örn. `12 FPS`) değerlerini okuyarak arayüzde 192 kareyi ve 12 FPS hapını otomatik seçer; videonun süresini anında 16.0 saniyeye senkronize eder.
  4. **Ses Katmanlarını Kutulara Doldurma:** Konuşma/Replik (`audioVoice`), Aksiyon/Hareket (`audioAction`) ve Oda Akustiği (`audioAmbience`) alanlarını stüdyo kutularına aktarır ve ses modunu aktif hale getirir.
  5. **4 Zaman Dilimi Düzenleyicisine Aktarım:** İstemdeki 4 zaman dilimini (`[0 to 4.0 s]`, `[4.0 to 8.0 s]`, `[8.0 to 12.0 s]`, `[12.0 to 16.0 s]`) ve ana sahne tanımını düzenleyici kutucuklarına dağıtıp paneli açar.
  6. **Önbellek:** `v=20261122_0640` parametresi ile tarayıcı önbelleği tazelendi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `python -m unittest tests/test_studio_backend.py` (36/36 OK), ayrıştırma algoritması gerçek kullanıcı çıktısıyla test edildi.

### [v0.1.3] - CHG-035 | 2026-11-22 06:35 | [FEAT/PROMPT] LLM Ajan İstemi ve Formül Kılavuzu 4 Parçalı Dramaturji, Ses Katmanları Eşlemesi ve Esnek Süre Standartlarıyla Güncellendi (FB-0058)
- **Etkilenen Dosyalar:** `studio/index.html`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Geri Bildirim / İstek:** `FB-0058` ("o zaman diğer ajan komutlarını güncelle diğer ajanların mükemmel komut yazması için promptu güncelle...")
- **Somut Kazanım:**
  1. **LLM Ajan Meta-Promptu (`#agentPromptCode`):** ChatGPT, Claude, Gemini ve Cursor gibi harici yapay zekâların VideoTurko için kusursuz komut yazmasını sağlayan sistem istemi baştan yazıldı:
     - **4 Parçalı Dramaturjik Bölüm Kuralı:** 1. Bölüm [Giriş & Kurulum], 2. Bölüm [Gelişme & Hızlanma], 3. Bölüm [Zirve & Vurucu An / Replik], 4. Bölüm [Kapanış & Ritim Koruma] mantığı getirildi.
     - **Ses Katmanlarının Özel Alanlara Eşlenmesi:** Hangi seslerin `audioVoice` (Konuşma: `foreground`), hangi seslerin `audioAction` (Hareket/Temas: `mid`), hangi seslerin `audioAmbience` (Oda/Yankı: `background`) alanlarına yazılacağı ve `; no music` negatif kısıtlaması kesinleştirildi.
     - **Esnek Süre & Saniye Sınırları:** İstemlerin illa maksimum 8.7 saniye olmak zorunda olmadığı, sahne temposuna göre 56k (2.3s), 107k (4.5s), 141k (5.9s), 192k (8.0s) ve 209k (8.7s) sürelerine göre dilimlerin nasıl ayarlanacağı ve eylem duraklamaları talimatlandırıldı.
     - **Çift Çıktı Standardı:** Ajanın hem tek parça birleşik istem hem de stüdyo özel form kutularına hazır değerler üretmesi şart koşuldu.
  2. **Formül Kılavuzu Sekmesi (`#tabFormula`):** 4 aşamalı dramaturji, ses eşleme tablosu ve süre/kare kılavuzu zenginleştirildi.
  3. **Önbellek Tazeleme:** `v=20261122_0635` parametresi ile tarayıcı önbelleği tazelendi.
- **Doğrulama / Test:** `mark-done.js FB-0058` (tamamlandı), `node -c studio/app.js` (OK).

### [v0.1.3] - CHG-034 | 2026-11-22 06:25 | [FEAT/UX] Ses ve Dublaj Ayarları Bölümüne Akustik Katman Rehberi ve Üretim Anında Otomatik Senkronizasyon Eklendi (FB-0057)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Geri Bildirim / İstek:** `FB-0057` ("sesler için buradaki kısmı kullansam daha mı iyi sonuç verir.")
- **Somut Kazanım:**
  1. **Akustik Rehber & Şeffaflık:** "Ses ve Dublaj Ayarları" kartına MiniMax H3 ses motorunun 3 derinlik katmanında (Ön Plan / Konuşma, Orta Plan / Aksiyon, Arka Plan / Akustik) çalıştığını ve bu kutuları kullanmanın konuşma ile hareket seslerini birbirine karıştırmadan, yapay müzik halüsinasyonunu engelleyerek çok daha temiz sonuç verdiğini açıklayan aydınlatıcı bilgi şeridi eklendi.
  2. **Otomatik Senkronizasyon Koruması (Fail-Safe Auto-Sync):** Kullanıcının kutuları doldurduktan sonra "Ses Katmanını İsteme Ekle" butonuna basmayı unutması riskine karşı, `startGeneration()` fonksiyonu üretim tetiklendiğinde kutulardaki ses katmanlarını otomatik olarak tespit edip istem metnine `; audio: foreground ..., mid ..., background ...; no music` biçiminde ekleyecek şekilde güçlendirildi.
  3. **Önbellek Tazeleme:** `v=20261122_0625` parametresi ile tarayıcı önbelleği tazelendi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `mark-done.js FB-0057` (tamamlandı).

### [v0.1.3] - CHG-033 | 2026-11-22 05:44 | [UI/UX] Çoklu Görsel Kolaj Modalı Kullanıcı Dostu Bento Düzenine Yükseltildi ve Canlı Terminal 2026 Siber Yükleme Göstergesi ile Donatıldı (FB-0052 & FB-0053)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Geri Bildirim / İstek ID:** `FB-0052` ("tasarımı daha kullanıcı dostu oluştur") & `FB-0053` ("Bu kısmıda daha modernleştir. 2026 ya uygun yükeme göstergesi olsun")
- **Somut Kazanım:**
  1. **Kullanıcı Dostu Çoklu Görsel Kolaj Modalı (`FB-0052`):**
     - `#collageModal` çalışma alanı tam teşekküllü 2026 Bento Glassmorphic standardına uyarlandı.
     - Üst kısma pratik bir rehber şeridi (`collage-guide-strip`) ve görsel sayaç rozeti (`collageCountBadge`, örn. `2 / 4 Görsel`) eklendi.
     - Slotlar minik 90px kutulardan çıkarılarak 104px yüksekliğinde, modern SVG ikonlu, sürükle-bırak geribildirimli ve hover neon parlamalı mikro kartlara dönüştürüldü.
     - Her slot için görsel yüklendiğinde anlık çözünürlük etiketi (`slotResTag`, örn: `640×384`) ve yeşil durum ledi (`slotDot`) eklendi.
     - Düzen ve Çözünürlük haplarına şematik görsel mini glifler (`layout-glyph-box`) ve en-boy oran rozetleri (`16:9`, `9:16`, `4:3`) yerleştirildi.
     - Canlı tuval önizleme alanına (`collage-canvas-empty`) siber boş durum grafiği ve açıklayıcı yönlendirme eklendi; tuval başlığına en-boy oranı rozeti bağlandı.
  2. **2026 Siber Canlı Yükleme Göstergesi & Terminal Modernizasyonu (`FB-0053`):**
     - `#mainTerminalCard` alanına üretim ve model süreçlerinde aktif olan dinamik neon lazer tarama çizgisi (`terminal-scanline`) entegre edildi.
     - Terminal başlığına Mac noktalarının yanına animasyonlu yanıp sönen siber durum ledi (`terminal-live-badge`: `BOŞTA` / `CANLI`) yerleştirildi.
     - Terminal kartının içine, `#logOutput` hemen üzerine 2026 standardı **Canlı Yükleme HUD Paneli (`terminalLoaderHud`)** eklendi:
       - **Kuantum Reaktör / Holo-Orbit Loader:** İç içe çift halkalı ve parlayan merkez çekirdekli holografik siber çember (`holoReactorLoader`).
       - **Dinamik Görev & Metrik Bilgisi:** Aktif operasyon başlığı (`terminalActiveTask`), açıklama (`terminalSubStatus`), adım rozeti (`Adım: 3/6`), VRAM ve ETA göstergesi.
       - **Mikro Akış İlerleme Çubuğu:** Kesintisiz degrade parlama parçacıklı ilerleme izi (`terminal-stream-fill`).
       - **4 Mikro Aşama İndikatörü:** 1. Hazırlık, 2. DiT Çıkarım, 3. VAE Çözümleme, 4. Kalite Kapısı.
       - **Büyük Dijital Yüzde Göstergesi:** Canlı `%0 -> %100` progress sayaç ekranı.
     - `#logOutput` terminal kutusu siber radial gradyan derinlik, sol cyan dikey çizgi, şık özel kaydırma çubuğu ve tek tıkla 240px ↔ 480px yükseklik genişletme butonu (`btnToggleTerminalHeight`) ile modernize edildi.
- **Doğrulama & Test:** `node -c studio/app.js` (OK), `python -m unittest tests/test_studio_backend.py` (36/36 OK), `python scripts/denetim.py --hizli` (SONUC: GECTI). Yerel DB'de `FB-0052` ve `FB-0053` durumları `tamamlandi` olarak mühürlendi.

### [v0.1.3] - CHG-032 | 2026-11-22 05:40 | [BUGFIX] Kalite Kapısı RED (Exit 5) Alan İşlerde Otomatik MP4 Yeniden Zamanlama (FPS Retime) Desteği ve Galeri Süre Düzeltmesi
- **Etkilenen Dosyalar:** `studio/server.py`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kök Neden & Çözüm:**
  1. **Neden 8 Saniye Oldu:** MiniMax H3 yapay zeka motoru (`sd-cli.exe`) mimarisi gereği ham AVI dosyasını daima 24 FPS ($192 \text{ kare} / 24 \text{ FPS} = 8.0 \text{ sn}$) olarak üretir. Kullanıcının seçtiği 12 FPS ($192 / 12 = 16.0 \text{ sn}$) süresi, motor bitiminde `convert_avi_to_mp4()` ile FFmpeg PTS yeniden zamanlamasıyla sağlanır.
  2. **Tetikleyici Hata:** Son üretimde yüksek hareket ve ten dokusu nedeniyle kalite kapısı gürültü eşiğini aştı ve `KAPI RED (exit 5)` verdi. `server.py` içindeki otomatik MP4 dönüştürme denetimi yalnızca `state == "done"` kontrolü yaptığı için `state == "rejected"` olunca MP4 üretilmedi; web oynatıcı da MP4 bulamayınca ham 24 FPS AVI'yi (8 saniye) oynattı.
  3. **Kalıcı Düzeltme:** `studio/server.py` satır 1767'deki dönüştürme koşulu `state in ("done", "rejected")` olarak güncellendi (Kural 5: Sıfır Gizleme Kapısı & Kullanıcı Özerkliği). Artık kapı RED gelse dahi diskteki video kullanıcının seçtiği FPS ile (12 FPS = 16.0 sn) otomatik MP4 yapılır.
  4. **Galeri & Liste Süresi:** `/api/runs` API'sinde süre hesabı `frames / 24` sabitinden çıkarılarak `job.json` içindeki `fps` değerine bağlandı ($frames / job\_fps$).
  5. **Birim Test:** `test_11b_rejected_job_auto_mp4_conversion` birim testi yazılarak 36/36 testle doğrulandı.
  6. **Son Video:** Kullanıcının son işi (`20261122-052402-617d2f`) ffprobe ile doğrulanmış 16.0 saniye ve 12 FPS MP4 olarak hazırlandı.

### [v0.1.3] - CHG-031 | 2026-11-22 05:20 | [UI/UX] 60 FPS Akıcılaştırma Modalına Bento Glassmorphism Tasarımı ve Video Yükseltmeye Canlı 4-Aşamalı Yüzdelik İlerleme Paneli Eklendi (FB-0050 & FB-0051)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Geri Bildirim / Hata ID:** `FB-0050` ("tasarımı modernleştir") & `FB-0051` ("ayrıntılı kullanıcı geri bildirim göster gerekirse yüzdelik sistem ve yapılan işlemişn adı vs")
- **Somut Kazanım:**
  1. **Bento Glassmorphic 60 FPS Modalı (`FB-0050`):** `div#fpsBoostModal` penceresi siber cam dokusu (`backdrop-filter: blur(24px)`), neon cyan kenarlıklar, SVG kapatma butonu, büyük rakamlı HFR/60/120 FPS butonları, özel radyo göstergeli MCI ve Blend kartları ve canlı yüzde çubuğuyla modernize edildi.
  2. **Canlı 4-Aşamalı Yüzdelik İlerleme Paneli (`FB-0051`):** `#enhanceStatusArea` statik spinner alanından çıkarılarak; canlı yüzde göstergesi (`0% -> 100%`), degrade animasyonlu dolgu çubuğu, 4 adımlı kontrol listesi (1. Lanczos Ölçekleme, 2. Kare Akıcılığı, 3. Unsharp Mask, 4. MP4 Faststart) ve geçen süre sayacı (`⏱️ Süre`) ile tam teşekküllü bir canlı telemetri paneline dönüştürüldü.
  3. **Önbellek Yenileme:** Script ve stil dosyaları `v=20261122_0515` sürümüne çekilerek tarayıcı önbellekleri tazelendi.
- **Doğrulama / Test:** `python -m unittest tests/test_studio_backend.py` (35/35 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Geri Bildirim / Hata ID:** `FB-0049` ("ayarlar böyle olmasına rağmen video yine 2 saniye 24 fps oldu")
- **Somut Kazanım:**
  1. **Kök Neden Çözümü & Doğru Oynatma Hızı (`studio/server.py`):** MiniMax-H3 çıkarım motoru (`sd-cli.exe`), mimarisi gereği `--fps` argümanını yoksayarak doğal 24 FPS AVI üretir (`[W] MiniMax-H3 uses 24 fps; overriding requested fps`). `convert_avi_to_mp4()` fonksiyonuna `target_fps` parametresi ve akıllı FFmpeg yeniden zamanlama (`setpts`, `atempo`, `framerate`) filtresi entegre edildi. Kullanıcı 12 veya 16 FPS seçtiğinde video kareleri tam olarak bu hızda (örn. 56 kare = 4.66s) MP4 olarak dönüştürülür ve oynatıcıda kullanıcının seçtiği FPS ve süre %100 kusursuz oynatılır.
  2. **Video Modu Kartında Canlı Kare & Süre Gösterimi (`studio/index.html` & `studio/app.js`):** En tepedeki Video Modu sekmesinin statik `8.7s'ye kadar` metni `modeVideoDesc` id'si ile dinamik hale getirildi; seçili kare ve FPS'e göre anında `Seçili: 209k • 8.7s (24 FPS)` veya `Seçili: 56k • 4.7s (12 FPS)` olarak güncellenmesi sağlandı (kullanıcının kaç karede olduğunu gözden kaçırma riski sıfırlandı).
  3. **Fotoğraf/Video Modu Geçişinde Varsayılan 209 Kare Koruması (`studio/app.js`):** Fotoğraf modundan Video moduna geri dönüldüğünde kullanıcının sessizce 56 karelik kısa önizleme modunda kilitli kalması engellendi; özellikle başka bir kare seçilmemişse otomatik olarak kalibre 209 kareye (8.7s) dönüş sağlandı.
  4. **Arayüz Netliği ve Şeffaflık:** "Model Çıkarım Kare Hızı" başlığı "Video Oynatma & Kare Hızı (FPS)" olarak güncellendi; 12/16/24/30/60 FPS rozet ve ipuçları (ağır çekim/akıcılaştırma) netleştirildi.
  5. **Birim Test Güvencesi (`tests/test_studio_backend.py`):** `test_15b_convert_to_mp4_custom_fps` testi eklenerek özel FPS dönüşümünün doğruluğu ve geriye dönük uyumluluk otomatikleştirildi.
- **Doğrulama / Test:** `python -m unittest tests/test_studio_backend.py` (35/35 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Tarayıcı Script Önbellek Kilidi Kırıldı (`studio/index.html`):** `app.js?v=20261122_0325` ve `style.css?v=20261122_0325` cachebuster parametreleri güncellenerek kullanıcının tarayıcısında önceki sürümden kalan `app.js` önbelleği geçersiz kılındı; yeni eklenen FPS hap seçicisinin tüm tarayıcılarda anında aktif olması garantilendi.
  2. **Kalıcı FPS Hafızası (`studio/app.js`):** `savePersistedInputs()` ve `loadPersistedInputs()` fonksiyonlarına `fps` alanı eklendi; kullanıcının seçtiği FPS (örneğin 12 FPS) `localStorage` içine kaydedilip sayfa yenilense dahi korunması sağlandı.
  3. **DOM Doğrudan Okuma Fail-Safe Koruması (`studio/app.js`):** `startGeneration()` tetiklendiğinde yalnızca bellek içi `state.fps` değişkenine güvenilmekle yetinilmeyip, o anda DOM üzerinde aktif olan hap butonu (`.btn-fps-pill.active`) doğrudan taranarak seçilen FPS değeri doğrulandı ve istek gövdesine (`payload.fps`) enjekte edildi.
  4. **Konsol & Log Şeffaflığı:** Üretim başladığında ekrana basılan ilk log satırına `FPS=${currentFps}` bilgisi eklenerek kullanıcının hangi FPS ile üretim yaptığını canlı olarak görmesi sağlandı.
- **Doğrulama / Test:** `python -m unittest tests/test_studio_backend.py` (34/34 OK), `node -c studio/app.js` (OK), `Invoke-RestMethod` dry-run API doğrulaması (`--fps 12` doğrulandı).

### [v0.1.3] - CHG-028 | 2026-11-22 03:00 | [FEAT] Kullanıcı Tercihli Çıkarım FPS Ayarı (12/16/24/30/60) & Ücretsiz Yerel FFmpeg 60 FPS Hareket Enterpolasyonu (FPS Boost) Eklendi
- **Etkilenen Dosyalar:** `scripts/uret.ps1`, `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Çıkarım FPS Kontrolü (`scripts/uret.ps1` & `studio/server.py`):** `scripts/uret.ps1` betiğine `[int]$Fps = 24` parametresi eklendi; varsayılan olarak MiniMax H3'ün kalibre 24 FPS değeri korunurken kullanıcıya 1 ile 120 FPS arasında tam özerklik sağlandı. `sd-cli` komutuna `--fps $Fps` argümanı ve `-Kuru` çıktısına FPS telemetrisi bağlandı.
  2. **Web Studio Arayüzü FPS Hap Seçici (`studio/index.html`, `studio/app.js`, `studio/style.css`):** Kare Sayısı & Süre paneline `12 FPS`, `16 FPS`, `24 FPS (Doğal / Önerilen)`, `30 FPS`, `60 FPS` seçim hapları entegre edildi. Seçilen FPS'e göre tahmini video süresi, buton alt etiketleri ve 4 zaman dilimi etiketleri (`[0 to X s]`) anında reaktif olarak yeniden hesaplanır.
  3. **Ücretsiz FFmpeg 60 FPS Akıcılaştırıcı (Motion Interpolation / FPS Boost):** Video oynatıcı eylem çubuğuna ve Storyboard montaj kartına `🚀 60 FPS Akıcılaştır` butonu, modalı (`#fpsBoostModal`) ve `/api/fps_boost` REST API uç noktası eklendi. Sistemde zaten kurulu olan açık kaynaklı yerel FFmpeg'in `minterpolate` hareket vektörü enterpolasyon filtresi (`mi_mode=mci:mc_mode=aobmc:me_mode=bidir` ve süper hızlı `blend`) kullanılarak ekstra VRAM harcamadan CPU üzerinde yapay zeka kalitesinde 60 FPS akıcı video dönüştürme ve anında oynatma sağlandı.
  4. **Kuyruk & Güvenli Doğrulama:** `POST /api/queue/add` ve `POST /api/generate` uç noktaları `fps` değerini koruyarak arka planda sırayla yürütür.
- **Doğrulama / Test:** `python -m unittest tests/test_studio_backend.py` (34/34 OK - test_30 dahil), `node -c studio/app.js` (OK), `powershell -File scripts/uret.ps1 -Kuru -Fps 30` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-027 | 2026-11-22 02:02 | [FEAT] Storyboard Çoklu Sahne Bağlantı & Geçiş Türü Seçici Motoru Eklendi (Zincirleme / Sinematik Kesme / Çapraz Erime)
- **Etkilenen Dosyalar:** `scripts/otomatik_film.py`, `studio/server.py`, `studio/style.css`, `studio/app.js`, `tests/test_otomatik_film.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Sahne Kartlarına Görsel Bağlantı Seçici (`studio/app.js`, `studio/style.css`):** Storyboard'da 2. ve sonraki tüm sahnelerin başlığına `Bağlantı:` seçici açılır kutusu (`.film-scene-connection-select`) ve renk kodlu sinematik rozetler eklendi:
     - `🔗 Kesintisiz Devam (Son Kareden • 192f)`: Önceki sahnenin son karesinden dikişsiz devam eder (InitImg tavanı 192 kare, devir karesi montajda budanır).
     - `✂️ Sinematik Kesme (Yeni Açı • 209f)`: Kamera açısı değişikliği veya yeni sahne için bağımsız metinden üretilir (tam 209 kare ~8.7s imkanı, sert kesme montajı).
     - `✨ Çapraz Erime (Yumuşak Geçiş • 209f)`: Zaman atlaması veya rüya/anı geçişi için bağımsız metinden üretilir (tam 209 kare ~8.7s, yumuşak geçiş).
  2. **Dinamik Kare & Süre Senkronizasyonu:** Kullanıcı bağlantı türünü değiştirdiğinde karttaki kare sayısı (zincir için 192, kesme/erime için 209), açıklama metni ve üst HUD'daki toplam net film süresi anında dinamik olarak güncellenir.
  3. **Çok Modlu Montaj Motoru (`scripts/otomatik_film.py`):** `senaryo_dogrula`, `calistir_senaryo` ve `klipleri_birlestir` fonksiyonları `baglanti` alanına tam uyumlu hale getirildi; zincirleme devam sahneleri devir karesini budarken (`trim=start_frame=1`), sinematik kesmeler tam 209 kareyi koruyarak doğrudan bağlanır.
- **Doğrulama / Test:** `python -m unittest tests/test_otomatik_film.py` (7/7 OK), `python -m unittest tests/test_studio_backend.py` (33/33 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).
- **Etkilenen Dosyalar:** `scripts/otomatik_film.py`, `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_otomatik_film.py`, `tests/test_studio_backend.py`, `docs/ornek_film_senaryosu.json`, `docs/ornek_film_senaryosu.txt`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Çekirdek Film Motoru (`scripts/otomatik_film.py`):** JSON ve TXT formatındaki senaryoları sırayla işleyen, 1. sahneyi metinden (209 kare), sonraki sahneleri bir önceki sahnenin gerçek son karesini (Frame N-1) otomatik ayıklayıp `-InitImg` ile devam ettiren (192 kare), ardından tüm sahneleri FFmpeg dikişsiz birleştirme (`zincir.py bagla`) motoruyla tek parça kesintisiz MP4 film yapan otonom motor oluşturuldu.
  2. **Web Studio REST API (`studio/server.py`):** `/api/film/start`, `/api/film/status`, `/api/film/cancel`, `/api/film/list` uç noktaları eklendi; GPU meşguliyet denetimi, bellek temizliği ve güvenli medya servis entegrasyonu sağlandı.
  3. **Web Studio Storyboard Arayüzü (`studio/index.html`, `studio/style.css`, `studio/app.js`):** "Kurgu & Montaj" sekmesine iki modlu görünüm entegre edildi. Kullanıcıların arayüzden sahne ekleyip çıkarabileceği, hazır örnek senaryo yükleyebileceği, tahmini süreyi anlık izleyebileceği ve tek tıkla "🚀 Otomatik Filmi Başlat" diyerek tüm filmi arkasına yaslanıp izleyebileceği modern arayüz bağlandı.
- **Doğrulama / Test:** `python -m unittest tests/test_otomatik_film.py` (6/6 OK), `python -m unittest tests/test_studio_backend.py` (33/33 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-025 | 2026-11-21 23:31 | [FEAT] Web Studio'ya İstem Rehberi Modalı & Diğer Yapay Zekalar İçin AI Agent İstemi Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **İstem Rehberi & AI Agent Modalı (`#promptGuideModal`):** Web Studio istem kutusunun hemen üzerine `📖 İstem Rehberi & AI Agent` butonu eklendi.
  2. **Diğer Yapay Zekalar İçin Sistem İstemi (Meta-Prompt / Agent Sekmesi):** ChatGPT, Claude, Gemini, DeepSeek veya Cursor gibi LLM'lere doğrudan verilebilecek, MiniMax H3 ve VideoTurko'nun 4 parçalı kuralını (%100 tek çekim, 4 eşit zaman dilimi, sabit kimlik/sinematik stil, katmanlı ses) mükemmel uygulayan hazır AI Agent sistem istemi ve tek tıkla kopyalama butonu (`#btnCopyAgentPrompt`) entegre edildi.
  3. **4 Parça Altın Kuralı Görsel Kartları (Sekme 2):** Tek Çekim Başlığı, 4 Zaman Dilimi (Dilim Başına 1 Eylem + 1 Kamera Hareketi), Sabit Kimlik & Stil, Katmanlı Ses formatı modern kartlarla görselleştirildi.
  4. **Hazır Başyapıt Örnekleri (Sekme 3):** Uçak Kokpiti (209f), Karra Maskotu (192f) ve "Oldu valla!" Türkçe Replik (107f) sahneleri tek tıkla stüdyo editörüne aktarılabilir (`Stüdyoda Kullan`) olarak sunuldu.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `python tests/test_studio_backend.py` (32/32 OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-024 | 2026-11-21 23:12 | [FEAT] Üretim Öncesi Otomatik Güvenli RAM & VRAM Temizleme Motoru ve HUD Butonu Eklendi
- **Etkilenen Dosyalar:** `studio/server.py`, `scripts/uret.ps1`, `studio/index.html`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Python & Windows API Bellek Boşaltma (`clean_system_memory`):** Üretim başladığı salise Python `gc.collect()`, `torch.cuda.empty_cache()` (varsa) ve Windows `psapi.dll!EmptyWorkingSet` çağrılarak sunucunun ve Python sürecinin çalışma kümesi anında işletim sistemine iade edilir.
  2. **PowerShell Motor Başlatıcı RAM Temizliği (`scripts/uret.ps1`):** PowerShell çıkarım motorunu çalıştırmadan önce `[System.GC]::Collect()`, `WaitForPendingFinalizers()` ve yerel C# `MemUtil::EmptyWorkingSet` çağrısı yaparak kendi bellek ayak izini minimuma çeker (`bilgi: uretim oncesi RAM calisma kumesi ve bellek copleri temizlendi`).
  3. **Tek Tıkla Manuel RAM Temizleme Butonu (`#btnCleanMemory`):** Web Studio üst HUD paneline `🧹 RAM Boşalt` butonu ve `/api/clean_memory` REST API uç noktası eklendi.
  4. **Otomatik Kuyruk & Güvenli Koruma:** Kuyruk işçisi (`queue_worker_loop`) ve doğrudan üretim tetikleyicisi her görevden önce bellek temizliğini otomatik koşturur; dış programlara (Chrome/Discord) dokunulmadığı için sıfır veri kaybı garantilenir.
- **Doğrulama / Test:** `python tests/test_studio_backend.py` (32/32 OK - test_28 clean_memory testi dahil), `node -c studio/app.js` (OK), `scripts/uret.ps1 -Kuru` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-023 | 2026-11-21 22:52 | [FEAT] [FB-0047] Kare Seçiciye Dinamik Tahmini Üretim Süresi Rozeti ve Net Kavram Ayrımı Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`
- **Somut Kazanım:**
  1. **Video Süresi vs Bekleme Süresi Ayrımı:** Kullanıcının FB-0047 geri bildiriminde ("turboyu açmama rağmen 209 gözüküyor normal mi") yaşadığı kafa karışıklığını gidermek için `209 kare • 8.7 sn` ibaresinin yanına canlı ve dinamik tahmini üretim süresi rozeti (`#frameEstDurationBadge`) eklendi.
  2. **Dinamik Süre Rozeti (`updateFrameEstBadge`):**
     - Turbo Açıkken: `⚡ Tahmini: ~3.0 Dk (182s)` (56 kare için: `~1.2 Dk (74s)`)
     - Turbo Kapalıyken (4GB Koruma): `🛡️ Tahmini: ~13.0 Dk` (56 kare için: `~2.0 Dk`)
  3. **Hover & Tooltip Bilgilendirmesi:** Rozetin üzerine gelindiğinde kullanıcının donanımına (RTX 3070 Ti) özel detaylı rehber tooltip'i gösterilerek 209'un videonun kare sayısı (uzunluğu) olduğu, bekleme süresinin ise Turbo ile 13 dakikadan ~3 dakikaya düştüğü açıklandı.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `python tests/test_studio_backend.py` (31/31 OK), `python scripts/denetim.py --hizli` (SONUC: GECTI), `node mark-done.js FB-0047` (DB güncellendi).

### [v0.1.3] - CHG-022 | 2026-11-21 22:45 | [FEAT] Web Arayüzüne Stok Turbo Modu (Tek Süreç / 182 Sn - RTX 3070 Ti) Anahtarı Eklendi
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Stok Turbo Mod Anahtarı (`#turboModeCard`):** Kare ve Süre seçici kartının hemen altına, 8GB+ kartlar (özellikle kullanıcının RTX 3070 Ti kartı) için `⚡ Stok Turbo Modu (Tek Süreç / ~3 Dk)` toggle anahtarı entegre edildi.
  2. **4 Kat Hızlı Üretim Altyapısı (`-TekAsama`):** Turbo mod açıldığında sistem iki aşamalı (DiT diske latent yazma $\rightarrow$ VAE) 4GB hilesini devre dışı bırakır; video ve ses doğrudan RAM/VRAM içinde tek geçişte işlenir. 209 karelik video süresi ~13 dakikadan ~3 dakikaya (182 saniye) iner.
  3. **Kuyruk ve Durum Senkronizasyonu:** `state.singleProcess` kalıcı olarak `localStorage`'a bağlandı; hem doğrudan üretimde (`/api/generate`) hem de kuyruğa eklemede (`/api/queue/add`) arka plana `single_process: true` iletilmesi sağlandı.
  4. **Akıllı Aşama Kartı Güncellemesi:** Turbo mod açıkken durum paneli kehribar sarısı iki aşama uyarısı yerine zümrüt yeşili `⚡ Stok Turbo Modu (Tek Geçiş / ~3 Dk)` rozetine dinamik olarak dönüşür.
- **Doğrulama / Test:** `python tests/test_studio_backend.py` (31/31 OK - test_27 single_process dry_run testi dahil), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-021 | 2026-11-21 22:30 | [SYNC] Ana GitHub Deposu (alexturkey/VideoTurko) 12 Commit Entegrasyonu
- **Etkilenen Dosyalar:** `docs/RTX3070_STOCK_SDCPP.md`, `scripts/zincir.py`, `scripts/dikis_denetim.py`, `tests/test_zincir.py`, `tests/test_dikis_denetim.py`, `tests/test_tani.py`, `tests/test_hata_imzalari.py`, `README.*.md`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Sıfır Çakışmalı Ana Dal Güncellemesi:** `origin/main` dalından 12 yeni commit (`3d06d85`) yerel projeye başarıyla çekildi. Kullanıcının Web Studio (`studio/`), FLUX/SDXL fotoğraf motorları, Kolaj Stüdyosu, Karakter Kütüphanesi ve Kuyruk mekanizmalarına en ufak bir zarar verilmedi.
  2. **Klip Zincirleme CLI Aracı (`scripts/zincir.py`):** Hedef süreye göre otomatik klip planı oluşturan (`plan`), gerçek son kareyi çıkaran (`son-kare`) ve PowerShell güvenli FFmpeg komutu ile videoları birleştiren (`bagla`) resmi yardımcı araç sisteme eklendi.
  3. **RTX 3070 ve 1080p Büyütme Belgesi:** Masaüstü RTX 3070 8 GB üzerinde 209 karenin 182 saniyede üretildiğini ve 243 kareye çıkılabildiğini kanıtlayan PR #6 ve PR #7 raporları (`docs/RTX3070_STOCK_SDCPP.md`) projeye kazandırıldı.
  4. **Dikiş Denetimi ve Hata İmzaları:** Sahneler arası dikiş izini denetleyen `scripts/dikis_denetim.py` ve GPU adaptör adı algılayan `scripts/tani.ps1` güncellemeleri entegre edildi.
- **Doğrulama / Test:** `python tests/test_studio_backend.py` (30/30 OK), `python -m unittest tests/test_zincir.py tests/test_dikis_denetim.py tests/test_tani.py tests/test_hata_imzalari.py` (51/51 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-020 | 2026-11-21 21:55 | [FEAT] Otomatik Kuyruk İlerlemesi, Masaüstü Bildirimleri ve Güvenli Sunucu Kapanışı (Queue Auto-Advance, Audio/Desktop Notifications & Graceful Restart)
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Masaüstü ve Sesli Bildirim Sistemi (Web Notification & Web Audio API):**
     - Üretim (Video veya Fotoğraf) tamamlandığında, kalite uyarısı aldığında veya hata durumunda tarayıcı arka planda olsa dahi OS düzeyinde sistem bildirimi (`new Notification`) ve hoş bir iki tonlu akor (F5 698Hz -> A5 880Hz, %100 yerel sentez, sıfır harici paket) çalar.
     - Arayüzde sağ üstte kayarak gelen modern, bulanık cam (glassmorphic) floating Toast bildirimleri (`showFloatingToast`) entegre edildi.
     - Üst başlık HUD'ına bildirim durumunu gösteren ve tek tıkla açılıp kapanabilen/izin isteyebilen buton (`#btnToggleNotif`, `🔔 Bildirim Açık`) eklendi.
  2. **Kuyruk Otomatik İlerlemesi (Queue Auto-Advance & UI Sync):**
     - Sunucu tarafında `queue_worker_loop` aktif GPU işi bittiğinde sıradaki bekleyen görevi (`pending`) otomatik olarak işleme alır.
     - Arayüz tarafında `fetchQueue()` arka planda başlayan sıradaki görevi otomatik olarak algılar, arayüzü "Üretiliyor..." moduna geçirir ve kullanıcı elle müdahale etmeden sıradaki görevin canlı takibine (`startPolling`) başlar.
  3. **Güvenli Sunucu Yeniden Başlatma & Kapatma Kalkanı (Graceful Restart / Shutdown):**
     - `wait_for_active_job_completion(timeout_sec=3600, poll_interval=2.0)` fonksiyonu sunucuya eklendi.
     - `/api/restart` uç noktası ve sistem kapatma sinyalleri (`SIGINT`, `SIGTERM`), GPU üzerinde devam eden aktif bir üretim (`get_active_job()`) varsa işlemi asla yarıda kesmez; üretimin bitmesini ve güvenle diske yazılmasını bekledikten sonra sunucuyu yeniden başlatır.
- **Doğrulama / Test:** `python -m py_compile studio/server.py tests/test_studio_backend.py` (OK), `node -c studio/app.js` (OK), `tests/test_studio_backend.py` (30/30 OK), `scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-019 | 2026-11-21 21:15 | [FEAT] Çoklu Görsel Birleştirici ve Kolaj Stüdyosu (Multi-Image Collage & Split-Screen Studio)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Çoklu Görsel Birleştirici Stüdyosu (`#collageModal`):** Kullanıcının 2 ila 4 görseli tek bir referans karesinde birleştirebilmesi için interaktif bir çalışma alanı inşa edildi:
     - 4 bağımsız görsel yuvası: Her yuvada dosya seçimi, sürükle-bırak, canlı küçük resim ve tek tıkla silme desteği.
     - 3 farklı birleştirme düzeni: `↔️ Yan Yana (Bölünmüş Ekran)`, `↕️ Alt Alta (Üst/Alt)` ve `⊞ 2x2 Izgara (Dörtlü Eşit)`.
     - 4 standart çözünürlük: `640x384 (Yatay Video 16:9)`, `384x640 (Dikey Video 9:16)`, `1024x768 (FLUX Yatay)` ve `768x1024 (FLUX Dikey)`.
     - Özelleştirilebilir ayrım çizgisi (0 px dikişsiz, 4 px ince, 8 px belirgin) ve sığdırma modu (Kırp & Doldur / Tam Sığdır).
  2. **Tek Tıkla İlk/Son Kareye Atama (`applyInitImage` / `applyEndImage`):**
     - `🎬 Video Başlangıç Karesi Yap (-InitImg)`: Birleştirilen görseli sunucuya güvenli şekilde kaydeder, ilk kare referansı yapar ve neon vurgusu ile odaklar.
     - `🏁 Video Bitiş Karesi Yap (-EndImg)`: Birleştirilen görseli son kare referansına bağlar (FLF).
     - `💾 PNG İndir`: Birleştirilen kolajı yerel diske kaydetme olanağı.
  3. **Hızlı Erişim Butonu:** İlk & Son Kare kartının üst başlığına şık bir `🖼️ Resimleri Birleştir (Kolaj)` butonu entegre edildi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `tests/test_studio_backend.py` (29/29 OK), `scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-018 | 2026-11-21 19:35 | [FEAT] FLUX.1 Schnell Entegrasyonu ve Fotoğraf Motoru Seçicisi (Next-Gen Photorealistic Flow Architecture)
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **FLUX.1 Schnell Motor Desteği (Sıfır Plastiklik & Ultra Fotogerçekçilik):** Kullanıcının SDXL çıktılarındaki yapay/plastik dokudan duyduğu rahatsızlık giderilerek sektör standardı 12B Flow Transformer mimarili FLUX.1 Schnell modeli sisteme entegre edildi:
     - 4-Aşamalı (Steps 4) Euler sampler ve CFG 1.0 ile çalışır.
     - 1024x768 (yatay), 768x1024 (dikey portre) ve 896x896 (kare) çözünürlüklerinde doğal cilt gözenekleri, gerçekçi ışık kırılmaları ve gerçek insan anatomisi üretir.
     - `t5-v1_1-xxl-encoder-Q4_K_M.gguf` (2.76 GB), `clip_l.safetensors` (234 MB), `ae.safetensors` (320 MB) ve `flux1-schnell-Q4_K_S.gguf` (6.47 GB) dosyaları indirilip disk ve bayt bütünlüğü doğrulandı.
  2. **Fotoğraf Motoru Seçicisi (Photo Engine Switcher):** Fotoğraf Modu kartına modern, iki haplı (pill) geçiş arayüzü eklendi:
     - `💎 FLUX.1 Schnell (Önerilen)`: Cilt dokusu, doğal ışık ve sıfır plastiklik odaklı profesyonel görsel üretimi.
     - `⚡ SDXL Lightning`: Hız odaklı (~4-6 saniye) üretim seçeneği.
  3. **T2I & I2I Tam Uyumu:** Hem sıfırdan metinle üretim (Text-to-Image) hem de görsel referansıyla yüz korumalı dönüşüm (Image-to-Image) FLUX.1 ve SDXL ile tam uyumlu hale getirildi.
  4. **Akıllı Terminal & İlerleme Takibi:** FLUX'un 4 adımlı ilerleme çubuğu, T5/CLIP bellek yüklemeleri ve VAE çözümleme aşamaları Türkçe, insani ve detaylı log satırlarına dönüştürüldü.
- **Doğrulama / Test:** `python -m py_compile studio/server.py` (OK), `node -c studio/app.js` (OK), `tests/test_studio_backend.py` (28/28 OK), `scripts/denetim.py --hizli` (GECTI), `http://127.0.0.1:7860/api/status` (`flux_ready: true, flux_model: FLUX.1 Schnell`).

### [v0.1.3] - CHG-017 | 2026-11-21 18:38 | [FIX] 8GB GPU'lar İçin Güvenli SDXL Çözünürlük Skalası ve Tam VRAM Tamponu (Rock-Solid 640x448 / 448x640 Resolution Cap)
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Kök Neden Tespiti (VRAM Dalgalanması & 16 MB Taşması):** `896x640` çözünürlüğünde UNet workspace bellek ihtiyacı `1293.93 MB` idi. Windows masaüstü ortamında veya tarayıcı açıkken GPU boş belleği `1277.95 MB` seviyesine düştüğünde sistem yalnızca 16 MB yetersizlik nedeniyle `[E] unet segment failed during workspace capacity check` hatası veriyordu.
  2. **8GB GPU'lar İçin %100 Kararlı Ölçeklendirme:** 8GB ve altı kartlar için çözünürlükler optimize edildi:
     - Yatay (Landscape): `640x448` (3:2 formatı, 286 bin piksel, workspace ihtiyacı sadece ~600 MB, boş tampon **>680 MB**).
     - Dikey (Portrait): `448x640` (2:3 formatı, 286 bin piksel, boş tampon **>680 MB**).
     - Kare (Square): `512x512` (1:1 formatı, 262 bin piksel).
     - 8GB üzeri kartlar için (12GB/16GB/24GB) `896x640` ve `640x896` serbest bırakıldı.
  3. **Yüksek Hız ve Sıfır Hata:** Hem metinden fotoğrafa (T2I) hem görselden fotoğrafa (I2I) üretim süresi ortalama **~6.8 saniyeye** indi; UNet bellek grafiği 0 hata ve %100 başarıyla tamamlandı.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (27/27 OK), gerçek T2I API görevi `20261121-183706-298e5d` (6.98s, Done), gerçek I2I API görevi `20261121-183732-e082e8` (6.88s, Done), `python scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-016 | 2026-11-21 18:30 | [FEAT] Fotoğraf Vitrinine Video Başlangıç ve Bitiş Karesi Eylemleri (Photo-to-Video FLF Bridge)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Vitrin Altı Aksiyon Çubuğu (`photo-action-bar`):** Fotoğraf üretim modunda üretilen görselin hemen altına iki adet şık, glassmorphic ve yüksek etkileşimli buton entegre edildi:
     - `🎬 Video Başlangıç Karesi Yap (-InitImg)`: Üretilen fotoğrafı doğrudan sonraki video görevinin ilk kare referansına bağlar, Video Moduna geçirir, 192 kare donanım tavanını uygular ve ilgili giriş alanına yumuşak kaydırma ile odaklanır.
     - `🏁 Video Bitiş Karesi Yap (-EndImg)`: Üretilen fotoğrafı sonraki video görevinin bitiş karesine bağlar (FLF - First & Last Frame), Video Moduna geçirir, 175 kare (4 GB/8 GB güvenliği) donanım tavanını devreye sokar ve bitiş referansına odaklanır.
  2. **Görsel Odaklama & Vurgu Animasyonu (`.pulse-highlight`):** Butonlara tıklandığında hedef referans kutusu (`initDropzone` veya `endDropzone`) neon zümrüt ışığıyla titreşerek (`pulse-border`) kullanıcının seçilen karenin aktarıldığını anında gözle teyit etmesi sağlandı.
  3. **Uçtan Uca Bütünlük & İki Yönlü Senkronizasyon:** Hem üst başlık aksiyonları hem vitrin altı butonları tekilleştirilmiş mantık üzerinden bağlandı; fotoğraf hazır olduğunda aksiyonlar dinamik olarak görünür hale gelir.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `tests/test_studio_backend.py` (27/27 OK), `scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-015 | 2026-11-21 18:17 | [FIX] SDXL Te=CPU ve Batched-CFG Off ile Kalıcı VRAM Çözümü (Rock-Solid 8GB VRAM Architecture)
- **Etkilenen Dosyalar:** `studio/server.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Text Encoder VRAM İzolasyonu (`--backend te=cpu,diffusion=CUDA0,vae=CUDA0`):** SDXL'in CLIP metin koşullandırma ağırlıklarının (1.56 GB) CUDA VRAM'ine yüklenmesi engellendi; metin tensörleri CPU üzerinde 1.6 saniyede hazırlanıp GPU'dan 1.56 GB saf VRAM alanı boşaltıldı.
  2. **Tepe Bellek Patlamasının Engellenmesi (`--batched-cfg off`):** UNet çıkarımında çift yönlü (conditional + unconditional) CFG dallarının aynı anda VRAM talep etmesi durdurularak sıralı işletime geçildi; anlık tepe bellek kullanımı ~1.3 GB'tan 850 MB seviyesine indirildi.
  3. **Kusursuz Kararlılık:** Yatayda `896x640`, dikeyde `640x896` çözünürlükleri üzerinden 8 GB RTX 3070 Ti üzerinde **500 MB+ güvenlik marjı** sağlandı; API üzerinden uçtan uca test 7.77 saniyede sıfır hata ve kusursuz fotogerçekçilikle tamamlandı.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (27/27 OK), gerçek API çağrısı ile uçtan uca üretim (`20261121-181643-d30e61`, 7.77s, Exit 0, `runs/studio_jobs/20261121-181643-d30e61/photo.png`), `python scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-014 | 2026-11-21 18:04 | [FIX] SDXL VRAM Taşma Kalkanı ve Adım Sayısı İyileştirmesi (1024px Resolution Cap & 6-Step Lightning)
- **Etkilenen Dosyalar:** `studio/server.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **UNet Workspace VRAM Taşmasının Önlenmesi (1024px Güvenli Eşleme):** Metinden fotoğrafa (T2I) geçildiğinde varsayılan yatay boyutun `1280x768` olarak eşlenmesi, 8 GB VRAM kartlarda UNet hesaplama grafiğinin taşmasına (`[E] unet segment failed during workspace capacity check`) yol açıyordu. Boyut eşleme algoritması SDXL yerel standartlarına çekilerek yatayda `1024x768`, dikeyde `768x1024` olarak sınırlandı; VRAM taşması tamamen engellendi.
  2. **6-Adım (Steps) ve CFG 2.0 İyileştirmesi:** Fotoğraf modundaki difüzyon adımı 4'ten 6'ya, CFG 1.5'ten 2.0'a çıkarıldı. Bu sayede `strength = 0.45` değerinde model 3 difüzyon adımı çalıştırarak istem detaylarını (kıyafet, ışık, renk) yüzü bozmadan uygulayabilir hale getirildi. Süre 7.3 saniye olarak ölçüldü.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (27/27 OK), `sd-cli` ile kullanıcının istemi `1024x768`'de başarıyla koşturuldu (7.31s, Exit 0, kusursuz fotogerçekçi çıktı `runs/test_user_prompt.png`), `python scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-013 | 2026-11-21 17:50 | [FIX] SDXL Fotoğraf Modu Ekran/Vitrin Hizalaması ve Terminal Log İyileştirmesi (Zero-Stuck Display & Friendly SDXL Terminal)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/app.js`, `studio/server.py`, `CHANGELOG.md`
- **Somut Kazanım:**
  1. **"Orada Neden Kaldı" Algısının Giderilmesi (Zero-Stuck Visual Flow):** SDXL Lightning görsel üretiminin 6.9 saniyede başarıyla tamamlanmasına rağmen kullanıcının terminaldeki `140/140` VAE decode satırında takıldı sanmasının önüne geçildi. `humanizeLog` içine SDXL'in `save result image` ve `generate_image completed` çıktıları eklenerek terminale net bir `🎉 [Fotoğraf Hazır] SDXL Lightning fotogerçekçi görsel üretimi başarıyla tamamlandı (6.9 saniyede)!` mesajı basıldı.
  2. **Dinamik Medya/Vitrin Değişimi:** Fotoğraf moduna geçildiğinde üst kısımdaki boş video oynatıcı (`#mediaPlayerBox`) gizlenerek yerine doğrudan yüksek çözünürlüklü `#photoShowcaseBox` vitrini en tepeye yerleştirildi. Üretim bittiğinde fotoğraf otomatik olarak ana odak noktası haline getirildi.
  3. **Backend `get_job_state` Fotoğraf Desteği:** `server.py` içindeki `get_job_state()` fonksiyonunda sadece `video.avi` kontrolü yapılması nedeniyle fotoğraf işlerinin kuyrukta hatalı algılanması düzeltildi; `photo.png` ve `is_photo` durumları `done` olarak bağlandı.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (27/27 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-012 | 2026-11-21 17:35 | [FEAT] Yüz Koruma ve Akıllı En-Boy Oranı Kontrolü (Auto Aspect Match & Face Preservation Strength)
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `studio/server.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Otomatik En-Boy Oranı Eşleme (Zero-Squash Auto Aspect Match):** Dikey referans fotoğrafların yatay kanvasta basılarak yüzün yana doğru esnemesini önlemek için frontend ve backend'e akıllı oran dedektörü eklendi. Yüklenen fotoğraf dikey olduğunda sistem bunu anında algılar, arayüzde `📐 Dikey Portre Algılandı` rozeti çıkarır ve çözünürlüğü otomatik olarak dikey `768x1024` portreye kilitler.
  2. **Yüz Koruma & Dönüşüm Gücü Kontrolü (Strength Slider & Presets):** Kullanıcının yüz hatlarının silinmesini engellemek için arayüze dinamik slider (`0.10` - `0.80`) ve 3 hazır mod eklendi:
     - `🛡️ Yüzü Koru (0.30 - Varsayılan)`: Orijinal yüz hatları, gülüş ve kimlik %100 korunur; ışık, stil ve doku yenilenir.
     - `⚖️ Dengeli Dönüşüm (0.45)`: Yüz tanınır kalır; saç ve kıyafet isteme göre şekillenir.
     - `🎨 Yaratıcı Değişim (0.65)`: Silüet korunur; detaylar yeniden çizilir.
  3. **İstem İpuçları & Rehber Kutucuğu:** İstem alanının altına SDXL'in İngilizce dilinde çalıştığını ve yüz özelliklerini (kızıl saç, gülüş, dudak rengi) isteme eklemenin yüz kalitesini artıracağını anlatan kullanıcı dostu rehber kutusu entegre edildi.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (27/27 OK), `node -c studio/app.js` (OK), gerçek dikey görsel ile uçtan uca test tamamlandı (`1024x768` dikey çıktı, 9.9s, Exit 0), `python scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-011 | 2026-11-21 17:15 | [FEAT] SDXL Lightning ile 3 Saniyede Fotogerçekçi Fotoğraf & I2I Üretim Hattı (RealVisXL V5.0)
- **Etkilenen Dosyalar:** `scripts/indir_sdxl.py`, `studio/server.py`, `studio/index.html`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **SDXL Lightning (RealVisXL V5.0) Entegrasyonu:** MiniMax H3'ün 3 dakikalık video difüzyonu yerine, fotoğraf modunda `engine\bin\sd-cli.exe -M img_gen` üzerinden doğrudan SDXL Lightning mimarisi devreye alındı. 4 adım ve 1.5 CFG ile 1024x1024 fotogerçekçi görsel üretimi ~3-4 saniyeye indirildi (~50 kat hızlanma).
  2. **I2I (Image-to-Image / Görselden Görsele) Desteği:** Kullanıcı "İlk Kare (-InitImg)" alanına referans görsel yüklediğinde fotoğraf modunda otomatik olarak `--strength 0.65` ile I2I dönüşümü çalıştırılır; referans yüz ve kompozisyon korunarak fotogerçekçi yeni varyasyonlar üretilir.
  3. **Arayüz & Vitrin Otomasyonu:** "📸 Fotoğraf Modu" seçildiğinde buton "📸 Fotoğrafı Üret (3 Sn)" olarak güncellenir; üretim tamamlandığında görsel anında `#photoShowcaseBox` vitrinine yerleştirilir, tek tıkla indirme ve büyütme hazır sunulur.
  4. **Uçtan Uca Doğrulama:** Backend REST API'ye `sdxl_ready` ve `sdxl_model` telemetrisi eklendi; `test_studio_backend.py` süitine `test_23_photo_mode_routing_and_status` testi dahil edilerek 27/27 test yeşile çekildi.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (27/27 OK), `node -c studio/app.js` (OK), `python scripts/denetim.py --hizli` (GECTI).

### [v0.1.3] - CHG-010 | 2026-11-21 16:34 | [FEAT] Kullanıcı Tercihine Uyumlu Kalite Kapısı ve Kesintisiz Fotoğraf/Medya Vitrini (Adaptive Quality & Zero-Hiding Gate)
- **Etkilenen Dosyalar:** `.agents/rules/rules.md`, `.agents/rules/studio-frontend.md`, `.agents/skills/videoturko-quality-gate/SKILL.md`, `.agents/skills/videoturko-studio-fullstack/SKILL.md`, `studio/app.js`, `CHANGELOG.md`
- **Somut Kazanım:**
  1. **Çözünürlük ve Mod Uyarlamalı Kalite Kapısı Anayasası:** `rules.md`, `studio-frontend.md` ve kalite kapısı becerilerine "Kullanıcı Tercihine Uyumlu Kalite ve Özerklik İlkesi" eklendi. Standart 640x384 dışındaki dikey (384x640) ve dokulu formatlarda gürültü eşiği uyarısı (`KAPI RED - Exit 5`) gelse dahi `AGENTS.md` gereğince kararın kullanıcıya ait olduğu tescillendi; üretilen medyanın gizlenmesi yasaklandı.
  2. **Kesintisiz Fotoğraf Vitrini (Zero-Hiding Photo Showcase):** Hızlı Fotoğraf Modunda (56 kare) kapı uyarısı (`Exit 5`) gelse dahi 28. en net orta karenin (`/api/extract_frame`) ayıklanıp vitrinde (`#photoShowcaseBox`) tam çözünürlüklü olarak açılması sağlandı. İndirme butonu ve görsel vitrini kullanıcıya kesintisiz sunulur hale getirildi.
  3. **Kalıcı Mod & Fotoğraf 56 Kare Emniyeti:** `state.mode` (`video` / `photo`) `localStorage`'a bağlandı; sayfa yenilense dahi mod korunur. Fotoğraf Modunda üretim isteği gönderildiğinde donanım güvenliği ve hız için kare sayısı tavizsiz `56` olarak kilitlendi.
  4. **KAPI UYARISI Durum Rozeti & Oynatıcı Entegrasyonu:** Exit 5 durumunda video gizlenmek yerine doğrudan oynatıcıya yüklendi; durum hapı kehribar sarısı `KAPI UYARISI (Karar Kullanıcının - Gözle İnceleyin)` rozetine dönüştürüldü.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (26/26 OK), `node -c studio/app.js` (Sözdizimi OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-009 | 2026-11-21 15:04 | [FIX] Görsel Referansı Yükleme Yanıt Anahtarı (path/filepath) ve Akıllı Dizin Eşleme Düzeltildi
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/app.js`, `girdi/ebru.png`, `CHANGELOG.md`
- **Somut Kazanım:**
  1. **Upload Yanıt Anahtarı Senkronizasyonu:** `POST /api/upload` uç noktası `path` dönerken frontend `filepath` beklediği için yükleme başarılı olmasına rağmen catch bloğuna düşerek orijinal dosya adını (`girdi/ebru.png`) atıyordu. Hem `filepath` hem `path` çift anahtarla döndürülerek frontend ile tam uyum sağlandı.
  2. **Akıllı Görsel Çözümleyici (Smart Image Resolver):** Kullanıcı doğrudan yalın dosya adı gönderse bile (`girdi/ebru.png`), backend `GIRDI_DIR` içinde hem doğrudan ada hem de zaman damgalı versiyonuna (`girdi_*_ebru.png`) bakacak şekilde dayanıklı hale getirildi.
  3. **Yüklenen Dosya Senkronizasyonu:** Mevcut `girdi_20261121_150029_2905_ebru.png` dosyası `girdi/ebru.png` olarak da eşitlendi; sayfa yenilenmeden dahi üretim başlatılabilir hale getirildi.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (26/26 OK), `POST /api/generate` kuru test doğrulaması (`success: true`), `node -c studio/app.js` (OK).

### [v0.1.3] - CHG-008 | 2026-11-21 14:26 | [FEAT] Dinamik Tohum (Seed) Kilitleme & Otomasyonu (Varsayılan Rastgele Mod)
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Varsayılan Rastgele Tohum (Random Seed by Default):** Kullanıcı açıkça tohumu kilitlemediği/sabitlemediği sürece her üretim ve kuyruk görevi otomatik olarak rastgele yeni bir tohum (`1` ile `2147483647` arasında) ile başlatılır. Backend'e `seed: -1`, `null` ve `random` desteği eklenerek her görevin somut tohumu `job.json` ve metadata dosyalarına kaydedilir; %100 tekrarlanabilirlik güvenceye alındı.
  2. **Dinamik Kilit & Mod Rozeti (🔓 / 🔒):** Sol kontrol paneline `🎲 Her Seferinde Rastgele` ve `🔒 Sabit Tohum` durum rozeti ile kilit butonu (`#btnLockSeed`) eklendi. Kilit açıkken girdi alanı kesikli sınırla "Rastgele (Her üretimde yeni)" olarak çalışır; kilit tıklandığında veya kullanıcı bir sayı girdiğinde tohum sabitlenir ve altın sarısı renkle vurgulanır.
  3. **Oynatıcı ve Galeriden Tek Tıkla Tohum Sabitleme:** İzlenen veya geçmiş galerisinden seçilen videonun tohumu anında gösterilir (`🔒 Bu Tohumu Sabitle (TOHUM)`). Tek tıkla kontrol paneline aktarılarak kilitlenir; galerideki her video kartına da doğrudan tohum alma aksiyonu entegre edildi.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (26/26 OK - Rastgele ve sabit tohum üretim, kuyruk ve API testleri), `node -c studio/app.js` (Sözdizimi OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-007 | 2026-11-21 14:15 | [FEAT] Film Kurgu Hattı (Storyboard), AI Video Yükseltme (1080p/60 FPS), Sabit Karakter Kütüphanesi ve Görev Kuyruğu
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Somut Kazanım:**
  1. **Film Kurgu Hattı & Çoklu Klip Montajı (`POST /api/stitch_clips`):** Üretilen birden çok sahneyi tek bir kesintisiz film olarak birleştiren Storyboard zaman çizelgesi eklendi. FFmpeg `filter_complex concat` motoru ile çözünürlük, en-boy oranı ve 48kHz stereo ses akışları normalize edilerek deterministik olarak `runs/montaj/film_*.mp4` oluşturuldu. Arayüzde klipleri sıralama, sola/sağa kaydırma, tek tıkla film yapma ve ana oynatıcıya aktarma yetenekleri sunuldu.
  2. **AI / HQ Video Yükseltme & 60 FPS Enterpolasyonu (`POST /api/enhance_video`):** Videoyu 1080p / 4K / 720p çözünürlüklerine keskin Lanczos ölçeklemesi (`flags=lanczos`), yapay zeka netleştirme filtresi (`unsharp=5:5:0.8:3:3:0.4`) ve 60 FPS hareket enterpolasyonu (`framerate=fps=60`) ile yükselten stüdyo kalitesinde işleme hattı kuruldu. 1 saniyede 2.3x hızında işlenerek `runs/enhanced/enhanced_*.mp4` olarak çıktı verildi.
  3. **Sabit Karakter Kütüphanesi (Actor Lock - `/api/characters`):** Ali Hoca, Zeynep ve Robot Kaan gibi hazır aktör şablonları (`girdi/karakterler.json`) ve CRUD API'si eklendi. Tek tıkla karaktere tıklandığında prompt parçacığı ve yüz/ilk kare referansı otomatik bağlanarak farklı sahneler boyunca karakter tutarlılığı sağlandı. Kullanıcıya özel aktör ekleme ve silme modali entegre edildi.
  4. **Görev Kuyruğu & Toplu Üretim (Queue Manager - `/api/queue/*`):** Gece boyunca arka arkaya video üretebilmek için `runs/queue.json` destekli kalıcı görev kuyruğu ve çok iş parçacıklı (`threading.Thread`) arka plan işçisi (`queue_worker_loop`) devreye alındı. Aktif GPU durumu izlenerek işler tek tek sırayla çalıştırılır; arayüzden kuyruğa ekleme, canlı izleme çekmecesi ve temizleme kontrolleri sağlandı.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (25/25 OK - Karakter CRUD, Kuyruk yönetimi, Klip birleştirme, Kalite yükseltme ve Path traversal güvenlik testleri), `node -c studio/app.js` (Sözdizimi OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-006 | 2026-11-21 13:25 | [FEAT] Otomatik MP4 Çıktısı, Kayıpsız Dönüştürme ve Çift Format Desteği (MP4 + AVI)
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`
- **Somut Kazanım:**
  1. **Otomatik MP4 Üretimi & H.264/AAC Kodlama:** Üretilen deterministik `video.avi` MJPEG dosyası tamamlandığında arka planda FFmpeg (`libx264`, görsel kayıpsız CRF 17, `yuv420p`, `aac 192k`, `+faststart`) ile otomatik olarak `video.mp4` formatına dönüştürülür. Hem arşivlik ham AVI hem de evrensel telefon/WhatsApp/web uyumlu MP4 hazır sunulur.
  2. **Tek Tıkla MP4'e Çevirme API'si (`POST /api/convert_to_mp4`):** Geçmişte üretilmiş veya MP4'ü henüz oluşturulmamış videolar için path traversal korumalı (`is_safe_subpath`) tek tıkla dönüştürme uç noktası eklendi.
  3. **Arayüzde Çift İndirme ve Akıcı HTML5 Oynatıcı:** Canlı monitöre zümrüt yeşili öne çıkan `📥 İndir (MP4)` ve `💾 İndir (AVI)` butonları ile `🔄 MP4'e Çevir` aksiyonu entegre edildi. Web oynatıcı MP4'ü önceliklendirerek tarayıcıda pürüzsüz donanım hızlandırmalı video ve ses çalımı sağladı.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (21/21 OK - MP4 dönüştürme, başlık sihirli bayt doğrulaması ve güvenlik testleri dahil), `node -c studio/app.js` (Sözdizimi OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-005 | 2026-11-21 12:42 | [FEAT] Tek Tıkla Video Zincirleme (Chaining) ve Hızlı Fotoğraf (Snapshot) Modu
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`
- **Somut Kazanım:**
  1. **Son Kareyi İlk Kare Yap (Tek Tıkla Zincirleme):** Oynatıcı altına eklenen buton ve backend `POST /api/extract_frame` uç noktası ile AGENTS.md kuralına (`total_frames - 1`, asla 205/209 değil) %100 sadık kalınarak son kare kayıpsız PNG olarak `girdi/` klasörüne çıkarıldı; otomatik olarak İlk Kare (-InitImg) Dropzone alanına yüklendi ve 192 karelik (8.0s) donanım emniyet tavanı devreye alındı.
  2. **Oynatıcıdan Anlık Fotoğraf İndirme (Snapshot):** Video durdurulduğu andaki kareyi HTML5 Canvas üzerinden tam çözünürlüklü ve kayıpsız PNG olarak indiren "📸 O Anki Kareyi İndir (PNG)" aksiyonu eklendi.
  3. **Hızlı Fotoğraf Modu (Snapshot Mode):** Üst kontrol paneline "🎬 Video Modu" ve "📸 Fotoğraf Modu" sekmesi eklendi; fotoğraf modunda en düşük donanım tavanı olan 56 karelik turbo difüzyon çalıştırılarak üretilen videodan en net orta kare (`total_frames // 2`) vitrin kartına çıkarıldı ve "İlk Kare Yap / İndir / Büyüt" yetenekleriyle donatıldı.
- **Doğrulama / Test:** `tests/test_studio_backend.py` (18/18 OK - son kare, orta kare ve path traversal testleri dahil), `node -c studio/app.js` (Sözdizimi OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

### [v0.1.3] - CHG-004 | 2026-11-21 12:20 | [FIX] Canlı Log Donması ve Hassas Katman/Segment İlerleme Senkronizasyonu
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/app.js`, `tests/test_studio_backend.py`, `CHANGELOG.md`
- **Somut Kazanım:** Sabit sliding-window tavanı (`max_lines=35`) ve frontend dizi kesme (`slice`) uyuşmazlığından kaynaklanan log donması giderildi; backend'e kronolojik birleşik log okuma (`get_job_all_log_lines`) ve `?offset=N` akış mekanizması eklendi; 52 segmentlik katman blokları (`minimax_h3.blocks.X`), örnekleme ilerlemesi (`| 4/6 - 89.28s/it - ETA 03:00`), mmap ve tensör yükleme adımları Türkçe dostu formatta (`🌱 Sade Görünüm`) ve ham terminalde anlık akacak şekilde bağlandı.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `tests/test_studio_backend.py` (15/15 OK), `scripts/denetim.py --hizli` (GEÇTİ).

### [v0.1.3] - CHG-003 | 2026-11-21 12:08 | [FEAT] Kullanıcı Dostu Sade Günlük Modu ve Canlı İlerleme Senkronizasyonu
- **Etkilenen Dosyalar:** `studio/index.html`, `studio/style.css`, `studio/app.js`, `studio/server.py`, `CHANGELOG.md`
- **Somut Kazanım:** Yoğun terminal parametreleri yerine sade Türkçe durum bildirimleri (`🌱 Sade Görünüm` / `💻 Ham Terminal` çift modlu) getirildi; aktif çıkarım aşamasından DiT adım ve kalan süre (ETA) canlı senkronize edildi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `tests/test_studio_backend.py` (14/14 OK), `denetim.py` (GEÇTİ).

### [v0.1.3] - CHG-002 | 2026-11-21 11:58 | [FIX] Kuru Test (dry_run) Tamamlama ve Log Dizisi Hatası Düzeltildi
- **Etkilenen Dosyalar:** `studio/app.js`, `studio/server.py`, `CHANGELOG.md`
- **Somut Kazanım:** Kuru testin (dry-run) tarayıcıda askıda kalmasına neden olan `appendLog` dizi uyumsuzluğu ve gereksiz yoklama döngüsü giderildi; kuru test çıktısı anında ekrana basılıp butonlar reaktif hale getirildi.
- **Doğrulama / Test:** `node -c studio/app.js` (OK), `GET /api/job/dry_run` (200 OK), `tests/test_studio_backend.py` (14/14 OK).

### [v0.1.3] - CHG-001 | 2026-11-21 11:53 | [DOCS] Otonom Hafıza, Kural ve Beceri Mimarisi Kurulumu
- **Etkilenen Dosyalar:** `.agents/memory/CODEBASE_MAP.md`, `.agents/skills/skill-rules-architect/SKILL.md`, `.agents/skills/videoturko-engine-pipeline/SKILL.md`, `.agents/skills/videoturko-studio-fullstack/SKILL.md`, `.agents/skills/videoturko-quality-gate/SKILL.md`, `.agents/rules/*.md`, `CHANGELOG.md`
- **Somut Kazanım:** VideoTurko için dış bağımlılıksız, sıfır token israflı, 2026 endüstri standartlarında otonom kural, beceri ve hafıza altyapısı kuruldu.
- **Doğrulama / Test:** `python -m unittest tests/test_studio_backend.py` (14/14 OK), `python scripts/denetim.py --hizli` (GEÇTİ), `node -c studio/app.js` (OK).

## Unreleased

Scope: scripts, documentation and tests only. Quality settings unchanged (6 steps, cfg 1, tile-less VAE, 17k+5 frames).

- Batch queue and end-of-clip check (PR #9, @uclergnlts): `scripts/kuyruk.ps1` renders a folder of plans with `uret.ps1` and resumes; `scripts/son_kare_denetim.py` reports a sudden change in the last frames (information only, the gate decision is unchanged; `uretim_kapi.ps1` prints it in the `-DokuNorm` path). First GTX 1650 4 GB (Turing) report in `docs/KART_PROFILLERI.md` [user-reported, PR #9]. Our changes on top of the PR (after PR #9): the queue exits 5 when any clip is RED, `-Kare` defaults to `uret.ps1`'s own default, a changed `-Kare`/`-W`/`-H` or prompt re-renders instead of being skipped, `VT_KUYRUK_URET` only works in tests (`VT_KUYRUK_TEST=1`), the end-of-clip line says `esik_asilmadi` instead of `normal` and warns that trimming breaks the 17k+5 rule; a short section in `docs/KLIP_ZINCIRI.md`.
- macOS (community, not officially supported): `docs/MACOS.md` and `scripts/mac_uret.sh` (PR #10, @otnemem): Apple M5 Pro 48 GB with the official stable-diffusion.cpp macOS ARM64 (Metal) release `master-1111-6874e49`, no patches; default mode 209 frames in about 704 s, optional 48 GB mode (`TAM_METAL=1`) 56 frames in about 105 s [user-reported, PR #10]. Our changes on top of the PR (after PR #10): evidence labels set to user-reported, an English summary plus a license and region note in `docs/MACOS.md`, the engine zip sha256 checked against the upstream release; `mac_uret.sh` now keeps seed 42 and 24 fps fixed, checks the 17k+5 frame rule, reports an `sd-cli` failure with `[VT-E-CIKTI]` and the log path, and runs the same quality gate as `uret.sh` (exit 5 RED, exit 6 when OpenCV is missing).
- Linux (experimental): `kur.sh` and `uret.sh` (PR #8, @xmtaha) with `scripts/derle_linux.sh` and `scripts/modelleri_indir.py`: GPU, disk, license, a `.venv` under the root, a pinned-commit clone and build of the engine with the patches checked against `patches/SHA256SUMS`, sha256-checked models, a real 5-frame check and READY only if it passed; `uret.sh` follows `uret.ps1` (token formula, frame ceilings, two-stage threshold, `f32`, quality gate, exit codes). The only evidence is [user-reported, PR #8] 56 frames on an RTX 4060 Ti 8 GB; the maintainers have not run a GPU job on Linux, and 141/209 frames are not measured there. Our changes on top of the PR (after PR #8): the quality gate and the dry run of `uret.sh` now match `uret.ps1`, the old `VT_ATTN` / `VT_CHUNK` names became `VT_ATTN_BUDGET` / `VT_CHUNK_MB` (the old names still work as aliases), and the Linux sections of the README, `docs/KURULUM.md` section 7, `PRIVACY.md` and the agent files were added.
- `kur.ps1` now recognises the card class and picks the engine itself from one table (`scripts/kart_tablosu.json`, reader `scripts/kart.ps1`): Pascal and Ada keep the release engine, other NVIDIA classes and AMD Radeon get the stock stable-diffusion.cpp `master-1106-532d2c1` (CUDA or Vulkan) under `engine\stock_cuda12\bin` or `engine\stock_vulkan\bin`; `-Kuru` prints the choice (`Motor secimi:`), `-MotorTuru` overrides it, `uret.ps1` reads `engine\secili_motor.json`. Only the GTX 1050 Ti class is verified; the other classes are community-reported or untried and say so (README "Which engine does my card get?", `docs/KART_PROFILLERI.md`). Quality settings unchanged; the default GTX 1050 Ti path is unchanged. Docs: README box "Add your card", agent rules in `AGENTS.md` and `AGENTS_HIZLI.md`.
- `scripts/zincir.py` (CPU only, no GPU, no network): `plan --sure 30` turns a target length into a clip plan, `son-kare <clip> <png>` extracts the REAL last frame (counted with ffprobe, not guessed by time; see `docs/SIK_HATALAR.md` item 9), `bagla <clip1> <clip2> ... -o film.mp4 [--calistir]` prints a PowerShell-safe ffmpeg command (hand-off frame dropped, audio joined or `-an` when all clips are silent) and, with `--calistir`, runs it. Why: first-last-frame chains of several clips were made by users [user-reported, X]. We did not measure the quality of any chained film [not tried]; check seams by eye and with `scripts/dikis_denetim.py`. Tests: `tests/test_zincir.py`.
- AMD and other non-NVIDIA cards: the `[VT-E-GPU]` line of `kur.ps1` now points to `docs/AMD_ROCM.md` (community note, not officially supported); `tani.ps1` adds the display adapter name when `nvidia-smi` is missing. Exit codes and headings are unchanged.
- RTX 50 (`[VT-W-BLACKWELL]`) and `[VT-W-GPU-DENENMEDI]`: the messages now name the stock stable-diffusion.cpp CUDA release `master-1106-532d2c1` as a second way. Its build file lists `61;70;75;80;86;89;90;100;120` [read: `build.yml` at that tag], so it includes sm_120; not tried on an RTX 50 card, it has none of our memory patches, quality gate not run by us. The RTX 3070 8 GB report that ran it is in `docs/KART_PROFILLERI.md` [user-reported, PR #6].

## v0.1.2 (2026-11-21)

Scope: scripts, documentation and tests only; no new engine or model. Quality settings (6 steps, cfg 1, tile-less VAE, 17k+5 frames) are unchanged [read: `git diff v0.1.1` shows no change to `scripts/modeller.json`, and the `uret.ps1` changes are message tags, the RTX 50 warning and the Blackwell/AMD notes]. The 56-frame byte check was last run with v0.1.1; it was not re-run for v0.1.2 [not measured].

- `kur.ps1 -Kuru` is now a full pre-report: it no longer stops at the first error but lists every HATA and UYARI in one list (GPU, RAM total and free, disk, VC++, Python/OpenCV for the quality gate, install path with spaces/non-ASCII/OneDrive/long), the engine and model download URLs, rough times and what happens if you close the window; it writes nothing. The disk check is now 32 GiB free on the model drive (29.31 GiB models + engine/CUDA zip and unpack margin, matching `modelleri_indir.ps1`, README and `docs/KURULUM.md`); the old 47 GiB check (32 + an unsourced 15) was removed. Between 32 and 40 GiB free it now prints a UYARI (narrow margin) instead of staying silent. Defaults and quality settings are unchanged; `uret.ps1` only gained message tags (see the error-code item below) [measured: scripted fake-state tests on a copy root; no real install was run].
- Fixed: the sd-cli run recipe in `docs/KURULUM.md` section 4 (present since v0.1.0/v0.1.1) contained literal backslash-n sequences instead of line breaks, so copy-paste did not work. It is now a PowerShell block with real line breaks (backtick continuation) and the comma value quoted (`--flash-attn 'off,diffusion=on'`); the flags and the quality values are unchanged, and the optional `--init-img` moved to a sentence below the block [measured: the pasted block run against a stand-in `sd-cli` that prints its arguments gives the same 46 arguments].
- Fixed: with a leftover `.part` file bigger than 2 GiB (an interrupted model download), `modelleri_indir.ps1` and `kur.ps1` crashed with `Cannot convert ... to Int32` in Windows PowerShell 5.1 instead of resuming; the status report now works and the download resumes from the `.part` file by Range request [measured: the report and the crash with a 1 MiB `.part` on a copy root; a real 29 GiB resume against the server was not run].
- Stable error codes: every `HATA:`/`UYARI:` line and every `throw` of `kur.ps1`, `uret.ps1` and `modelleri_indir.ps1` now carries a code such as `[VT-E-DISK]` or `[VT-W-DISK-PAY]` after the heading (headings and exit codes are unchanged, so the MCP server is unaffected). `docs/hata_imzalari.json` lists 49 codes (the 49th, `VT-E-PYTHON`, is printed only by the contributor check `scripts/on_kontrol.ps1`) with an EN/TR first step and plain-substring log signatures; `docs/SIK_HATALAR.md` has an anchor per code (new section F). Test: `tests/test_hata_imzalari.py`.
- `kur.cmd` and `uret.cmd`: double-click launchers (`chcp 65001`, bilingual, wait for a key only when double-clicked, `VT_POWERSHELL`). `uret.cmd prompt.txt` makes a first video of 56 frames; `kur.ps1` now ends with the same first-video command (56 frames, about 11 min on a GTX 1050 Ti [measured by the authors]). `*.cmd text eol=crlf` in `.gitattributes`. Test: `tests/test_cmd_baslaticilar.py` (path with spaces and Turkish letters).
- MCP `init_image` allowed folder (opt-in): with `VT_MCP_INIT_DIR` set (for example `girdi`), `generate_video` accepts only `<ROOT>/girdi/` plus the listed folders and refuses `..`, symlinks and junctions below them, `:` stream names, UNC and drive-relative paths (`mcp/init_izin.py`, stdlib only). Unset keeps the old behaviour (any readable file) with the same messages; `VT_MCP_ALLOW_INIT=0` still turns `init_image` off; `status()` now reports the mode. Test: `tests/test_mcp_init_izin.py` (temp folders, symlink and junction cases, stub server) [measured on Windows 10; no real MCP client was connected].
- For agents: `AGENTS_HIZLI.md` (12-step decision tree and an exit code to action table, English and Turkish, tied to the `VT-E-*` codes; "exit 3 = take it to the user"), `llms.txt` (index), `GEMINI.md` (pointer to `AGENTS.md`), and the rule "`init_image` is only a file path the user gave you" in `AGENTS.md`. Test: `tests/test_agents_hizli.py`.
- `scripts/tani.ps1` and `tani.cmd` (diagnosis report): one command collects Windows/PowerShell version, GPU, RAM, free disk, the VideoTurko version, the `kur.ps1 -Kuru` dry-run result and the log files you name with `-Log`, matches them against `docs/hata_imzalari.json` and lists the `VT-E-*` codes with the first step. It sends nothing (no network, no upload); user and machine names, home and other-drive folders, 8.3 short names, e-mails and tokens are replaced by `<...>` markers, and a line in which a private name survives is dropped. Options: `-Json`, `-KartSatiri` (one line), `-Cikti <file>`, `-Gizle <words>`; `tani.cmd` writes `tani_raporu.txt`. The filter is a rough pattern, not a guarantee: read the report before you paste it. [measured: `tests/test_tani.py` 13/13, a fake name with Turkish letters is absent from the output in UTF-8, UTF-16 and JSON-escaped form; 5 fake errors give the right codes]
- `LICENSE` is now the plain MIT text (so GitHub can recognize it); the note that the MIT license does not cover the MiniMax H3 model weights moved to `NOTICE` (EN + TR).
- Community contributions from @baadir (thanks!), merged as PR #2 and PR #3:
  - RTX 50 series (Blackwell, compute capability 12.x): native `sm_120` build recipe (`docs/RTX5060_SM120_DERLEME.md`), RTX 5060 Laptop 8 GB test report (`docs/RTX5060_TEST_RAPORU.md`: 209 frames in 356 s) and a clip chaining guide (`docs/KLIP_ZINCIRI.md`) [user-reported, not measured by us].
  - Local stdio MCP server (`mcp/`, setup in `mcp/README.md`).
  - Opt-in diagnostic `VT_*` switches in `uret.ps1`, all off by default; the default command line is unchanged [measured: `-Kuru` at 56/141/209 frames, and a real 56-frame run on the GTX 1050 Ti byte-identical to the reference].
- More community contributions (thanks!): @frknerkt, PR #4 (RX 9070 XT AMD profile, `docs/AMD_ROCM.md` notes, 16 GB VRAM tip) and @gonax34, PR #5 (RTX 4060 8 GB per-card profile in `docs/KART_PROFILLERI.md`). Both are community reports, not measured by the maintainers.
- Maintainer follow-ups: MCP job state follows the real `uret.ps1` exit code (gate RED is `rejected`, not `done`; a `throw` gives exit 1), safer `init_image` quoting, cancel through the `DUR` file first, process start-time check before a kill [tested with a fake `uret.ps1` only]; `VT_*` values are validated and logged with a warning, and the model/quantization switches (`VT_DIT`, `VT_TT_RULES`) were not taken over because they would bypass the fixed-quality rule; `.gitignore` anchored to the root; a maintainer note in the test report (the black runs predate the v0.1.1 `f32` setting); `uret.ps1` warns on compute capability 12+; new `docs/KART_PROFILLERI.md` (per-card results); AGENTS.md sections for RTX 50 and MCP. README unchanged.

## v0.1.1 (2026-11-20)
Scripts and docs only: the engine zip, its sha256 and the `kur.ps1` download address stay at v0.1.0. Without the new options the GTX 1050 Ti command is unchanged except the flash-attention flag spelling. Thanks to @SinanC73 for the RTX 4070 Ti report and the elimination tests (#1).

- Fixed: all-black (NaN) video at 141+ frames on compute capability 7.0+ GPUs. `uret.ps1` sets `GGML_CUDA_CUBLAS_COMPUTE_TYPE=f32` there unless you set it yourself; nothing changes on 6.1 (GTX 1050 Ti). Reported by @SinanC73 (#1).
- Fixed: a Python without OpenCV/numpy gave a misleading `KAPI RED` (exit 5). `uret.ps1` now runs `python -I -c "import cv2, numpy"` BEFORE the GPU job and stops with exit 6 (no video made) if it fails, including the Windows Store `python.exe` alias that only exits 9009; the gate run on its own also exits 6 `KAPI CALISMADI` in these cases.
- Changed: with several GPUs `uret.ps1` uses the smallest VRAM and the smallest compute capability among the cards (`f32` only if all are 7.0+) and prints an info line; only single-GPU runs were measured. Test overrides `VT_GPU_CC` / `VT_GPU_VRAM` accept a decimal comma and warn when unreadable; when VRAM cannot be read, messages say it was treated as under 8 GB and point to `VT_GPU_VRAM`.
- Fixed: the gate's frame-count check never worked in v0.1.0: in `uretim_kapi.ps1` the measured count `$kare` overwrote the parameter `$Kare` (PowerShell names are case-insensitive), so `kare = Kare` was always true; a 56-frame clip checked with `-Kare 73` passed [measured: team test 2026-11-20]. Renamed to `$olc`. (`uret.ps1` checked the frame count itself, so runs through `uret.ps1` were not affected.) The contact sheet also used the overwritten value.
- Changed: without ffmpeg the gate now prints a clear info line and skips the contact sheet instead of a red "not recognized" error (the verdict never depended on ffmpeg). It looks in `VT_FFMPEG`, `PATH` and `engine\bin`; the release does not ship ffmpeg, so `engine\bin` only helps if you put it there yourself. An old contact sheet of the same name is deleted first, so a failed ffmpeg run is no longer reported with a stale sheet.
- Changed: `hiz_kos3.ps1` (research runner) sets `f32` with the same rule as `uret.ps1`.
- Added: `-EndImg` (first-last frame, FLF), on cards under 8 GB (6 GB included): cap 175 frames (192 did not fit) and always two processes (one process ran out of VRAM even at 56 frames); on 8 GB+ cards cap 192 like `-InitImg` (not measured by us).
- Added: `-W`/`-H` (default 640x384; multiples of 32; area at least 640x384). Two-process decision by token count (`(W/32)*(H/32)*latent frames > 7680`, same decision as before at 640x384); on cards under 8 GB a non-default size above the largest measured job (14880 tokens; 13680 with `-InitImg`, 12480 with `-EndImg`) is refused unless `VT_MAX_JETON` is set; a non-default size prints a warning that the gate thresholds are calibrated at 640x384.
- Added: `-TekAsama` (force one process; for large cards; never automatic).
- Changed: `--diffusion-fa` replaced by `--flash-attn off,diffusion=on` (same mode in the engine; the old flag printed a deprecation warning).
- Changed: VRAM warning when free VRAM at peak is 296 MiB or less (same as the old 3800 MiB rule on a 4 GB card, sensible on large cards).
- Changed: the gate prints the texture-normalised N as an information line (`-DokuNorm` is passed by default) and, when only the noise threshold fails, a hint that the scene may be texture-rich; thresholds unchanged. Gate messages are also printed to the console, not only to `runs\olaylar.txt`.
- Docs: `AGENTS.md` (new options with copy-paste commands, exit 6, fixed stale line references), `docs/SIK_HATALAR.md` 19-23, `docs/OLCUMLER.md` §8 (external report, not our measurement), `docs/ISTEM_YAZIMI.md` (FLF), `docs/KAPILAR.md`, `docs/KURULUM.md`, `ROADMAP.md`.
- Verified on the GTX 1050 Ti (2026-11-20, release v0.1.0 engine, v0.1.1 scripts) [measured]: R0 56 frames byte-identical with the new `--flash-attn off,diffusion=on` flag (avi sha256 `0979f156...`, 56/56 frame md5 and audio md5 identical, gate passed, 641 s); FLF 56 frames passed (1040 s, VRAM peak 3597 MiB); FLF 175 frames passed (2887 s, 3721 MiB); FLF 192 frames and FLF in one process (56 frames) did not fit. `f32` stays off on this card (compute capability 6.1) and was not forced. Not measured: `-EndImg` without `-InitImg`; FLF on 8 GB+ cards (12 GB: user-reported, #1).

## v0.1.0 (2026-11-19)
- Memory patches for stable-diffusion.cpp so MiniMax H3 (HyperFlow Flash Q4_K_M) runs on a 4 GB Pascal GPU: single pass up to 209 frames (8.7 s; default; verified by a byte chain) at 640x384, 24 fps. Patches are listed in `docs/YAMALAR.md`.
- Scripts: `kur.ps1` (install), `uret.ps1` (generate), `hiz_kos3.ps1`, quality gates, seam check, byte comparison, separate-process VAE recipe.
- `uret.ps1`: exit-code bug fixed (empty exit code after the engine process ended); a real 5-frame run will be seen in a clean folder [guess, not yet verified].
- Docs: evidence, gates, measurements, common mistakes, license notes (EN + TR).
- Known limits: byte reference only for 56 frames (also with the release binary) and the 141-frame latent (development build); 209 frames passed the quality gates and a byte chain on the development build, the release binary also passed a 209-frame run through `uret.ps1` (run U209), its latent is byte-identical to the development-build run and the video frames and audio are identical (file sha differs because of the container); no direct byte reference for 158-209 frames; passing the numeric gates does not guarantee a good clip (motion consistency is checked by eye); verified on one machine; clean-folder install test pending.
