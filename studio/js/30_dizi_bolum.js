// VideoTurko Studio: 30f. Mini dizi: "Bölüm" sekmesi (ad, özet, senaryoyu yazdırma, ilk kareler, üretim seçenekleri) ve dizi ayarları

  // =========================================================================
  // 30f.1 BÖLÜM
  // =========================================================================
  function diziBolumuYaz() {
    const b = diziBolum();
    if (!b) return;
    const mesgul = !!diziMasa.istek;
    filmYaz(diziEl('diziBolumPlaka'), vtPlaka(Number(b.episode_no), diziBolumDurumu(b), 'plaka-buyuk'));
    diziDeger('seriesEpisodeTitle', b.title || `Bölüm ${b.episode_no}`);
    diziDeger('seriesEpisodePremise', b.premise_tr);
    diziOncekiniYaz(b);

    const yaziliyor = diziMasa.istek === 'senaryo';
    diziMetin('btnSeriesWriteScriptYazi', yaziliyor ? 'Senaryo yazılıyor' : ((b.scenes || []).length ? 'Senaryoyu yeniden yaz' : 'Senaryoyu yaz'));
    ['btnSeriesWriteScript', 'btnSeriesImportJson', 'btnDiziSahneEkle', 'btnSeriesDeleteEpisode'].forEach(k => diziKapali(k, mesgul || diziFilm.etkin));

    diziGoster('btnSeriesImportJsonBos', !(b.scenes || []).length);
    diziKapali('btnSeriesImportJsonBos', mesgul);

    const eksik = diziEksikKareler();
    const kareli = diziSahneler().filter((s, i) => s.hero_image || eksik.includes(i));
    diziGoster('diziBolumKareler', kareli.length > 0);
    diziMetin('diziKareSayisi', eksik.length ? `${kareli.length - eksik.length}/${kareli.length} hazır` : 'Hepsi hazır');
    const toplu = !!diziKare.suren && diziKare.suren.toplam > 1;
    diziGoster('btnSeriesDrawAllStoryboards', eksik.length > 0 && !toplu);
    diziKapali('btnSeriesDrawAllStoryboards', mesgul || diziFilm.etkin);
    diziGoster('btnDiziKareleriDurdur', toplu);
    diziKapali('btnDiziKareleriDurdur', diziKare.dur);
    diziGoster('diziTekAsamaSatiri', filmTekAsamaSorulurMu());
    ['chkSeriesApprovalMode', 'chkSeriesSingleProcess'].forEach(k => diziKapali(k, diziFilm.etkin));
    if (window.vtSeriesRefs) window.vtSeriesRefs.syncRefsUI();
  }

  // Önceki bölümün nasıl bittiği: metni senaryodan, görseli önceki bölümün son sahnesinden
  function diziOncekiniYaz(b) {
    const metin = (b.continuity_in || '').trim();
    const kare = b.carryover_frame ? `/media/${String(b.carryover_frame).replace(/^\/+/, '')}` : '';
    diziGoster('seriesContinuityBanner', !!(metin || kare));
    if (!metin && !kare) return;
    diziMetin('diziOncekiMetin', metin || 'Önceki bölümün son karesi.');
    const img = diziEl('diziOncekiKare');
    filmGoster(img, !!kare);
    if (img && kare && img.getAttribute('src') !== kare) img.src = kare;
  }

  async function diziSenaryoYaz() {
    const b = diziBolum();
    if (!b) return;
    const ozet = (b.premise_tr || '').trim();
    if (!ozet) { vtAlanHatasi(diziEl('seriesEpisodePremise'), 'Özet boş. Bölümde ne olduğunu bir iki cümleyle yazın.'); return; }
    const n = (b.scenes || []).length;
    if (n) {
      const evet = await vtOnay({
        baslik: 'Senaryo yeniden yazılsın mı?',
        metin: `Şimdiki ${n} sahnenin istemleri, replikleri ve ilk kareleri yerine yenileri gelir, geri alınamaz. Üretilmiş videolar durur.`,
        onayMetni: 'Yeniden yaz',
        yikici: true,
      });
      if (!evet) return;
    }
    const s = diziSeri();
    const secim = (k, yoksa) => { const d = diziEl(k); return d && d.value ? d.value : yoksa; };
    const ses = diziEl('chkSeriesIncludeAudio');
    await diziIstek('senaryo', async () => {
      const data = await filmIste('/api/series/episode/script', {
        series_id: s.series_id,
        episode_no: b.episode_no,
        premise_tr: ozet,
        scene_count: parseInt(secim('seriesEpSceneCount', '4'), 10) || 4,
        connection_mode: secim('seriesEpConnMode', 'storyboard'),
        model_variant: s.model_variant || 'censored',
        include_audio: ses ? ses.checked : true,
      });
      diziYerineKoy(data.series);
      const yeni = (data.episode && data.episode.scenes) || diziSahneler();
      Object.assign(diziMasa, { sahne: 0, izle: 'sahne', sag: 'sahne' });
      await diziSesleriAl();
      diziPlaniIste();
      vtBildir(`${yeni.length} sahnelik senaryo hazır.`, 'hazir');
    }, { hata: (e) => vtBildir(e.kod === 409 ? 'Üretim sürerken senaryo yazılamaz, bitince deneyin.' : diziHataMetni(e), 'dikkat') });
  }

  // =========================================================================
  // 30f.2 DİZİ AYARLARI
  // =========================================================================
  const DIZI_AYAR_GIRDILERI = { seriesMetaTitle: 'title', seriesMetaLogline: 'logline', seriesMetaStyle: 'visual_style', seriesMetaAspect: 'aspect', seriesMetaVariant: 'model_variant', seriesMetaEngine: 'storyboard_engine' };

  function diziAyarlariYaz() {
    const s = diziSeri();
    if (!s) return;
    Object.entries(DIZI_AYAR_GIRDILERI).forEach(([k, alan]) => diziDeger(k, s[alan]));
    const kart = diziEl('chkSeriesTitleCard');
    if (kart) kart.checked = s.include_title_card !== false;
  }

  function diziAyarDegisti(kimlik) {
    const s = diziSeri();
    const d = diziEl(kimlik);
    if (!s || !d) return;
    s[DIZI_AYAR_GIRDILERI[kimlik]] = d.value;
    if (kimlik === 'seriesMetaAspect') Object.assign(s, d.value === 'portrait' ? { width: 384, height: 640 } : { width: 640, height: 384 });
    diziDegisti('dizi');
  }

  function initDiziBolumu() {
    diziDinle('seriesEpisodeTitle', 'input', (e) => { const b = diziBolum(); if (b) { b.title = e.target.value; diziDegisti(); diziBolumleriYaz(); } });
    diziDinle('seriesEpisodePremise', 'input', (e) => { const b = diziBolum(); if (b) { b.premise_tr = e.target.value; diziDegisti(); } });
    ['seriesEpisodeTitle', 'seriesEpisodePremise', 'seriesMetaTitle', 'seriesMetaLogline'].forEach(k => diziDinle(k, 'blur', () => setTimeout(diziEkraniYaz, 0)));
    diziDinle('seriesEpSceneCount', 'change', diziEkraniYaz);
    diziDinle('btnSeriesWriteScript', 'click', diziSenaryoYaz);
    diziDinle('btnDiziSahneEkle', 'click', () => diziSahneEkle());
    diziDinle('btnDiziAyar', 'click', () => { diziKaydiKapat(); diziMasa.ayar = true; diziEkraniYaz(); const d = diziEl('seriesMetaTitle'); if (d) d.focus(); });
    Object.keys(DIZI_AYAR_GIRDILERI).forEach(k => {
      diziDinle(k, 'input', () => { diziAyarDegisti(k); if (k === 'seriesMetaTitle') diziSoluYaz(); });
      diziDinle(k, 'change', () => { diziAyarDegisti(k); diziEkraniYaz(); });
    });
    diziDinle('chkSeriesTitleCard', 'change', (e) => { const s = diziSeri(); if (s) { s.include_title_card = e.target.checked; diziDegisti('dizi'); } });
  }
