# Studio modül haritası

VideoTurko Studio tarayıcıda çalışan düz JavaScript, düz CSS ve Python standart kütüphanesiyle yazılmış yerel bir sunucudur. Derleme adımı ve paket yöneticisi yoktur: dosyayı değiştirip sayfayı yenilemek yeter.

Üst çubukta beş çalışma alanı vardır: **Üret** (tek video ya da fotoğraf), **Film** (sahne sahne film), **Mini dizi** (dizi, kadro, bölüm, seslendirme), **Montaj** (hazır videoları birleştirme) ve **Galeri** (üretilen her şey). Ayar işi solda, görüntü ortada, ayrıntı sağdadır.

## Kurallar

- **`js/` dosyaları sıralı klasik betiklerdir.** `import` ve `export` yoktur; üst düzey `const`, `let` ve `function` adlarını bütün `js/` dosyaları paylaşır. Yükleme sırası `index.html` içindeki `<script>` sırasıdır ve dosya adı sırasıyla aynıdır. Aynı ad iki dosyada tanımlanmaz.
- **Yüklenirken yalnız tanım yapılır.** Bir dosya yüklenirken sonraki dosyadaki bir işlevi çağırmaz; çağrılar açılışta (`app.js`) ya da olay işleyicilerinde yapılır.
- **`app.js` yalnız açılıştır.** `init*()` işlevlerini çağırır, saklanan girdileri geri yükler, ilk verileri ister. Yeni özelliğin kurulum çağrısı buraya eklenir.
- **CSS sırası `style.css` içindeki `@import` sırasıdır** ve dosya adı sırasıyla aynıdır. Sonraki parça öncekini ezer; `26` (dar ekran) ve `27` (az hareket, yüksek karşıtlık) bu yüzden sonlardadır.
- **Her CSS parçası kendi başına tamdır.** Tarayıcı her parçayı ayrı okur; yarım kalan kural sessizce düşer. Dosya hep bir `}` ile biter.
- **HTML parçaları** `index.html` içindeki `<!-- include partials/AD.html -->` satırıyla eklenir (`sunucu/sayfa.py`). Ad küçük harf, rakam, `_` ve `-` içerir. Her parça bir kez eklenir, parçanın içinde başka include olmaz.
- **Önbellek:** değişen dosyanın `index.html` içindeki `?v=` değeri değiştirilir. Yoksa kullanıcı eski dosyayı görür.
- **Boyut:** arayüz dosyaları en çok 500 satırdır. Sınır yükseltilmez, büyüyen dosya bölünür.
- **Durum tek yerdedir.** Ekranlar `state`, `filmMasa` ve `diziMasa` nesnelerinden çizilir. Öğeleri `el` (`js/03_el.js`) tutar; kullanılmayan kimlik oradan ve HTML'den birlikte silinir.
- **Ekrandaki her metin güvenli yazılır.** Kullanıcıdan ya da sunucudan gelen metin HTML'e `vtKacis()` ile ya da `textContent` ile girer.
- **Kullanıcının ürettiği dosya sessizce silinmez.** Yerine yenisi gelecekse eskisi aynı iş klasöründe saklanır; kalıcı silme `vtOnay` ile sorulur.

## Yeni bir şey nereye yazılır

| Eklenecek | Yer |
|---|---|
| Yeni ekran parçası | `partials/` içinde yeni dosya ve `index.html` içine include satırı |
| Yeni pencere | `partials/modal_AD.html`: `.modal-overlay` > `.modal-content` > `.modal-header`, `.modal-body`, `.modal-footer`. Esc, odak tuzağı ve odağın geri dönmesi kendiliğinden gelir |
| Kısa soru | Dosya gerekmez: `vtOnay` (evet, hayır) ya da `vtMetinSor` (tek metin) |
| Ekranın davranışı | O alanın dosya grubu: `22_` montaj, `23_film_` film, `30_dizi_` mini dizi, `17_` galeri, `24_` medya işlemleri. Grup büyüdüyse aynı ön ekle yeni dosya |
| Birden çok alanın kullandığı davranış | `js/00_*.js` |
| Yalnız bir alanın görünümü | O alanın CSS dosyası, belirteçlerle |
| Birden çok alanın kullandığı bileşen | `css/02` girdi, `css/03_kontroller` düğme ve plaka, `css/03_liste` satır, sekme, menü, `css/05_*` görüntü ve şerit |
| Yeni renk, boşluk ya da yazı boyu | Eklenmez; `css/01_temel.css` belirteçleri kullanılır |
| Yeni simge | `partials/ikonlar.html` içinde `<symbol id="ik-AD">`, kullanımı `ikon('AD')` |
| Süren bir işi sorma | `vtYokla(alan, is, ms)`: alan ekranda değilken üç turda bir sorar. Genel durum ve kuyruk zaten `initNabiz()` ile sorulur |
| Yeni sunucu rotası | Konunun modülü ve `sunucu/ek_rotalar.py` tablosu; `server.py` değişmez |
| Ekran kartını kullanan yeni iş | `sunucu/mesgul.py` ile yer ayırır; aynı anda tek iş çalışır |

