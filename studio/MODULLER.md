# Studio modül haritası

Stüdyo arayüzü ve sunucusu küçük dosyalara bölünmüştür. Davranış bölmeden önceki tek dosyalarla aynıdır.

## Kurallar

- **js/ dosyaları sıralı klasik betiklerdir.** Üst düzey `const`, `let` ve `function` adları bütün `js/` dosyalarınca paylaşılır; `import`/`export` yoktur. Yükleme sırası `index.html`'deki `<script>` sırasıdır. Yeni bir dosya `app.js`'ten önce, kullandığı adları tanımlayan dosyalardan sonra eklenir.
- **Yükleme anında yalnız tanım yapılır.** Bir `js/` dosyası yüklenirken daha sonraki bir dosyadaki işlevi çağırmamalıdır; çağrılar ilk kurulumda (`app.js`) ya da olay işleyicilerinde yapılır.
- **app.js yalnız açılıştır (boot).** `DOMContentLoaded` dinleyicisi `init*()` çağrılarını ve ilk veri isteklerini yapar. Yeni özelliğin kurulum çağrısı buraya eklenir.
- **CSS sırası `style.css`'teki `@import` sırasıdır.** Sonraki parça öncekini ezer; `26_sade_katman.css` ve `27_sakin_katman.css` bilerek en sondadır.
- **Her CSS parçası kendi başına tamdır.** Tarayıcı her `@import` dosyasını ayrı ayrıştırır; bir parça yarım kalmış bir kural ya da seçici listesiyle (`.a,` gibi) bitmemelidir, yoksa o kural sessizce düşer. Kesimi her zaman bir `}`'den sonra yapın.
- **HTML parçaları:** `index.html`'deki `<!-- include partials/AD.html -->` satırı, sayfa sunulurken `partials/AD.html` içeriğiyle değiştirilir (`sunucu/sayfa.py`). Ad yalnız küçük harf, rakam, `_` ve `-` içerir; parçaların içinde başka include satırı açılmaz. Bir öğenin `id`'sini taşırken JS'in onu hâlâ bulduğunu doğrulayın.
- **Önbellek:** değiştirdiğiniz dosyanın `index.html`'deki `?v=` etiketini artırın.
- **Boyut:** dosyaları 500 satırın altında tutun. Bilinen istisna: `js/23_oto_film.js` (tek büyük `initAutoFilm` işlevi; bölmek iç kapanımların yeniden düzenlenmesini ister). Sınırları `tests/test_index_partials.py` denetler; sınırlar yükseltilmez, büyüyen dosya bölünür.

## Testler

Testler birleşik sayfayı, uygulama betiklerini (sayfa sırasıyla) ve CSS parçalarını `tests/_studio_kaynak.py` ile okur. Node duman testleri betikleri sayfadaki sırayla aynı bağlamda çalıştırır (`__APP_FILES__`, `__INDEX_HTML__` yer tutucuları). `tests/test_index_partials.py` içindeki `TestStudioModulYapisi`: her partial bir kez kullanılır, her `js/` ve `css/` parçası bir kez ve sırayla yüklenir, her CSS parçası tamdır, satır sınırları aşılmaz.

## js/ (eski app.js, sırayla)

| Dosya | İçerik |
|---|---|
| 01_sabitler.js | Sabitler: fotoğraf motoru etiketleri/ipuçları, kare dizisi, süre tahminleri, AI mod etiketleri |
| 02_durum.js | `state` nesnesi |
| 03_el.js | `el`: DOM öğeleri önbelleği |
| 04_kare_fps.js | Kare/süre seçici, FPS seçimi, tek süreç modu |
| 05_istem.js | İstem kutusu ve 4 zaman dilimi |
| 06_istem_ai.js | Qwen istem iyileştirme/çeviri modalı |
| 07_istem_dagit.js | İstemi alanlara dağıtma |
| 08_sablonlar.js | Hızlı şablonlar |
| 09_ilk_son_kare.js | İlk/son kare yükleme alanları |
| 10_ses.js | Ses ve dublaj |
| 11_boyut_tohum.js | Boyut seçimi ve tohum kilidi |
| 12_uretim.js | Üret/Kuru test düğmeleri, istek gövdesi, iş izleme, telemetri |
| 13_uretim_sonuc.js | Üretim sonucu, kalite kapısı, iptal, süre sayacı |
| 14_foto_mod.js | Fotoğraf motorları ve video/fotoğraf modu |
| 15_guc_zincir.js | I2I gücü, zincirleme ve kare yakalama |
| 16_fps_artir.js | FPS artırma, fotoğrafı oynatıcıda gösterme |
| 17_sekme_galeri.js | Sekmeler ve galeri |
| 18_terminal_durum.js | Günlük, durum isteği, kapı uyarısı |
| 19_karakter.js | Pafta modalı ve sabit karakterler |
| 20_bildirim.js | Bildirimler, kayan uyarılar, bellek temizleme |
| 21_kuyruk.js | Üretim kuyruğu |
| 22_storyboard.js | Manuel montaj |
| 23_oto_film.js | Otomatik film zinciri |
| 24_iyilestir.js | İyileştir modalı (kalite + FPS) |
| 25_kolaj.js | Kolaj stüdyosu |
| 26_istem_rehberi.js | İstem rehberi modalı |
| 27_yerlesim.js | Gelişmiş bölümü, ses kartı, hız profili, galeri araçları |
| 28_kalici_girdiler.js | Girdilerin tarayıcıda saklanması |

