// VideoTurko Studio: 30g. Bölümün üretimi (üret, devam et, durdur, onay, durumu izleme, plan)
// Bölümün filmi Film alanındakiyle aynı iştir: durum /api/film/status, karar /api/film/action, plan /api/film/plan.

  // Açık bölümün filmi
  const diziFilm = {
    id: null,
    film: null,
    etkin: false,         // şu an üretiliyor
    soruldu: false,       // durumu en az bir kez alındı
    kayit: null,          // /api/film/takes: filmin ayarları ve sahnelerin seçili çekimleri
    duruyor: false,
    plan: null,           // { imza, sahneler, cekilecek_sayisi, toplam_tahmini_sn } ya da { imza, hata }
    kararda: '',          // gönderilen onay kararının ait olduğu an
  };
  // Süren üretim; açık bölümünki olmayabilir
  let diziCeviri = null;      // üretimden önceki çeviri: { sira, toplam }
  const diziCalisan = { id: null, seriId: null, bolumNo: 0, takip: true, filmde: false, soruluyor: false, zaman: null };

  // =========================================================================
  // 30g.1 FİLM İLE SAHNELER
  // =========================================================================
  // Bölüm film üretildikten sonra sahne ekleyip çıkararak ya da sıralayarak değiştiyse film eski düzenindedir
  function diziFilmUyumlu() {
    const f = diziFilm.film;
    const sahneler = diziSahneler();
    if (!f || !Array.isArray(f.sahneler)) return false;
    if (f.sahneler.length !== sahneler.length) return false;
    const bolum = sahneler.map(s => String(s.name || ''));
    const film = f.sahneler.map(s => String(s.ad || ''));
    return bolum.every((ad, i) => ad === film[i]) || [...bolum].sort().join('\n') !== [...film].sort().join('\n');
  }

  function diziFilmSahnesi(i) {
    const f = diziFilm.film;
    if (!f || !Array.isArray(f.sahneler)) return null;
    if (diziFilmUyumlu()) return f.sahneler[i] || null;
    const ad = String((diziSahne(i) || {}).name || '');
    const ayni = f.sahneler.filter(x => x.ad === ad);
    return ayni.length === 1 ? ayni[0] : null;
  }

  // Plaka: üretilirken filmdeki hâl, dururken plandaki hâl (değişen sahne yeniden çekilir, değişmeyen hazırdır)
  function diziSahneDurumu(i) {
    const x = diziFilmSahnesi(i);
    const film = x && ['hazir', 'hata', 'durduruldu'].includes(x.durum) ? x.durum : 'sirada';
    if (diziFilm.etkin) return (x && x.durum) || 'sirada';
    const p = diziFilm.plan && diziFilm.plan.imza === diziPlanImzasi() && (diziFilm.plan.sahneler || [])[i];
    if (!p) return film;
    return p.hazir ? 'hazir' : (film === 'hazir' ? 'sirada' : film);
  }

  async function diziFilmKaydiniAl(id) {
    const kayit = await filmIste(`/api/film/takes?film_id=${encodeURIComponent(id)}`).catch(() => null);
    if (id === diziFilm.id) diziFilm.kayit = kayit;
  }

  // =========================================================================
  // 30g.2 PLAN: hangi sahne hazır, hangisi çekilecek, ne kadar sürer
  // =========================================================================
  let diziPlanZamani = null;
  let diziPlanIstegi = 0;

  // Sunucunun üretimde kurduğu senaryonun aynısı (series_routes.py, /api/series/episode/render). İstemi değişmeyen
  // sahneye önceki filmde seçilen çekimin tohumunu iki yerde de sunucu verir.
  function diziPlanGovdesi() {
    const s = diziSeri();
    return {
      title: s.title,
      width: Number(s.width) || 640,
      height: Number(s.height) || 384,
      fps: 24,
      seed: 42,
      single_process: diziTekAsama(),
      secilen_cekimler: true,
      scenes: diziSahneler().map(x => ({
        name: x.name || '',
        prompt: (x.prompt || '').trim(),
        baglanti: x.baglanti || 'kesme',
        frames: Math.min(Number(x.frames) || 192, diziKareSiniri(x)),
        ...(x.hero_image ? { init_img: x.hero_image } : {}),
        ...(x.end_image ? { end_img: x.end_image } : {}),
      })),
    };
  }

  function diziPlanImzasi() {
    if (!diziSeri()) return '';
    const g = diziPlanGovdesi();
    delete g.title;
    g.scenes.forEach(x => { delete x.name; });
    const filmde = ((diziFilm.kayit || {}).sahneler || []).map(x => x.etkin_cekim);
    return JSON.stringify([g, (diziBolum() || {}).film_id, filmde]);
  }

  function diziPlaniIste() {
    clearTimeout(diziPlanZamani);
    if (!diziMasasiVar() || !diziSahneler().length || diziSahneler().some(s => !(s.prompt || '').trim())) return;
    if (diziFilm.plan && diziFilm.plan.imza === diziPlanImzasi()) return;
    diziPlanZamani = setTimeout(diziPlaniAl, 350);
  }

  async function diziPlaniAl() {
    if (!diziSeri()) return;
    const imza = diziPlanImzasi();
    const istek = ++diziPlanIstegi;
    let plan = { imza, hata: '' };
    try {
      plan = { ...await filmIste('/api/film/plan', { ...diziPlanGovdesi(), film_id: (diziBolum() || {}).film_id || undefined }), imza };
    } catch (e) { /* plan yoksa ayakta yalnız sahne sayısı ve süre yazar */ }
    if (istek !== diziPlanIstegi || imza !== diziPlanImzasi()) return;
    diziFilm.plan = plan;
    diziEkraniYaz();
  }

  // Yarım kalan bölüm başladığı ayarla sürer; ötekilerde son seçilen geçerlidir
  function diziUretimAyariniKoy() {
    let son = {};
    try { son = JSON.parse(localStorage.getItem('vt_dizi_uretim') || '{}') || {}; } catch (e) { /* varsayılanlar */ }
    const f = diziFilm.film;
    const yarim = !!f && f.durum !== 'tamamlandi';
    const a = (diziFilm.kayit && diziFilm.kayit.ayarlar) || {};
    [['chkSeriesApprovalMode', yarim ? f.onayli_mod !== false : son.onay !== false],
      ['chkSeriesSingleProcess', yarim && a.tek_asama !== undefined ? a.tek_asama : son.tekAsama !== false]].forEach(([k, acik]) => { const d = diziEl(k); if (d) d.checked = acik; });
  }

  function diziUretimAyariniSakla() {
    const onay = diziEl('chkSeriesApprovalMode');
    try { localStorage.setItem('vt_dizi_uretim', JSON.stringify({ onay: !onay || onay.checked, tekAsama: diziTekAsama() })); } catch (e) { /* depolama kapalı */ }
  }

  const diziTekAsama = () => { const d = diziEl('chkSeriesSingleProcess'); return d ? d.checked : true; };

  // =========================================================================
  // 30g.3 DURUMU İZLEME
  // =========================================================================
  // Açılan bölümün filmi varsa bir kez sorulur; sürüyorsa izlenir
  async function diziFilmiAl() {
    const b = diziBolum();
    const id = (b && b.film_id) || null;
    if (id !== diziFilm.id) Object.assign(diziFilm, { id, film: null, kayit: null, etkin: diziCalisan.id === id && !!id, soruldu: false, duruyor: false, kararda: '' });
    if (!id) { diziUretimAyariniKoy(); diziPlaniIste(); return; }
    const calisan = diziSeri().series_id;
    try {
      const data = await filmIste(`/api/film/status?film_id=${encodeURIComponent(id)}`);
      if (diziFilm.id !== id) return;
      if (!data.is_active) await diziFilmKaydiniAl(id);
      if (diziFilm.id !== id) return;
      const yeni = !diziFilm.soruldu;
      Object.assign(diziFilm, { film: data.film, etkin: !!data.is_active, soruldu: true });
      if (yeni) {
        diziUretimAyariniKoy();
        // Yarıda kalmış bölüm açılınca neden kaldığı görünsün
        const hatali = !data.is_active && diziMasa.izle === 'bolum' && (data.film.sahneler || []).find(x => x.durum === 'hata');
        if (hatali) diziTakipEt(hatali.sahne);
      }
      if (data.is_active) diziIzlemeyeBasla(id, calisan, b.episode_no);
    } catch (e) {
      if (diziFilm.id !== id) return;
      Object.assign(diziFilm, { film: null, etkin: false, soruldu: true });
    }
    diziPlaniIste();
    diziEkraniYaz();
  }

  function diziIzlemeyeBasla(id, seriId, bolumNo) {
    if (diziCalisan.id !== id) Object.assign(diziCalisan, { id, seriId, bolumNo: Number(bolumNo), takip: true, filmde: false });
    clearInterval(diziCalisan.zaman);
    let tik = 0;
    // Başka alandayken üst çubuk için daha seyrek sorulur
    diziCalisan.zaman = setInterval(() => { tik += 1; if (vtAlan === 'dizi' || tik % 3 === 0) diziYokla(); }, 1500);
    if (diziCalisan.zaman && diziCalisan.zaman.unref) diziCalisan.zaman.unref();
    return diziYokla();
  }

  function diziIzlemeyiBirak() {
    clearInterval(diziCalisan.zaman);
    Object.assign(diziCalisan, { id: null, zaman: null });
    Object.assign(diziFilm, { etkin: false, duruyor: false, kararda: '' });
    vtDurum('dizi', null);
    if (typeof fetchStatus === 'function') fetchStatus();
  }

  async function diziYokla() {
    const id = diziCalisan.id;
    if (!id || diziCalisan.soruluyor) return;
    diziCalisan.soruluyor = true;
    try {
      const data = await filmIste(`/api/film/status?film_id=${encodeURIComponent(id)}`);
      if (id === diziCalisan.id && data.film) await diziDurumuAl(data.film, !!data.is_active);
    } catch (e) {
      if (e.kod === 404 && id === diziCalisan.id) { diziIzlemeyiBirak(); diziEkraniYaz(); }   // film silindi
    } finally {
      diziCalisan.soruluyor = false;
    }
  }

  const diziOnayAni = (f) => (f && f.durum === 'onay_bekliyor'
    ? `${f.bekleyen_sahne} ${((f.sahneler || []).find(s => s.sahne === f.bekleyen_sahne) || {}).cekim_sayisi || 0}` : '');

  // Süren filmi Film alanı da izler (sayfa açılınca bulduğunu alır). Bölümün haberini bu alan verir, iki kez söylenmez;
  // film orada açıksa ya da Film alanındaysanız izleme orada kalır ve haberi orası verir.
  function diziHaberiUstlen(id) {
    if (filmCalisan.id === id && vtAlan !== 'film' && filmMasa.id !== id) filmIzlemeyiBirak();
    diziCalisan.filmde = filmCalisan.id === id;
  }

  async function diziDurumuAl(film, etkin) {
    const ekranda = film.film_id === diziFilm.id;
    const onceki = ekranda ? diziFilm.film : null;
    if (etkin) diziHaberiUstlen(film.film_id);
    filmYuzdeyiKoru(film);
    if (ekranda) Object.assign(diziFilm, { film, etkin, soruldu: true });
    if (diziFilm.kararda && diziOnayAni(film) !== diziFilm.kararda) diziFilm.kararda = '';
    if (!etkin) { await diziBitti(film, ekranda); return; }

    const onay = film.durum === 'onay_bekliyor';
    const t = film.tahmin || {};
    vtDurum('dizi', filmCalisan.id === film.film_id ? null : {
      metin: filmDurumCumlesi(film),
      kalan_sn: onay || (film.canli && film.canli.asildi) ? null : t.kalan_sn,
      oran: (t.yuzde || 0) / 100,
      durum: onay ? 'onay_bekliyor' : 'cekiliyor',
      alan: 'dizi',
    });
    if (ekranda && diziCalisan.takip && !onay) diziTakipEt((film.canli && film.canli.sahne) || film.aktif_sahne);
    if (onay && diziOnayAni(film) !== diziOnayAni(onceki)) {
      if (ekranda) {
        diziTakipEt(film.bekleyen_sahne);
        diziKaydiKapat();
        Object.assign(diziMasa, { sag: 'sahne', ayar: false });
        diziEkraniYaz();
        diziIzleneniYukle({ oynat: vtAlan === 'dizi' && !document.hidden });
      }
      if (!diziCalisan.filmde) sendDesktopNotification(`Sahne ${film.bekleyen_sahne} onay bekliyor`, 'Sahneyi izleyin. Yeniden çekerseniz bu çekim de saklanır.', 'info', 'dizi');
    }
    diziEkraniYaz();
  }

  // Kullanıcı başka sahne seçmedikçe ekran çekilen sahneyi gösterir
  function diziTakipEt(no) {
    if (!no) return;
    diziMasa.sahne = Math.max(0, Math.min(no - 1, diziSahneler().length - 1));
    diziMasa.izle = 'sahne';
  }

  // Bu alandayken kutuda, başka yerdeyken masaüstü bildirimiyle
  function diziBildir(baslik, metin, tur, { ekranda = false } = {}) {
    if (vtAlan === 'dizi' && !document.hidden && !ekranda) vtBildir(metin || baslik, tur, { baslik: metin ? baslik : '' });
    sendDesktopNotification(baslik, metin, tur, 'dizi');
  }

  function diziHaberVer(...bilgi) {
    if (!diziCalisan.filmde) diziBildir(...bilgi);
  }

  async function diziBitti(film, ekranda) {
    const duruyordu = diziFilm.duruyor;
    const { seriId } = diziCalisan;
    diziIzlemeyiBirak();
    diziFilm.plan = null;
    if (ekranda) { diziFilm.film = film; await diziFilmKaydiniAl(film.film_id); }
    await diziTazele(seriId);
    if (ekranda) {
      const hatali = (film.sahneler || []).find(x => x.durum === 'hata');
      if (film.durum === 'tamamlandi') diziMasa.izle = 'bolum';
      else if (hatali) diziTakipEt(hatali.sahne);
      await diziSesleriAl();
    }
    const hazir = (film.sahneler || []).filter(x => x.durum === 'hazir').length;
    if (film.durum === 'tamamlandi') diziHaberVer(`Bölüm hazır, ${vtSayac(film.net_sure_sn)}`, film.uyari || film.baslik || '', film.uyari ? 'warn' : 'success');
    else if (['hata', 'kismen_tamamlandi'].includes(film.durum)) {
      const birlesme = film.durum === 'kismen_tamamlandi' || film.hata_turu === 'BIRLESTIRME';
      diziHaberVer(birlesme ? 'Bölüm birleştirilemedi' : `Sahne ${film.aktif_sahne} çekilemedi`, film.hata_aciklama || vtMotorHatasi(film.hata), 'error', { ekranda });
    } else if (duruyordu || film.durum === 'durduruldu') {
      diziHaberVer('Üretim durduruldu', hazir ? `Hazır ${hazir} sahne duruyor, devam edebilirsiniz.` : '', 'info');
    }
    diziPlaniIste();
    diziEkraniYaz();
  }

  // Tek dizinin güncel kaydı (bölümlerin ilerlemesi sunucuda hesaplanır)
  async function diziTazele(id = diziMasa.id) {
    if (!id) return;
    try { diziYerineKoy((await filmIste(`/api/series/${encodeURIComponent(id)}`)).series); } catch (e) { /* liste eski hâliyle kalır */ }
  }

  // =========================================================================
  // 30g.4 ÜRET, DEVAM ET, DURDUR
  // =========================================================================
  async function diziBolumuUret(devam = false) {
    const s = diziSeri();
    const b = diziBolum();
    if (!s || !b || diziFilm.etkin) return;
    const sahneler = b.scenes || [];
    if (!sahneler.length) { vtBildir('Bölümde sahne yok. Önce senaryoyu yazın ya da yapıştırın.', 'dikkat'); return; }
    const bos = sahneler.findIndex(x => !(x.prompt || '').trim());
    if (bos !== -1) {
      diziSahneSec(bos);
      vtAlanHatasi(diziEl('diziVideoIstemi'), `Sahne ${bos + 1} istemi boş.`);
      return;
    }
    const onay = diziEl('chkSeriesApprovalMode');
    const onayli = onay ? onay.checked : true;
    await diziIstek('uret', async () => {
      await diziIstemleriCevir(b);
      const data = await filmIste('/api/series/episode/render', {
        series_id: s.series_id,
        episode_no: b.episode_no,
        resume: devam,
        single_process: diziTekAsama(),
        approval_mode: onayli,
      });
      if (data.series) diziYerineKoy(data.series);
      diziSesiSifirla();
      Object.assign(diziFilm, { id: data.film_id, film: devam ? diziFilm.film : null, etkin: true, soruldu: true, duruyor: false, kararda: '' });
      diziMasa.izle = 'sahne';
      await diziIzlemeyeBasla(data.film_id, s.series_id, b.episode_no);
    });
  }

  // Türkçe istemler üretim isteğinden önce sahne sahne çevrilir: hangi sahnede olduğu görünür, çeviri bölüme kaydedilir
  async function diziIstemleriCevir(b) {
    const sahneler = b.scenes || [];
    diziCeviri = { sira: 0, toplam: sahneler.length };
    try {
      for (const [i, s] of sahneler.entries()) {
        diziCeviri.sira = i + 1;
        const data = await filmIste('/api/series/translate_prompt', { series_id: diziMasa.id, text: s.prompt, kind: 'video_prompt' });
        if (data.translated && data.english_text && data.english_text !== s.prompt) { s.prompt = data.english_text; diziDegisti(b.episode_no); }
      }
      await diziKaydet();
    } finally {
      diziCeviri = null;
    }
  }

  async function diziDurdur() {
    const f = diziFilm.film;
    if (!diziFilm.etkin || diziFilm.duruyor) return;
    const hazir = ((f && f.sahneler) || []).filter(x => x.durum === 'hazir').length;
    const yarim = f && f.durum === 'onay_bekliyor' ? '' : ' Şu an çekilen sahne yarım kalır.';
    const evet = await vtOnay({
      baslik: 'Üretim durdurulsun mu?',
      metin: `${hazir ? `Hazır ${hazir} sahne durur, sonra devam edebilirsiniz.` : 'Sonra devam edebilirsiniz.'}${yarim}`,
      onayMetni: 'Durdur',
      vazgecMetni: 'Devam etsin',
    });
    if (!evet || !diziFilm.etkin) return;
    diziFilm.duruyor = true;
    diziEkraniYaz();
    try {
      await filmIste('/api/film/cancel', {});
    } catch (e) {
      diziFilm.duruyor = false;
      vtBildir(e.message, 'dikkat');
    }
    await diziYokla();
  }

  // eylem: 'approve' | 'retry' | 'stitch'
  async function diziKararVer(eylem) {
    const f = diziFilm.film;
    if (!diziFilm.etkin || !f || f.durum !== 'onay_bekliyor' || diziFilm.kararda) return;
    const no = f.bekleyen_sahne;
    const govde = { film_id: diziFilm.id, action: eylem, sahne: no };
    if (eylem === 'retry') {
      // İstem değiştiyse yeni istemle, değişmediyse yeni tohumla çekilir
      const x = diziFilmSahnesi(no - 1);
      const istem = ((diziSahne(no - 1) || {}).prompt || '').trim();
      govde.prompt = x && x.istem !== undefined && String(x.istem).trim() === istem ? '' : istem;
      govde.seed = Math.floor(Math.random() * 2147483647);
    }
    if (eylem === 'stitch') {
      const kalan = f.toplam_sahne - no;
      const evet = await vtOnay({
        baslik: 'Bölüm burada bitsin mi?',
        metin: `${no > 1 ? `Onaylanan ${no} sahne birleştirilir` : 'Bölüm yalnız bu sahneden oluşur'}, kalan ${kalan} sahne çekilmez.`,
        onayMetni: 'Bölümü bitir',
      });
      if (!evet) return;
    }
    diziFilm.kararda = diziOnayAni(f);
    diziEkraniYaz();
    try {
      await diziKaydet().catch(() => {});
      await filmIste('/api/film/action', govde);
      diziCalisan.takip = true;
      const an = diziFilm.kararda;
      setTimeout(() => { if (diziFilm.kararda === an) { diziFilm.kararda = ''; diziEkraniYaz(); } }, 8000);
    } catch (e) {
      diziFilm.kararda = '';
      vtBildir(e.message, 'dikkat');
    }
    await diziYokla();
    diziEkraniYaz();
  }

  function diziOnayAyaginiYaz() {
    const f = diziFilm.film;
    const acik = !diziMasa.ayar && !diziMasa.kayit && diziMasa.sag === 'sahne' && diziFilm.etkin && !!f && f.durum === 'onay_bekliyor' && f.bekleyen_sahne === diziMasa.sahne + 1;
    diziGoster('diziOnayAyagi', acik);
    if (!acik) return;
    const son = f.bekleyen_sahne >= f.toplam_sahne;
    diziMetin('btnDiziOnaylaYazi', son ? 'Onayla ve birleştir' : 'Onayla');
    diziGoster('btnDiziBuradaBitir', !son);
    ['btnDiziOnayla', 'btnDiziYenidenCek', 'btnDiziBuradaBitir'].forEach(k => diziKapali(k, !!diziFilm.kararda));
  }

  function initDiziAkisi() {
    diziDinle('btnSeriesRenderEpisode', 'click', () => diziBolumuUret(false));
    diziDinle('btnSeriesResumeEpisode', 'click', () => diziBolumuUret(true));
    diziDinle('btnDiziDurdur', 'click', diziDurdur);
    diziDinle('btnDiziYenidenDene', 'click', () => diziBolumuUret(diziSolEylem() === 'devam'));
    diziDinle('btnDiziOnayla', 'click', () => diziKararVer('approve'));
    diziDinle('btnDiziYenidenCek', 'click', () => diziKararVer('retry'));
    diziDinle('btnDiziBuradaBitir', 'click', () => diziKararVer('stitch'));
    diziDinle('chkSeriesSingleProcess', 'change', () => { diziUretimAyariniSakla(); diziPlaniIste(); diziEkraniYaz(); });
    diziDinle('chkSeriesApprovalMode', 'change', diziUretimAyariniSakla);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) { diziYokla(); diziSesYokla(); } });
    document.addEventListener('vt:alan', (e) => {
      if (e.detail.alan === 'film' && diziCalisan.id) filmSureniBul();      // Film alanı "başka film çekiliyor" desin
      if (e.detail.alan !== 'dizi') return;
      if (diziCalisan.id) diziYokla(); else if (diziMasa.yuklendi && diziSeri()) diziTazele().then(diziFilmiAl);
      diziEkraniYaz();
    });
  }