Yeni `js/` dosyası `app.js` satırından önce, kullandığı adları tanımlayan dosyalardan sonra gelir.

## Tasarım kuralları

Ekran bir ayar formu değil, bir kurgu masasıdır: ortada görüntü, altında şerit, yanlarda bölmeler. Çevre nötr gridir. Ekranda renkli olan iki şey vardır: kullanıcının görüntüsü ve durum ışığı.

- **Plaka.** Sahne numarası bir plakada durur (`vtPlaka(3, 'cekiliyor')`) ve zemini durumu söyler: kırmızı çekiliyor, sarı karar ya da sorun, yeşil hazır, gri sırada. Renk yalnız zemindir; yazı ve simge renklenmez.
- **Kırmızı yalnız üretimdir.** Ekranda en çok bir kırmızı düğme (`.dugme-ana`) olur ve ekran kartında üretim başlatır. Üretim başlatmayan ana eylem beyazdır (`.dugme-acik`). Kalıcı silme sarıdır (`.dugme-karar`). Hata da sarıdır: kırmızı burada "kayıtta" demektir.
- **Başlatan ve durduran düğme aynı yerdedir:** bölmenin sabit ayağında (`.bolme-ayak`).
- **Belirteçler.** Bileşen dosyasında ham renk, `!important` ya da satır içi stil yazılmaz. Zemin `--dikis`, `--cevre`, `--girdi`, `--zemin`, `--panel`, `--kat`, `--tus`, `--secili`; yazı `--yazi`, `--yazi-2`, `--yazi-3` (yalnız panel, zemin ve girdi üstünde). Yazı boyları 12, 13, 15, 20, 28 (`font: var(--y-13)`), aralıklar 4 px katları (`--a-1` ile `--a-8`), köşe en çok 4 px.
- **Bölümler çizgi ve boşlukla ayrılır.** Kart içinde kart, degrade, parıltı, hap biçimi yoktur. Gölge yalnız menü, pencere, çekmece ve bildirimdedir.
- **Beklerken bilgi verilir.** Dönen halka yerine hangi evrede olunduğu ve kalan süre yazar. Bilinmeyen süre uydurulmaz, satır gizlenir.
- **Boş ekran ilk adımı söyler.** Hata cümlesi ne olduğunu ve ne yapılacağını söyler, alanın kendi yanında durur (`vtAlanHatasi`).
- **Metin sade Türkçedir:** cümle düzeni, `İ` ve `ı` doğru, ondalık virgül. Emoji, ok karakteri, uzun çizgi ve büyük harfli etiket kullanılmaz. Teknik terim gerekiyorsa ilk geçtiği yerde açıklanır.
- **Klavye.** Her işlem klavyeyle yapılır: Alt ve 1-5 alan değiştirir, sekmelerde ve listelerde ok tuşları gezinir, odak halkası her zaman görünür.
- **Dar ekran.** 1080 px altında sağ bölme ortanın altına iner, 900 px altında sayfa tek sütun olur. Yatay kaydırma çıkmaz.

## Ortak işlevler (`js/00_*.js`, `js/20_bildirim.js`)

