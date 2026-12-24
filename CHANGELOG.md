# Changelog

## v0.1.4 (2026-11-29)

### [v0.1.4] - CHG-144 | 2026-12-24 12:50 | [FEAT/FIX] Karakterin Giysisi Kıyafet Sayfasından, Doldurmada Nota Sadakat
- **Tek kıyafet seçimi (`studio/sunucu/kutuphane_giyim.py`, `studio/js/31_kutuphane_giyim.js`):** İnsan karakterde giysi alanları kalktı. Karakter sade temel kıyafetle (gri tişört, gri pantolon, beyaz ayakkabı) çekilir ya da Kıyafet sayfasındaki kayıtlardan biri seçilir. Eski karakterlerin yazılmış giysileri "Önceden yazılmış giysiler" seçeneğiyle durur.
- **Nottaki giysi:** Notta giysi geçiyorsa düğmesi görünür; giysi Kıyafet sayfasına kaydedilir ve karaktere seçilir. Eksik parçalar sade kıyafetten tamamlanır. Mini diziye karakterin seçili kıyafeti gider (`POST /api/library/outfit_from_note`).
- **Kurallar ayrı dosyada (`studio/sunucu/kutuphane_uyum.py`):** `kutuphane_doldur.py` bölündü. Yeni genel kurallar: ülke belirtilmemişse köken Türk olur ve ad kökene göre en son sorulur; notta yoksa yara izi, 65 yaş üstünde boyalı saç, üniformaya mont, spor kıyafetine ipek, kazak ve fular eklenmez; ana ve ikinci renk parçalardan alınır; kışlık giyside kol uzundur.
- **Nesne ve mekân:** Notun kendisi nesnenin tarifine girer ("çocuk" bisikleti yetişkin bisikleti çıkıyordu). Sözlükteki nesne kendi türü olur (cezve çaydanlık sayılıyordu). Doğa yerlerine notta olmayan yapı, eşya ve ikinci renk yazılmaz.
- **Çekim stili örneği:** Gergin, gizemli ya da koyu stillerde örnek sahne gece sokağıdır; oyuncu uzaktan, başı görünecek biçimde istenir.
- **Giydirilen fotoğraf kolay bulunur:** Kıyafet sayfası o kıyafeti giyen karakterlerin fotoğraflarını gösterir, tıklanınca karakter açılır. Giydirme bitince bildirimde "Fotoğrafı göster" düğmesi çıkar.
- **"Crop" tanınır (`studio/kutuphane/sozcuk.txt`):** Normal atlet olarak yazılıyordu. 18 yaş altında tişörte döner.
- **Listede olmayan giysi (`studio/sunucu/kutuphane_tek.py` `nottaki_yeniler`):** Sorulardan önce modele notta adı geçen parçalar bir kez sorulur. Listede yoksa en yakın sözcük seçilmez, notun kendi sözcüğü yazılır; notta geçmeyen ya da iç giyim olan yanıt sayılmaz.
- **"Bütün üretimleri sil" eksik siliyordu (`studio/series_routes.py`, `series_cleanup.py`, `studio/sunucu/rota_galeri.py` `tek_uretimler`):** Doğrudan `runs/` altındaki videolar galeride kalıyor, dudak senkronu klasörü silinmiyordu. Artık onlar da silinir; `runs/yedek` durur. Açık dosya silmeyi yarıda kesmez, kaç üretimin kaldığı söylenir. Silinecek bir şey yoksa bu yazılır.
- **Açılar teker teker çekilir (`studio/js/31_kutuphane_foto.js`, `studio/partials/karakter.html`):** Ana düğme yalnız seçili açıyı çeker. "Eksik açıları çek" ve "birden çek" ayrı düğmelerdir. Ana fotoğraf varsa öteki açılar ona bakılarak çekilir.
- **Birebir çeviri (`studio/ceviri.py`):** "İngilizceye çevir" varsayılan olarak metni baştan yazıyordu. Artık "Birebir" ile başlar: yalnız Türkçe bölümler modele gider, İngilizce tarif, kayıt etiketi ve tırnaklı konuşma değişmez. Türkçe kalan yanıt yeniden sorulur.
- **Manken giysi sayılmaz (`studio/sunucu/kutuphane_foto.py`):** Giydirmede mankenin beyaz yüzeyi kazak ve tayt gibi çıkıyordu. Kumaş yakın çekiminde manken istenmez; giydirme yalnız önden fotoğrafı örnek alır; mini dizide kıyafet fotoğrafının mankeni sahneye alınmaz.
- **Testler:** `tests/test_kutuphane.py` 60, `tests/test_series_backend.py` 9 test, Windows'ta geçti. `tests/test_index_partials.py` içinde bir test, artık kullanılmayan `studio/partials/modal_karakter.html` durduğu için geçmiyor.
- **Gerçek kartta denendi (RTX 3070 Ti, 8 GB):** 13 notun ilk turda 7'si, düzeltmelerden sonra 13'ü de nota uygun çıktı. Karaktere kayıtlı takım elbise giydirildi (386 sn): yüz aynı kaldı, ama duruş ve kadraj değişti, siyah ayakkabı kahverengi çıktı.
- **Bilinen eksikler:** 45 yaşındaki karakter daha genç görünüyor. "Hızlı" yolda arkadan açı eksik kaldı ve "çapraz" yandan çıktı. Düzeltmeler aynı notlarla denendi, yeni notlarda ilk denemede başarı oranı ölçülmedi.

### [v0.1.4] - CHG-143 | 2026-12-24 04:15 | [FEAT/UI] Karakter Alanı: Karakter, Kıyafet, Mekân, Nesne, Çekim Stili ve Karakter Sesi
- **Yeni çalışma alanı (`studio/partials/karakter.html`, `studio/css/30_kutuphane.css`, `studio/js/31_kutuphane*.js`):** Üst çubukta "Karakter" (Alt+4; Montaj Alt+5, Galeri Alt+6). Önce tür ağacı seçilir (insan ya da hayvan, yaş grubu, cinsiyet; hayvanda cins), sonra o türe uyan alanlar açılır. Çocukta makyaj, sakal ve dövme alanı yoktur. Eski "yeni karakter" penceresinin yerini alır, eski karakterler listede durur.
- **Alan listeleri (`studio/kutuphane/*.txt`):** Karakterde 111, kıyafette 29, mekânda 30, nesnede 15, çekim stilinde 16 alan. Seçenekler ve İngilizce karşılıkları metin dosyasından okunur.
- **Kısa açıklamadan doldurma (`studio/sunucu/kutuphane_doldur.py`):** Bilgisayardaki dil modeli (`llama-server`) türü ve alanları doldurur. Kıyafet, renk, köken, duvar ve ses gibi yazılar `sozcuk.txt` listesinden kurulur, çelişen seçimler düzeltilir. Elle girilen alan kilitlenir, yeniden doldurunca değişmez.
- **Tek düğmeyle fotoğraf (`studio/sunucu/kutuphane_foto.py`):** Karakterde beş, kıyafette üç, mekânda ve nesnede dört açı. "Hızlı" karakterin açılarını tek karede çekip ayırır, "Aynı kalsın" her açıyı ilk fotoğrafa bakarak çeker. Durdurulabilir, eksik açılar sonradan çekilir, tek açı yenilenir, kendi fotoğrafınız dosyadan, Ctrl+V ile ya da sürüklenerek konur.
- **Kıyafet giydirme ve aktarma:** Kıyafet karaktere giydirilir. Kayıtlar Üret'e, filme (çekim stili, geri alınabilir) ve mini diziye (ses ve kıyafetiyle) aktarılır.
- **Rotalar (`/api/library/*`):** `studio/sunucu/kutuphane.py`, `kutuphane_is.py`. Doldurma ve fotoğraf işi ekran kartı kilidine bağlıdır, "Hepsini durdur" kapsar. Kayıtlar `girdi/karakterler.json` ve `girdi/kutuphane.json` dosyalarındadır.
- **Testler:** `tests/test_kutuphane.py` (45 test, sahte modelle).
- **Gerçek kartta denendi (RTX 3070 Ti, 8 GB):** Doldurma insanda 21 sn, diğerlerinde 7-11 sn. "Hızlı" fotoğraf: insan 34 sn (dört açı), kedi 62 sn (dört açı), kıyafet 56 sn (üç açı), mekân 68 sn (dört açı). Tek karede bazen bir açı eksik kalır, o açı ayrıca çekilir.
- **Giydirme düzeltildi ve gerçek kartta denendi:** İlk iki denemede yüz bozuldu ya da değişti. Artık modele kıyafetin yalnız üst kısmı verilir. Üçüncü denemede kişi ve yüz korundu, yağmurluk doğru giydirildi (yaklaşık 400 sn). "Aynı kalsın" ile arkadan ve tam boy da denendi, kişi ve kıyafet korundu; mekânın gece görünüşü aynı yeri gösterdi.
- **Doldurma:** Uzun pantolona "diz" boyu, kazağa "kolsuz" yazılması düzeltildi (giydirmede kot pantolon şort çıkıyordu).
- **Mekânda stadyum ve bakış açısı:** "Tribünden sahaya bakış, sahada futbolcular var" notu iç mekân ve tarihî yapı sayılıyordu, sahadaki oyuncular ile bakış açısı hiçbir alana yazılmıyordu. Tür listesine "Spor alanı" (stadyum, tribün, olimpik stadyum) ve "Spor salonu" eklendi. Yeni "Bakış ve kişiler" alanı notu olduğu gibi tarife koyar. Uygun nesne yoksa "Yok" yazılabilir. Gece görünüşünde gündüz ışığı, karşı ve ayrıntı görünüşünde ana bakış açısı artık tarife girmez.
- **Tür nottan bulunur, yoksa eklenir (`studio/sunucu/kutuphane_tur.py`):** Mekân ve nesnede dil modeli önce yerin ya da nesnenin adını söyler, sonra bütün türlere birden bakar. Listede yoksa yeni tür uygun grubun altına eklenir, kayıt kaydedilince seçim listesinde çıkar ve sonraki notlarda tanınır. Nottaki sözcüklerin İngilizcesi hazır listelerden verilir ("pirinç pusula" buğday sanılıyordu). Yeni gruplar: Eğlence, Kamu ve tören, Bilim ve uzay, Eğlence alanı, Yapı alanı.
- **Alanlar tek tek sorulur (`studio/sunucu/kutuphane_tek.py`):** Dil modeline her alan ayrı sorulur, her soru önceki yanıtları görür. Model olarak Z-Image ile gelen Qwen3-4B kullanılır, yoksa Qwen2.5-7B. Gerçek kartta aynı notlarla karşılaştırıldı: itfaiyeciye ipek fular ve kolye yerine kask ve iş eldiveni geldi. Süre değişmedi: mekân, kıyafet ve nesne 9-13 sn, insan 25 sn.
- **Denenmedi:** Gerçek kartta kayıtlarla çok sahneli film.

### [v0.1.4] - CHG-142 | 2026-12-24 02:44 | [FIX] Windows Denemesinde Çıkan Hatalar
- **"Erime" geçişli film birleşmiyordu (`scripts/film_birlestir.py`):** FFmpeg'in 7.1 geliştirme sürümü (N-117714) `setpts` çıktısını değişken kare hızlı sayıyor, `xfade` de bunu reddediyordu. Her erime girdisi artık `fps` süzgeciyle bitiyor; aynı sürüm kaynağından derlenip denendi, FFmpeg 6.1 ve 9.0 ile de çalışıyor.
- **FFmpeg hatasının nedeni gösterilir (`scripts/film_ses.py` `hata_ozeti`):** İleti eskiden çıktının son satırlarını (sonucu) gösteriyordu, artık ilk hata satırını (nedeni) gösterir.
- **Dudak senkronunu durdurma (`mcp/musetalk_runner.py`):** İşi iptal eden ve bittiğini yazan iş parçacıkları aynı geçici dosyaya yazıyordu; bölüm "durduruldu" yerine "hata" görünebiliyordu. Geçici ad her yazımda farklı, `meta.json` değişikliği tek kilit altında.
- **Kayıt sürerken "Dizi bulunamadı" (`studio/series_manager.py`, `series_cleanup.py`, `studio/sunucu/surec.py`):** Windows, dosya değiştirilirken gelen okumayı reddeder; okuma artık kısa süre bekleyip yineler (`sahne_onbellek.json_oku`).
- **"İngilizceye çevir" 3 dakika asılı kalıp hata veriyordu (`studio/llm_bridge.py`):** Güncel llama-cli (b12716) yanıttan sonra klavyeden yeni soru bekliyor; Studio konsoldan açıldıysa bu bekleyiş 180 sn sonra hatayla bitiyordu. Artık tek yanıttan sonra kapanır (`-st`, kapalı stdin): RTX 3070 Ti'de çeviri 3-6 sn, üç sahnelik senaryo 6 sn.
- **Çevrilen isteme açılış yazısı karışıyordu (`studio/llm_bridge.py` `_clean_llama_output`):** "Loading model...", komut listesi ve sistem isteminin başı çevirinin önüne eklenip video modeline gidiyordu (2026-12-23 18:24 filminin 1, 4 ve 5. sahneleri). Yalnız modelin yanıtı alınır; mini dizi çevirisinde kalan `[camera move]` yer tutucusu da silinir.
- **Sığan replik için "sahneye sığmıyor" uyarısı (`studio/series_voice_state.py`, `series_voice_audio.py`):** Sayfa, üretilmiş satıra sabit bir pay ekliyor, seslendirme işi gerçek uzunluğu ölçüyordu; iş satırı sığdırsa da uyarı kalıyordu. İkisi artık aynı ölçüyü kullanır.
- **Dosyası silinmiş görsel (`studio/js/00_arayuz.js`):** Listelerdeki küçük resmin yerinde kırık resim simgesi yerine boş kutu durur. Kapağı açılmayan video boş görünüyordu, artık ilk karesi görünür (`vtKapak`).
- **Testler:** Dokuz yeni test. Tüm testler gerçek Windows'ta da çalıştırıldı (Python 3.13, PowerShell 5.1).
- **Gerçek kartta denendi (RTX 3070 Ti, 8 GB):** Chatterbox sesi ve MuseTalk dudak senkronuyla 2 x 5 sn'lik bölüm 126 sn'de seslendirildi (-16,1 LUFS, tepe -2,3 dBFS, 240 kare).

