// VideoTurko Studio: 23a. Film masası: ekranı çizme, kurulum ve dış arayüz
// Parçalar: 23_film_ayristir (yapıştırılan senaryo), 23_film_taslak (sahneler, saklama, plan), 23_film_liste (sol bölme, şerit),
// 23_film_izle (orta bölme), 23_film_sahne ve 23_film_cekim (sağ bölme), 23_film_ayar (film ayarları, sürümler),
// 23_film_akis (üretim ve durum), 23_film_pencere (pencereler), 23_oto_film_devam (film açma), 23_oto_film_serit (filmle ne yapılır).

  // Birim testlerin eksik sayfasında masa kurulmaz ve çizilmez (toggleAttribute gerçek öğede her zaman vardır)
  const filmMasasiVar = () => !!(el.filmMasasi && el.filmMasasi.toggleAttribute);

  // Masanın tamamını filmMasa, filmAyar ve state.autoFilmScenes'ten çizer. Değişmeyen parçaya dokunulmaz, sık çağrılabilir.
  function filmEkraniYaz() {
    if (!filmMasasiVar()) return;
    filmMasa.secili = Math.max(0, Math.min(filmMasa.secili, state.autoFilmScenes.length - 1));
    filmListesiYaz();
    filmSeridiYaz();
    filmSahneyiYaz();
    filmAyariYaz();
    filmAyagiYaz();
    if (el.btnFilmOzeti) el.btnFilmOzeti.disabled = !state.autoFilmScenes.length;
    if (el.btnAutoFilmClear) el.btnAutoFilmClear.disabled = !state.autoFilmScenes.length || filmKilitli();
    filmGoruntuYaz();
    filmSeciliyiGoster();
  }

  function initAutoFilm() {
    if (!filmMasasiVar()) return;
    filmTaslagiYukle();
    [initFilmListesi, initFilmSeridi, initFilmOynatici, initFilmSahnesi, initFilmCekimleri,
      initFilmAyarlari, initFilmPencereleri, initFilmIslemleri, initFilmAkisi].forEach(kur => kur());
    filmEkraniYaz();
    filmAcilis();
  }

  // Mini dizi, bölümün filmini burada izletir (series.js, series_scene_tools.js)
  window.vtOpenSeriesFilmMonitor = (filmId, sahneler, baslik) => {
    if (!filmId) return;
    alanAc('film');
    filmAc(filmId, { sahneler, baslik });
  };