| İşlev | Ne zaman |
|---|---|
| `vtBildir(metin, tur, { baslik, sure, eylem })` | Biten iş ya da kısa uyarı. `tur`: `bilgi`, `hazir`, `dikkat` |
| `await vtOnay({ baslik, metin, onayMetni, yikici, cekim })` | Geri alınamayan iş (`yikici`) ya da üretim başlatan onay (`cekim`) |
| `await vtMetinSor({ baslik, etiket, deger, ipucu })` | Tek metin sorma; vazgeçilirse `null` |
| `vtAlanHatasi(girdi, metin)` | Eksik ya da yanlış alan; yazmaya başlayınca silinir |
| `vtDurum(kaynak, { metin, kalan_sn, oran, durum, alan })` | Üst çubuktaki durum cümlesi ve sekme başlığı. İş bitince `vtDurum(kaynak, null)` |
| `sendDesktopNotification(baslik, metin, tur, alan)` | Uzun iş bitince; `alan` ekrandaysa uygulama içi bildirim çıkmaz |
| `alanAc(ad)` ve `vt:alan` olayı | Alan değiştirme ve alan değişince yapılacak iş |
| `vtSerit(kap, { sec, git })`, `vtOynatici(video, cubuk)` | Film şeridi ve oynatıcı çubuğu |
| `vtPlaka`, `ikon`, `vtSayi`, `vtSureKare`, `vtSureMetni`, `vtKisaSure`, `vtSayac`, `vtZaman`, `vtTarih` | Plaka, simge, sayı, süre ve tarih yazımı |
| `initMenuler()` | `popovertarget` ve `.menu` ile açılır menü. Satır `.menu-oge`; tıklayınca açık kalacaksa `data-acik-kal` |
| `window.vtImageClipboard.registerZone({ id, container, onFile })` | Görsel alanına Ctrl+V ve sürükleme |

## Testler

Testler sayfayı, betikleri ve CSS'i `tests/_studio_kaynak.py` ile sunucunun gönderdiği biçimde okur. Node testleri betikleri sayfadaki sırayla aynı bağlamda çalıştırır (`__APP_FILES__`, `__INDEX_HTML__` yer tutucuları). `tests/test_index_partials.py`: her parça bir kez kullanılır, her `js/` ve `css/` dosyası bir kez ve sırayla yüklenir, her CSS parçası tamdır, 500 satır aşılmaz.

## js/

**Ortak**

| Dosya | İçerik |
|---|---|
| `00_arayuz.js` | Çekirdek: simge, sayı ve süre yazımı, plaka, bildirim, alan hatası, açılmayan görsel ve kapak, onay, pencere |
| `00_calisma_alani.js` | Beş alan, düzenli sorma (`vtYokla`), durum cümlesi, açılır menü |
| `00_oynatici.js` | Oynatıcı çubuğu, kare kare gezinme |
| `00_serit.js` | Film şeridi |
| `01_sabitler.js` | Kare basamakları, fotoğraf modelleri |
| `02_durum.js` | `state` |
| `03_el.js` | `el`: sayfa öğeleri |
| `18_terminal_durum.js` | Günlük, sistem durumu, düzenli durum sorgusu (`initNabiz`) |
| `20_bildirim.js` | Masaüstü bildirimi, ses, bellek boşaltma |
| `21_kuyruk.js` | Üretim kuyruğu |
| `27_yerlesim.js` | Gelişmiş bölümü, hız profili, bölütlü seçim, kaydırıcı |
| `28_kalici_girdiler.js` | Girdilerin tarayıcıda saklanması |
| `29_hiz_ayari.js` | Kart hız ayarı penceresi |

**Üret**

| Dosya | İçerik |
|---|---|
| `04_kare_fps.js` | Süre, kare hızı, tek aşama |
| `05_istem.js`, `06_istem_ai.js`, `07_istem_dagit.js` | İstem ve zaman dilimleri, İngilizceye çevirme penceresi, hazır istemi alanlara dağıtma |
| `08_sablonlar.js`, `19_karakter.js` | Şablonlar; kayıtlı karakterler ve kare tablosu penceresi |
| `09_ilk_son_kare.js`, `15_guc_zincir.js` | İlk ve son kare; değişim miktarı, oynatıcıdaki kareyi kullanma |
| `10_ses.js`, `11_boyut_tohum.js` | Ses katmanı; boyut, tohum, kapalı bölümlerin özeti |
| `12_uretim.js`, `13_uretim_sonuc.js` | Üretim isteği ve izleme; sonuç, görüntü denetimi, durdurma |
| `13_goruntu_alani.js` | Boş, bekleme, sonuç ve hata görünümleri, son üretimler |
| `14_foto_mod.js` | Video ve fotoğraf modu, fotoğraf modelleri |
| `16_fps_artir.js` | Akıcılaştırma ve üretilen fotoğrafı gösterme |
| `25_kolaj.js`, `26_istem_rehberi.js` | Kolaj penceresi; istem rehberi |