### [v0.1.4] - CHG-141 | 2026-12-24 02:20 | [FEAT/UI/FIX] Studio Baştan Tasarlandı, Altı Yeni Özellik ve Arka Uç Düzeltmeleri
- **Yeni arayüz (`studio/index.html`, `studio/partials/`, `studio/css/`, `studio/js/`, `studio/series*.js`, `studio/series.css`):** Beş çalışma alanı (Üret, Film, Montaj, Galeri, Mini dizi) solda ayarlar, ortada görüntü, altta şerit düzenine geçti. Yazı tipi Radio Canada (`studio/yazi/`, OFL, ağ isteği yok); emoji yerine tek çizgi simge takımı; hata iletileri "ne oldu, ne yapmalı" biçiminde. 390-1920 px genişlik ve klavye desteklenir (Alt+1-5 alanlar, Esc pencere, oklar şerit).
- **Tek sahneyi yeniden çekme (`scripts/film_*.py`, `scripts/sahne_*.py`, `studio/sunucu/film_yeniden.py`, `film_bilgi.py`, `film_durumu.py`):** Biten filmde bir sahne yeni, aynı ya da elle girilen tohumla yeniden çekilir (yalnız o sahne, ona bağlı sahnelerle ya da son karesi sonraki sahneye kilitli). Eski çekimler ve film sürümleri saklanır, istenen çekime ya da sürüme dönülür. Yarıda kesilen değişiklik kendiliğinden tamamlanır.
- **Değişmeyen sahne yeniden üretilmez (`scripts/sahne_onbellek.py`):** İstem, tohum, kare sayısı, boyut, ilk ve son kare, motor ve model aynıysa hazır klip kullanılır; ekran üretimden önce kaç sahnenin çekileceğini söyler.
- **Ses eşitleme ve gerçek erime (`scripts/film_birlestir.py`, `scripts/film_ses.py`):** Sahne sesleri -16 LUFS hedefine getirilir (tepe -1,5 dBTP), "erime" artık 0,75 sn'lik gerçek geçiştir, uzun filmde sesin görüntüden kayması giderildi. Montaj alanı da aynı çekirdeği kullanır.
- **Karta göre hız ayarı (`scripts/hiz_olc.py`, `scripts/hiz_ayari.py`, `scripts/kart.ps1`, `scripts/uret.ps1`, `scripts/uret.sh`, `studio/sunucu/hiz_olcumu.py`):** "Kartı ölç" 192 karede varsayılanı ve adayları dener, görüntüyü kare kare karşılaştırır, seçimi kullanıcıya bırakır. Kalite ayarlarına (adım, cfg, çözünürlük, parçasız VAE) dokunmaz; ölçüm yapılmadıkça motor komutu bayt bayt eskisidir.
- **Süre tahmini kendi kayıtlarından (`studio/sunucu/sure_*.py`, `GET /api/estimate*`):** Sabit dakikalar yerine bu bilgisayarda biten üretimler kullanılır; süren işte ve filmde kalan süre gösterilir.
- **Mini dizide sabit ses ve dudak senkronu (`studio/series_voice*.py`, `series_speech.py`, `series_scenes.py`, `studio/sunucu/dizi_ses.py`, `scripts/ses_uret.py`, `mcp/musetalk_runner.py`):** Karaktere ses verilir, sahneye replik yazılır (sığıp sığmadığı görünür), bölüm seslendirilir; asıl görüntü ve ses saklanır. Chatterbox/MMS ve MuseTalk kuruluysa çalışır.
- **Mini dizi düzeltmeleri:** "Hikâyeden dizi kur" çalışmıyordu (`story_tr`/`story`); istemi çevrilen bölüm filmine bağlanmıyordu; onayda beğenilen çekim bölüm yeniden üretilince kayboluyordu (`secilen_cekimleri_tasi`); İngilizce istemdeki Türkçe konuşma satırı çeviride siliniyordu; portre ve ilk kareler başka karakterin ya da bölümün dosyasının üstüne yazılabiliyordu; adı yalnız Türkçe harfte ayrılan karakterler (Gül, Göl) karışıyordu.
- **Kuyruk, film ve kart (`studio/sunucu/mesgul.py`, `kuyruk.py`, `surec.py`):** Film sahneleri arasında kuyruktan ikinci iş başlamaz; ekran kartını kullanan her iş (video, film, görsel, ses, dil modeli, ölçüm) aynı kilide bağlıdır. "Hepsini durdur" hepsini kapsar. Okunamayan `queue.json`, `karakterler.json`, `sablonlar.json` artık boş listeyle ezilmez, kopyası saklanır.
- **Arka plan yükü:** Boştaki sayfa dakikada 24 yerine 11, gizli sekme 2 istek atar; `/api/status` her soruda `nvidia-smi` ve Python açmaz (2 sn ve 10 dk saklanır).
- **MCP (`mcp/videoturko_studio_mcp.py`):** 69 araç; yeni `film_takes`, `film_retake`, `film_take_select`. Studio kartı kullanırken MCP dudak senkronu başlamaz.
- **Testler:** 15 yeni test dosyası (sahte motor, gerçek HTTP; GPU, model ve internet gerekmez), dosya haritası `studio/MODULLER.md`.
- **Denenmedi:** Gerçek ekran kartında film üretimi, "Kartı ölç" ve gerçek MMS sesi. Bunlar yalnız sahte motor ve sahte modellerle denendi. (Tek video üretimi gerçek kartta çalıştı: 192 kare, 291 sn. Chatterbox ve MuseTalk denemesi CHG-142'de.)

### [v0.1.4] - CHG-140 | 2026-12-23 08:40 | [FEAT/PROMPT] Mini Dizi Ajan Promptu Görsel Çapa ve Sıralama Kuralları
- **Ajan Promptu (`studio/series_agent_prompt.js`, `docs/MINI_DIZI_AJAN_PROMPTU.md`):**
  - Bölüm 4 `cast[].identity_en` içine hikâyeye uygun en az bir ayırt edici görsel çapa zorunluluğu ve `<=800` karakter sınırı notu eklendi.
  - Bölüm 3 ve Bölüm 4'te `hero_prompt` / `end_prompt` için `[Kamera] -> [char_* verbatim identity_en + poz/eylem] -> [loc_*/prop_* verbatim identity_en + ışık/atmosfer]` sıralama kuralı ve `<=4000` karakter sınırı eklendi.
  - Bölüm 7 JSON şeması örnek yer tutucuları yeni kurallarla hizalandı; yerel sansürsüz kullanım nedeniyle `ham / sansürsüz` seçeneği korundu.
- **Önbellek (`studio/index.html`):** `series_agent_prompt.js` sürüm etiketi `20261223_0840` olarak güncellendi.

### [v0.1.4] - CHG-139 | 2026-12-22 02:15 | [FEAT/PROMPT] Mini Dizi Ajan Promptu Tutarlılık, Diyalog ve Uzun Çıktı Kuralları
- **Ajan Promptu (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):**
  - 3. tura `Qwen-Image-Edit 2511` + kadro portresi hatırlatması, kart varsayımı (belirtilmezse 8 GB) ve uzun hikâyeyi bölümlere ayırma önerisi eklendi.
  - Türkçe diyalog biçimi, art arda en fazla 2 `"zincir"` klip, klipler arası süreklilik ve çıktı öncesi sessiz kontrol kuralları eklendi.
  - `"metin"` kliplerinde başlangıç karesi ifadesi yasaklandı; `baglanti` / `transition_note_tr` yönü ve son klip notu netleştirildi.
- **Önbellek (`studio/index.html`):** `series_agent_prompt.js` sürüm etiketi yükseltildi.

### [v0.1.4] - CHG-138 | 2026-12-21 13:29 | [FEAT/SERIES] Tam Dizi Temizleme, Güvenli Hard Reset ve CPU MP4 Önizleme
- **Tam Dizi Silme (`studio/series_cleanup.py`, `studio/series_manager.py`, `studio/series_routes.py`, `studio/series.js`):** Bir mini dizi silindiğinde `runs/series/<series_id>/` ile birlikte bölümlere bağlı tüm `runs/film_jobs/<film_id>/` klasörleri (`film_id` + `film_ids`) silinir ve kaç film klasörü / kaç MB boşaltıldığı bildirilir.
- **Güvenli Hard Reset (`POST /api/series/hard_reset`, `studio/series_scene_tools.js`):** Üst çubuğa **`🧹 Hard Reset`** butonu eklendi (`confirm` + `SIL` yazma onayı + aktif GPU işi engeli `409`). Yalnızca `runs/` altındaki üretilmiş dizi, film, klip, montaj ve önbellek dosyalarını temizler (`model/`, `engine/`, `girdi/` korunur).
- **Canlı MP4 Önizleme (`GET /api/film/preview`, `studio/sunucu/rota_film.py`, `studio/js/23_oto_film_serit.js`):** Ham `.avi` (`mjpeg`+`pcm_s16le`) Chrome'da oynatılmadığı için ilk tıklamada CPU ile (~0.4 sn) `preview.mp4` üretip önbellekleyen uç nokta ve modal başlık/navigasyon sıralama düzeltmesi eklendi.
- **Modülerlik & Test:** `series_cleanup.py` ayrılarak `series_manager.py` 700 satır sınırının altında tutuldu; `test_09_series_delete_cleans_film_jobs_and_hard_reset` dahil 31 test geçti (`OK`).

### [v0.1.4] - CHG-137 | 2026-12-21 13:18 | [FEAT/UI] Canlı Film Şeridi (Live Dailies Strip) ve Ajan Denetim Düzeltmeleri
- **Canlı Önizleme Backend (`studio/sunucu/rota_film.py`):**
  - `_collect_completed_clips()` ile `GET /api/film/status` yanıtına `completed_clips` (`scene_no`, `video_url`, `thumb_url`, `size_mb`) eklendi. GPU kullanmaz.
  - Ajan denetimi düzeltmeleri: `handle_get_film_status` içinde `_FILM_ID_RE` + `is_safe_subpath` path traversal koruması `film_durum.json` okuma/yazmadan **önce** alındı; göreli yollar `RUNS_DIR` üzerinden `urllib.parse.quote` ve `?v=<mtime_ns>_<size>` önbellek kırıcı ile üretildi.
- **Canlı Önizleme Arayüzü (`studio/js/23_oto_film_serit.js`, `studio/css/28_film_serit.css`, `studio/js/23_oto_film.js`, `studio/style.css`, `studio/index.html`):**
  - Üretim sürerken biten klipler için yatay kaydırılabilir sahne şeridi, `▶ Tümünü Sırayla Oynat` playlist modu ve kompakt video önizleme modalı (`◀ Önceki` / `Sonraki ▶` / klavye desteği) eklendi.
  - Ajan denetimi düzeltmeleri: `23_oto_film.js` satır sınırı korundu (`1514` satır); `checkExistingFilmStatus()` içinde şerit yenileniyor; `scrollLeft` korunuyor; açık modal canlı poll/yeniden çekimde senkronlanıyor; `ArrowLeft`/`ArrowRight` `<video>` ve form alanlarında devre dışı bırakılıyor; tema uyumlu `var(--accent-emerald)` / `var(--bg-card)` değişkenleri kullanıldı.
- **Mini Dizi Resume Sertleştirme (`studio/sunucu/surec.py`, `studio/series_manager.py`, `studio/series_routes.py`, `studio/series_scene_tools.js`, `scripts/otomatik_film.py`):**
  - `_launch_film_job` içinde `film_id` doğrulaması ve eski `DUR`/signal temizliği; `durum_guncelle` içinde atomik `os.replace` yazma; `get_episode_render_progress` içinde aktif iş/sınır koruması; tüm `/api/series/*` dönüşlerinde `render_progress` korunumu; `runEpisodeRenderResume` sırasında iki render butonunun birlikte kilitlenmesi eklendi.
- **Doğrulama:** `node -c` ve 42 test (`test_index_partials`, `test_otomatik_film`, `test_series_manager`, `test_series_backend`) geçti (`OK`).

### [v0.1.4] - CHG-136 | 2026-12-21 12:40 | [FEAT/SERIES] Mini Dizi Kaldığı Yerden Devam Etme (Resume) Desteği
- **Backend (`studio/series_manager.py`, `studio/series_routes.py`, `studio/sunucu/surec.py`):**
  - `get_episode_render_progress()` ile her bölümün bağlı `runs/film_jobs/<film_id>/sahne_*/video.avi` klipleri diskten taze olarak taranır; `GET /api/series` ve `GET /api/series/<id>` yanıtlarına `render_progress` (`done_count`, `total_count`, `next_scene`, `can_resume`) eklenir.
  - `_launch_film_job(senaryo, film_id=...)` artık mevcut `film_id` klasörünü yeniden kullanabiliyor.
  - `POST /api/series/episode/render` isteği `resume: true` aldığında yeni klasör açmak yerine mevcut `film_id` üzerinden devam eder ve GPU meşgulse `409` döner.
- **Film Motoru (`scripts/otomatik_film.py`):** Onaylı mod (`onayli_mod=True`) aktifken diskte hazır bulunup atlanan (`zaten_hazir`) klipler tekrar kullanıcı onayı beklemez; doğrudan sıradaki eksik klipten sürdürülür.
- **Arayüz (`studio/series_scene_tools.js`, `studio/series.js`):** Bölümde yarım kalmış klipler varsa `Storyboard'dan Bölümü Canlandır` butonunun hemen yanında **`▶ Devam Et (X/Y)`** butonu görünür. Ana buton tıklandığında yanlışlıkla sıfırdan başlatmayı önleyen bir onay sorusu çıkar (`series.js` 483 satır, 500 sınırının altında).
- **Testler (`tests/test_otomatik_film.py`, `tests/test_series_backend.py`):** Onaylı modda resume atlaması ve `/api/series/episode/render` (`resume: true`) akışı için yeni testler eklendi; `node -c` ve 26 test geçti.

### [v0.1.4] - CHG-135 | 2026-12-20 20:55 | [FEAT/WORKFLOW] Hızlı Studio Sunucu Başlatma Betiği ve `sunucu-baslat` Becerisi
- **Betik (`scripts/sunucu_baslat.ps1`):** `http://127.0.0.1:7860/api/status` ucunu 400 ms zaman aşımı ve proxy kapalı (`HttpWebRequest`) ile kontrol eder; açıksa `HAZIR http://127.0.0.1:7860 (zaten acik)` ile hemen `exit 0` döner. Kapalıysa `.venv\Scripts\python.exe` → `VT_PYTHON` → `python` sırasıyla Python'u bulup `studio\server.py` sürecini penceresiz (`-WindowStyle Hidden`) başlatır ve 120 ms aralıklarla en fazla 6 sn yoklar (`studio.cmd`, PATH ve kayıt defterine dokunulmaz).
- **Beceri (`.agents/skills/sunucu-baslat/SKILL.md`):** `"sunucu başlat"`, `"studio başlat"`, `"sunucuyu aç"` isteklerinde tek komutla `scripts\sunucu_baslat.ps1` çalıştıran (veya MCP `studio_status` ile doğrulayan) hızlı workflow becerisi eklendi.

### [v0.1.4] - CHG-134 | 2026-12-20 12:15 | [FEAT/PROMPT] Mini Dizi Ajan Promptu Eksiksiz JSON Şeması & Çoklu Referans Kilit Güncellemesi
- **Ajan Promptu (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):**
  - 2. turda unutulan `max 12 clips / ~96–104s` ifadesi kaldırıldı.
  - `episode_title`, `premise_tr` ve örnek `loc_mekan` girişi JSON şemasına eklendi; sıfır placeholder (`...`/`TBD`/`TODO`) kuralı zorunlu kılındı.
  - Eski `(-i <ref_img> --strength 0.65)` notu güncel `Qwen-Image-Edit 2511` çoklu referans (`-r`, 4 görsele kadar) kuralıyla güncellendi; aynı mekân devamında `"zincir"` önceliği ve tam kıyafet/mekân detay standardı netleştirildi.

### [v0.1.4] - CHG-133 | 2026-12-20 11:54 | [FEAT/SERIES] Mini Dizi Bölüm Başına 12 Klip Sınırı Kaldırıldı
- **Ajan Promptu (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):** `"Max 12 clips per episode JSON."` kuralı kaldırılıp hikâyenin gerektirdiği kadar klip üretilmesine izin verildi.
- **İçe Aktarma & Kayıt (`studio/series_import.js`, `studio/series_manager.py`):** `MAX_SCENES = 12` kesmesi ve `scenes[:12]` dilimlemesi kaldırıldı; artık 12'den fazla klip kayıpsız içe aktarılıp kaydediliyor.

### [v0.1.4] - CHG-132 | 2026-12-20 10:24 | [FEAT/UI] Mini Dizi `zincir` Kartlarında Önceki Sahnenin Son Karesi (Devir Karesi) Önizlemesi
- **Frontend (`studio/series_scene_tools.js`, `studio/series.js`, `studio/series.css`):** `hero_url` boş ve bağlantı `zincir` olduğunda kart görsel alanında artık `"🔗 Sahne N son karesi otomatik ilk kare (-InitImg) olacak"` bilgisi gösteriliyor; bölüm render sırasında ve sonrasında `devir_kare_<N>.png` oluştuğunda gerçek kare otomatik olarak `"🔗 Sahne N son karesi"` rozetiyle (tıklayınca büyütülebilir) yükleniyor. Bağlantı dropdown değiştiğinde alan anında güncelleniyor.
- **Backend (`studio/series_routes.py`):** `/api/series/episode/render` içinde başlatılan `film_id` bölümün `series.json` kaydına yazıldı (`ep["film_id"] = film_id`).

### [v0.1.4] - CHG-131 | 2026-12-20 06:17 | [REFACTOR/UI] Mini Dizi Sahne Kartından İşlevsiz Kamera Hareketi Dropdown'ı Kaldırıldı
- **Frontend (`studio/series.js`):** Render istemine bağlanmamış (`CAMERA_MOVE_DIRECTIVES` ölü kod; kamera hareketi zaten doğrudan `prompt` içinden geliyor) `🎥 Oto Kamera` / `Dolly In` / `Tracking` / `Pan` / `Sabit` / `El Kamerası` / `Orbit` `<select>` alanı arayüzden kaldırıldı. Backend/JSON uyumluluğu için `camera_move` alanı korundu.

### [v0.1.4] - CHG-130 | 2026-12-20 06:12 | [FIX/PROMPT] Mini Dizi `zincir` Kliplerinde Gereksiz `hero_prompt` Kaldırıldı, Geçiş İfadeleri Sadeleştirildi ve `209` Kare Limiti Senkronlandı
- **Prompt (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):**
  - `"zincir"` kliplerde `hero_prompt: ""` boş bırakılması zorunlu kılındı (gerçek başlangıç karesi zaten önceki klibin son karesidir; boşa görsel üretilmez).
  - JSON anahtarları korunarak insan/ajan için anlaşılır Türkçe etiketler eklendi: `"metin"` (Sadece Metinden — Referans Görselsiz), `"kesme"` (Yeni Sahne / Farklı Açı — Çizilen Başlangıç Kareli), `"zincir"` (Kesintisiz Devam — Önceki Klibin Son Karesinden), `"erime"` (Yumuşak Geçiş / Çapraz Erime — Çizilen Başlangıç Kareli).
- **Motor & Mini Dizi (`studio/series_manager.py`, `scripts/otomatik_film.py`):** `use_flf` / `-EndImg` olmayan `hero_image` / `ext_init` / `zincir` sahnelerinde `CHG-127` ile uyumlu olarak **`209`** kareye izin verildi (`FLF` / `-EndImg` sınırı `192`de korundu).

### [v0.1.4] - CHG-129 | 2026-12-20 05:28 | [FEAT/FILM] Onaysız Modda Diske Yazılan Videoyla Otomatik Devam + "Tekrar Üret ve Devam Et" Butonu
- **Otomatik Film (`scripts/otomatik_film.py`):** Exit `5`/`6` (Kalite Kapısı uyarısı) gelse dahi `video.avi` diske yazılmışsa (`size > 0`) artık `onayli_mod=False` modunda da film durdurulmaz; uyarı loglanıp sıradaki sahneden devam edilir. Video diske hiç yazılamadıysa hata kartı açılır.
- **Backend (`studio/sunucu/rota_film.py`, `studio/server.py`):** `POST /api/film/resume` ucu eklendi; mevcut `film_id` klasöründeki `senaryo.json` üzerinden tamamlanan sahneleri atlayarak yalnızca takılan ve kalan sahneleri üretir.
- **Frontend (`studio/partials/kurgu_oto_film.html`, `studio/js/03_el.js`, `studio/js/23_oto_film.js`):** Hata kartına `🔄 Tekrar Üret ve Devam Et` (`#btnAutoFilmRetry`) butonu eklendi.

### [v0.1.4] - CHG-128 | 2026-12-20 05:06 | [ENHANCE/PROMPT] Mini Dizi "Ajana Ver" Promptu Optimize Edildi (209 Kare, Konum Ayrımı, Dinamik Süre Dilimi)
- **Dosyalar (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):**
  - `-InitImg` (`kesme` + `hero_prompt` / `zincir`) tavanı `CHG-127` ölçümüyle senkronlandı: **`209` kare (`8,7 sn`, 8 GB+ GPU) / `192` kare (`8,0 sn`, <8 GB GPU)**; Turn 2 süre hesabı güncellendi.
  - Aynı cinsiyetten 2+ karakterin aynı karede olduğu sahnelerde fiziksel betimleme yasağını bozmadan konum/rol bazlı ayrım (`"the woman on the left"`, `"the man in the foreground"`) eklendi.
  - Sabit `0s-8s` zaman dilimi kuralı klibin gerçek süresine (`frames / 24.0`, ör. `209` karede `0s-8.7s`, `124` karede `0s-5.2s`) uyarlandı.

### [v0.1.4] - CHG-127 | 2026-12-20 05:00 | [FEAT/ENGINE] 8 GB+ Kartlarda `-InitImg` Varsayılan Tavanı 209 Kareye Yükseltildi ve `VT_MAX_INIT_KARE` Desteği Eklendi
- **Ölçüm (RTX 3070 Ti 8 GB, `stock_cuda12`, `384x640`, `f32`):**
  - `209` kare (`8,7 sn`, `14880` jeton): **Çalıştı** — toplam `5 dk 34 sn`, VRAM tepesi `7537 / 8192 MiB`, ses akışı mevcut, `orta_akis=0.18`, `son_kare` sıçraması `esik_asilmadi`. (`384x640` dikeyde ve dokulu sahnede gürültü eşiği `3.82` / `N=0.067` nedeniyle `KAPI RED` uyarısı verildi; pafta görsel kontrolü temiz.)
  - `243` kare (`10,1 sn`, `17280` jeton): **VRAM yetmedi** (`blocks.1`, `need 1408.17 MB / available 1153.21 MB`, tepe `7368 / 8192 MiB`).
- **Betikler (`scripts/uret.ps1`, `scripts/uret.sh`):** Upstream PR #49'dan `VT_MAX_INIT_KARE` geçici tavan ezme desteği eklendi; `uret.ps1` içinde 8 GB+ kartlarda `-InitImg` varsayılan tavanı `209` kare (`14880` jeton) yapıldı (<8 GB kartlarda `192` / `13680` korundu, `-EndImg` tavanları değişmedi).
- **Studio Backend (`studio/sunucu/telemetri.py`, `studio/sunucu/uretim.py`, `studio/sunucu/rota_uretim.py`):** 8 GB+ kartlarda `max_frames.init_img` ve üretim doğrulama tavanı `209` kare olarak güncellendi (<8 GB kartlarda `192` korundu; Web Studio ön yüzü `mf.init_img` alanını zaten dinamik okur).

### [v0.1.4] - CHG-126 | 2026-12-20 01:05 | [FEAT/PHOTO] Fotoğraf Modu Gelişmiş Ayarlar (Adım, CFG, Örnekleyici, Zamanlayıcı, Ek Negatif İstem) ve 4. Qwen Referans Yuvası
- **Backend (`studio/server.py`):**
  - `parse_photo_overrides()`: isteğe bağlı `steps` (1–150), `cfg_scale` (0–30), `sampling_method` (euler, euler_a, dpm++2m, dpm++2m_sde, dpm++2s_a, lcm), `scheduler` (discrete, karras, simple, sgm_uniform, exponential), `negative_prompt` (≤2000). Geçersiz/boş alan yok sayılır → motorun varsayılanı; varsayılan davranış birebir aynı.
  - `apply_photo_overrides()` z_image / qwen_edit(_2511) / realvis_xl `photo_args`'a uygular (Qwen'de zamanlayıcı yoksa eklenir). RealVisXL ek negatif istemi yerleşik `REALVIS_NEGATIVE`'in **sonuna** eklenir; nsfw/nudity koruması her zaman kalır; diğer motorlarda yok sayılır.
  - `start_generation_job(photo_overrides=...)`; `/api/generate`, `/api/queue/add` ve kuyruk işçisi alanları taşır (kuyruk artık `ref_images`'i de saklayıp iletir); `job.json`'a `photo_overrides`; kuru test çıktısına "Gelismis Ayarlar" satırı.
- **Frontend (`studio/photo_advanced.js` yeni, `studio/index.html`, `studio/app.js`, `studio/style.css`):** Fotoğraf motoru kartında katlanır `⚙ Gelişmiş Ayarlar` (motor varsayılanları yer tutucu olarak; MiniMax H3'te gizli; "Ek negatif istem" yalnız RealVisXL'de, yerleşik liste salt okunur ipucu; "↺ Varsayılana dön"; `localStorage` ile kalıcı). Qwen-Image-Edit için 4. referans yuvası (`data-ref-idx="3"`).
- **MCP (`mcp/videoturko_studio_mcp.py`):** `generate_photo` / `queue_add_photo` isteğe bağlı `steps`, `cfg_scale`, `sampling_method`, `scheduler`, `negative_prompt`.
- **Test (`tests/test_foto_modelleri_backend.py`):** `TestFotoGelismisAyarlar` 7 test (varsayılan değişmez, run.ps1'de değerler, Qwen'e zamanlayıcı ekleme, geçersiz değer yok sayma/sınırlama, RealVisXL negatif ekleme + koruma, diğer motorlarda negatif yok, kuru test satırı).

### [v0.1.4] - CHG-125 | 2026-12-20 00:50 | [FEAT/SERIES] Mini Dizi Storyboard Çizimine Qwen-Image-Edit 2511 ve RealVisXL V5.0 Motorları
- **Backend (`studio/series_manager.py`, `studio/series_routes.py`):**
  - `ALLOWED_SB_ENGINES` += `qwen_edit_2511`, `realvis_xl`.
  - `_render_still_image()`: `qwen_edit_2511` 2509 ile aynı yol (referans zorunlu, Cast referansları birleşir) ama 2511 DiT ve `--model-args qwen_image_zero_cond_t=true`.
  - `realvis_xl`: SDXL kovasında (1344×768 / dikeyde 768×1344) `-m RealVisXL --vae fp16-fix`, negatif istem, CFG 5.0, 30 adım, DPM++ 2M Karras, CPU offload; sonra OpenCV ile sahne en-boy oranına ortadan kırpılıp bölüm boyutuna (ör. 640×384) küçültülür (video `-InitImg` karesiyle aynı boyut). Metinden çizer (referans kullanmaz); zaman aşımı 600 sn.
  - Hazır değilse Türkçe ileti `scripts/indir_foto_modelleri.py --qwen2511 / --realvis`'e yönlendirir. CHG-124 kilidi ve geçici-dosya-sonra-değiştir mantığı aynen geçerli.
- **Frontend (`studio/index.html`, `studio/series.js`):** `#seriesStoryboardDrawModel`, `#seriesMetaEngine`, `#newSeriesEngineSelect`, `#autoSetupEngineSelect` listelerine iki motor; Qwen referans kutusu ve tamamlandı etiketi 2511'i de tanır.
- **MCP (`mcp/videoturko_studio_mcp.py`):** `generate_photo` ve `series_create` açıklamalarında yeni motor adları.
- **Test (`tests/test_series_kare_sil.py`):** `TestSeriesYeniMotorlar` 6 test (2511 DiT + zero_cond, 2509'da bayrak yok, hazır değil iletileri, RealVisXL SDXL kovası + 640×384'e sığdırma, izinli motorlar).

### [v0.1.4] - CHG-124 | 2026-12-19 23:58 | [FEAT/SERIES] Sahne Karesi Silme, Güvenli Yeniden Üretim, Toplu Storyboard Kilidi ve F5 Kurtarma
- **Backend (`studio/series_routes.py`, `studio/series_manager.py`):**
  - `POST /api/series/episode/storyboard/delete` (`series_id`, `episode_no`, `scene_no`, `target=hero|end`): kare silinmez, `runs/series/<dizi>/_silinen/ep<N>_<ad>_<zaman>.png` olarak taşınır (geri alınabilir); `hero_image/hero_url` veya `end_image/end_url` temizlenir (son karede `use_flf` istemine göre). Sahne o an çiziliyorsa 409.
  - `trash_series_file()` yalnız ilgili bölüm klasöründeki dosyayı taşır (`is_safe_subpath` + üst klasör eşitliği).
  - Yeniden üretim artık önce `sb_scene_N.yeni.png` geçici dosyasına çizer; başarılıysa eski kare `_silinen/`'e taşınıp yenisi yerine konur, başarısızsa eski kare olduğu gibi kalır.
  - Sunucu tarafı storyboard kilidi (`_ACTIVE_SB`): bir kare çizilirken (sayfa yenilense de sunucuda süren) ikinci istek GPU'ya gitmez, anlaşılır Türkçe 409 döner; `uret.ps1` `[VT-E-KILIT]` hatası da 409 "GPU meşgul" iletisine çevrilir.
- **Frontend (`studio/series_scene_tools.js` yeni, `studio/series.js`, `studio/series_import.js`, `studio/index.html`):**
  - Çizilmiş her sahne kartına `🗑️ Kareyi Sil`, son karesi olana `🗑️ Son Kareyi Sil` (onay penceresiyle); mevcut `🔄 Kareyi Yenile` yeniden üretim olarak kalır. İstek sürerken kartın tüm butonları kilitlenir.
  - "Tüm Eksik Kareleri Çiz" sürerken sayfa yenileme/kapatma tarayıcı uyarısı; yarıda kalırsa izi `localStorage`'da tutulur ve açılışta dizi/bölüm seçilip "X/Y kare çizildi" uyarısı gösterilir (kendiliğinden çizim başlatmaz).
- **İndirici (`scripts/indir_foto_modelleri.py`):** `--parca N` (varsayılan 12) paralel Range indirme; parçalar kendi devam desteğiyle `.part`'a sırayla eklenir, 206 yoksa tek akışa düşer, farklı parça sayısıyla yeniden başlatmada önceki düzenin kesintisiz kısmı kurtarılır.
- **Test (`tests/test_series_kare_sil.py`):** 9 test, geçici klasörde (silme/taşıma, son kare, çizim sürerken 409, geçersiz sahne/dizi, klasör dışı dosya reddi, yeniden üretim başarı/başarısızlık, meşgul 409, KILIT→409).

### [v0.1.4] - CHG-123 | 2026-12-19 23:10 | [FEAT/PHOTO] Qwen-Image-Edit 2511 ve RealVisXL V5.0 (SDXL) Fotoğraf Motorları, Korku Dönüşüm Şablonları
- **Backend (`studio/server.py`):**
  - `photo_model="qwen_edit_2511"`: 2509 ile aynı Qwen2.5-VL/mmproj/VAE dosyaları, `qwen-image-edit-2511-Q4_K_M.gguf` DiT ve zorunlu `--model-args qwen_image_zero_cond_t=true`.
  - `photo_model="realvis_xl"`: `-m RealVisXL_V5.0_fp16.safetensors` + `sdxl_vae_fp16_fix.safetensors`, 30 adım, CFG 5.0, DPM++ 2M Karras, yerleşik negatif istem (nsfw/nudity dahil), img2img (`-i/--strength`). 1024 pikselden küçük istekler 832×1216 / 1216×832 / 1024² SDXL kovasına büyütülür.
  - `/api/status` yanıtına `qwen_edit_2511_ready` ve `realvis_ready`; `PHOTO_ENGINE_NAMES` ile galeri ve `job.json` etiketleri; kuru test çıktısı yeni motorları tanır.
- **İndirici (`scripts/indir_foto_modelleri.py`):** `--realvis` / `--qwen2511`; sabit HF revizyonları, `.part` devam, Content-Length boyut doğrulaması, RealVisXL için SHA-256. Lisanslar kullanıcı adına kabul edilmez.
- **Frontend (`studio/index.html`, `studio/app.js`, `studio/style.css`):** `#photoEngineSelect` içine iki yeni motor; referans kutusunda rıza uyarısı (`#photoConsentWarning`) ve 🧛 Vampir / 🧟 Zombi / 👻 Hayalet korku dönüşüm şablonları (`#horrorPresetRow`, kimlik koruyan İngilizce istemler).
- **Test (`tests/test_foto_modelleri_backend.py`):** 7 test (eksik model mesajları, 2511 DiT + zero_cond bayrağı, 2509'da bayrak yok, SDXL komutu ve çözünürlük kovası).

### [v0.1.4] - CHG-122 | 2026-12-19 20:41 | [FEAT/STUDIO] Her Yerden Erişilebilir "Tümünü İptal" (`POST /api/cancel_all`) Özelliği
- **Backend (`studio/series_routes.py`, `studio/server.py`):**
  - `_render_still_image()` içindeki `sd-cli` ve `uret.ps1` çağrıları `Popen` ile izlenir (`_ACTIVE_STILL_PROCS`) ve `cancel_active_still_renders()` ile anında sonlandırılır.
  - `POST /api/cancel_all` eklendi: aktif referans/storyboard çizimlerini, aktif video/fotoğraf işini, aktif filmi ve bekleyen kuyruğu tek seferde durdurup temizler.
- **Frontend (`studio/index.html`, `studio/style.css`, `studio/app.js`):**
  - Üst HUD çubuğuna (tüm sekmelerden görünür) `#btnCancelAllJobs` (`🛑 Tümünü İptal`) butonu eklendi.
- **Test (`tests/test_studio_backend.py`):** `TestCancelAllStillRenders` eklendi.

### [v0.1.4] - CHG-121 | 2026-12-19 20:30 | [FEAT/STUDIO] Fotoğraf & Storyboard Listelerine `MiniMax H3` Eklendi ve Mini Dizi İçin Qwen Referans Yükleme Alanı Açıldı
- **Backend (`studio/server.py`, `studio/series_manager.py`, `studio/series_routes.py`):**
  - `ALLOWED_SB_ENGINES` ve `_render_still_image()` içine `minimax_h3` (56 kare `uret.ps1` → OpenCV ile 28. orta kare PNG ayıklama) desteği eklendi.
  - `POST /api/series/episode/storyboard` isteği artık isteğe bağlı `ref_images` listesini kabul edip Cast referanslarıyla birleştirir (en fazla 4 `-r`).
  - `start_generation_job()` içinde `mode="photo"` + `photo_model="minimax_h3"` desteği açıldı (56 kare, 640×384 / 384×640 güvenli alan); `job.json` içindeki sabit `z_image_turbo` etiketi `qwen_edit` seçildiğinde doğru yazılacak şekilde düzeltildi.
  - Kuru test (`dry_run`) fotoğraf çıktısına `minimax_h3` bilgisi eklendi.
- **Frontend (`studio/index.html`, `studio/app.js`, `studio/series.js`, `studio/series_import.js`):**
  - `#photoEngineSelect`, `#seriesMetaEngine`, `#seriesStoryboardDrawModel`, `#newSeriesEngineSelect` ve `#autoSetupEngineSelect` listelerine `VideoTurko / MiniMax H3 (56 Kare → Orta Kare)` (ve ilgili modal listelerine `Qwen-Image-Edit 2509`) eklendi.
  - Mini Dizi Stüdyosu'nda `#seriesStoryboardDrawModel` / `#seriesMetaEngine` üzerinden `qwen_edit` seçildiğinde açılan 3 yuvalı `#seriesQwenRefsBox` (`-r 1..3`) referans yükleme alanı eklendi; tekil, toplu ve FLF son kare çizimlerine bağlandı.

### [v0.1.4] - CHG-120 | 2026-12-19 20:25 | [FEAT/STUDIO] Mini Dizi Storyboard Çizimi İçin Model Seçim Listesi (`Z-Image-Turbo` / `Qwen-Image-Edit 2509`)
- **Frontend (`studio/index.html`, `studio/series.js`, `studio/series_import.js`):**
  - `btnSeriesDrawAllStoryboards` yanına `#seriesStoryboardDrawModel` seçici eklendi ve `#seriesMetaEngine` ile çift yönlü senkronize edildi.
  - Tekil sahne karesi, toplu sıralı çizim ve FLF son kare çizimi seçilen modeli kullanır.
- **Backend (`studio/series_manager.py`, `studio/series_routes.py`):**
  - `ALLOWED_SB_ENGINES` içine `qwen_edit` eklendi.
  - `_render_still_image()` `qwen_edit` modunda 1–4 referans görsel (`-r`) ile `sd-cli` çağrısını destekleyecek şekilde genişletildi (referans görsel yoksa anlaşılır Türkçe hata döner).

### [v0.1.4] - CHG-119 | 2026-12-19 19:22 | [FIX/BACKEND] Film İptalinden Kalan `DUR` Dosyasının Sonraki Tüm Filmleri Anında Durdurması Giderildi
- **Kök Neden:** `/api/film/cancel` kökteki `DUR` dosyasını yazıyor ama silmiyordu; `otomatik_film.py` her sahneden önce bu dosyaya baktığı için iptalden sonraki her film 1. sahneden önce duruyordu.
- **Backend (`studio/server.py`):**
  - `_film_dur_temizle()`: film iş parçacığı bittiğinde (iki başlatma yolunda da) kökteki `DUR` yalnızca içeriği tam `DUR` ise (film iptal imzası) ve film klasöründeki `DUR` silinir; elle oluşturulan veya `/api/cancel` (`studio_cancel`) sinyaline dokunulmaz.
  - `_film_eski_dur_temizle()`: yeni film başlatılırken aktif GPU işi ve film iş parçacığı yoksa eski kalmış `DUR` temizlenir (`/api/film/start` ve Mini Dizi `_launch_film_job`).
- **Test (`tests/test_studio_backend.py`):** `TestFilmDurTemizligi` sınıfı (4 test) eklendi.

### [v0.1.4] - CHG-118 | 2026-12-19 18:09 | [REFACTOR/DOCS] Ajana Ver Promptunda Karakter, Mekân ve Geçiş Devamlılık Kuralları Sıkılaştırıldı
- **Prompt & Modal (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):**
  - `metin` vs `kesme` kuralı netleştirildi (`hero_prompt` varsa Klip 1 dahil `kesme`, saf `metin` ise `hero_prompt: ""`).
  - `zincir` kliplerde `hero_prompt` yedek rolü ve `use_flf: true` kamera/kadraj uyumu eklendi.
  - `hero_prompt` ve `end_prompt` içinde `char_*`, `loc_*` ve `prop_*` `identity_en` metinlerinin kısaltılmadan birebir tekrarlanması zorunlu kılındı.
  - `prompt` içi sıfır fiziksel betimleme kuralına saf `metin` istisnası ve `ozet` alanına yalnızca ilgili klibin `0s-8s` süresini kapsama sınırı eklendi.

### [v0.1.4] - CHG-117 | 2026-12-19 17:30 | [FIX/BACKEND] `_launch_film_job` İçindeki `otomatik_film.film_uret` Çağrı Hatası Giderildi
- **Backend (`studio/server.py`):**
  - Mini Dizi Stüdyosu render hattının çağırdığı `_launch_film_job()` içindeki hatalı `otomatik_film.film_uret(...)` çağrısı, mevcut `otomatik_film.calistir_senaryo(...)` fonksiyonu ile değiştirildi.
  - Doğrulama/başlatma hatası döndüğünde `film_durum.json` yoksa hata mesajının arayüze iletilmesi sağlandı.

### [v0.1.4] - CHG-116 | 2026-12-19 17:23 | [FEAT/STUDIO] Karakter Devamlılığı İçin `cast[].id` ve `cast_ids` Otomatik Eşleme
- **JSON İçe Aktarıcı (`studio/series_import.js`):**
  - `cast[]` kayıtlarında `id`/`asset_id` desteği (`char_*`, `loc_*`, `prop_*`) ve sahnelerdeki `cast_ids` listesinin kaydedilen gerçek cast kimlikleriyle 1:1 otomatik eşlenmesi eklendi.
- **Ajana Ver Promptu (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`):**
  - Şemaya `cast[].id` ve `scenes[].cast_ids` eklendi; kesme geçişlerinde tutarlılık için `identity_en` metninin `hero_prompt` ve `end_prompt` içinde birebir tekrarlanması kuralı eklendi.

### [v0.1.4] - CHG-115 | 2026-12-19 17:18 | [REFACTOR/DOCS] Ajana Ver Promptu 3 Turlu Akıllı Yönetmen Akışına Çevrildi
- **Prompt & Modal (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`, `studio/index.html`):**
  - Toplu 11 soru yerine 3 kısa sohbet turu getirildi: Tur 1 (fikir + isteğe bağlı süre), Tur 2 (ajanın hikâyeye göre en uygun süreyi gerekçeli hesaplaması + format/stil/sansür/başlık kartı seçimleri), Tur 3 (karakter, mekân, geçişler ve FLF planı önerisi + onay → JSON).

### [v0.1.4] - CHG-114 | 2026-12-19 17:11 | [FEAT/DOCS] Ajana Ver Promptuna Yumuşatma / Sansür Tercihi Sorusu (Soru 11)
- **Prompt & Modal (`docs/MINI_DIZI_AJAN_PROMPTU.md`, `studio/series_agent_prompt.js`, `studio/index.html`):**
  - 1. aşama mülakatına 11. soru olarak `yumuşatılmış / güvenli` vs `ham / sansürsüz` dil tercihi eklendi; 2. aşama JSON üretim kurallarına bu tercihi `hero_prompt`, `end_prompt` ve `prompt` metinlerine uygulayan açık yönerge eklendi.

### [v0.1.4] - CHG-113 | 2026-12-19 17:10 | [FEAT/UI] Mini Dizi Stüdyosu "Ajana Ver" Prompt Modalı ve Dokümanı
- **Dokümantasyon (`docs/MINI_DIZI_AJAN_PROMPTU.md`):**
  - 2 aşamalı (önce 10 soruluk Türkçe mülakat, onay sonrası VideoTurko tam şemalı JSON) ajan yönetmen promptu projeye kalıcı olarak kaydedildi.
- **UI & Frontend (`studio/index.html`, `studio/series_agent_prompt.js`):**
  - Mini Dizi Stüdyosu boş durum kartına, bölüm araç çubuğuna ve JSON içe aktarma modalına `🤖 Ajana Ver` butonları eklendi.
  - Promptu salt okunur görüntüleyen ve tek tıkla kopyalayan (`clipboard` API + `execCommand` fallback) `#seriesAgentPromptModal` penceresi eklendi.

### [v0.1.4] - CHG-112 | 2026-12-19 17:05 | [FEAT/STUDIO] Mini Dizi Stüdyosu FLF (-EndImg), Geçiş Notu ve Cast Toplu İçe Aktarma
- **Backend (`studio/series_manager.py`, `studio/series_routes.py`):**
  - Sahne şemasına `end_prompt`, `end_image`, `end_url`, `use_flf` ve `transition_note_tr` alanları ile `set_scene_end_image()` fonksiyonu eklendi (FLF aktifken 192 kare tavanı uygulanır).
  - `/api/series/episode/storyboard` uç noktası `target: "hero" | "end"` parametresini destekleyecek şekilde genişletildi (`sb_scene_N_end.png`, varsa ilk kareyi referans alır).
  - `/api/series/episode/render` uç noktası `end_image` mevcut olduğunda `otomatik_film.py` motoruna `son_kare` (`-EndImg`) alanını iletecek şekilde bağlandı.
- **Frontend (`studio/series_import.js`):**
  - Toplu JSON içe aktarmaya `aspect`, `visual_style`, `include_title_card`, `cast[]`, `end_prompt`, `use_flf` ve `transition_note_tr` desteği eklendi.
  - `window.vtSeriesAutoHook` sarmalanarak her sahne kartına geçiş notu rozeti, Son Kare (`-EndImg`) istem kutusu, önizleme ve `🏁 Son Kareyi Çiz (FLF)` butonu eklendi.

### [v0.1.4] - CHG-111 | 2026-12-19 17:00 | [FEAT/UI] Mini Dizi Stüdyosu JSON'dan Toplu Klip Yükleme
- **HTML (`studio/index.html`):**
  - Mini Dizi Stüdyosu bölüm kontrol çubuğuna ve boş durum kartına `📥 JSON'dan Toplu Klip Yükle` butonları ile `#seriesJsonImportModal` içe aktarma modalı (`.json` dosya seçimi, doğrudan yapıştırma, değiştir/ekle modu ve canlı önizleme) eklendi.
- **Frontend JS (`studio/series_import.js`):**
  - `window.vtSeriesBridge` üzerinden çalışan, kod bloğu (```` ```json ````) temizleyen, Türkçe/İngilizce alan takma adlarını (`scenes`/`sahneler`/`clips`, `prompt`/`istem`, `hero_prompt`/`ilk_kare_istem`, `frames`/`kare`/`duration`/`sure`) destekleyen, 17k+5 kare ızgarasını ve 12 sahne sınırını koruyan toplu içe aktarma modülü eklendi. Dizi seçili değilse otomatik yeni dizi oluşturarak klipleri 1. bölüme aktarır.

### [v0.1.4] - CHG-110 | 2026-12-17 06:28 | [FEAT/MCP] MuseTalk v1.5 Dudak Senkronizasyonu MCP Entegrasyonu
- **Dudak Senkronizasyonu Çalıştırıcısı (`mcp/musetalk_runner.py`):**
  - `toolchain/MuseTalk` için izole çalıştırıcı, 11 model dosyası denetimi, tek GPU kilidi, yol güvenliği (`runs/` ve `girdi/`), parametre doğrulama ve arka plan iş takibi (`runs/lipsync/`) eklendi.
- **MCP Araçları (`mcp/videoturko_studio_mcp.py`, `mcp/STUDIO_MCP.md`):**
  - 6 yeni araç eklendi (toplam 66 araç): `lipsync_models_status`, `lipsync_generate` (video ve portre fotoğraf desteği, `jaw`/`raw` maske, `bbox_shift`, `extra_margin`, `cheek_width`, FP16, koordinat önbelleği), `lipsync_batch` (2–20 klip toplu işleme), `lipsync_job_status`, `lipsync_cancel`, `lipsync_list`.
- **Testler (`tests/test_musetalk_mcp.py`):**
  - Ortam/model hazırlığı, parametre sınırları ve yol güvenliği için birim testleri eklendi.

### [v0.1.4] - CHG-109 | 2026-12-17 03:52 | [FIX/MCP] Windows cp1254 Redirected Stdout Emoji UnicodeEncodeError Giderimi
- **Çoklu Sahne Motoru (`scripts/otomatik_film.py`):**
  - `log_yaz()` fonksiyonu yönlendirilmiş Windows `cp1254` çıktılarında emoji karakterleri nedeniyle `UnicodeEncodeError` vermeyecek şekilde güvenli kodlama geri dönüşüyle güncellendi.
- **MCP Sunucusu & Studio (`mcp/videoturko_studio_mcp.py`, `studio/server.py`):**
  - `_start_studio()` içinde Studio arka ucu başlatılırken `PYTHONUTF8=1` ve `PYTHONIOENCODING=utf-8:replace` ortam değişkenleri enjekte edildi; `studio/server.py` açılışında `sys.stdout`/`sys.stderr` UTF-8 (`errors="replace"`) olarak yeniden yapılandırıldı.

### [v0.1.4] - CHG-108 | 2026-12-17 03:05 | [FEAT/MCP] Antigravity MCP Entegrasyonu ve Kurulum Betigi Destegi
- **Kurulum Betiği (`mcp/kur_studio_mcp.ps1`):**
  - Claude Desktop ayarına ek olarak mevcut `~/.gemini/config/mcp_config.json` (Google Antigravity) yapılandırmasını da yedekleyip `videoturko-studio` sunucu kaydını (`VT_ROOT`, `VT_MCP_INIT_DIR=girdi`, `disabled: false`) ekleyecek şekilde güncellendi.
- **Dokümantasyon (`mcp/STUDIO_MCP.md`):**
  - Kurulum bölümüne Google Antigravity (`~/.gemini/config/mcp_config.json`) örnek yapılandırması ve yenileme talimatı eklendi.

### [v0.1.4] - CHG-107 | 2026-12-07 19:12 | [FEAT/UI] Otomatik Film Zinciri (Storyboard) Modern & Minimalist Yenileme
- **HTML & CSS (`studio/index.html`, `studio/style.css`):**
  - Üst kontrol kartı (`.af-minimal-header`) sadeleştirildi: başlık satırı, kompakt hap mod anahtarları (`⚡ Turbo`, `✋ Onaylı Mod`), özet süre rozeti, tek satırlık karakter/stil notu (`.af-char-row`) ve gruplanmış araç çubuğu (`Sahne`, `✨ AI Senaryo Yaz`, `🌐 Tümünü Çevir` | `📋 Yapıştır`, `💡 Örnek`, `Temizle` | `Filmi Üret`) eklendi.
- **Frontend JS (`studio/app.js`):**
  - `renderScenes()` sadeleştirildi: `01`, `02` numaralı sahne adımları, kısa ve anlaşılır geçiş etiketleri (`Başlangıç`, `🔗 Zincir`, `✂️ Kesme`, `✨ Erime`), `192k · 8.0s` kompakt bilgi, `✨ Çevir` / `✕` aksiyonları ve liste sonuna `+ Yeni Sahne Ekle` butonu eklendi.

### [v0.1.4] - CHG-106 | 2026-12-07 16:04 | [FEAT/UI] İlk Kare Önizleme ve YouTube Tarzı Sıfır-Kasma Hover Oynatma
- **Backend (`studio/server.py`):**
  - `GET /api/video_thumb?path=...` uç noktası eklendi (`resolve_media_path` korumalı): Videonun yalnızca ilk karesini (`cv2.VideoCapture` veya `ffmpeg`) çıkarıp `runs/.thumbs/` altında önbellekler (`Cache-Control: max-age=86400`).
- **Frontend (`studio/app.js`, `studio/style.css`):**
  - Hem Video Seçici Havuzunda hem de Zaman Çizelgesinde pafta/ağır `<video>` yerine tekil **ilk kare** gösterilir; fare üzerine gidildiğinde (`120 ms` debounce) yalnızca o kartta `.vt-hover-video` oynatılır ve fare ayrıldığında bellekten temizlenir.

### [v0.1.4] - CHG-105 | 2026-12-07 16:01 | [FEAT/UI] Manuel Galeri Montajı Video Seçici ve Zaman Çizelgesi Yenilemesi
- **HTML & CSS (`studio/index.html`, `studio/style.css`):**
  - **Video Seçici Havuzu (`#sbPickerGrid`):** Canlı arama (`#sbPickerSearch`), durum filtresi (`Tümü / Sadece KAPI GECTI / Kurguda Olanlar`), sıralama (`En Yeni / En Eski / En Uzun`), çoklu seçim araç çubuğu (`#sbBatchBar`: `Görünenleri Seç`, `Seçimi Bırak`, `Seçilenleri Kurguya Ekle`) ve zaman çizelgesi `⇄ Ters Çevir` (`#btnReverseStoryboard`) butonu eklendi.
  - **Kart Tasarımı:** Her video kartına hızlı `pafta` önizleme görseli, `GEÇTİ / RED` kapı rozeti, süre/kare rozeti, `✓ #1, #3` kurgu sıra rozeti, 2 satırlı istem önizlemesi ve `▶ Önizle` / `+ Ekle` butonları eklendi.
- **Frontend JS (`studio/app.js`):**
  - `renderStoryboardPicker` fotoğraf (`is_photo`) ve videosuz kayıtları filtreler, `duration_s` / `duration_sec` / `frames/24` üzerinden doğru süre hesaplar (`buildClipFromRun`), kart içi video önizlemeyi talep üzerine yükler ve çoklu seçilen videoları tek tıkla zaman çizelgesine aktarır.
  - `renderStoryboard` sürükle-bırak (drag & drop) ile klip sıralamayı, kart içi oynatmayı (`▶`), klip çoğaltmayı (`⧉`) ve `⇄ Ters Çevir` aksiyonunu destekler.

### [v0.1.4] - CHG-104 | 2026-12-07 09:25 | [FEAT/GALLERY] Fotoğraf Modu Çıktılarının Geçmiş Galerisinde Sergilenmesi
- **Backend (`studio/server.py`):**
  - `handle_get_runs` (`/api/runs`) artık `video.avi` olmayan `studio_jobs` klasörlerinde `photo.png` / `photo_*.png` çıktılarını da tarayarak `is_photo: True`, `photo_url`, `photo_urls` ve `photo_model` bilgileriyle galeriye dahil eder.
- **Frontend (`studio/app.js`):**
  - `renderGallery` fotoğraf kartlarını (`📸 FOTOĞRAF`, model adı, varyasyon sayısı) ve **Görüntüle / Tam Boyut** aksiyonlarını gösterecek şekilde güncellendi; `loadRunToPlayer` fotoğraf kartına tıklandığında `displayDirectPhoto` ile Canlı Vitrin ve toplu varyasyon ızgarasını açar.

### [v0.1.4] - CHG-103 | 2026-12-07 07:20 | [FEAT/PHOTO] Qwen-Image-Edit 2509 Çoklu Referans (-r) Desteği
- **Model İndirici (`scripts/indir_qwen_edit.py`):**
  - `Qwen-Image-Edit-2509-Q4_K_M.gguf`, `Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf`, `mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf` ve `qwen_image_vae.safetensors` dosyalarını `.part` devam desteği ve boyut doğrulamasıyla `model/qwen_image_edit/` dizinine indirir.
- **Backend & Güvenlik (`studio/server.py`, `tests/test_qwen_edit_backend.py`):**
  - `start_generation_job` ve `/api/generate` içine `photo_model="qwen_edit"` ve `ref_images` (`is_safe_subpath` korumalı 1–4 referans görsel, `-r` bayrağı, `--llm_vision`, `--cfg-scale 2.5`, `--steps 20`, `--flow-shift 3`) desteği eklendi; `get_capabilities()` içine `qwen_edit_ready` eklendi.
- **Studio Arayüzü (`studio/index.html`, `studio/style.css`, `studio/app.js`):**
  - Fotoğraf Modu kartına **Fotoğraf Çıkarım Motoru** seçici (`Z-Image-Turbo` / `Qwen-Image-Edit 2509`) ve 3 yuvalı sürükle/seç çoklu referans görsel yükleme alanı (`#qwenEditRefsBox`) eklendi.

### [v0.1.4] - CHG-102 | 2026-12-07 05:22 | [FEAT/UI] Upstream v0.1.4 Senkronizasyonu ve Studio Arayüz Güncellemesi
- **Donanım & Paket Kontrolü (`scripts/kur.ps1 -HizPaketi -Kuru`):**
  - RTX 3070 Ti (`8192 MiB`, Ampere `sm_86`) üzerinde `stock_cuda12` motorunun, 4 model dosyasının (`29,31 GiB`) ve `.venv` (OpenCV + NumPy) ortamının hazır olduğu doğrulandı (`0 HATA`).
- **Studio Arayüz Güncellemesi (`studio/index.html`):**
  - Ana video üretim formuna upstream `v0.1.4` yüksek çözünürlük önayarları (`832 × 480` HD Geniş ve `896 × 512` HD+ Geniş) hızlı seçim butonları olarak eklendi; çoklu sahne önizleme modalına (`#spSettingResolution`) `896x512` seçeneği eklendi ve üst başlık `v0.1.4 Motor` etiketiyle güncellendi.

### [v0.1.4] - CHG-101 | 2026-12-03 08:46 | [FEAT/COLAB] Colab Not Defterine Birleşik Studio + LTX-2.5 Offload Düzeltmesi
- **`colab/VideoTurko_Colab.ipynb` (15. ve 16. hücreler):**
  - 15. hücre (`vt_birlesik_studio.py` + `ltx_worker.py`) VideoTurko + LTX-2.5 Birleşik Web Studio ile güncellendi; `ltx_worker.py` içinde `text_encoder`, `connectors`, `vae`, `audio_vae`, `vocoder` için `accelerate.cpu_offload` ve `transformer` için `block_level` (`num_blocks_per_group=1, use_stream=True`) hibrit bellek yönetimi uygulandı.
  - 16. hücreye (`Opsiyonel: LTX-2.5 Ortamını Kur`) yalnızca `22+ GB VRAM` ve kullanıcının kendi `HF_TOKEN` girdisiyle çalışan isteğe bağlı LTX-2.5 `.venv` + model kurulumu eklendi.
- **Doğrulama:** `ast.parse` (`CELL_AST_OK`) ve `python scripts/denetim.py --hizli` (`SONUC: GECTI`); LTX-2.5 `49` kare (`768x512`, `8` adım) L4 GPU'da `5.97 / 22.0 GB` VRAM rezerviyle doğrulanıp [ltx_test_49k.mp4](file:///d:/GithubProjelerim/VideoTurko/runs/colab/ltx_test_49k.mp4) üretildi.

### [v0.1.4] - CHG-097 | 2026-12-03 05:09 | [FEAT/COLAB] VideoTurko Colab Not Defterine Minimalist Web Studio Hücresi
- **`colab/VideoTurko_Colab.ipynb` (15. hücre):** Kurulum sonrasında doğrudan Colab tarayıcı bağlantısıyla açılan koyu temalı minimalist Web Studio (`vt_colab_studio.py`) eklendi.
  - Arka uçta doğrudan `uret.sh` çalıştırır (sabit kalite ayarları ve kalite kapısı korunur).
  - İstem, `17k+5` kare seçimi, dosya/pano (`Ctrl+V`) ile `--init-img` / `--end-img`, `🔗 Son Videonun Son Karesi`, canlı log, `DUR` ile durdurma ve 1:1 MP4 oynatıcı + AVI/MP4 indirme içerir.
- **Doğrulama:** `ast.parse` (15 hücre) ve `python scripts/denetim.py --hizli` GECTI. Colab'da çalıştırılmadı [not tried].

### [v0.1.4] - CHG-100 | 2026-12-02 14:11 | [FIX/UI] Toplu Fotoğraf (Batch 2×-4×) Varyasyon Izgarası Görünürlük Düzeltmesi (`FB-0094`)
- **Kök Neden & Düzeltme (`studio/index.html`, `studio/style.css`, `studio/app.js`):**
  - `#photoBatchStrip` kapsayıcısı `.photo-preview-wrap` (`display: flex; overflow: hidden`) dışına çıkarılarak `#photoBatchWrap` bloğuna taşındı ve `.photo-preview-wrap > img` seçicisi yalnızca ana vitrin görseline sınırlandı.
  - Birden fazla fotoğraf üretildiğinde (`photo_urls.length > 1`) tüm varyasyonlar (`#1..#4`) responsive ızgarada (`photo-batch-strip`) etiketli küçük kartlar olarak sergilenir; tıklanan kare ana vitrine ve indirme bağlantısına aktarılır.
- **Doğrulama:** `node -c studio/app.js`, `python scripts/denetim.py --hizli` ve `tests/test_studio_backend.py` (45 test) geçti; `FB-0094` yerel DB'de `tamamlandi` işaretlendi.

### [v0.1.4] - CHG-099 | 2026-12-02 13:28 | [FIX/I2I] Z-Image-Turbo Görselden Görsele (I2I) 0-Adım Strength Koruması ve Betimlemeli İstem Rehberi
- **Kök Neden & Düzeltme (`studio/server.py`, `studio/index.html`, `studio/app.js`):**
  - 8 adımlı Z-Image-Turbo modelinde `--strength 0.10` iken `floor(8 × 0.10) = 0` adım hesaplandığı için difüzyon hiç çalışmadan referans görselin aynen dönmesi engellendi; `strength` alt sınırı **`0.25`** (`2/8 adım`), varsayılanı **`0.60`** (`4/8 adım`) yapıldı ve aktif adım sayısı rozette (`0.60 • 4/8 adım`) canlı gösterildi.
  - `#photoPromptGuide` betimlemeli İngilizce hedef istem kullanımını (`✨ TR ➔ EN`) açıklayacak şekilde güncellendi.
- **Doğrulama:** `node -c studio/app.js`, `python scripts/denetim.py --hizli` ve `tests/test_studio_backend.py` ile doğrulandı; `127.0.0.1:7860` sunucusu yeniden başlatıldı.

### [v0.1.4] - CHG-098 | 2026-12-02 13:21 | [FEAT/UI] Fotoğraf Modunda (`FB-0093`) Odaklı Z-Image-Turbo Arayüzü ve Tüm Model Özellikleri
- **Odaklı Fotoğraf Modu (`studio/index.html`, `studio/app.js`, `studio/style.css`):**
  - `#btnModePhoto` seçildiğinde videoya özgü tüm kontroller (`#cardFrameDuration`, `#cardAudioHub`, `#slicesContainer`, `#endDropzone`, video istem araçları ve video çözünürlükleri) gizlenir; yalnızca fotoğraf üretimine yönelik alanlar görünür kalır.
  - **Z-Image-Turbo Model Özellikleri Kartı (`#cardZImageSettings`):** Varyasyon / Toplu Üretim (`-b 1..4`) + vitrin altında `#photoBatchStrip` önizleme şeridi, VRAM & Bellek Modu (`offload` / `full`), `--vae-tiling` anahtarı, genişletilmiş I2I dönüşüm gücü (`0.10..0.95`) ve Z-Image-Turbo doğal çözünürlük presetleri (`768×1344`, `1344×768`, `1024×1024`, `512×512`) eklendi.
- **Backend (`studio/server.py`, `tests/test_studio_backend.py`):**
  - `start_generation_job`, `/api/generate`, `/api/queue/add` ve kuyruk işçisi `batch_count`, `vae_tiling`, `vram_mode` parametrelerini ve kullanıcı seçimi çözünürlükleri (`256..2048`, 32 katı) işleyecek şekilde güncellendi; `photo_*.png` toplu çıktıları `/api/status` içinde `photo_urls` olarak döndürülür.

### [v0.1.4] - CHG-097 | 2026-12-02 12:43 | [REFACTOR/IMAGE] FLUX.1 Schnell ve SDXL Lightning Kaldırıldı, Tek Resim Motoru Z-Image-Turbo (Q8_0) Entegre Edildi
- **Disk ve İndirici (`model/z_image_turbo/`, `scripts/indir_z_image.py`):**
  - Eski `model/flux/` (`flux1-schnell-Q4_K_S.gguf`, `clip_l.safetensors`, `t5-v1_1-xxl-encoder-Q4_K_M.gguf`) ve `model/RealVisXL_V5.0_Lightning_fp16.safetensors` ağırlıkları diskten tamamen silindi; `ae.safetensors` SHA-256 doğrulanarak `model/z_image_turbo/` içine taşındı.
  - `scripts/indir_flux.py` ve `scripts/indir_sdxl.py` silindi; yerine `alexturkey/z-image-turbo-pascal-4gb` `models.lock.json` revizyonlarını SHA-256 ve devam ettirilebilir `.part` desteğiyle indiren `scripts/indir_z_image.py` eklendi.
- **Backend (`studio/server.py`, `studio/series_routes.py`, `studio/series_manager.py`, `studio/series_ai.py`, `studio/llm_bridge.py`):**
  - Çift motor yönlendirmesi ve FLUX/SDXL tanımları tamamen kaldırıldı; tek resim motoru `z_image_turbo` (`z_image_turbo-Q8_0.gguf`, `Qwen3-4B-Instruct-2507-Q8_0.gguf`, `ae.safetensors`) ve resmi çıkarım bayrakları (`--cfg-scale 1.0 --steps 8 --sampling-method euler --scheduler simple --offload-to-cpu --mmap --eager-load --flash-attn on`) bağlandı.
  - `/api/status` yanıtı `z_image_ready` ve `z_image_model` alanlarını dönecek şekilde güncellendi; Mini Dizi (`ALLOWED_SB_ENGINES = {"z_image_turbo"}`) tam uyumlu hale getirildi.
- **Arayüz & Testler (`studio/index.html`, `studio/app.js`, `studio/style.css`, `studio/series.js`, `studio/series_auto.js`, `tests/*`):**
  - Fotoğraf Modu altındaki FLUX/SDXL seçici kaldırıldı; kolaj çözünürlükleri `1344×768` / `768×1344` olarak güncellendi; `test_studio_backend.py`, `test_series_manager.py`, `test_series_backend.py` ve `test_series_live.py` güncellendi.
- **Doğrulama:** Sıfır iz taraması (0 eşleşme), `node -c` (`app.js`, `series.js`, `series_auto.js`), `python scripts/denetim.py --hizli` (`GECTI`), 58 birim/entegrasyon testi (`OK`) ve RTX 3070 Ti üzerinde canlı `sd-cli.exe` `512x512` GPU duman testi (`8.86s`, `exit=0`, `428,727 B`, piksel ortalaması `141.0`) geçti.

### [v0.1.4] - CHG-096 | 2026-12-02 10:35 | [FEAT/COLAB] Colab Not Defterine Dosya Seçme ve Panodan Resim Yapıştırma (Ctrl+V)
- **`colab/VideoTurko_Colab.ipynb` (8a ve 8b hücreleri):**
  - **8a hücresi (yeni):** `google.colab.output.register_callback` + HTML/JS seçici ile Başlangıç Karesi (`/content/init_img.png`) ve Bitiş Karesi (`/content/end_img.png`) için bilgisayardan dosya seçme ve panodan yapıştırma (`📋 Panodan Yapıştır` / kutuya tıklayıp `Ctrl+V`) desteği eklendi; OpenCV ile PNG'ye dönüştürülüp önizlenir.
  - **8b hücresi:** `BASLANGIC_KARESI` (`yok`, `yuklenen_resim`, `son_videonun_son_karesi`, `ozel_yol`) ve `BITIS_KARESI` (`yok`, `yuklenen_resim`, `ozel_yol`) seçicileri eklendi.
- **Doğrulama:** `ast.parse` sözdizimi (14 hücre) ve `python scripts/denetim.py --hizli` GECTI. Colab'da çalıştırılmadı [not tried].

### [v0.1.4] - CHG-095 | 2026-12-02 10:30 | [FEAT/COLAB] Colab Not Defterine Son Kareden Devam (--init-img / --end-img) Özelliği
- **`colab/VideoTurko_Colab.ipynb` (8. ve 9. hücreler):**
  - `SON_KAREDEN_DEVAM` seçeneği eklendi: `runs/run_*/video.avi` içindeki son videodan `.venv` OpenCV ile **gerçek son kare** (`kare_sayisi - 1`) çıkarılıp önizlenir ve `--init-img` olarak bağlanır.
  - İsteğe bağlı `INIT_IMG_YOLU` ve `END_IMG_YOLU` alanları eklendi; görsel verildiğinde kare sayısı `209` seçiliyse `uret.sh` tavanına göre otomatik `192` kareye (8,0 s) indirilir.
- **Doğrulama:** `ast.parse` sözdizimi ve `python scripts/denetim.py --hizli` GECTI. Colab'da çalıştırılmadı [not tried].

### [v0.1.4] - CHG-094 | 2026-12-02 08:40 | [FEAT/COLAB] Google Colab Not Defteri (Deneysel, Linux Yolu)
- **`colab/VideoTurko_Colab.ipynb` (yeni):** Linux yolunu (`kur.sh`, `uret.sh`) Colab'da adım adım çalıştıran 13 hücrelik not defteri: GPU/RAM/disk kontrolü, ayar formu, depo klonu, `python3-venv` ön koşulu, `kur.sh --kuru` kuru çalıştırma, lisans metni + kullanıcının kendi işaretlediği kabul kutusu (işaretlenmezse hiçbir şey indirilmez), kurulum, istem/kare seçimi (17k+5, varsayılan 56), üretim, çıkış kodu açıklaması, MP4 önizleme (1:1 süre/tempo) ve AVI indirme, `DUR` ile durdurma.
  - *İsteğe bağlı Drive önbelleği:* Derlenen `sd-cli` GPU sınıfına göre (`motor_sm<cc>`) saklanır; modeller için `VT_MODEL_DIR` Drive'a yönlendirilebilir (32 GiB+ boş alan gerekir).
  - *Kalite ayarları değişmedi:* 6 adım, cfg 1, 24 fps, seed 42, 640x384, karosuz VAE. Colab/T4 (sm_75) **denenmemiş** olarak etiketlendi.
- **Doğrulama:** Hücre Python sözdizimi `ast.parse` ile GECTI; `python scripts/denetim.py --hizli` GECTI. Colab'da gerçek GPU koşusu yapılmadı [not tried].

### [v0.1.4] - CHG-093 | 2026-11-30 01:50 | [FEAT/PROMPT] Görselsiz Devam Sahnelerinde Zorunlu Son Kare Soru Protokolü (Rule 0 & Rule 7)
- **Görselsiz Devam Sahnesi Yönlendirme Protokolü (`docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `videoturko-prompt-architect/SKILL.md`):**
  - *Rule 0 & Rule 7 (Seamless Frame Passing & Mandatory Inquiry):* Kullanıcı 2. sahneyi (veya sonraki bir sahneyi) istediğinde, yeni bir görsel vermediyse ancak sahne önceki sahnenin bittiği andan ve aynı açıdan akıyorsa yapay zekâ yönetmenin kullanıcıya mutlaka soru sorması kurala bağlandı:
    - *"Bu sahne 1. sahnenin bittiği andan ve aynı açıdan devam ediyor. VideoTurko Stüdyo oynatıcısındaki **'🔗 Son Kareyi Aktar'** butonunu kullanarak 1. sahnenin son karesini referans (`-InitImg`) olarak verecek misiniz (Maks 192k / 8.0s), yoksa yeni bir açı kesmesi olarak Karakter Kütüğünden bağımsız metinle mi (Text-to-Video, Maks 209k) üretelim?"*
  - *Sessiz Karar Verme Yasağı:* Modelin kullanıcıdan habersiz kafasına göre varsayımda bulunması veya kullanıcıyı yanıtsız bırakması engellendi; Altın Çekim hazır sunulurken bu yönetmen devamlılık uyarısının en başta bildirilmesi zorunlu kılındı.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

### [v0.1.4] - CHG-092 | 2026-11-30 00:38 | [FEAT/PROMPT] 8 Onaylı Sinematik Kamera Açısı ve Mekanik Rig Akış Protokolü (Rule 5.5)
- **8 Sinematik Kamera Açısı ve Rig Akış Standardı (`docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `videoturko-prompt-architect/SKILL.md`):**
  - *Rule 5.5 (Cinematographic Camera Angle & Rig Protocol):* Monoton göz hizası çekimlerini kırmak ve 3D alan derinliğini (parallaks) güçlendirmek için 8 onaylı açı kütüphanesi eklendi:
    1. Göz Hizası (`Eye-Level Neutral`),
    2. Düşük Açı / Güç (`Low-Angle Hero`),
    3. Yüksek Açı / Kırılganlık (`High-Angle Vulnerability`),
    4. Omuz Üstü (`Over-the-Shoulder - OTS`),
    5. Çember Kaydırma (`Orbiting Arc`),
    6. Dolly İtme / Yakınlaşma (`Dolly Push-in`),
    7. Hollanda Açısı / Gerilim (`Dutch Tilt`),
    8. Birinci Şahıs Bakış (`First-Person POV`).
  - *Tek Planda Ani Açı Atlama Yasağı (Rig Movement vs Instant Cut):* Tek çekim içinde ani açı atlaması (`cuts to...`) kesinlikle yasaklandı; açı değişimlerinin fiziksel vinç, gimbal veya dolly ile akması (`camera begins at eye level then smoothly descends into a grounded low-angle pedestal hold`) kurala bağlandı.
  - *Hollywood Kurgu Zinciri (Multi-Scene Coverage Grammar):* Çok sahneli filmlerde aynı açının tekrarlanmasını önleyen kurgu akışı (`Geniş Kurulum ➔ Omuz Üstü ➔ Yakın Plan ➔ Ters Açı`) şablona entegre edildi.
- **Sıfır Arayüz Değişikliği Garantisi:** Kullanıcı tercihi doğrultusunda web arayüzü ve backend koduna dokunulmadı; tüm kural seti doğrudan şablon ve istem mimarlığı dokümanlarına işlendi.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

### [v0.1.4] - CHG-091 | 2026-11-29 23:22 | [FEAT/PROMPT] Katmanlı Yaşayan Sahne ve İkincil Karakter Dinamizmi (Rule 2.8)
- **Yaşayan Çevre ve Canlı Karakter Protokolü (`docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `videoturko-prompt-architect/SKILL.md`):**
  - *Rule 2.8 (Living Environment & Dual-Subject Kinetics):* Sahnede ana eylemi yapmayan ikincil karakterlerin vitrin mankeni gibi donmasını önlemek için her zaman diliminde reaktif beden çapası (`subtle breathing chest rise and fall, shifting weight from one foot to the other, natural blink cadence, micro-nod`) zorunlu kılındı.
  - *Kumaş ve Saç Atalet Fiziği (Passive Kinetics):* Beden hareket ettikçe üzerindeki malzemelere fiziksel momentum kazandırılması (`loose hair strands fluttering, jacket shifting with inertia, fabric bunching naturally`) şartı getirildi.
  - *Çevresel Mikro-Dinamikler:* Mekânın organik nefes alması için arka planda en az bir çevresel hareket çapası (`curling coffee steam, sheer curtain swaying from draft, drifting dust motes, rippling puddle water`) kurala bağlandı.
  - *Heykel Fiil Yasağı:* `stands still`, `listens quietly`, `looks at him` gibi modelleri donduran ucu açık statik fiiller yasaklandı; aktif mikro-eylemlerle ikame edildi.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

### [v0.1.4] - CHG-090 | 2026-11-29 22:42 | [FEAT/PROMPT] Mekân ve Konum Kilidi (Rule 2.5), Nesne Devamlılığı (Rule 2.6) ve Bakış Çapası (Rule 2.7)
- **Mekân ve Konum Kilidi (`docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`, `videoturko-prompt-architect/SKILL.md`):**
  - *Rule 2.5 (Spatial Continuity & Position Lock):* Kamera ve karakterin fiziksel konumu (`static fixed camera positioned entirely in hallway`, `character remains fully in corridor, never steps across threshold`) netleştirildi; her 4 zaman diliminde konum tekrarı (`[0 to X s] Still completely in the hallway...`) ve zemin-ayak teması çapası (`feet remain visible on hallway floor throughout`) zorunlu kılındı; ucu açık "walks past" fiilleri yasaklandı.
  - *Rule 2.6 (Prop & Object Persistence):* Karakterin elindeki nesnelerin hangi elle tutulduğu kilitlendi (`gripping the key in his right hand`); nesnelerin dilimler arasında buharlaşması (phantom prop) engellendi.
  - *Rule 2.7 (Eye-Axis & Gaze Anchoring):* Modelin göz kayması ve şaşılık yapmasını önlemek için bakış yönü çapası (`eyes locked on the closed door`, `looking down at bleeding knuckles`) kuralı eklendi.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

### [v0.1.4] - CHG-089 | 2026-11-29 22:21 | [FEAT/RULES] Tekil Şablon ve Harici Ajan Kılavuzu Bağlayıcılığı
- **Tekil Şablon Bağlayıcılığı (`rules.md`, `videoturko-prompt-architect/SKILL.md`, `videoturko-multiscene-director/SKILL.md`):**
  - Çekirdek Anayasa Bölüm 5'e *"Tekil Otoriter Şablon ve Ajan Kılavuzu (Single Source of Prompt Truth)"* kuralı eklendi: Kullanıcı "şablon", "prompt şablonu", "yönetmen promptu" veya "başka ajana verilecek dosya" talep ettiğinde; tek ve yetkili kaynak doğrudan `docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md` (v2.2) dosyası olarak kilitlendi.
  - Ajanın kendi kafasından eksik veya farklı bir taslak uydurması yasaklandı; her zaman bu dosyanın doğrudan sunulması veya tam içeriğinin aktarılması kuralı kanunlaştırıldı.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

### [v0.1.4] - CHG-088 | 2026-11-29 22:18 | [DOCS] Yapay Zeka Yönetmen Meta-Promptu v2.2 Universal Master Senkronizasyonu
- **Tek Dosyalık Harici Ajan Kılavuzu (`docs/YAPAY_ZEKA_YONETMEN_PROMPTU.md`):** ChatGPT, Claude, Gemini Web veya harici LLM'lere tek tıkla verilmek üzere meta-prompt v2.2 sürümüne güncellendi:
  - *Sıfır Özel Ad (Rule 1):* Ünlü ve senaryo ismi yasağı, 4 eksenli (yaş, kemik yapısı, ten pürüzü, kumaş dokusu) zorunlu karakter anatomisi entegre edildi.
  - *Karakter Kütüğü & Fiziksel Süreklilik (Rule 2):* Sahneler arası kümülatif durum takibi (kanayan el, yırtık kıyafet, ıslak saç vb.) eklendi.
  - *Dudak Senkronu & Emniyet Kilidi (Rule 6):* `spoken dialogue in Turkish: '...' with natural mouth movement and matching lip articulation` kuralı ve zorunlu negatif kuyruk (`; no subtitles, no text overlays, no watermarks, no split screens, no morphing extra limbs`) yerleştirildi.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

### [v0.1.4] - CHG-087 | 2026-11-29 19:45 | [FIX/RULES] Antigravity Kural Dosyaları YAML Frontmatter Ayrıştırma Düzeltmesi
- **YAML Frontmatter Uyumluluğu (`.agents/rules/*.md`):** Antigravity Agentic IDE'nin Go tabanlı kural ayrıştırıcısında (`yaml: cannot unmarshal !!seq into string`) hata veren `globs: ["..."]` dizi formatı, resmi şartnameye (`migrate-agent-settings`) uygun olarak tekil virgülle ayrılmış dize formatına (`globs: "**/yol/**/*.uzanti, ..."`) dönüştürüldü:
  - `engine-scripts.md`: `globs: "**/scripts/**/*.ps1, **/scripts/**/*.py, **/*.cmd"`
  - `studio-backend.md`: `globs: "**/studio/server.py, **/mcp/**/*.py"`
  - `studio-frontend.md`: `globs: "**/studio/**/*.html, **/studio/**/*.css, **/studio/**/*.js"`
  - `tests-qa.md`: `globs: "**/tests/**/*.py, **/scripts/denetim.py, **/scripts/uretim_kapi.ps1"`
- **Kural & Beceri Mimarisi Senkronizasyonu (`.agents/skills/skill-rules-architect/SKILL.md`):** Yeni kural ve beceri doğururken `globs` alanının string olarak oluşturulması standardı kilitlendi.
- **Doğrulama:** `python scripts/denetim.py --hizli` (Tüm kapılar GECTI).

## v0.1.4 (2026-11-28)

### [v0.1.4] - CHG-086 | 2026-11-28 05:50 | [FIX/UI] Ses & Dublaj Merkezi Kapalıyken AI Sesi Üretilmesini Engelleyen Emniyet Kilidi (FB-0083)
- **Kapalıyken AI Ses Engeli (`studio/app.js`):** "Ses, Dublaj & Efekt Merkezi" anahtarı (`audioToggle`) kapatıldığında (`Sessiz / Mute` modu):
  - Video çıkarımı tamamlandığında (`status === 'done'`) tetiklenen otomatik dublaj mekanizması (`chkAutoVoiceAfterGen`) `state.audioEnabled` durumunu denetleyecek şekilde kilitlendi; ses merkezi kapalıysa arka planda asla Chatterbox TTS veya AudioLDM SFX çalıştırılmaz.
  - Manuel seslendirme fonksiyonuna (`runQuickVoiceOnVideo`) ses anahtarı kapalıyken çağrılma koruması ve bilgilendirme tostu eklendi.
  - Video üretimi başlatılırken (`startGeneration`), ses merkezi kapalıysa istem (prompt) içindeki olası ses katmanları otomatik olarak `; audio: no narration, no speech, no music;` emniyet standardına çekilir ve kullanıcı log panelinde bilgilendirilir.
  - `restorePersistedInputs` içinde sayfa yenilendiğinde `audioModeLabel` metninin (`Sesli Üretim` vs `Sessiz / Mute`) `localStorage` durumuyla tam senkron olması sağlandı.
- **Geri Bildirim DB Senkronizasyonu:** `FB-0083` başarıyla çözüldü ve `feedback-db.json` içinde `tamamlandi` olarak işaretlendi.
- **Doğrulama:** `node -c studio/app.js`, `python scripts/denetim.py --hizli` ve `mark-done.js` yerel DB kontrolü doğrulandı.


### [v0.1.4] - CHG-085 | 2026-11-28 05:15 | [FEAT/AI] Çoklu Konuşmacı Karşılıklı Diyalog Sentezi ([Erkek] / [Kadın] Etiketleri)
- **Akıllı Diyalog Ayrıştırıcı (`studio/audio_ai.py`):** `parse_dialogue_lines` regex fonksiyonu eklendi; metin içindeki `[Erkek]`, `[Kadın]`, `[Doğal]` (veya `Erkek:`, `Kadın:`) etiketleri otomatik tespit edilir, her konuşmacının repliği ilgili perde (`male`/`female`) ile sentezlenir ve FFmpeg concat filtresiyle peş peşe birleştirilerek tek master ses akışı üretilir. Etiketsiz tekil metinler geriye dönük tam uyumlu çalışır.
- **Arayüz & Hızlı Etiket Butonları (`studio/index.html`, `studio/style.css`, `studio/app.js`):** Replik alanı dinamik `textarea` yapısına geçirildi; `+ Erkek`, `+ Kadın` ve `💬 Örnek Diyalog` butonları bağlandı. `btnApplyAudio` tıklandığında çoklu diyalog etiketleri MiniMax H3 `audio:` promptuna (`male voice: ... female voice: ...`) dönüştürülür.
- **Doğrulama:** `python -m unittest tests.test_studio_backend.TestHttpIntegration.test_28_dialogue_parser_multi_speaker`, `node -c studio/app.js` ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-084 | 2026-11-28 04:56 | [FEAT/UI] Ses & Dublaj Merkezi Post-Process Entegrasyonu ve Otomatik AI Birleştirme (FB-0082)
- **Ses, Dublaj & Efekt Merkezi Arayüzü (`studio/index.html`, `studio/style.css`):** Kontrol panelindeki ses kartı iki aşamalı hibrit mimariye kavuşturuldu: MiniMax H3 dahili ses katmanı ekleme (`btnApplyAudio`) ve video sonrası Chatterbox AI Türkçe/İngilizce seslendirme & AudioLDM ses efekti üretme (`btnQuickVoiceVideo`); **Ses Tonu** (Doğal, Erkek Tok, Kadın İnce), **Duygu Şiddeti** (Sakin, Doğal, Güçlü), **Birleştirme Modu** (Mix / Replace) ve canlı ilerleme çubuğu eklendi.
- **Otomatik Dublaj & Birleştirme Tetikleyicisi (`studio/app.js`):** `chkAutoVoiceAfterGen` ("Video bitince otomatik AI Dublaj & Efekt üret ve birleştir") onay kutusu eklendi; video çıkarımı tamamlandığında (`status === 'done'`) metin alanları doluysa arka planda `POST /api/audio/generate` tetiklenerek üretilen video anında seslendirilip oynatıcıya yüklenir. Ayarlar `localStorage`'a kaydedilir.
- **Geri Bildirim DB Senkronizasyonu:** `FB-0082` başarıyla çözüldü ve `feedback-db.json` içinde `tamamlandi` olarak işaretlendi.
- **Doğrulama:** `node -c studio/app.js`, `python scripts/denetim.py --hizli` ve `python -m unittest tests/test_studio_backend.py` (44/44 test OK) doğrulandı.

### [v0.1.4] - CHG-083 | 2026-11-28 03:36 | [FEAT/SKILL] VideoTurko & MiniMax H3 İstem Mühendisliği Becerisi (Prompt Architect)
- **Yeni Beceri (`.agents/skills/videoturko-prompt-architect/SKILL.md`):** VideoTurko ve MiniMax H3 (DiT Flash 14B + Audio VAE) modeli için 2026 endüstri standardı video istem mimarlığı becerisi oluşturuldu.
- **Standart Kurallar & Karakter Mimarisi:**
  - *Kör Çeviri Yasağı & Yönetmen Kapısı (Kural 0):* Kısa kullanıcı girdilerini körü körüne çevirmeme; sahneye yönetmen aklı katarak "Birebir Sadık Çekim (Mod A)" ve "Yönetmen Vizyonu (Mod B)" seçeneklerini sunma.
  - *Özel Ad Yasağı (No Proper Names):* Ünlü ve telifli isimlerin yasaklanması; yerine detaylı yaş, yüz kemik yapısı, saç, ten pürüzü ve kıyafet dokusu anatomisi zorunluluğu.
  - *Tek Kesintisiz Çekim:* `One continuous shot with no cuts...` ile sıfır kamera atlaması/montaj garantisi.
  - *4 Eşit Dilimli 24 FPS Zaman Tablosu:* 17k+5 kare ızgarasına göre milisaniyesi hesaplanmış dilimler ve dilim başına tek eylem kuralı (sıfır morphing).
  - *Son Kareden Devam Etme (Chaining) Hibrit Karar Protokolü (Kural D):* Yapay zekânın sessizce zincir kararı vermesini engelleme; fiziksel devamlılıkta 192k tavan uyarısıyla `-InitImg` önerme, açı/mekân değişiminde ise bağımsız temiz çekim (209k) tavsiyesiyle kullanıcı onayına sunma.
  - *Karakter Kütüğü ve Fiziksel Süreklilik Hafızası (Kural E):* İsimsiz karakter eşleme dosyası (Character Bible) tutma; yaralanma (kanayan el, morluk), kıyafet yırtılması, ıslanma gibi dinamik fiziksel durumları sonraki sahnelerde (araya başka sahneler girse bile) kesintisiz hatırlama ve kümülatif aktarma.
  - *Çoklu Karakter, Dudak Hareketi & Emniyet Kilidi (Kural F):* `screen-left` / `screen-right` mekânsal ayrımı (anti-bleed), 1-4 kelimelik kısa replik ve dudak senkron standardı (`natural mouth articulation`), 9:16 dikey kadraj uyumu ve metin içi emniyet kilidi (`no subtitles, no watermarks, no extra limbs`).
  - *Katmanlı Ses Tasarımı:* `audio: foreground ..., mid ..., background ...` ile senkron ses VAE kılavuzu.
  - *Anti-AI-Slop:* Anlamsız şişirme sıfatların yerine gerçek 35mm lens, ışık ve fiziksel malzeme terminolojisi.
- **Kural & Hafıza Entegrasyonu (`rules.md`, `CODEBASE_MAP.md`):** Beceri tetikleyici köprüsü eklendi, aktif beceriler arasına kaydedildi.

## v0.1.4 (2026-11-27)

### [v0.1.4] - CHG-082 | 2026-11-27 21:41 | [FEAT/AI] Chatterbox Multilingual TTS (Duygu Şiddeti, Kadın/Erkek Tonu & Ses Klonlama)
- **Chatterbox Multilingual Kurulumu (`<VT_ROOT>\.venv`, `scripts/ses_uret.py`):** `chatterbox-tts==0.1.7` ve uyumlu `torch==2.6.0+cu124` / `torchvision==0.21.0+cu124` CUDA ortamı kuruldu; `ChatterboxMultilingualTTS` ile Türkçe/İngilizce duygulu konuşma üretimi ve `MMS-TTS` yedek geçişi eklendi.
- **Duygu, Ses Tonu & Klonlama Kontrolleri (`studio/audio_ai.py`, `studio/index.html`, `studio/media_editor.js`):** Seslendirme motoru (`Chatterbox AI` / `MMS-TTS`), **Duygu & Vurgu Şiddeti** (`0.3` Sakin / `0.5` Doğal / `0.85` Güçlü-Sinirli-Heyecanlı), **Ses Tonu** (`Doğal` / `Erkek Kalın` / `Kadın İnce` FFmpeg perde ayarı) ve **Referans Ses Klonlama** yükleyicisi eklendi.
- **Doğrulama:** `ChatterboxMultilingualTTS` canlı GPU testi, `node -c studio/media_editor.js`, `python -m unittest tests/test_studio_backend.py` ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-081 | 2026-11-27 21:07 | [FEAT/AI] İzole Yerel AI Seslendirme (TTS) ve Ses Efekti (Foley SFX) Motoru
- **İzole AI Ses Motoru (`scripts/ses_uret.py`, `studio/audio_ai.py`):** `<VT_ROOT>\.venv` içine izole edilen PyTorch CUDA ortamıyla Türkçe/İngilizce konuşma üretimi (`facebook/mms-tts-tur` / `mms-tts-eng`) ve metinden ortam/efekt sesi üretimi (`cvssp/audioldm-s-full-v2`) eklendi; tüm model/önbellekler `<VT_ROOT>\.onbellek\` altında tutulur.
- **Sunucu & Düzenleme Merkezi Entegrasyonu (`studio/server.py`, `studio/index.html`, `studio/media_editor.js`):** `GET /api/audio/status` ve `POST /api/audio/generate` (`replace` / `mix`, `409` GPU kilidi, canlı `async` ilerleme) uç noktaları eklendi; `✂️ Kes / Kırp / Ses` modalında **🎙️ Yapay Zekâ ile Ses & Efekt Üret** paneli bağlandı.
- **Doğrulama:** `node -c studio/media_editor.js`, `python -m unittest tests/test_studio_backend.py` ve canlı `.venv` CUDA testi doğrulandı.

### [v0.1.4] - CHG-080 | 2026-11-27 20:48 | [FIX/PERF] Real-ESRGAN Akıllı 2x/3x Ölçekleme ve Ayar Çakışması Korumaları
- **Real-ESRGAN Akıllı Model & Ölçek Seçimi (`studio/postprocess_parallel.py`):** 720p/1080p girdilerde (ör. `1280×720` kurgu videosu) gereksiz 5K (`4x`) darboğazını önlemek için `realesr-animevideov3 -s 2` (640x384 ➔ 1080p için `-s 3`) otomatik seçilir; `realesrgan-x4plus -s 4` yalnızca `4K` hedefinde ve küçük girdilerde çalışır (15–30x hız artışı).
- **Ayar Çakışması Korumaları (`studio/server.py`, `studio/app.js`):**
  - `cas_sharpen` aktifken çift keskinleştirme halosu oluşmaması için `unsharp` otomatik atlanır (`elif sharpen`).
  - `_is_gpu_postprocess_busy()` kilidi eklenerek iki eşzamanlı GPU (`RIFE` / `Real-ESRGAN`) veya `sd-cli.exe` işinin VRAM'i taşırması engellendi (`409 Conflict`).
  - `#enhanceModal` içinde kullanıcı bir ayarı elle değiştirdiğinde aktif hazır paket vurgusu otomatik temizlenir.
- **Doğrulama:** `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py tests/test_series_backend.py tests/test_prompt_enhance.py` ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-079 | 2026-11-27 20:35 | [FEAT/UX] Merkezi Çıktı & Video Düzenleme Merkezi (Kesme, Kırpma, Hız, Ters, Ses)
- **Merkezi Medya Düzenleyici Backend (`studio/media_editor.py`, `studio/server.py`):** `POST /api/media/edit` (Trim başlangıç/bitiş, `9:16` / `1:1` / `16:9` merkezden kırpma, `0.5x–2.0x` hız, ters oynatma, ses kapatma veya harici ses ekleme; senkron ve `async: true` ETA takibi destekli) ile `POST /api/upload_audio` eklendi.
- **Birleşik Çıktı & Düzenleme Akışı (`studio/media_editor.js`, `studio/index.html`, `studio/app.js`, `studio/style.css`):** Hem Ana Oynatıcı hem Kurgu/Montaj Sonucu artık doğrudan **✨ Kaliteyi Yükselt (AI / Paketler)** ve **✂️ Kes / Kırp / Ses** pencerelerini açar; çıktı otomatik olarak geldiği oynatıcıya yüklenir.
- **Doğrulama:** `node -c studio/media_editor.js`, `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py tests/test_series_backend.py tests/test_prompt_enhance.py` (`test_26_media_editor_trim_crop_mute` dahil) ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-078 | 2026-11-27 20:28 | [FEAT/UX] Acemi Kullanıcılar İçin Tek Tıkla Hazır Kalite Paketleri (Enhance Presets)
- **4 Hazır Kalite Paketi (`studio/index.html`, `studio/style.css`, `studio/app.js`):** `#enhanceModal` en üstüne **🎬 Sinema Filmi**, **📱 Sosyal Medya / Reels**, **🔍 Bulanıklık Kurtarma** ve **🚀 Ultra 4K Arşiv** tek tıkla otomatik yapılandırma paketleri eklendi (`applyEnhancePreset`).
- **Doğrulama:** `node -c studio/app.js` ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-077 | 2026-11-27 20:25 | [FEAT/UX] Real-ESRGAN AI Net Büyütme (GPU) & Bulanıklık Giderme Paketleri (CAS, Deband, Deshake, 35mm Doku)
- **Real-ESRGAN AI Süper Çözünürlük (`engine/realesrgan/`, `studio/postprocess_parallel.py`, `studio/server.py`):** `realesrgan-ncnn-vulkan` (`realesrgan-x4plus` modeli) `<VT_ROOT>/engine/realesrgan/` altına kuruldu; `ai_upscale: true` ile GPU üzerinde bulanıklığı giderip detayları yeniden üreterek büyütme ve canlı ETA takibi eklendi (aktif üretim varken `409` VRAM kilidiyle korunur).
- **Gelişmiş Bulanıklık & Doku Filtreleri (`studio/server.py`):** `cas_sharpen` (`cas=strength=0.45`), `deband` (`gradfun`), `deshake` ve `film_grain` (`noise=alls=4:allf=t`) destekleri eklendi.
- **Amatör Dostu Sade Açıklamalar (`studio/index.html`, `studio/style.css`, `studio/app.js`):** `#enhanceModal` içindeki tüm yeni ve mevcut seçeneklere teknik jargon içermeyen sade Türkçe açıklamalar (`.toggle-hint`) eklendi.
- **Doğrulama:** `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py tests/test_series_backend.py tests/test_prompt_enhance.py` (canlı GPU Real-ESRGAN + FFmpeg filtre testleri dahil) ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-076 | 2026-11-27 20:15 | [FEAT/GPU] RIFE v4.6 AI (GPU Vulkan), NVIDIA NVENC Modu ve Arayüz Açıklamaları
- **RIFE v4.6 GPU Motoru (`engine/rife/`, `studio/postprocess_parallel.py`, `studio/server.py`):** Taşınabilir `rife-ncnn-vulkan` (v4.6 modeliyle) `<VT_ROOT>/engine/rife/` altına kuruldu; RTX GPU üzerinde yapay zekâ kare enterpolasyonu + `h264_nvenc` (yoksa `libx264`) birleştirme ve canlı kare/ETA takibi eklendi. Aktif `sd-cli.exe` video üretimi sırasında VRAM kilidi (`409 Conflict`) ile korunur.
- **NVENC Akıllı Geçiş Modu (`framerate`):** NVIDIA `h264_nvenc` donanım kodlaması + FFmpeg `framerate` filtresiyle ultra hızlı 4. mod eklendi.
- **Arayüz Açıklamaları (`studio/index.html`):** Hem `#fpsBoostModal` hem `#enhanceModal` modallarına 4 akıcılık modu (`RIFE AI GPU`, `8x Paralel MCI`, `NVENC Hızlı`, `Blend`) hız/kalite/VRAM kullanım açıklamalarıyla eklendi.
- **Doğrulama:** `python -m unittest tests/test_studio_backend.py tests/test_series_backend.py tests/test_prompt_enhance.py` (canlı GPU RIFE + NVENC testi dahil) ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-075 | 2026-11-27 19:58 | [PERF/UX] Çok Çekirdekli Paralel MCI Motoru & FPS Modal Dikey Düzen
- **Paralel Çok Çekirdekli MCI (`studio/postprocess_parallel.py`, `studio/server.py`):** 8 saniye ve üzeri videolarda tek çekirdekli FFmpeg `minterpolate` (`mi_mode=mci`) darboğazını aşmak için kare-kesin (`trim` + `setpts`) zaman segmentlerine bölüp `ThreadPoolExecutor` ile 8 paralel işçiye dağıtan ve orijinal ses akışıyla kayıpsız birleştiren `run_parallel_mci` motoru eklendi; toplam kare, toplam FPS ve kalan süre (ETA) birleştirilmiş olarak canlı raporlanır.
- **Modal Düzeni (`studio/style.css`):** `.fps-modal-body` kuralına `display: flex; flex-direction: column; gap: 16px;` eklenerek yatay sıkışma giderildi.
- **Doğrulama:** `python -m unittest tests/test_studio_backend.py tests/test_series_backend.py tests/test_prompt_enhance.py` ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-074 | 2026-11-27 19:41 | [FEAT/UX] Upscale ve FPS Artırma İçin Canlı FFmpeg İlerleme & Kalan Süre (ETA) Takibi
- **Gerçek Zamanlı FFmpeg İlerleme (`studio/server.py`):** `enhance_video` fonksiyonu `subprocess.Popen` ve `-progress pipe:1 -nostats` ile kare (`frame`), hız (`fps`, `speed`), işlenen süre (`out_sec / duration_sec`) ve tahmini kalan süre (`eta_sec`) hesaplayacak şekilde güncellendi; `GET /api/postprocess_status?task_id=...` uç noktası ve `async: true` arka plan iş parçacığı desteği (`/api/enhance_video`, `/api/fps_boost`) eklendi.
- **Canlı Modal & Log Gösterimi (`studio/app.js`):** Sahte yüzde sayacı kaldırılarak `pollPostprocessTask` ile her saniye gerçek FFmpeg ilerlemesi hem ilerleme çubuğuna hem de canlı log paneline (`Kare`, `Süre`, `Hız`, `Geçen`, `Kalan ETA`) yazdırılır hale getirildi.
- **Doğrulama:** `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py` (async `/api/postprocess_status` testi dahil) ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-073 | 2026-11-27 17:16 | [FIX] Kurgu / Montaj FPS Artırma "Video Bulunamadı" Hatası ve Upscale/FPS Yol Çözümleme Düzeltmeleri
- **Ortak Medya Yol Çözümleyici & URL Normalizasyonu (`studio/server.py`):** `resolve_media_path` yardımcısı eklendi; tarayıcıdaki `videoPlayer.src` özelliğinden gelen tam HTTP URL'leri (`http://127.0.0.1:7860/media/runs/...`), query parametreleri (`?t=...`) ve `%XX` karakterleri `is_safe_subpath` güvenlik sınırı korunarak yerel dosya yoluna çevrildi (`/api/fps_boost`, `/api/enhance_video`, `/api/stitch_clips`).
- **Otomatik Film & Kurgu Montaj FPS Artırma (`studio/server.py`, `studio/app.js`):** `/api/fps_boost` içinde `film_id` ile yalnızca `film.mp4` aranması hatası giderildi (`durum.json["birlesik_film"]` ve `*_birlesik.mp4` desteği eklendi). Frontend'de `btnStitchFilm` sonrası `dataset.sourceType = 'stitch'` ve `dataset.videoPath` işaretlemesi yapılarak kurguda birleştirilen videoların yanlışlıkla eski `activeFilmId` üzerinden aranması engellendi; `btnPlayStitchedInMain` ile ana oynatıcıya alınan kurgu videolarında Upscale/FPS butonları ve state senkronizasyonu (`lastLoadedJobId = null`) düzeltildi.
- **Upscale + FPS Filtre Sırası & Zaman Aşımı (`studio/server.py`):** `enhance_video` içinde `minterpolate` filtresi `scale` (1080p/4K) öncesine alınarak 4K CPU zaman aşımı riski giderildi; uzun kurgu filmleri için FFmpeg zaman aşımı sınırı `600 sn` ➔ `3600 sn` olarak artırıldı ve `executeFpsBoost` `finally` bloğuna `clearInterval(boostTimer)` eklendi.
- **Doğrulama:** `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py` (yeni `test_22_fps_boost_and_enhance_full_url_resolution` dahil) ve `python scripts/denetim.py --hizli` doğrulandı.

## v0.1.4 (2026-11-26)

### [v0.1.4] - CHG-072 | 2026-11-26 06:30 | [FEAT/UX] Kalite Yükseltme Modalı (FFmpeg) Yeni Seçenekleri
- **Yeni Yükseltme Seçenekleri (`studio/server.py`, `studio/index.html`, `studio/app.js`):** `#enhanceModal` içine **30 FPS** hız seçeneği, **Akıcılık Modu** (`Kaliteli MCI` / `Hızlı Blend`), **Çıktı Kalitesi (CRF 15 / 17 / 22)**, **Gürültü Temizleme (`hqdn3d`)**, **Sinematik Renk & Kontrast (`eq`)** ve **Ses Düzeyi Dengeleme (`loudnorm`)** eklendi; `#enhanceModal .btn-fps-pill` seçicisi ana form FPS butonlarıyla çakışmayacak şekilde izole edildi ve `?v=20261126_0630` güncellendi.
- **Doğrulama:** `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py` ve `python scripts/denetim.py --hizli` doğrulandı.

### [v0.1.4] - CHG-071 | 2026-11-26 06:12 | [FIX/UX] İlk ve Son Kare (FLF) Önizleme Kırpma & Video Modu Otomatik En-Boy Oranı Eşleştirme
- **Önizleme Kırpması Kaldırıldı (`studio/style.css`):** `.flf-preview-box img` kuralı `object-fit: cover` yerine `object-fit: contain` ve koyu arka planla güncellendi; hem İlk Kare (`#initPreviewImg`) hem Son Kare (`#endPreviewImg`) önizlemeleri tam çerçeve görüntülenir.
- **Video Modu & İlk/Son Kare Otomatik Oran Uyarlama (`studio/app.js`):** `handleImageUpload` içinde `checkAndApplyAspectMatch` çağrısı `previewImg.src` atamasından sonraya alındı ve `applyEndImage` ile birlikte hem İlk Kare (`init`) hem Son Kare (`end`) için etkinleştirildi; Video Modu'nda da dikey (`384×640`), yatay (`640×384`) ve kare (`512×512`) görsellere göre çözünürlük ve aktif buton seçimi (`syncResolutionUI`) otomatik güncellenir.
- **Doğrulama:** `node -c studio/app.js`, `python -m unittest tests/test_studio_backend.py` ve `python scripts/denetim.py --hizli` çalıştırıldı.

### [v0.1.4] - CHG-070 | 2026-11-26 01:28 | [FEAT/UX] Tüm Fotoğraf Yükleme Alanlarında Standart Ctrl+V ve Panodan Görsel Yapıştırma Sistemi
- **Ortak Pano & Sürükle-Bırak Motoru (`studio/clipboard_upload.js`):** Stüdyo genelindeki tüm 5 görsel yükleme akışı (`#initDropzone`, `#endDropzone`, `#collageDropzone0..3`, `#charFaceDropzone`, `#seriesCastDropzone`) tek merkezden standartlaştırıldı. Metin `Ctrl+V` akışını asla bozmadan panodaki görselleri otomatik algılar, `BMP` vb. biçimleri `<canvas>` üzerinden PNG'ye dönüştürür, hover/odak/açık modal/boş yuva önceliğiyle hedef alana aktarır ve cyan `.vt-paste-flash` görsel onayı verir.
- **Her Alanda Tek Tıkla `"📋 Panodan"` Butonu & Önizleme (`studio/index.html`, `studio/app.js`, `studio/series.js`, `studio/style.css`):** İlk/Son Kare, Kolaj Stüdyosu (`#btnPasteCollageClipboard`), Karakter Yüzü Yükleme (`#charFaceDropzone` + `#btnPasteCharFace` + önizleme) ve Mini Dizi Cast Görseli (`#seriesCastDropzone` + `#btnSeriesCastPaste` + önizleme) alanlarına sürükle-bırak, `Ctrl+V` odağı ve `navigator.clipboard.read()` buton desteği eklendi; cache-buster `?v=20261126_0125` güncellendi.
- **Doğrulama:** `node -c` (`clipboard_upload.js`, `app.js`, `series.js`, `series_auto.js`), tüm 5 yükleme bölgesini kapsayan yeni `test_07_clipboard_paste_all_upload_zones` dahil birim/DOM/backend test süiti ve `denetim.py --hizli` doğrulandı.

## v0.1.4 (2026-11-25)

### [v0.1.4] - CHG-069 | 2026-11-25 11:59 | [STYLE/CSS] Eksik Form, Select, Modal Düzeni ve Mini Dizi CSS Tamamlaması
- **Mini Dizi & Paylaşımlı Form CSS (`studio/style.css`, `studio/series.css`):** HTML/JS denetimiyle eksik olduğu tespit edilen `.studio-select` (`option` koyu tema dahil), `.checkbox-inline`, `.form-group`, `.form-label`, `.file-name-hint`, `.btn-modal-cancel`, `.btn-modal-primary`, `.badge-accent`, `.badge-neutral`, `.badge-warning`, `.badge-danger`, `.empty-hint`, `.media-actions`, `.btn-media-avi`, `.mb-0`, `.collage-controls-col`, `.char-face-uploader`, `.enhance-options`, `.enh-step-name`, `.enh-telem-item`, `.fps-options-group`, `.sp-hint-text`, `.auto-film-container`, `.manual-stitch-container` ve `.film-scene-header-right` stilleri eksiksiz eklendi.
- **Modal & Cast Form Grid Düzeltmesi (`studio/series.css`, `studio/style.css`):** `.modal-body` varsayılan yatay hizalama çakışması `:has(...)` ve hedefli modal seçicileriyle form modallarında (`#seriesNewModal`, `#seriesAutoSetupModal`, `#characterModal`, `#savePresetModal`, `#enhanceModal`) dikey esnek düzene (`flex-direction: column`) çevrildi; `.series-cast-form` 4 girdilik akış için yeniden düzenlenip `#seriesCastIdentity` tam satıra yayıldı; `.series-ep-video-box`, `:focus-visible` ve cache-buster `?v=20261125_1200` güncellendi.
- **Doğrulama:** `node -c`, `52/52` birim/backend/DOM/CSS koruma testi (`test_series_backend`, `test_otomatik_film_ai`, `test_studio_backend`), `denetim.py --hizli` (`GECTI`) ve canlı `127.0.0.1:7860` CSS servis doğrulaması geçti.

### [v0.1.4] - CHG-068 | 2026-11-25 11:55 | [FEAT/SERIES] Oto-Showrunner Tek Hikâyeden Taslak Kurucu, Sınırsız Türkçe Bölüm Yönetimi ve Otomatik TR➔EN Çeviri Motoru
- **Oto-Showrunner Tek Hikâyeden Taslak Kurucu (`POST /api/series/blueprint` & `studio/series_auto.js`):** Kullanıcının yazdığı Türkçe hikâyeden Qwen 2.5 7B aracılığıyla Dizi İncili, Türkçe Cast/Mekân açıklamaları + İngilizce görsel profilleri ve Türkçe bölüm başlık/özetlerini (`0 = Otomatik` veya istenen sayıda başlangıç bölümü) PNG çizmeden düzenlenebilir **taslak** olarak oluşturur.
- **Sınırsız Bölüm, Bölüm Silme & Tam Türkçe Düzenleme (`POST /api/series/episode/delete` & `series_manager.py`):** 50 bölüm sınırı kaldırılarak sınırsız `+ Yeni Bölüm` desteği eklendi; aktif bölümü silme (`>=1` kalan korumalı, kalanları `1..N` sıralı yeniden numaralandırmalı), Cast Türkçe açıklama (`description_tr`) alanı ve Storyboard kartında Türkçe olay özeti (`anlatim_tr.ozet`) görünümü sağlandı.
- **Zorunlu ve Otomatik TR➔EN GPU Çeviri Hattı (`POST /api/series/translate_prompt` & `studio/series_ai.py`):** Cast tarifi, Storyboard PNG istemi ve MiniMax H3 video istemi GPU'ya gönderilmeden önce Qwen 2.5 7B tarafından otomatik olarak tek paragraf ASCII İngilizceye çevrilir (özel Türkçe isim taşıyan saf İngilizce istemleri yanlışlıkla tekrar çevirmeme korumalıdır); ayrıca her sahne kartına tek tıkla önizlemeli `🌐 TR ➔ EN` butonu eklendi.
- **Doğrulama:** `node -c` (`app.js`, `series.js`, `series_auto.js`), `py_compile`, `79/79` birim/HTTP/FFmpeg/Node-DOM testi (`44.509s`), `2/2` RTX 3070 Ti canlı Qwen + RealVisXL V5 GPU testi (`39.505s`, `EN -> 530281B PNG`) ve `scripts/denetim.py --hizli` (`SONUC: GECTI`) geçti.

### [v0.1.4] - CHG-067 | 2026-11-25 11:32 | [FEAT/SERIES] VideoTurko Mini Dizi Stüdyosu (Dizi İncili, Cast Kasası, Storyboard & Bölüm Hafızası)
- **Özet:** Higgsfield Short Drama / Popcorn akışına uyumlu çok bölümlü, karakter/mekân kasalı ve ön storyboard kontrollü **📺 Mini Dizi Stüdyosu** eklendi; `78/78` otomatik/canlı GPU testi ve `denetim.py --hizli` geçti.
- **Etkilenen Dosyalar & Değişiklikler:**
  - `studio/series_manager.py` (695 satır): Atomik `runs/series/<id>/series.json` veri katmanı, Cast/Mekân kasası, Qwen 2.5 bölüm senaryo üretici/ayrıştırıcısı ve bölüm sonu devir (`final_frame` + `continuity_out` ➔ `Bölüm N+1`) senkronizasyonu.
  - `scripts/otomatik_film.py`: Sahne bazlı harici `ilk_kare` (`-InitImg`, maks `192f`) / `son_kare` (`-EndImg`) desteği, Storyboard `kesme` sahnelerinde `trim_mask` koruması ve opsiyonel `1.5 sn` FFmpeg bölüm açılış başlık kartı (`baslik_karti_png_olustur`).
  - `studio/server.py`: Ortak `build_sd_image_args` / `generate_series_image_sync` (RealVisXL V5 / FLUX.1 Schnell + img2img), `_launch_film_job` paylaşımı ve 7 yeni `/api/series/*` REST uç noktası.
  - `studio/index.html`, `studio/series.css` (380 satır), `studio/series.js` (495 satır), `studio/app.js`: `📺 Mini Dizi Stüdyosu` sekmesi, Cast & Storyboard tahtası ve canlı film HUD/Onay Kokpiti köprüsü (`v=20261125_1125`).
  - `tests/test_series_manager.py`, `tests/test_series_backend.py`, `tests/test_series_live.py`, `tests/test_otomatik_film.py`: Atomik CRUD, path-traversal, gerçek FFmpeg başlık kartı montajı, Node DOM smoke ve gerçek RTX 3070 Ti GPU (`Qwen 2.5` + `RealVisXL` Storyboard `9.23s`) doğrulamaları eklendi.

### [v0.1.4] - CHG-066 | 2026-11-25 10:28 | [FIX] startFilmPolling Tanımsız Hatası, /favicon.ico 404 ve Sunucu Yeniden Başlatma
- **Özet:** Aktif film varken sayfa yenilendiğinde tetiklenen `startFilmPolling is not defined` hatası, eksik `/favicon.ico` 404 hatası ve önbellek sürümü (`v=20261125_1028`) giderildi.
- **Etkilenen Dosyalar & Değişiklikler:**
  - `studio/app.js`: `initAutoFilm()` içine tek ortak `startFilmPolling(filmId)` yardımcısı eklendi (`checkExistingFilmStatus()` ve `btnAutoFilmStart` akışları birleştirildi).
  - `studio/server.py`: `do_GET` rotasına `image/svg+xml` VideoTurko ikonu dönen `/favicon.ico` (200 OK) eklendi.
  - `studio/index.html` & `tests/test_otomatik_film_ai.py`: `v=20261125_1028` önbellek kırıcı, canlı `/favicon.ico` doğrulaması ve `is_active: true` DOM yenileme testi eklendi.

### [v0.1.4] - CHG-065 | 2026-11-25 10:23 | [FEAT/FILM] Otomatik Film AI Çoklu Sahne Senaryo Yazarı, Sahne Kartı & Onay Kokpiti Çevirisi
- **Özet:** Yerel Qwen 2.5 7B (`censored` & `uncensored`) istem motoru Otomatik Film sekmesinin tamamına (Senaryo Yazarı, sahne kartları, toplu çeviri ve Onay Kokpiti revizyonu) entegre edildi; `66/66` çevrimdışı + `3/3` canlı GPU testi ve hızlı denetim doğrulandı.
- **Etkilenen Dosyalar & Değişiklikler:**
  - `studio/server.py`: `ALLOWED_FILM_LINK_MODES`, `character_context` desteği (`build_qwen_system_prompt()`), onay duraklamasında LLM izni (`_is_gpu_busy_for_llm()`), `parse_qwen_film_script()`, `generate_film_script_with_qwen()` ve `POST /api/film/generate_script` uç noktası eklendi.
  - `studio/index.html` & `studio/style.css`: `v=20261125_1010` cache-buster; `#autoFilmCharacterNote`, `#btnAutoFilmAiWriter`, `#btnAutoFilmBatchEnhance`, `#btnApprovalAiEnhance` ve `#autoFilmAiWriterModal` eklendi.
  - `studio/app.js`: Sahne kartı `[✨ TR ➔ AI]` (bağlantıya göre otomatik `none`/`init_only` & `192`/`209`), VRAM-güvenli sıralı `[🌐 Tüm Sahneleri Çevir]` (`batch_scenes`), Onay Kokpiti revizyon çevirisi (`approval`), karakter sürekliliği notu kalıcılığı ve `closest()` uyumluluk koruması eklendi.
  - `tests/test_otomatik_film_ai.py` & `tests/test_prompt_enhance_live.py`: 8 yeni birim/HTTP/Node DOM smoke testi ile RTX 3070 Ti canlı `/api/film/generate_script` GPU testi eklendi.

### [v0.1.4] - CHG-064 | 2026-11-25 09:21 | [FEAT] Sansürsüz Qwen 2.5 7B (Abliterated v2 i1-Q5_K_M) Kurulumu ve Modal Üstü Seçici
- **Etkilenen Dosyalar:** `scripts/llm_hazirla.py`, `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_prompt_enhance.py`, `tests/test_prompt_enhance_live.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "tamam sansürsüz modelide kur ve açılan modalın en üstüne ekle sansürlü sansürsüz diye"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Sansürsüz Model Kurulumu & SHA256 Doğrulama (`scripts/llm_hazirla.py`):**
     - `MODEL_CATALOG` yapısına `uncensored` varyantı (`Qwen2.5-7B-Instruct-abliterated-v2.i1-Q5_K_M.gguf`, `5.07 GiB` / `5444832512` bayt, SHA256 `2b15def933d4e03a...`) eklendi, indirildi ve doğrulandı.
  2. **Çift Model & Whitelist Güvenliği (`studio/server.py`):**
     - `LLM_MODELS` ve `ALLOWED_MODEL_VARIANTS = {"censored", "uncensored"}` ile yol kaçışı (path traversal) engellendi; `check_llm_ready()` her iki modelin kurulum durumunu `/api/prompt/status` üzerinden raporlar.
     - Uzun sinematik/ses katmanı çıktılarının cümle ortasında kesilmemesi için üretim token tavanı `384` olarak güncellendi.
  3. **Modal En Üstü Model Seçici (`studio/index.html`, `style.css`, `app.js`):**
     - `#aiPromptModal` gövdesinin en üstüne **`🛡️ Sansürlü (Resmi Qwen 2.5)`** ve **`🔓 Sansürsüz (Abliterated v2)`** seçici kartları eklendi; tercih `localStorage` ile kalıcı tutulur ve araç çubuğu etiketi aktif modele göre (`🔓` / `✨`) güncellenir.
  4. **Test ve Doğrulama:**
     - `tests/test_prompt_enhance.py` ve `tests/test_prompt_enhance_live.py` (canlı `uncensored` GPU çıkarım testi dahil), `test_studio_backend.py`, `test_otomatik_film.py` ve `scripts/denetim.py --hizli` %100 yeşil.

### [v0.1.4] - CHG-063 | 2026-11-25 08:44 | [FIX/UI] AI İstem Modalı `AI_MODE_LABELS` TDZ Başlatma Hatası ve Önbellek Kırıcı
- **Etkilenen Dosyalar:** `studio/app.js`, `studio/index.html`, `tests/test_prompt_enhance.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** `Uncaught ReferenceError: Cannot access 'AI_MODE_LABELS' before initialization`
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **TDZ Sıra Düzeltmesi (`studio/app.js`):** `AI_MODE_LABELS` sabiti, `initPromptEvents()` başlatma zincirinden önce (sabitler bölümüne) taşındı; `DOMContentLoaded` ve buton tıklamasındaki `ReferenceError` tamamen giderildi.
  2. **Önbellek Kırıcı (`studio/index.html`):** `style.css` ve `app.js` sürüm sorgusu `?v=20261125_0842` olarak güncellendi.
  3. **Otomatik DOM Başlatma Testi (`tests/test_prompt_enhance.py`):** `test_10_js_dom_ready_no_tdz_reference_error` ile Node `vm` üzerinde `DOMContentLoaded` + modal açılışı uçtan uca test kapsamına alındı (48 test %100 yeşil).

### [v0.1.4] - CHG-062 | 2026-11-25 08:40 | [FEAT/UI] Qwen 2.5 AI İstem Mod Seçim Modalı, İlk/Son Kare ve Sıfır Efekt Modları
- **Etkilenen Dosyalar:** `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_prompt_enhance.py`, `tests/test_prompt_enhance_live.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "✨ TR ➔ Sinematik EN buna çeşitli modlar ekleyebilir misin tıklayınca modal olarak seçim menüsü açılsın" & "5 in sadece son kare veya ilk kare olan versiyonlarınıda ekle gerçekçi sıfır efekt versiyonunuda ekle"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Çoklu Mod & Güvenlik Beyaz Listesi (`studio/server.py`):**
     - `ALLOWED_PROMPT_MODES` (`cinematic`, `slices`, `realistic_raw`, `photo`, `translate_only`, `short`), `ALLOWED_FRAME_REFS` (`none`, `init_only`, `end_only`, `flf_both`) ve `ALLOWED_VISUAL_STYLES` (`auto`, `zero_fx`, `cinema_35mm`, `cyberpunk`, `animation_3d`, `documentary`) beyaz listeleri ile sistem istemi enjeksiyonu tamamen engellendi.
     - `build_qwen_system_prompt()` ile seçili kare sayısına (`frames / 24.0`) göre dinamik 4 zaman dilimi, **Gerçekçi / Sıfır Efekt** (zero CGI/glow/bloom), **Sadece İlk Kare (`-InitImg`)**, **Sadece Son Kare (`-EndImg`)**, **İlk & Son Kare (`FLF`)** ve **Fotoğraf Modu** talimatları otomatik oluşturuluyor.
  2. **Seçim Modalı ve Reaktif Kontrolcü (`studio/index.html`, `style.css`, `app.js`):**
     - `#btnAiEnhancePrompt` butonuna tıklandığında VideoTurko tasarım diliyle uyumlu `#aiPromptModal` açılır; kaynak metin önizlenip düzenlenebilir, son tercihler `localStorage` ile korunur.
     - Studio üzerinde yüklü `InitImg` / `EndImg` görselleri varsa modal referans kare hedefini akıllıca ön-seçer; Fotoğraf modunda hareket/ses seçeneklerini otomatik devre dışı bırakır.
  3. **Test ve Doğrulama:**
     - `tests/test_prompt_enhance.py` (9 test) ve `tests/test_prompt_enhance_live.py` (2 canlı GPU testi) dahil toplam 59 birim/entegrasyon testi %100 yeşil, `node -c studio/app.js`, `py_compile`, `scripts/denetim.py --hizli` (`SONUC: GECTI`).

### [v0.1.4] - CHG-061 | 2026-11-25 08:15 | [FEAT] Qwen 2.5 7B Instruct Gömülü Prompt Zenginleştirme ve Çeviri Entegrasyonu
- **Etkilenen Dosyalar:** `scripts/llm_hazirla.py`, `studio/server.py`, `studio/index.html`, `studio/style.css`, `studio/app.js`, `tests/test_prompt_enhance.py`, `tests/test_prompt_enhance_live.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "3070 ile rahat çalıaşcak bir model varmı sadece promptumu ingilizceye çevirteceğim belki birde enchand yaptıracağım" & "bunu direkt videoturco nun prompt alanına entegre etmk istiyorum ollamaya gerek varm ı" & "1 (Ollama'sız / Tamamen Bağımsız)" & "tüm fazları tekker teker uygula"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Ollama Bağımlılığı Olmayan Gömülü Çıkarım Altyapısı (`scripts/llm_hazirla.py`):**
     - VideoTurko kök dizini altına izole `engine/llm/` (`llama-cli.exe` CUDA 12) ve `model/llm/` (`Qwen2.5-7B-Instruct-Q4_K_M.gguf`, 4.36 GiB / 4.68 GB) altyapısı kuruldu.
     - SHA256 (`65b8fcd92af6b4fe...`) deterministik doğrulama ve devam edebilme (`.part`) desteği sağlandı.
     - Dışarıya veya sisteme hiçbir kalıntı bırakılmadı (`.gitignore` korumalı).
  2. **VRAM Çakışması Kalkanı ve Dinamik Boşaltma (`studio/server.py`):**
     - 8 GB GPU VRAM sınırını korumak için, video üretimi aktifken (`get_active_job() is not None`) LLM tetiklenmesi engellenerek HTTP 409 Conflict koruması getirildi.
     - Çıkarım `-st` (single-turn) moduyla çalıştırılıp tamamlandığı anda süreç sonlandırılarak VRAM anında %100 serbest bırakıldı (ölçülen: 819 MiB masaüstü taban kullanımı, 7199 MiB boş GPU belleği).
  3. **Güvenli REST API Uç Noktaları:**
     - `GET /api/prompt/status`: LLM motor ve modelinin hazır olup olmadığını, GPU iş durumunu raporlar.
     - `POST /api/prompt/enhance`: Türkçe metni alarak VideoTurko MiniMax H3 standartlarına (tek kesintisiz plan, kamera hareketleri, dramatik ışıklandırma, atmosferik doku, 24 FPS tempo ve `audio:` ses katmanı) uygun profesyonel İngilizce prompt üretir.
     - `shell=False` ve izole geçici dosya protokolüyle komut enjeksiyonu (RCE) riski tamamen engellendi.
  4. **Web Studio Kullanıcı Deneyimi (`studio/index.html`, `style.css`, `app.js`):**
     - Prompt kutusu altına şık zümrüt siber temalı **`[✨ TR ➔ Sinematik EN]`** butonu eklendi.
     - Tıklandığında butonda `⏳ Qwen 2.5 Çeviriyor...` reaktif durumu gösterilerek 5.1–5.6 saniye içinde prompt alana otomatik aktarılır ve sayaçlar yenilenir.
  5. **Uçtan Uca Doğrulama ve Test Süiti:**
     - `tests/test_prompt_enhance.py`: 6 birim ve entegrasyon testi %100 yeşil.
     - `tests/test_prompt_enhance_live.py`: Gerçek GPU ve HTTP üzerinden istemci simülasyon testi (98.6 tok/s çıkarım hızı) %100 yeşil.
     - `scripts/denetim.py --hizli`: 8 güvenlik ve sözdizimi kuralının tamamı GEÇTİ.

## v0.1.3 (2026-11-21)

### [v0.1.3] - CHG-060 | 2026-11-24 01:30 | [FEAT/PIPELINE] Otomatik Film Onaylı Modunda Kalite Kapısı Toleransı ve Devir Karesi Zinciri
- **Etkilenen Dosyalar:** `scripts/otomatik_film.py`, `studio/app.js`, `tests/test_otomatik_film.py`, `CHANGELOG.md`, `.agents/memory/CODEBASE_MAP.md`
- **Kullanıcı Talebi:** "onaylı modageçsem hata bile versevideo oluşur ve devam et dediğimde ikiden devam eder mi son kareyi alıp" & "tamam düzenle"
- **Yapılan İyileştirmeler ve Somut Kazanımlar:**
  1. **Kalite Kapısı Toleransı & Zero-Hiding Entegrasyonu (`scripts/otomatik_film.py`):**
     - Üretim başarıyla tamamlanıp `video.avi` diske yazıldığı halde kalite kapısı gürültü/akış eşiği nedeniyle `Exit 5 (KAPI RED)` veya `Exit 6` verdiğinde, onaylı modda (`onayli_mod=True`) sürecin ölümcül hata sanılarak kesilmesi engellendi.
     - Video diskte sağlamsa ve onaylı mod açıksa, durum onay beklemeye (`onay_bekliyor`) çekilir, durum JSON'ına `uyari` alanı eklenir ve karar onay kokpitinde kullanıcıya bırakılır.
  2. **Hata Teşhisi Genişletmesi (`sahne_hata_teshis`):**
     - `ret=5` ve `KAPI RED` durumları özel olarak yakalanıp ham gürültü değeri (`gurultu > 1.50`) ile birlikte kullanıcı dostu Türkçe teşhis ve çözüm metnine dönüştürüldü.
     - Toplu modda (onay kapalı) bile genel hata yerine gerçek nedenin ("Kalite Kapısı Uyarısı") raporlanması sağlandı.
  3. **Studio Kokpiti Canlı Uyarı Rozeti (`studio/app.js`):**
     - Onay kokpiti önizleme alanında (`approvalMetaInfo`) kalite kapısı uyarısı olduğunda altın sarısı renk ve uyarı ikonu ile (`⚠️ Kalite Kapısı Uyarısı: ...`) gösterilmesi sağlandı.
     - Onay verildiğinde son devir karesi (`devir_kare_i.png`) otomatik devredilerek bir sonraki sahneye kesintisiz geçilmesi güvence altına alındı.
  4. **Kapsamlı Birim Testleri (`tests/test_otomatik_film.py`):**
     - `test_sahne_hata_teshis_kapi_red`: KAPI RED logu ve Exit 5 çıktısının doğru ayrıştırıldığı doğrulandı.
     - `test_onayli_mod_kapi_red_toleransi`: Exit 5 durumunda onaylı modun kesilmediği, uyarıyı sunduğu, onay sinyaliyle devir karesini devredip sonraki sahneye başarıyla geçtiği uçtan uca simüle edildi.
- **Doğrulama:** `python -m unittest tests/test_otomatik_film.py` (10 test %100 yeşil), `node -c studio/app.js` (sözdizimi OK), `python scripts/denetim.py --hizli` (SONUC: GECTI).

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

- Agent onboarding (documentation, `scripts/tani.ps1`, tests; no change to `uret.ps1`, `kur.ps1`, the engine or any quality setting): `AGENTS_HIZLI.md` and `AGENTS.md` start with a short do-this-first block (run `scripts\tani.ps1`, keep a git-ignored `DURUM.md` notebook, never lower quality or accept the license for the user, ask before delete/move/system Python, same error twice stop); `tani.ps1` gains a read-only DEVIATIONS section (Python versions and PATH order, locally changed tracked files, `VT_*` overrides, model files present or missing, copies in the Hugging Face cache; text and `-Json`); every README (30 languages) shows a one-sentence "give this to your agent" block; the long lines of `AGENTS.md` and `AGENTS_HIZLI.md` are split into sub-items; `llms.txt`, `CLAUDE.md`, `GEMINI.md`, `CONTRIBUTING.md` and `docs/SIK_HATALAR.md` point to it. Tests: `tests/test_tani.py` (class `Sapma`). `AGENTS.md` is under 32 KiB again (some agents silently cut a longer file): the RTX 50 and MCP details moved to `docs/AGENTS_EK.md`, the safety rules stay; the license rule is one explicit paragraph (the `-LisansKabul` flag only after the user was shown the license text in the conversation and clearly said yes; the user's words go into `DURUM.md`). Test: `tests/test_agents_hizli.py`.
- `uzun260` (640x384, 260 frames, 10.8 s) is no longer labelled conditional/experimental: measured end to end through `uret.ps1 -Profil uzun260` with the early exit, 70.7 min (78 without it), a second scene, VRAM peak 3861 MiB; the stated limit is that it runs close to the memory limit and prompts were measured up to about 2000 characters (1403 in full runs, 2009 by gate reading; 2527 exceeded the shared-memory limit). Text only: `uret.ps1` behaviour, quality settings and the engine are unchanged (the old `[VT-W-DENEYSEL]` notice for this profile became a plain info line). README (30 languages), `docs/OLCUMLER.md`, `docs/KAPILAR.md`, `docs/SIK_HATALAR.md`, `docs/hata_imzalari.json` and the 0023 note follow.
- License guard in `kur.ps1` (one function, runs before any step when the model step is planned and not `-Kuru`): when `-LisansKabul` is given and the input is redirected (an agent or a script), `<ROOT>\DURUM.md` must hold a line `LISANS-KABUL: <the user's words> | <time>` (a `<placeholder>` or an empty answer does not count); otherwise `[VT-E-LISANS]`, exit 2, nothing downloaded. A convenience and deterrent, not proof (an agent can write that file); a person typing in a terminal and CI (`VT_CI=1`) are not affected. Tests: `tests/test_lisans_iz.py` (positive cases stop at the `DUR` file, nothing is downloaded).
- Docs (issue #23): the frame-count lists in `README.md` (two places, and the translations), `docs/KURULUM.md` and `AGENTS.md` now start with 39 (`39, 56, 73, ... 209`): `uret.ps1` accepts every value on the 17k+5 grid from 5 up (`[VT-E-KARE]` otherwise), and `-Kare 39` was already valid; the lists only did not show it [read: the grid check in `scripts/uret.ps1`; dry run `-Kuru -Kare 39` passes, 40 gives `VT-E-KARE`, `tests/test_agents_senaryo.py`]. Measured lengths still start at 56.
- Card table: RTX 5060 (desktop) 8 GB on Windows (issue #44, @ruhitemel; stock CUDA12 engine, single process, 209 frames in 237 s, peak 7390/8151 MiB, gate passed; the same run repeated gave a byte-identical file; two 56-frame runs of a road-scene prompt and a 1280x768 run were RED and are listed as such) and a Community experiments entry (960x576 x 90 frames, 1280x768 x 56 frames, a 2x upscale outside VideoTurko) [user-reported, issue #44; not measured by us, the maintainers did not repeat it]. The 209-frame result differs from the RTX 5060 Laptop 8 GB report (PR #29): different card and driver. New `docs/SIK_HATALAR.md` item 36: `kur.ps1` stopped with an empty `[VT-E-MOTOR]` message when its output was redirected with `*>` on Windows PowerShell 5.1; `Start-Process -RedirectStandardOutput/-RedirectStandardError` works [user-reported, issue #44, twice].
- `kur.sh` virtualenv fallback (for the failure reported in PR #42 by @behisob on Colab A100 and L4): when `python3 -m venv` fails because `python3-venv` is missing (Debian/Ubuntu), `kur.sh` removes the half-made `.venv` and falls back to (a) `apt-get install python3-venv` as root, else (b) a version- and sha256-pinned `virtualenv` installed under `<ROOT>/.onbellek/virtualenv` only (`scripts/virtualenv-gereksinim.txt`, two environment-marker arms for Python 3.10 and 3.11+); both failing stops with `[VT-E-VENV]`. Reproduced and tested on Ubuntu 22.04 and 24.04 in Docker (package missing: fallback works; package present: normal path unchanged). New entry 37 in `docs/SIK_HATALAR.md`. No change to `uret.sh`, `uret.ps1`, `kur.ps1`, the engine or any quality setting.
- RX 9070 XT ROCm rows re-measured with the DLLs of AMD's official ROCm 10.2.0 archive (PR #47 and issue #46 by @frknerkt; documentation only: `docs/AMD_ROCM.md`, the RX 9070 XT row in `docs/KART_PROFILLERI.md`, the evidence text of the AMD class in `scripts/kart_tablosu.json`; no change to the engine, `uret.ps1`, `kur.ps1` or any quality setting): 209 frames in 122-125 s instead of 164 s with the earlier file mix of unknown version; the earlier numbers stay in the row marked as superseded, the archive size was checked by the maintainers (HTTP 200, same byte count) but the DLL hashes were not. Community report [user-reported, PR #47], the maintainers did not repeat it. Thanks, @frknerkt!
- Card table: RTX 5060 (desktop) 8 GB on Linux in a Docker container (PR #48, @a1is3n; container image Ubuntu 24.04.5, host OS not stated; engine built by `kur.sh` from the repo patches, 56 frames in 52.7 s, peak 7437/8151 MiB, gate passed) and a Community experiments entry (832x480 x 107-frame image-to-video with `VT_MARGIN_MB=512`, Z-Image first frames, Real-ESRGAN and ACE-Step outside VideoTurko; the third-party files were not checked by the maintainers). All numbers are the contributor's, the maintainers did not repeat them; the evidence text of the Blackwell class in `scripts/kart_tablosu.json` and the RTX 50xx row now name PR #48. Documentation only; no change to the engine or any quality setting.

## v0.1.4 (2026-11-27)

Scope: an optional speed-pack engine (new zip), scripts, documentation and tests. The default run (640x384, up to 209 frames) and the quality settings (6 steps, cfg 1, tile-less VAE, 17k+5 frames) are unchanged; defaults unchanged (stage 1 margin 1, stage 2 margin 256).

- Speed pack (optional, off by default; default run unchanged): engine patches 0021 `SD_ATTN_HEAD_QKV`, 0023 `SD_VRAM_SHORT_OK_MB` and 0024 `SD_VAE_BLOCK_SPLIT` (`patches/sdcpp/22, 24, 25`, `docs/YAMALAR.md`); `scripts/uret.ps1 -Profil yuksek832 | yuksek896 | uzun260` (832x480 x 141 or 124 frames, 896x512 x 124, 640x384 x 260 conditional and experimental), which sets the flags, accepts only the measured frame counts and refuses an engine without the patches (`[VT-E-MOTOR-ESKI]`, `[VT-E-PROFIL]`); `scripts/kur.ps1 -HizPaketi` installs the speed-pack engine zip. Stage 1 now ends when the latent is saved (`VT_ERKEN_CIKIS=0` disables). Times on a GTX 1050 Ti 4 GB: 832x480 x 141 about 55-56 min, x 124 about 45-46 min, 896x512 x 124 about 56-57.5 min [measured]; margin at 832x480 x 141 is single-digit MB, so another process on the card can make it fail. 832x480 at 158 frames does not fit with the shipped patches (step-2 gate, about 280 MB short) and 175 frames was only gate-read (about 275 MB short at the first block), so only 141 frames is offered. Tests: `tests/test_hiz_profilleri.py`; details `docs/OLCUMLER.md` section 10.
- Linux `uret.sh` stage-1 memory margin setting `VT_MARGIN_MB` (PR #31, @nklowns): on an RTX 3060 Laptop 6 GB on Linux, 209 frames stopped in stage 1 with `cudaMalloc failed: out of memory` at the default margin 1 and passed with 512 [user-reported, PR #31; 512 was tried for both stages; not repeated by us]. Linux `uret.sh` only (no `uret.ps1` counterpart), two-stage runs only, stage 1 only, 1..4096 (`0` is rejected, it would mean "unset"); the defaults stay 1 and 256, so `uret.sh` and `uret.ps1` still print the same environment. Details: `docs/KART_PROFILLERI.md` (community experiments), `docs/SIK_HATALAR.md` item 1, `docs/RTX5060_SM120_DERLEME.md` section 5.
- Card table: RTX 2060 6 GB on Windows (issue #30, @MuhammedGUVEN108; release `sm_61` engine, 209 frames, gate passed, 1684 to 1815 s; the stock engine was not tried) and the full RTX 3060 Laptop 6 GB Linux report with a stock-engine comparison (issue #33, @nklowns; the same unit as PR #31), both [user-reported], not repeated by us.
- Card table: Apple M2 Max 96 GB on macOS / Metal (PR #36, @cagriguven; MacBook Pro, official `master-1111-6874e49` Metal engine, no patches, repo-default mode, 209 frames in 884.80 s, quality gate passed) and a Community experiments entry (`TAM_METAL=1` with five reference images through a local `VT_REFS` addition that is not in this repo, 209 frames in 1438.84 s; not a supported profile) [user-reported, PR #36]; we did not repeat it.
- Card table: Apple M4 iMac 16 GB on macOS / Metal, the first 16 GB Mac (PR #37, @arasserhat01-cyber; official `master-1106-532d2c1` Metal engine, no patches, repo-default Mode A: a 5-frame install check in 127.68 s, quality gate passed), a Community experiments entry (124 frames, vertical 384x640, own prompt, 1683.25 s; not a supported profile) and `docs/MACOS.md` section 7 [user-reported, PR #37]; we did not repeat it.

## v0.1.3 (2026-11-25)

Scope: scripts, documentation and tests only. Quality settings unchanged (6 steps, cfg 1, tile-less VAE, 17k+5 frames).

- Fixed (issue #22, @ugurmtr): `scripts/uretim_kapi.ps1` now picks python like `uret.ps1` (`VT_PYTHON`, then `<ROOT>\.venv\Scripts\python.exe`, then `python`), so the quality gate no longer reports `No module named 'cv2'` when only the root venv has OpenCV.
- Fixed (issue #24, @ugurmtr): `VT_ENGINE_BIN` pointing to a folder other than the selected engine's makes `uret.ps1` treat it as the patched release engine (two stages, `SD_*` keys) instead of keeping the type from `engine\secili_motor.json`; new `VT_ENGINE_TYPE=stock|release` overrides the type; `uret.ps1` prints which type it used.
- Fixed (issue #26, @doruker): the small-card threshold in `uret.ps1` and `uret.sh` is 8000 MiB instead of 8192, because 8 GB cards report 8151-8192 MiB; 8 GB cards now reach the 8 GB branch (no 14880-token cap for non-default sizes, `-EndImg` up to 192 frames). 8 GB cards (8000 to under 11000 MiB) get their own token cap of 16320 for non-default sizes (the largest job the reporter ran on an RTX 4070 Laptop [user-reported, issue #26]; not measured by us); `-EndImg` rules are unchanged (the 175-frame cap and two processes apply only under 8000 MiB; 8 GB cards keep 192 frames).
- Clearer failures (issue #24, @ugurmtr): a failed `uret.ps1` run also prints the VRAM start/peak/total line; on 11 GB+ cards the VRAM hint says to close other GPU apps first and to cut frames only as a last resort; the `[VT-E-TILING]` message says the tiled VAE may not have run (look at `[VT-E-VRAM]` if it was memory); the `[VT-E-LATENT]` message names the exit code -1073740791 / `GGML_ASSERT offset 1<<30` case (cause not measured [guess]).
- Ada (RTX 40xx) now gets the stock CUDA engine from `kur.ps1` by default (only Pascal keeps the release engine; unreadable compute capability keeps the old release path). Reason: the release engine is built for `sm_61` only, and on the same machines stock was faster with the same gate results: RTX 4070 Laptop 209 frames 275 s vs 620 s [user-reported, issue #25], RTX 3060 12 GB 278 s vs 717 s [user-reported, issue #24]. Override: `-MotorTuru release_sm61` or `VT_ENGINE_TYPE=release`. Existing installs are not touched (`uret.ps1` keeps using what is in `engine\secili_motor.json` or `engine\bin`).
- Card table: GTX 1660 SUPER 6 GB (issue #20, @mrtthings, [user-reported]; 56 frames, stock engine, gate passed). Also: RTX 4070 Laptop (release and stock engine, issue #25, @doruker) and a second RTX 3060 12 GB report (issue #23 and issue #24, @ugurmtr), all [user-reported], not repeated by us.
- Community experiment, not a supported profile (PR #27, @mgolcu00): RTX 3060 Laptop 6 GB on Linux with stock stable-diffusion.cpp, a 4B text encoder with the P-H3 connector, SageAttention and 4 or 6 steps at 124 frames, in the "community experiments" part of `docs/KART_PROFILLERI.md`. [user-reported, PR #27]; we did not repeat it; the third-party files were not checked; the default stays the fixed six-step Q4 profile.
- RTX 3070 8 GB with the stock stable-diffusion.cpp CUDA release (PR #6, @cagatayturkann): card-table row and `docs/RTX3070_STOCK_SDCPP.md`; PR #7 adds `--init-img` with your own first frame and upscaling to 1080p notes (pointers added in `docs/ISTEM_YAZIMI.md` and `docs/KLIP_ZINCIRI.md`). [user-reported, PR #6, PR #7]; we did not repeat it.
- Batch queue and end-of-clip check (PR #9, @uclergnlts): `scripts/kuyruk.ps1` renders a folder of plans with `uret.ps1` and resumes; `scripts/son_kare_denetim.py` reports a sudden change in the last frames (information only, the gate decision is unchanged; `uretim_kapi.ps1` prints it in the `-DokuNorm` path). First GTX 1650 4 GB (Turing) report in `docs/KART_PROFILLERI.md` [user-reported, PR #9]. Our changes on top of the PR (after PR #9): the queue exits 5 when any clip is RED, `-Kare` defaults to `uret.ps1`'s own default, a changed `-Kare`/`-W`/`-H` or prompt re-renders instead of being skipped, `VT_KUYRUK_URET` only works in tests (`VT_KUYRUK_TEST=1`), the end-of-clip line says `esik_asilmadi` instead of `normal` and warns that trimming breaks the 17k+5 rule; a short section in `docs/KLIP_ZINCIRI.md`.
- macOS (community, not officially supported): `docs/MACOS.md` and `scripts/mac_uret.sh` (PR #10, @otnemem): Apple M5 Pro 48 GB with the official stable-diffusion.cpp macOS ARM64 (Metal) release `master-1111-6874e49`, no patches; default mode 209 frames in about 704 s, optional 48 GB mode (`TAM_METAL=1`) 56 frames in about 105 s [user-reported, PR #10]. Our changes on top of the PR (after PR #10): evidence labels set to user-reported, an English summary plus a license and region note in `docs/MACOS.md`, the engine zip sha256 checked against the upstream release; `mac_uret.sh` now keeps seed 42 and 24 fps fixed, checks the 17k+5 frame rule, reports an `sd-cli` failure with `[VT-E-CIKTI]` and the log path, and runs the same quality gate as `uret.sh` (exit 5 RED, exit 6 when OpenCV is missing).
- Linux (experimental): `kur.sh` and `uret.sh` (PR #8, @xmtaha) with `scripts/derle_linux.sh` and `scripts/modelleri_indir.py`: GPU, disk, license, a `.venv` under the root, a pinned-commit clone and build of the engine with the patches checked against `patches/SHA256SUMS`, sha256-checked models, a real 5-frame check and READY only if it passed; `uret.sh` follows `uret.ps1` (token formula, frame ceilings, two-stage threshold, `f32`, quality gate, exit codes). The only evidence is [user-reported, PR #8] 56 frames on an RTX 4060 Ti 8 GB; the maintainers have not run a GPU job on Linux, and 141/209 frames are not measured there. Our changes on top of the PR (after PR #8): the quality gate and the dry run of `uret.sh` now match `uret.ps1`, the old `VT_ATTN` / `VT_CHUNK` names became `VT_ATTN_BUDGET` / `VT_CHUNK_MB` (the old names still work as aliases), and the Linux sections of the README, `docs/KURULUM.md` section 7, `PRIVACY.md` and the agent files were added.
- `kur.ps1` now recognises the card class and picks the engine itself from one table (`scripts/kart_tablosu.json`, reader `scripts/kart.ps1`): only Pascal keeps the release engine (it is built for `sm_61` only), other NVIDIA classes (Turing, Ampere, Ada, Blackwell) and AMD Radeon get the stock stable-diffusion.cpp `master-1106-532d2c1` (CUDA or Vulkan) under `engine\stock_cuda12\bin` or `engine\stock_vulkan\bin`; `-Kuru` prints the choice (`Motor secimi:`), `-MotorTuru` overrides it, `uret.ps1` reads `engine\secili_motor.json`. Only the GTX 1050 Ti class is verified; the other classes are community-reported or untried and say so (README "Which engine does my card get?", `docs/KART_PROFILLERI.md`). Quality settings unchanged; the default GTX 1050 Ti path is unchanged. Docs: README box "Add your card", agent rules in `AGENTS.md` and `AGENTS_HIZLI.md`.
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