Ayrı modüller (kendi IIFE'leri içinde, `window.vt*` köprüleriyle konuşur): `clipboard_upload.js`, `photo_advanced.js`, `media_editor.js`, `series.js`, `series_refs.js`, `series_auto.js`, `series_scene_tools.js`, `series_import.js`, `series_agent_prompt.js`.

## css/ (eski style.css, sırayla)

01_temel (değişkenler, temel, başlık, yerleşim, kartlar) · 02_girdiler · 03_kontroller · 04_eylemler · 05_monitor · 06_terminal · 07_galeri · 08_mod_foto · 09_kuyruk_karakter · 10_storyboard · 11_iyilestir_ai · 12_foto_i2i · 13_kolaj · 14_kolaj_duzen · 15_bildirim · 16_istem_rehberi · 17_oto_film · 18_oto_film_kokpit · 19_fps_iyilestir · 20_senaryo_onizleme · 21_film_ayar · 22_onay_kokpiti · 23_form_modallar · 24_pano_yukleme · 25_foto_kontroller · 26_sade_katman · 27_sakin_katman. Mini Dizi stilleri ayrıca `series.css`'tedir.

## partials/ (index.html parçaları)

- Sol sütun: `sol_istem`, `sol_zaman_dilimleri`, `sol_kareler`, `sol_ses`, `sol_boyut`, `sol_gelismis`
- Sağ sütun: `sag_canli_izleme`; Kurgu ve Montaj: `kurgu_oto_film`, `kurgu_manuel`, `kurgu_mini_dizi`
- Modallar: `modal_karakter`, `modal_sablon_kaydet`, `modal_kolaj`, `modal_iyilestir`, `modal_ai_istem`, `modal_pafta`, `modal_istem_rehberi`, `modal_film_ice_aktar`, `modal_film_ai_yazar`, `modal_senaryo_onizleme`, `modal_dizi_yeni`, `modal_dizi_oto_kurulum`, `modal_dizi_json`, `modal_dizi_ajan_istemi`, `modal_dizi_lightbox`, `modal_medya_duzenleyici`

## sunucu/ (eski server.py)

`server.py` yolları, sabitleri, paylaşılan durumu, yönlendiricileri (`do_GET`/`do_POST`) ve `main()`'i tutar; modüller paylaşılan adlara `srv.AD` ile ulaşır (ayrıntı: `sunucu/__init__.py`).

| Dosya | İçerik |
|---|---|
| foto.py | Fotoğraf motorlarının hazır olma kontrolleri ve gelişmiş fotoğraf ayarları |
| profiller.py | Video hız profilleri |
| surec.py | Süreç ve yol yardımcıları, Qwen CLI, Oto Film başlatıcı |
| medya.py | ffmpeg yardımcıları (dönüştürme, birleştirme, inceleme) |
| iyilestirme.py | Video iyileştirme ve FPS ara karesi |
| kayitlar.py | Karakter ve şablon kayıtları |
| kuyruk.py | Üretim kuyruğu ve arka plan işçisi |
| telemetri.py | CPU/RAM/GPU, kalite kapısı, `/api/status` |
| isler.py | İş durumu, günlük ayrıştırma, bellek temizleme |
| uretim.py | Üretim işini kurma ve başlatma |
| sayfa.py | index.html parça birleştirme |
| rota_*.py | HTTP rotaları: is, galeri, uretim, dosya, kuyruk, sonislem, film |