**Film**

| Dosya | İçerik |
|---|---|
| `23_oto_film.js` | Masanın kurulumu ve çizimi |
| `23_film_taslak.js`, `23_film_ayristir.js` | Taslak, saklama, üretim planı; yapıştırılan senaryoyu sahnelere ayırma |
| `23_film_liste.js`, `23_film_izle.js` | Sol bölme ve şerit; orta bölme |
| `23_film_sahne.js`, `23_film_cekim.js`, `23_film_ayar.js` | Sağ bölme: sahne; çekimler ve karar; film ayarları |
| `23_film_akis.js` | Üret, devam et, durdur, izleme |
| `23_film_pencere.js` | Senaryo yazdırma, yapıştırma, özet, son filmler, günlük |
| `23_oto_film_devam.js`, `23_oto_film_serit.js` | Film açma; hazır sahneleri oynatma, iyileştirme, düzenleme |

**Mini dizi**

| Dosya | İçerik |
|---|---|
| `30_dizi_durum.js` | Durum, seçim, kendiliğinden kayıt |
| `30_dizi_liste.js`, `30_dizi_izle.js` | Sol bölme; orta bölme |
| `30_dizi_sahne.js`, `30_dizi_bolum.js`, `30_dizi_kadro.js` | Sağ bölme: sahne, bölüm, kadro |
| `30_dizi_kare.js`, `30_dizi_replik.js` | İlk ve son kareler, çeviri; replikler |
| `30_dizi_ses.js`, `30_dizi_ses_karakter.js` | Seslendirme; karakterin sesi, örnek ve izin |
| `30_dizi_akis.js` | Bölümün üretimi, onay, izleme |
| `series.js`, `series_auto.js`, `series_import.js`, `series_agent_prompt.js`, `series_refs.js`, `series_scene_tools.js` | Kurulum; yeni dizi; senaryo yapıştırma; başka yapay zekâya yönerge; görsel ekleme; bütün üretimleri silme |

**Karakter alanı (karakter, kıyafet, mekân, nesne, çekim stili)**

| Dosya | İçerik |
|---|---|
| `31_kutuphane.js` | Durum, liste, sekmeler, kaydetme, çoğaltma, silme |
| `31_kutuphane_alan.js` | Tür ağacı, özellik alanları, kilit, otomatik doldurma, İngilizce tarif |
| `31_kutuphane_foto.js` | Açılar, çekim, süren iş, kendi fotoğrafı |
| `31_kutuphane_giyim.js` | İnsan karakterin tek kıyafet seçimi, notta geçen giysiyi Kıyafetlere ekleme |
| `31_kutuphane_kullan.js` | Giydirme fotoğrafı, ses, Üret'e, filme ve diziye aktarma |

Sorulan alanlar kodda değil `studio/kutuphane/*.txt` dosyalarındadır; yazım kuralı `karakter.txt` dosyasının başındadır.

**Montaj, Galeri, medya**

| Dosya | İçerik |
|---|---|
| `22_storyboard.js`, `22_montaj_havuz.js`, `22_montaj_goruntu.js`, `22_montaj_surukle.js` | Şerit ve birleştirme; video havuzu; görüntü; sürükleme |
| `17_sekme_galeri.js`, `17_galeri_veri.js`, `17_galeri_ayrinti.js` | Liste ve süzme; veri yardımcıları; sağdaki ayrıntı |
| `24_iyilestir.js`, `24_once_sonra.js` | İyileştirme penceresi; önce ve sonra karşılaştırması |
| `media_editor.js`, `24_medya_kesit.js` | Düzenleme penceresi; kesme şeridi |
| `24_medya_islem.js` | İyileştirme ve düzenlemenin ortak işi: kaynak, süren iş, sonucun yeri |
| `clipboard_upload.js`, `photo_advanced.js` | Panodan ve sürükleyerek görsel; fotoğraf modelinin kendi ayarları |

