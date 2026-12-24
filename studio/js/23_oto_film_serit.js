// VideoTurko Studio: 23. Filmle ne yapılır (hazır sahneleri sırayla oynatma, iyileştirme, akıcılaştırma, düzenleme)

  // =========================================================================
  // 23.1 HAZIR SAHNELERİ SIRAYLA OYNATMA (film sürerken ya da yarım kaldığında; birleşik film gerekmez)
  // =========================================================================
  let filmDonguTercihi = true;

  const filmHazirSiralar = () => state.autoFilmScenes.map((_, i) => i).filter(i => (filmdekiSahne(i) || {}).durum === 'hazir' && filmIzlenenCekimi(i));

  function filmDongu(evet) {
    const v = el.filmVideo;
    if (!v) return;
    v.loop = evet;
    const d = el.filmCubuk && el.filmCubuk.querySelector('[data-is="dongu"]');
    if (d) d.setAttribute('aria-pressed', String(evet));
  }

  function filmSiraliBaslat() {
    const hazir = filmHazirSiralar();
    if (!hazir.length) return;
    if (filmOynatici.sirali) { filmSiraliBitir(); filmGoruntuYaz(); if (el.filmVideo) el.filmVideo.pause(); return; }
    filmDonguTercihi = el.filmVideo ? el.filmVideo.loop : true;
    filmOynatici.sirali = true;
    filmDongu(false);
    const bas = hazir.includes(filmMasa.secili) && filmMasa.secili !== hazir[hazir.length - 1] ? filmMasa.secili : hazir[0];
    filmSahneSec(bas, { sirali: true, oynat: true, sn: 0 });
  }

  // Oynayan sahne bitti: sıradaki hazır sahneye geç
  function filmSiradaki() {
    if (!filmOynatici.sirali) return;
    const sonraki = filmHazirSiralar().find(i => i > filmMasa.secili);
    if (sonraki === undefined) { filmSiraliBitir(); filmGoruntuYaz(); return; }
    filmSahneSec(sonraki, { sirali: true, oynat: true, sn: 0 });
  }

  function filmSiraliBitir() {
    if (!filmOynatici.sirali) return;
    filmOynatici.sirali = false;
    filmDongu(filmDonguTercihi);
  }

  // =========================================================================
  // 23.2 İYİLEŞTİR, AKICILAŞTIR, DÜZENLE
  // Pencereler (24_iyilestir, media_editor) filmin kopyasını işler; sonucu 24_medya_islem buraya verir.
  // =========================================================================
  function filmIslemSonucu(filmId, sonuc) {
    if (filmId !== filmMasa.id) return;      // bu arada başka film açılmış; sonuç galeride durur
    filmIslenmis = sonuc;
    filmiIzle({ oynat: vtAlan === 'film' });
  }

  function filmIslenmisiBirak() {
    filmIslenmis = null;
  }

  // Film alanı kapalıyken de açılabilsin diye Üret'in oynatıcısına verir
  function filmiUretteAc() {
    const adres = filmAdresi();
    const v = el.activeVideoPlayer;
    if (!adres || !v) return;
    if (el.photoShowcaseBox && el.photoShowcaseBox.style.display !== 'none' && typeof setMode === 'function') setMode('video');
    v.src = adres;
    if (typeof v.load === 'function') v.load();
    if (typeof window.vtSyncEditedMainVideo === 'function') window.vtSyncEditedMainVideo(adres, adres);
    if (el.downloadMp4Btn) { el.downloadMp4Btn.href = adres; el.downloadMp4Btn.style.display = 'inline-flex'; }
    ['btnOpenEnhanceModal', 'btnBoostFps'].forEach(k => { if (el[k]) el[k].style.display = 'inline-flex'; });
    if (typeof goruntuTazele === 'function') goruntuTazele();
    alanAc('uret');
  }

  function initFilmIslemleri() {
    const tikla = (d, is) => { if (d) d.addEventListener('click', is); };
    tikla(el.btnFilmSirali, filmSiraliBaslat);
    tikla(el.btnFilmIyilestir, () => window.vtOpenEnhanceForSource(filmAdresi(), 'film', 'quality'));
    tikla(el.btnFilmAkici, () => window.vtOpenEnhanceForSource(filmAdresi(), 'film', 'fps'));
    tikla(el.btnFilmDuzenle, () => window.vtOpenMediaEditor(filmAdresi(), 'film'));
    tikla(el.btnFilmUretteAc, filmiUretteAc);
    tikla(el.btnFilmAsil, () => { filmIslenmisiBirak(); filmiIzle(); });
  }

  // Mini dizi betiği (series_scene_tools.js) bütün üretimler silinince masayı da boşaltır
  window.vtFilmDailies = {
    reset() { filmSonListe = null; filmBagla(null); filmEkraniYaz(); },
    update() { filmEkraniYaz(); },
  };
