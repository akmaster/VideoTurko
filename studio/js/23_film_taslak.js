// VideoTurko Studio: 23b. Film taslağı (sahneler, ayarlar, saklama, üretim planı)
// Taslak state.autoFilmScenes dizisidir: { id, name, frames, baglanti, prompt, film_no, tohumKip, seed, ilk_kare }.
// filmMasa.id taslağın bağlı olduğu filmdir; sahnenin film_no alanı o filmdeki sırasıdır (yoksa henüz çekilmemiştir).

  const FILM_SAHNE_SINIRI = 20;
  const FILM_FPS = 24;               // sahne süresi hep 24 kareden hesaplanır; 30 ve 60 fps ara kare ekler, süreyi değiştirmez
  const FILM_ERIME_SN = 0.75;

  const filmMasa = {
    id: null,
    film: null,          // /api/film/status yanıtındaki film
    etkin: false,        // bu film şu an çekiliyor (onay beklerken de true)
    cekimler: null,      // /api/film/takes yanıtı: sahnelerin çekimleri, sürümler, filmin ayarları
    plan: null,          // { imza, sahneler, hazir_sayisi, cekilecek_sayisi, toplam_tahmini_sn }
    secili: 0,
    izle: 'sahne',       // 'sahne' | 'film'
    izlenenCekim: null,  // çekim numarası; null ise filmdeki çekim
    izlenenSurum: null,  // sürüm numarası; null ise şimdiki film
    sekme: 'sahne',      // sağ bölme: 'sahne' | 'ayar'
    kapsam: 'yalniz',
    istek: false,        // başlat, durdur, onayla gibi bir istek yolda
  };

  const FILM_AYAR_ILK = { ad: '', en: 640, boy: 384, fps: 24, tohum: null, onay: false, ses: true, onbellek: true, tekAsama: true };
  const filmAyar = { ...FILM_AYAR_ILK };

  const filmSahneleri = () => state.autoFilmScenes;
  const filmSeciliSahne = () => state.autoFilmScenes[filmMasa.secili] || null;
  const filmSn = (sahne) => sahne.frames / FILM_FPS;
  const filmToplamSn = () => state.autoFilmScenes.reduce((t, s) => t + filmSn(s), 0);
  const filmAdi = () => filmAyar.ad.trim() || 'Adsız film';

  // =========================================================================
  // 23b.1 SAKLAMA (tarayıcıda; sayfa yenilenince taslak ve filme bağı geri gelir)
  // =========================================================================
  function filmKaydet() {
    try {
      localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes));
      localStorage.setItem('vt_film_masasi', JSON.stringify({ ...filmAyar, film_id: filmMasa.id, secili: filmMasa.secili }));
      if (el.autoFilmCharacterNote) localStorage.setItem('vt_auto_film_char_note', el.autoFilmCharacterNote.value || '');
    } catch (e) { /* tarayıcı saklamaya izin vermiyorsa taslak sayfa açık kaldıkça durur */ }
  }

  function filmOku(anahtar) {
    try { return JSON.parse(localStorage.getItem(anahtar) || 'null'); } catch (e) { return null; }
  }

  function filmTaslagiYukle() {
    const sahneler = filmOku('vt_auto_film_scenes');
    const kayit = filmOku('vt_film_masasi') || {};
    // Eski sürüm boş masada iki boş sahne tutardı; onlar taslak sayılmaz
    const dolu = Array.isArray(sahneler) && (kayit.film_id !== undefined || sahneler.some(s => s && String(s.prompt || '').trim()));
    state.autoFilmScenes = dolu ? sahneler.slice(0, FILM_SAHNE_SINIRI).map((s, i) => {
      const t = filmSahneKur(s, i);
      ['film_no', 'tohumKip', 'seed', 'ilk_kare', 'geri'].forEach(k => { if (s && s[k] !== undefined) t[k] = s[k]; });
      return t;
    }) : [];
    Object.keys(FILM_AYAR_ILK).forEach(k => { if (typeof kayit[k] === typeof FILM_AYAR_ILK[k] || (k === 'tohum' && kayit[k])) filmAyar[k] = kayit[k]; });
    filmMasa.id = typeof kayit.film_id === 'string' ? kayit.film_id : null;
    filmMasa.secili = Math.min(Math.max(0, parseInt(kayit.secili, 10) || 0), Math.max(0, state.autoFilmScenes.length - 1));
    try {
      const not = localStorage.getItem('vt_auto_film_char_note');
      if (not && el.autoFilmCharacterNote) el.autoFilmCharacterNote.value = not;
    } catch (e) { /* yok sayılır */ }
  }

  // Taslağın kopyası: başka film açılınca "Önceki taslağa dön" bunu geri koyar
  function filmTaslagiAl() {
    return {
      sahneler: JSON.parse(JSON.stringify(state.autoFilmScenes)),
      ayar: { ...filmAyar },
      not: el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value : '',
      id: filmMasa.id,
      secili: filmMasa.secili,
    };
  }

  function filmTaslagiKoy(t) {
    state.autoFilmScenes = t.sahneler;
    Object.assign(filmAyar, FILM_AYAR_ILK, t.ayar);
    if (el.autoFilmCharacterNote && t.not !== undefined) el.autoFilmCharacterNote.value = t.not;
    filmMasa.secili = Math.min(t.secili || 0, Math.max(0, t.sahneler.length - 1));
    filmBagla(t.id || null);
  }

  // Ekrandaki filmi değiştirir; yanıtlar gelene kadar eski filmin bilgisi gösterilmez
  function filmBagla(id) {
    Object.assign(filmMasa, { id, film: null, etkin: false, cekimler: null, plan: null, izle: 'sahne', izlenenCekim: null, izlenenSurum: null, kapsam: 'yalniz' });
    filmIslenmisiBirak();
    if (!id) state.autoFilmScenes.forEach(s => { delete s.film_no; });
    filmKaydet();
  }

  // =========================================================================
  // 23b.2 SAHNENİN FİLMDEKİ HÂLİ
  // =========================================================================
  const filmBagliMi = () => !!(filmMasa.id && filmMasa.film);

  function filmdekiSahne(i) {
    const s = state.autoFilmScenes[i];
    const liste = filmMasa.film && filmMasa.film.sahneler;
    return (s && s.film_no && liste && liste.find(x => x.sahne === s.film_no)) || null;
  }

  function filmdekiCekimler(i) {
    const s = state.autoFilmScenes[i];
    const liste = filmMasa.cekimler && filmMasa.cekimler.sahneler;
    return (s && s.film_no && liste && liste.find(x => x.sahne === s.film_no)) || null;
  }

  // Filmin bu sahne için kullandığı istem: etkin çekiminki, çekim yoksa senaryodaki. Film okunmadıysa null.
  function filmdekiIstem(i) {
    const t = filmdekiCekimler(i);
    return t ? String(t.istem || '') : null;
  }

  function filmIstemDegisti(i) {
    const eski = filmdekiIstem(i);
    return eski !== null && eski.trim() !== state.autoFilmScenes[i].prompt.trim();
  }

  const filmIlkKaresi = (s) => (s.ilk_kare && s.ilk_kare.path && s.baglanti !== 'zincir' ? s.ilk_kare.path : '');

  // "/media/girdi/a%20b.png?v=1" -> "girdi/a b.png": sunucunun çekim listesinde yazdığı biçim
  function filmKareYolu(adres) {
    const yol = String(adres || '').split('?')[0].replace(/^\/media\//, '');
    try { return decodeURIComponent(yol); } catch (e) { return yol; }
  }

  // Yeniden çekmenin gideremeyeceği farklar: süre, geçiş, sıra, ilk kare. Bunlar için film yeniden üretilir.
  function filmSahneYapisiDegisti(i) {
    const s = state.autoFilmScenes[i];
    const f = filmdekiSahne(i);
    const t = filmdekiCekimler(i);
    if (!f || s.film_no !== i + 1) return true;
    const gecis = i > 0 && f.baglanti !== s.baglanti;      // ilk sahnenin geçişi yoktur; dizi filmlerinde 'kesme' yazar
    return f.kare !== s.frames || gecis || (!!t && filmIlkKaresi(s) !== String(t.ilk_kare || ''));
  }

  // Çekimi olan sahnede tohum "Yeniden çek" içindir; çekilmemiş sahnede filmin kendisini değiştirir
  function filmBekleyenTohumDegisti(i) {
    const s = state.autoFilmScenes[i];
    const f = filmdekiSahne(i);
    const elle = s.tohumKip === 'elle' ? filmTohumOku(s.seed) : null;
    return elle !== null && !!f && !f.cekim_sayisi && elle !== f.tohum;
  }

  function filmBoyutuDegisti() {
    const a = filmMasa.cekimler && filmMasa.cekimler.ayarlar;
    return !!a && (a.genislik !== filmAyar.en || a.yukseklik !== filmAyar.boy || a.fps !== filmAyar.fps);
  }

  // Taslak filmden öyle ayrıldı ki "Filmi üret" gerekiyor: yapı değişti ya da birden çok sahnenin istemi değişti
  function filmUretimGerekli() {
    const s = state.autoFilmScenes;
    if (!s.length || filmMasa.etkin) return false;
    if (!filmMasa.id) return true;
    if (!filmBagliMi() || !Array.isArray(filmMasa.film.sahneler)) return false;
    if (s.length !== filmMasa.film.sahneler.length || filmBoyutuDegisti()) return true;
    if (s.some((_, i) => filmSahneYapisiDegisti(i))) return true;
    if (s.some((_, i) => filmBekleyenTohumDegisti(i))) return true;
    if (filmMasa.film.durum === 'tamamlandi' && filmMasa.film.sahneler.some(x => !x.cekim_sayisi)) return true;   // "Filmi burada bitir"
    const istemi = s.filter((_, i) => filmIstemDegisti(i)).length;
    return istemi > 1 || (istemi === 1 && s.some((x, i) => filmIstemDegisti(i) && !filmdekiSahne(i).cekim_sayisi));
  }

  function filmPlanSatiri(i) {
    const p = filmMasa.plan;
    return (p && p.sahneler && p.imza === filmPlanImzasi() && p.sahneler[i]) || null;
  }

  // Plakanın durumu: filmdeki hâl; film yeniden üretilecekse plandaki hâl
  function filmSahneDurumu(i) {
    const f = filmdekiSahne(i);
    if (filmMasa.etkin || !filmUretimGerekli()) return f ? f.durum : 'sirada';
    const p = filmPlanSatiri(i);
    if (p) return p.hazir ? 'hazir' : 'sirada';
    return f && !filmSahneYapisiDegisti(i) && !filmIstemDegisti(i) ? f.durum : 'sirada';
  }

  // Film sürerken sahneler değişmez; yalnız onay bekleyen sahnenin istemi ve tohumu açıktır
  const filmKilitli = () => filmMasa.etkin;
  const filmOnaydaMi = (i) => filmMasa.etkin && !!filmMasa.film && filmMasa.film.durum === 'onay_bekliyor'
    && !!state.autoFilmScenes[i] && state.autoFilmScenes[i].film_no === filmMasa.film.bekleyen_sahne;

  const filmHazirSayisi = () => ((filmMasa.film && filmMasa.film.sahneler) || []).filter(x => x.durum === 'hazir').length;

  // =========================================================================
  // 23b.3 ÜRETİM İSTEĞİ VE PLAN
  // =========================================================================
  // İlk üretimde tohum rastgeledir; sonrakilerde filmin tohumları yazılır ki değişmeyen sahneler hazır bulunsun
  function filmGovdesi() {
    const film = filmMasa.film;
    const filmTohumu = filmAyar.tohum !== null ? filmAyar.tohum : (film && film.tohum >= 0 && film.tohum !== null && film.tohum !== undefined ? film.tohum : -1);
    return {
      title: filmAdi(),
      single_process: filmAyar.tekAsama,
      approval_mode: filmAyar.onay,
      width: filmAyar.en,
      height: filmAyar.boy,
      fps: filmAyar.fps,
      seed: filmTohumu,
      onbellek: filmAyar.onbellek,
      ses_esitle: filmAyar.ses,
      scenes: state.autoFilmScenes.map((s, i) => {
        const f = filmdekiSahne(i);
        const satir = { name: s.name, prompt: s.prompt.trim(), frames: s.frames, baglanti: i === 0 ? 'metin' : s.baglanti };
        const elle = s.tohumKip === 'elle' ? filmTohumOku(s.seed) : null;
        const tohum = elle !== null ? elle : (f && f.cekim_sayisi ? f.tohum : null);
        if (tohum !== null && tohum !== undefined) satir.seed = tohum;
        if (filmIlkKaresi(s)) satir.init_img = filmIlkKaresi(s);
        return satir;
      }),
    };
  }

  function filmPlanImzasi() {
    const g = filmGovdesi();
    delete g.title;
    delete g.approval_mode;
    g.scenes.forEach(s => { delete s.name; });
    return JSON.stringify(g);
  }

  let filmPlanBekle = null;
  let filmPlanIstegi = 0;

  // Taslak değişince çağrılır; yazarken her tuşta değil, durunca sorar
  function filmPlaniIste() {
    clearTimeout(filmPlanBekle);
    if (!filmUretimGerekli() || state.autoFilmScenes.some(s => !s.prompt.trim())) return;
    if (filmMasa.plan && filmMasa.plan.imza === filmPlanImzasi()) return;
    filmPlanBekle = setTimeout(filmPlaniAl, 450);
  }

  async function filmPlaniAl() {
    const imza = filmPlanImzasi();
    const istek = ++filmPlanIstegi;
    try {
      const data = await filmIste('/api/film/plan', { ...filmGovdesi(), film_id: filmMasa.id || undefined });
      if (istek !== filmPlanIstegi || imza !== filmPlanImzasi()) return;
      filmMasa.plan = { ...data, imza, hata: '' };
    } catch (e) {
      if (istek !== filmPlanIstegi) return;
      filmMasa.plan = { imza, hata: e.kod === 400 ? e.message : '' };
    }
    filmEkraniYaz();
  }

  // "2 sahne hazır, 4 sahne çekilecek, yaklaşık 19 dk"
  function filmPlanCumlesi() {
    const s = state.autoFilmScenes;
    const bos = s.map((x, i) => (x.prompt.trim() ? 0 : i + 1)).filter(Boolean);
    if (bos.length) return bos.length === 1 ? `Sahne ${bos[0]} istemi boş.` : `${bos.length} sahnenin istemi boş.`;
    const p = filmMasa.plan;
    if (!p || p.imza !== filmPlanImzasi()) return `${s.length} sahne, ${vtSayac(filmToplamSn())}`;
    if (p.hata) return p.hata;
    if (!Array.isArray(p.sahneler)) return `${s.length} sahne, ${vtSayac(filmToplamSn())}`;
    if (!p.cekilecek_sayisi) return 'Bütün sahneler hazır, yalnız birleştirilecek';
    const sure = p.toplam_tahmini_sn ? vtSureMetni(p.toplam_tahmini_sn) : '';
    return [p.hazir_sayisi ? `${p.hazir_sayisi} sahne hazır` : '', `${p.cekilecek_sayisi} sahne çekilecek`, sure].filter(Boolean).join(', ');
  }

  // =========================================================================
  // 23b.4 SAHNE İŞLEMLERİ
  // =========================================================================
  // Karttaki en uzun süre: ilk kareyle başlayan sahnede (zincir, görselli) daha kısadır
  function filmKareSiniri(s) {
    const c = state.frameCaps || {};
    return s.baglanti === 'zincir' || filmIlkKaresi(s) ? (c.init || 192) : (c.t2v || 209);
  }

  const filmUygunKareler = (s) => FRAME_SEQUENCE.filter(k => k <= filmKareSiniri(s));

  function filmKareyiSinirla(s) {
    const uygun = filmUygunKareler(s);
    if (s.frames > uygun[uygun.length - 1]) s.frames = uygun[uygun.length - 1];
  }

  // Sıra değişince: ilk sahne hep metinden başlar; eski ilk sahne araya giderse kesmeyle başlar (görüntüsü aynı kalır)
  function filmSirayiDuzelt() {
    state.autoFilmScenes.forEach((s, i) => {
      if (i === 0) s.baglanti = 'metin';
      else if (s.baglanti === 'metin') s.baglanti = 'kesme';
      filmKareyiSinirla(s);
    });
  }

  function filmSinirdaMi() {
    if (state.autoFilmScenes.length < FILM_SAHNE_SINIRI) return false;
    vtBildir(`Bir filmde en çok ${FILM_SAHNE_SINIRI} sahne olur.`, 'dikkat');
    return true;
  }

  // Yeni sahne verilen yerin altına, yer verilmezse sona gelir
  function filmSahneEkle(altina = state.autoFilmScenes.length - 1) {
    if (filmKilitli() || filmSinirdaMi()) return;
    const yer = altina + 1;
    const s = filmSahneKur({ baglanti: 'zincir' }, yer);
    s.name = filmBosAd();
    filmKareyiSinirla(s);
    state.autoFilmScenes.splice(yer, 0, s);
    filmSirayiDuzelt();
    filmSahneSec(yer);
    if (el.filmSahneIstem) el.filmSahneIstem.focus();
  }

  function filmBosAd() {
    const adlar = new Set(state.autoFilmScenes.map(s => s.name));
    for (let n = state.autoFilmScenes.length + 1; ; n += 1) if (!adlar.has(`Sahne ${n}`)) return `Sahne ${n}`;
  }

  function filmSahneCikar(i) {
    const s = state.autoFilmScenes[i];
    if (!s || filmKilitli()) return;
    const onceki = JSON.parse(JSON.stringify(state.autoFilmScenes));
    state.autoFilmScenes.splice(i, 1);
    filmSirayiDuzelt();
    filmSahneSec(Math.min(i, state.autoFilmScenes.length - 1));
    vtBildir(`${s.name} çıkarıldı.`, 'bilgi', {
      sure: 9000,
      eylem: { metin: 'Geri al', calistir: () => { state.autoFilmScenes = onceki; filmSahneSec(i); } },
    });
  }

  function filmSahneTasi(i, yere) {
    const liste = state.autoFilmScenes;
    if (filmKilitli() || yere < 0 || yere >= liste.length || i === yere) return;
    const [s] = liste.splice(i, 1);
    liste.splice(yere, 0, s);
    filmSirayiDuzelt();
    filmSahneSec(yere);
  }

  // Geçiş değişince süre de o geçişin varsayılanına gider; kullanıcının seçtiği süre korunur, yalnız sınıra çekilir
  function filmGecisDegistir(i, baglanti) {
    const s = state.autoFilmScenes[i];
    if (!s || i === 0 || filmKilitli() || s.baglanti === baglanti) return;
    if (s.frames === filmVarsayilanKare(s.baglanti)) s.frames = filmVarsayilanKare(baglanti);
    s.baglanti = baglanti;
    filmKareyiSinirla(s);
    filmDegisti();
  }

  // Taslakta her değişiklikten sonra: sakla, ekranı yaz, planı sor
  function filmDegisti() {
    filmKaydet();
    filmEkraniYaz();
    filmPlaniIste();
  }

  // =========================================================================
  // 23b.5 SUNUCU İSTEĞİ
  // =========================================================================
  // Hata: message Türkçe ve gösterilebilir, kod HTTP durumudur (sunucuya ulaşılamadıysa 0)
  async function filmIste(yol, govde) {
    let yanit;
    let data = {};
    try {
      yanit = await fetch(yol, govde ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : undefined);
    } catch (e) {
      throw Object.assign(new Error('Sunucuya ulaşılamıyor. Siyah pencere kapandıysa studio.cmd ile yeniden açın.'), { kod: 0 });
    }
    try { data = await yanit.json(); } catch (e) { data = {}; }
    if (!yanit.ok || data.success === false) {
      throw Object.assign(new Error(data.error || 'İstek işlenemedi. Sayfayı yenileyip yeniden deneyin.'), { kod: yanit.status || 500, veri: data });
    }
    return data;
  }