## css/

| Dosya | İçerik |
|---|---|
| `01_temel` | Belirteçler, yazı tipi, sıfırlama, odak |
| `02_girdiler`, `03_kontroller`, `03_liste` | Girdiler; düğme, plaka, lamba; satır, sekme, menü, ilerleme, künye, uyarı, boş durum |
| `04_eylemler` | İskelet: üst çubuk, alanlar, masa, bölme, bölüm |
| `05_monitor`, `05_serit`, `06_terminal` | Görüntü alanı ve oynatıcı; şerit, sahne listesi, çekimler, ızgara; günlük |
| `08_uret`, `08_mod_foto`, `09_kuyruk_karakter`, `12_foto_i2i`, `25_foto_kontroller` | Üret: ayarlar, fotoğraf, şablon ve karakter menüleri, ilk ve son kare, referanslar |
| `17_oto_film`, `18_oto_film_kokpit`, `20_senaryo_onizleme`, `21_film_ayar`, `22_onay_kokpiti`, `28_film_serit` | Film: sol bölme, orta bölme, pencereler, film ayarları, sahne bölmesi, şerit |
| `10_storyboard`, `07_galeri` | Montaj; Galeri |
| `30_kutuphane` | Karakter alanı |
| `11_iyilestir_ai`, `19_fps_iyilestir`, `13_kolaj`, `14_kolaj_duzen`, `16_istem_rehberi`, `29_hiz` | Pencereler: iyileştirme ve düzenleme, kesme, kolaj, istem rehberi ve çeviri, kart hız ayarı |
| `23_form_modallar`, `15_bildirim`, `24_pano_yukleme` | Pencere kabuğu; bildirim, kuyruk çekmecesi, ayarlar menüsü; yapıştırma tepkisi |
| `26_sade_katman`, `27_sakin_katman` | Dar ekran; az hareket ve yüksek karşıtlık |

Mini dizinin stilleri `series.css` dosyasındadır.

## partials/

- **Kabuk:** `ust_cubuk`, `ikonlar`, `kuyruk_cekmecesi`
- **Üret:** `sol_mod`, `sol_istem`, `sol_zaman_dilimleri`, `sol_kitaplik`, `sol_sure`, `sol_kareler`, `sol_foto_guc`, `sol_ses`, `sol_boyut`, `sol_gelismis`, `sol_ayak`, `sag_canli_izleme`
- **Diğer alanlar:** `kurgu_oto_film`, `kurgu_mini_dizi`, `kurgu_manuel`, `karakter`, `galeri`
- **Üret pencereleri:** `modal_ai_istem`, `modal_istem_rehberi`, `modal_sablon_kaydet`, `modal_kolaj`, `modal_pafta`, `modal_hiz`
- **Film pencereleri:** `modal_film_ai_yazar`, `modal_film_ice_aktar`, `modal_senaryo_onizleme`
- **Mini dizi pencereleri:** `modal_dizi_yeni`, `modal_dizi_oto_kurulum`, `modal_dizi_json`, `modal_dizi_ajan_istemi`, `modal_dizi_ses`, `modal_dizi_lightbox`
- **Medya pencereleri:** `modal_iyilestir`, `modal_medya_duzenleyici`

## Sunucu

`server.py` yolları, sabitleri, paylaşılan durumu, yönlendirmeyi ve `main()` işlevini tutar. `sunucu/` modülleri paylaşılan adlara çalışma anında `srv.AD` ile ulaşır (ayrıntı: `sunucu/__init__.py`).

