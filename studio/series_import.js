// VideoTurko Studio: Mini dizi, "Senaryo yapıştır"
// Başka bir yapay zekânın verdiği metni bölümün sahnelerine çevirir: JSON (kod bloğu içinde ya da açıklamanın ortasında)
// ya da "Sahne 1: ..." diye yazılmış düz metin (js/23_film_ayristir.js). Dizi yoksa yeni dizi eklenir.

(() => {
  'use strict';

  const GECISLER = { metin: 'metin', zincir: 'zincir', kesme: 'kesme', erime: 'erime', chain: 'zincir', continue: 'zincir', devam: 'zincir', cut: 'kesme', hero: 'kesme', text: 'metin', t2v: 'metin', fade: 'erime', dissolve: 'erime' };
  const KAMERALAR = ['auto', 'dolly_in', 'tracking', 'pan', 'static', 'handheld', 'orbit'];
  const KAYIT_TURLERI = ['character', 'location', 'prop'];
  const OKUNAMADI = 'Metin okunamadı. Kopyalarken bir bölümü eksik kalmış olabilir.';

  const metinAl = (o, ...adlar) => { const a = adlar.find(x => o[x] !== undefined && o[x] !== null && o[x] !== ''); return a ? String(o[a]).trim() : ''; };
  const secenekAl = (deger, liste) => { const v = String(deger || '').trim().toLowerCase(); return liste.includes(v) ? v : ''; };
  const secenekler = (ad) => DIZI_SECENEKLERI[ad].map(x => x[0]);

  // =========================================================================
  // AYRIŞTIRMA
  // =========================================================================
  function jsonBul(metin) {
    const adaylar = [metin];
    const kod = metin.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (kod) adaylar.unshift(kod[1]);
    const bas = metin.search(/[{[]/);
    const son = Math.max(metin.lastIndexOf('}'), metin.lastIndexOf(']'));
    if (bas !== -1 && son > bas) adaylar.push(metin.slice(bas, son + 1));
    for (const a of adaylar) {
      try { const v = JSON.parse(a.trim()); if (v && typeof v === 'object') return v; } catch (e) { /* sıradaki aday denenir */ }
    }
    return null;
  }

  // Kare sayısı motorun kabul ettiği en yakın değere (17k + 5) iner; 15 ve altı saniye sayılır
  function kareSayisi(ham, sinir) {
    let n = Number(ham);
    if (!Number.isFinite(n) || n <= 0) return sinir;
    if (n <= 15) n = Math.round(n * 24);
    return FRAME_SEQUENCE.filter(k => k <= sinir).reduce((en, k) => (Math.abs(k - n) < Math.abs(en - n) ? k : en));
  }

  function sahneKur(ham, i) {
    const s = ham && typeof ham === 'object' ? ham : {};
    const ilk = metinAl(s, 'hero_prompt', 'ilk_kare_istem', 'start_frame_prompt');
    const son = metinAl(s, 'end_prompt', 'son_kare_istem', 'last_frame_prompt');
    const gecis = GECISLER[metinAl(s, 'baglanti', 'link', 'transition').toLowerCase()] || (i === 0 ? 'kesme' : 'zincir');
    const ad = metinAl(s, 'name', 'ad', 'title') || `Sahne ${i + 1}`;
    let anlatim = s.anlatim_tr;
    if (typeof anlatim === 'string') anlatim = { ozet: anlatim.trim(), dilimler: [], sesler: '' };
    else if (!anlatim || typeof anlatim !== 'object') anlatim = { ozet: metinAl(s, 'ozet', 'summary_tr', 'description_tr') || ad, dilimler: [], sesler: metinAl(s, 'sesler', 'audio') };
    const sonKareli = !!(s.use_flf || son);
    return {
      scene_no: i + 1,
      name: ad.slice(0, 80),
      baglanti: gecis,
      transition_note_tr: metinAl(s, 'transition_note_tr', 'gecis_notu').slice(0, 400),
      frames: kareSayisi([s.frames, s.kare, s.duration, s.sure].find(x => x !== undefined && x !== null), gecis === 'zincir' || ilk || sonKareli ? 192 : 209),
      camera_move: secenekAl(s.camera_move || s.kamera || s.camera, KAMERALAR) || 'auto',
      use_flf: sonKareli,
      cast_ids: Array.isArray(s.cast_ids) ? s.cast_ids.map(String).filter(Boolean).slice(0, 8) : [],
      hero_prompt: ilk.slice(0, 4000),
      hero_image: '',
      end_prompt: son.slice(0, 4000),
      end_image: '',
      prompt: metinAl(s, 'prompt', 'istem', 'video_prompt').slice(0, 10000),
      anlatim_tr: anlatim,
    };
  }

  function kadroAl(liste) {
    if (!Array.isArray(liste)) return [];
    return liste.filter(k => k && typeof k === 'object' && metinAl(k, 'name')).slice(0, 12).map(k => ({
      id: metinAl(k, 'id', 'asset_id').toLowerCase().replace(/[^a-z0-9_]/g, '').slice(0, 48),
      kind: secenekAl(k.kind, KAYIT_TURLERI) || 'character',
      name: metinAl(k, 'name').slice(0, 80),
      description_tr: metinAl(k, 'description_tr').slice(0, 400),
      identity_en: metinAl(k, 'identity_en', 'description_tr', 'name').slice(0, 800),
    }));
  }

  // { hata } ya da { sahneler, kadro, diziAdi, konu, stil, bicim, baslikKarti, bolumAdi, ozet }
  function senaryoyuOku(ham) {
    const metin = String(ham || '').trim();
    const veri = jsonBul(metin);
    if (!veri) {
      if (/"\s*(scenes|sahneler|clips|klipler|prompt|istem)\s*"\s*:/.test(metin)) return { hata: OKUNAMADI };      // yarım kopyalanmış JSON
      const f = filmSenaryoAyristir(metin);
      if (!f.sahneler.length) return { hata: OKUNAMADI };
      const sahneler = f.sahneler.map((s, i) => sahneKur({ ...s, baglanti: i === 0 ? 'kesme' : s.baglanti }, i));
      return bosIstemDenetle({ sahneler, kadro: [], diziAdi: f.baslik, konu: f.aciklama, stil: '', bicim: f.boy > f.en ? 'portrait' : '', baslikKarti: null, bolumAdi: f.baslik, ozet: f.aciklama });
    }
    const d = Array.isArray(veri) ? {} : veri;
    const bolum = (Array.isArray(d.episodes) && d.episodes[0]) || {};
    const liste = Array.isArray(veri) ? veri : [d.scenes, d.sahneler, d.clips, d.klipler, bolum.scenes, bolum.sahneler, bolum.clips].find(x => Array.isArray(x) && x.length);
    if (!liste || !liste.length) return { hata: OKUNAMADI };
    const diziAdi = metinAl(d, 'title', 'baslik');
    const konu = metinAl(d, 'logline', 'ozet');
    return bosIstemDenetle({
      sahneler: liste.map(sahneKur),
      kadro: kadroAl(d.cast),
      diziAdi,
      konu,
      stil: secenekAl(d.visual_style || d.stil, secenekler('stil')),
      bicim: secenekAl(d.aspect, secenekler('bicim')),
      baslikKarti: typeof d.include_title_card === 'boolean' ? d.include_title_card : null,
      bolumAdi: metinAl(d, 'episode_title', 'bolum_baslik') || diziAdi || metinAl(bolum, 'title'),
      ozet: metinAl(d, 'premise_tr', 'hikaye') || konu || metinAl(bolum, 'premise_tr'),
    });
  }

  function bosIstemDenetle(x) {
    const bos = x.sahneler.findIndex(s => !s.prompt);
    return bos === -1 ? x : { hata: `Sahne ${bos + 1} istemi boş.` };
  }

  // =========================================================================
  // PENCERE
  // =========================================================================
  const kip = () => (diziEl('seriesJsonImportMode') || {}).value || 'replace';
  const metinAlani = () => diziEl('seriesJsonPasteInput');

  function kipiYaz(deger) {
    const gizli = diziEl('seriesJsonImportMode');
    if (gizli && deger) gizli.value = deger;
    document.querySelectorAll('#seriesJsonModeBolutlu button').forEach(b => b.setAttribute('aria-pressed', String(b.value === kip())));
    diziGoster('seriesJsonYeri', diziSahneler().length > 0);
  }

  function onizle() {
    const kutu = diziEl('seriesJsonPreview');
    const ham = (metinAlani() || {}).value || '';
    const bos = !ham.trim();
    filmGoster(kutu, !bos);
    const x = bos ? null : senaryoyuOku(ham);
    diziKapali('btnConfirmSeriesJsonImport', !x || !!x.hata || !!diziMasa.istek);
    if (bos || !kutu) return;
    if (x.hata) { filmYaz(kutu, `<div class="uyari">${ikon('uyari')}<div>${vtKacis(x.hata)}</div></div>`); return; }
    const gecis = { metin: 'Kesme (ilk karesiz)', zincir: 'Zincir', kesme: 'Kesme', erime: 'Erime' };
    filmYaz(kutu, `<p class="dizi-onizleme-ozet">${x.sahneler.length} sahne bulundu, ${vtSayi(diziToplamSn(x.sahneler))} sn.${x.kadro.length ? ` Kadroya ${x.kadro.length} kayıt eklenir.` : ''}</p>
      <ol>${x.sahneler.map((s, i) => `<li><span>${i + 1}</span><span>${vtKacis(s.name)}</span><span>${i ? `${gecis[s.baglanti]}, ` : ''}${vtSayi(diziSn(s))} sn</span></li>`).join('')}</ol>`);
  }

  function pencere(acik) {
    diziPencere('seriesJsonImportModal', acik, 'seriesJsonPasteInput');
    if (!acik) return;
    kipiYaz();
    onizle();
  }

  // Kadro kayıtları tek tek eklenir; biri eklenemezse senaryo yine alınır
  async function kadroyuEkle(seriId, kadro) {
    const esler = new Map();
    let eklenemeyen = 0;
    for (const k of kadro) {
      const govde = { series_id: seriId, kind: k.kind, name: k.name, description_tr: k.description_tr, identity_en: k.identity_en };
      if (/^(?:char|loc|prop)_[a-z0-9_]+$/.test(k.id)) govde.asset_id = k.id;
      const onceki = new Set((diziMasa.liste.find(s => s.series_id === seriId) || { cast: [] }).cast.map(c => c.id));
      try {
        const data = await filmIste('/api/series/cast', govde);
        diziYerineKoy(data.series);
        const yeni = (data.series.cast || []).find(c => (k.id && c.id === k.id) || (!onceki.has(c.id) && c.name === k.name)) || (data.series.cast || []).find(c => c.name === k.name);
        if (yeni) { if (k.id) esler.set(k.id, yeni.id); esler.set(k.name.toLowerCase(), yeni.id); }
      } catch (e) {
        eklenemeyen += 1;
      }
    }
    return { esler, eklenemeyen };
  }

  async function sahneleriAl() {
    const x = senaryoyuOku((metinAlani() || {}).value);
    if (x.hata) { onizle(); return; }
    const yerine = kip() === 'replace' || !diziSahneler().length;
    const oncekiler = diziBolum() ? { title: diziBolum().title, premise_tr: diziBolum().premise_tr, scenes: diziSahneler() } : null;
    const sonuc = await diziIstek('ice', async () => {
      let seri = diziSeri();
      if (!seri) {
        seri = (await filmIste('/api/series/create', {
          title: x.diziAdi || 'Yeni dizi', logline: x.konu, visual_style: x.stil || 'zero_fx', aspect: x.bicim || 'landscape',
          storyboard_engine: 'z_image_turbo', include_title_card: x.baslikKarti !== null ? x.baslikKarti : true,
        })).series;
        diziYerineKoy(seri);
        Object.assign(diziMasa, { id: seri.series_id, bolumNo: 1, sahne: 0 });
      }
      const bolum = diziBolum() || { episode_no: 1, scenes: [] };
      const { esler, eklenemeyen } = await kadroyuEkle(seri.series_id, x.kadro);
      const yeniler = x.sahneler.map(s => ({ ...s, cast_ids: s.cast_ids.map(id => esler.get(id) || esler.get(id.toLowerCase()) || id) }));
      const govde = {
        series_id: seri.series_id,
        episode_no: bolum.episode_no || 1,
        episode_title: (yerine && x.bolumAdi) || bolum.title || `Bölüm ${bolum.episode_no || 1}`,
        premise_tr: (yerine && x.ozet) || bolum.premise_tr || '',
        scenes: (yerine ? yeniler : [...(bolum.scenes || []), ...yeniler]).map((s, i) => ({ ...s, scene_no: i + 1 })),
      };
      if (x.bicim) govde.aspect = x.bicim;
      if (x.stil) govde.visual_style = x.stil;
      if (x.baslikKarti !== null) govde.include_title_card = x.baslikKarti;
      diziYerineKoy((await filmIste('/api/series/update', govde)).series);
      return { no: govde.episode_no, ilk: yerine ? 0 : (bolum.scenes || []).length, eklenemeyen };
    }, { hata: (e) => filmYaz(diziEl('seriesJsonPreview'), `<div class="uyari">${ikon('uyari')}<div>${vtKacis(diziHataMetni(e))}</div></div>`) });
    if (!sonuc) return;
    metinAlani().value = '';
    pencere(false);
    diziBolumuAc(sonuc.no, { sahne: sonuc.ilk, sag: 'sahne' });
    const geri = yerine && oncekiler && oncekiler.scenes.length ? { eylem: { metin: 'Geri al', calistir: () => geriAl(sonuc.no, oncekiler) }, sure: 12000 } : {};
    vtBildir(`${x.sahneler.length} sahne alındı.${sonuc.eklenemeyen ? ` Kadrodan ${sonuc.eklenemeyen} kayıt eklenemedi, elle ekleyin.` : ''}`, sonuc.eklenemeyen ? 'dikkat' : 'hazir', geri);
  }

  function geriAl(no, onceki) {
    const b = diziBolumler().find(y => Number(y.episode_no) === Number(no));
    if (!b) return;
    Object.assign(b, onceki);
    diziDegisti(no);
    diziBolumuAc(no, { sag: 'sahne' });
  }

  function dosyaAl(dosya) {
    if (!dosya) return;
    const o = new FileReader();
    o.onload = () => { metinAlani().value = String(o.result || ''); onizle(); };
    o.onerror = () => vtBildir('Dosya okunamadı.', 'dikkat');
    o.readAsText(dosya, 'utf-8');
  }

  window.vtSeriesImport = { oku: senaryoyuOku };

  document.addEventListener('DOMContentLoaded', () => {
    ['btnSeriesImportJson', 'btnSeriesImportJsonBos', 'btnSeriesImportJsonEmpty'].forEach(k => diziDinle(k, 'click', () => pencere(true)));
    ['btnCloseSeriesJsonModal', 'btnCancelSeriesJsonModal'].forEach(k => diziDinle(k, 'click', () => pencere(false)));
    diziDinle('seriesJsonPasteInput', 'input', onizle);
    diziDinle('btnConfirmSeriesJsonImport', 'click', sahneleriAl);
    diziDinle('seriesJsonModeBolutlu', 'click', (e) => { const b = e.target.closest('button'); if (b) kipiYaz(b.value); });
    const dosya = diziEl('seriesJsonFileInput');
    diziDinle('btnSeriesJsonDosya', 'click', () => dosya && dosya.click());
    diziDinle(dosya, 'change', () => { dosyaAl(dosya.files && dosya.files[0]); dosya.value = ''; });
  });
})();