| `sunucu/` dosyası | İçerik |
|---|---|
| `rota_uretim`, `rota_is`, `rota_kuyruk`, `rota_film`, `rota_galeri`, `rota_dosya`, `rota_sonislem` | HTTP rotaları: üretim, iş durumu, kuyruk ve kayıtlar, film, galeri, dosya, birleştirme ve iyileştirme |
| `ek_rotalar` | Özellik modüllerinin rota tabloları |
| `uretim`, `isler`, `kuyruk`, `surec`, `mesgul` | İşi kurma; iş durumu ve günlük okuma; kuyruk; süreç ve yol yardımcıları; ekran kartını kimin kullandığı |
| `film_durumu`, `film_bilgi`, `film_yeniden` | Film durumu ve planı; çekimler, sürümler, film listesi; yeniden çekme |
| `sure_tahmini`, `sure_kayitlari`, `sure_modeli` | Kullanıcının biten işlerinden süre tahmini |
| `hiz_olcumu`, `profiller` | Kart hız ayarı; video hız profilleri |
| `dizi_ses` | Karakter sesleri ve seslendirme rotaları |
| `kutuphane`, `kutuphane_alan` | Karakter alanının kayıtları ve rotaları; alan listelerini okuma ve İngilizce tarif |
| `kutuphane_giyim` | Karakterin giysisi: sade temel kıyafet, kayıtlı kıyafet ya da eski sürümde yazılmış giysiler; nottaki giysiden kıyafet kaydı |
| `kutuphane_uyum` | Doldurulan alanların tutarlılık kuralları (çelişen saç, kıyafet, hayvan ve nesne seçimleri, renklerin parçalarla uyumu) |
| `kutuphane_tek` | Alanları dil modeline tek tek sorma, her soru önceki yanıtları görür |
| `kutuphane_tur` | Mekân ve nesne türünü nottan bulma, listede olmayan türü ekleme, türe uymayan ayrıntıları ayıklama |
| `kutuphane_sozcuk` | Doldurulan yazı alanlarının hazır Türkçe ve İngilizce sözcükleri (`studio/kutuphane/sozcuk.txt`) |
| `kutuphane_is`, `kutuphane_doldur`, `kutuphane_foto` | Arka plan işi; yerel modelle doldurma ve çeviri; açılardan fotoğraf, açıları ayırma, giydirme |
| `foto`, `medya`, `iyilestirme`, `galeri_bilgi`, `kayitlar` | Fotoğraf modelleri; ffmpeg yardımcıları; iyileştirme; medya bilgisi; karakter ve şablon kayıtları |
| `telemetri`, `sayfa` | İşlemci, bellek, ekran kartı ve `/api/status`; `index.html` parçalarını birleştirme |

`studio/` içindeki diğer modüller: `series_manager`, `series_scenes`, `series_ai`, `series_routes`, `series_cleanup` (dizi kayıtları, sahneler, taslak yazdırma, rotalar, temizlik); `series_voice`, `series_voice_store`, `series_voice_audio`, `series_voice_lips`, `series_voice_job`, `series_voice_state`, `series_speech` (seslendirme ve dudak senkronu); `audio_ai` (ses üretimi), `llm_bridge` (yerel senaryo modeli), `media_editor` (kesme, oran, hız), `postprocess_parallel` (çok çekirdekli ara kare).

## Stüdyonun kullandığı betikler (`scripts/`)

| Dosya | İçerik |
|---|---|
| `uret.ps1`, `uret.sh` | Tek üretim: motoru çalıştırır, görüntü denetimini yapar |
| `kart.ps1` | Ekran kartını tanır, kart ayarını ve ölçülmüş hız ayarını okur |
| `otomatik_film.py` | Filmi baştan ya da kaldığı yerden üretir |
| `film_kosu.py`, `sahne_cekim.py`, `sahne_onbellek.py` | Film işlerinin ortak adımları; tek sahnenin çekimi; daha önce çekilmiş aynı sahneyi bulma |
| `film_cekimler.py`, `film_islemleri.py` | Çekimler ve film sürümleri; biten filmde değişiklik |
| `film_birlestir.py`, `film_ses.py` | Sahneleri birleştirme ve başlık kartı; ses düzeyini eşitleme |
| `hiz_olc.py`, `hiz_ayari.py` | Kartta en hızlı ayarı ölçme; ölçülmüş ayarı okuma ve yazma |
| `ses_uret.py` | Yerel seslendirme ve ses efekti |

Dudak senkronunu `mcp/musetalk_runner.py` çalıştırır.
