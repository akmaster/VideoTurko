// VideoTurko Studio: 30d. Mini dizi masasının sağ bölmesi: sekmeler ve "Sahne" (ilk kare, istemler, süre, geçiş, kadro, son kare)
// "Replikler" bölümü 30_dizi_replik.js'dedir.

  const DIZI_GECISLERI = [['kesme', 'Kesme (ilk kareyle)'], ['metin', 'Kesme (ilk karesiz)'], ['zincir', 'Zincir'], ['erime', 'Erime']];
  const DIZI_BASLANGICLAR = [['kesme', 'İlk kareyle'], ['metin', 'İlk karesiz']];
  const DIZI_GECIS_NOTU = {
    zincir: 'Sahne, öncekinin son karesinden devam eder.',
    kesme: 'Sahne kendi ilk karesinden başlar.',
    metin: 'Sahne yalnız istemden çekilir.',
    erime: 'Önceki sahne silinirken yeni sahne belirir.',
  };

  // =========================================================================
  // 30d.1 SAĞ BÖLME
  // =========================================================================
  function diziSagAcik() {
    if (!diziSeri()) return '';
    if (diziMasa.ayar) return 'ayar';
    if (diziMasa.kayit) return 'kayit';
    return diziMasa.sag === 'bolum' || diziSahneler().length ? diziMasa.sag : 'bolum';
  }

  function diziSagSekmeAc(ad) {
    diziKaydiKapat();
    Object.assign(diziMasa, { sag: ad, ayar: false, sol: 'bolumler' });
    diziEkraniYaz();
  }

  function diziSagiYaz() {
    const acik = diziSagAcik();
    const sekmeli = ['sahne', 'bolum', 'ses'].includes(acik);
    const sahneVar = diziSahneler().length > 0;
    diziGoster('diziSagSekmeler', sekmeli);
    diziGoster('diziSagBaslik', acik === 'ayar' || acik === 'kayit');
    diziGoster('diziSekmeSahne', sahneVar);
    diziGoster('diziSekmeSes', sahneVar);
    diziSekmeleriYaz([['sahne', 'diziSekmeSahne'], ['bolum', 'diziSekmeBolum'], ['ses', 'diziSekmeSes']], acik);
    [['sahne', 'diziPanelSahne'], ['bolum', 'diziPanelBolum'], ['ses', 'diziPanelSes'], ['kayit', 'diziPanelKayit'], ['ayar', 'diziPanelAyar']].forEach(([ad, k]) => diziGoster(k, ad === acik));
    diziGoster('diziKayitAyagi', acik === 'kayit');
    diziMetin('diziSagBaslikMetni', acik === 'ayar' ? 'Dizi ayarları' : (diziMasa.kayit && diziMasa.kayit.id ? 'Kadro kaydı' : 'Kadroya ekle'));
    if (acik === 'sahne') diziSahneyiYaz();
    if (acik === 'bolum') diziBolumuYaz();
    if (acik === 'ses') diziSesPaneliniYaz();
    if (acik === 'kayit') diziKaydiYaz();
    if (acik === 'ayar') diziAyarlariYaz();
    diziOnayAyaginiYaz();
    diziSesAyaginiYaz(acik === 'ses');
  }

  // =========================================================================
  // 30d.2 SEÇİLİ SAHNE
  // =========================================================================
  function diziSahneyiYaz() {
    const i = diziMasa.sahne;
    const s = diziSahne();
    if (!s) return;
    const mesgul = !!diziMasa.istek;
    const n = diziSahneler().length;
    filmYaz(diziEl('diziSahnePlaka'), vtPlaka(i + 1, diziSahneDurumu(i), 'plaka-buyuk'));
    diziDeger('diziSahneAdi', s.name);
    const ac = { ekle: true, one: i > 0, geri: i < n - 1, cikar: true };
    document.querySelectorAll('#diziSahneMenu [data-dizi-sahne-is]').forEach(d => { d.disabled = mesgul || diziFilm.etkin || !ac[d.dataset.diziSahneIs]; });
    const ozet = ((s.anlatim_tr || {}).ozet || '').trim();
    diziMetin('diziSahneOzeti', ozet);
    diziGoster('diziSahneOzeti', !!ozet && ozet !== s.name);
    diziSahneUyarisiYaz(i);
    diziIlkKareyiYaz(i, s, mesgul);
    diziDeger('diziVideoIstemi', s.prompt);
    diziKapali('btnDiziCevir', mesgul);
    diziReplikleriYaz(i, s);
    diziSureyiYaz(s);
    diziGecisiYaz(i, s);
    diziSahnedekileriYaz(s);
    diziSonKareyiYaz(s, mesgul);
  }

  function diziSahneUyarisiYaz(i) {
    const f = diziFilm.film;
    const onayda = diziFilm.etkin && f && f.durum === 'onay_bekliyor' && f.bekleyen_sahne === i + 1;
    const x = diziFilmSahnesi(i);
    const metin = onayda && f.uyari ? f.uyari : (x && x.kapi === 'RED' ? 'Denetimden geçmedi. İzleyip karar verin; beğenmezseniz yeniden çekin.' : '');
    diziGoster('diziSahneUyari', !!metin);
    if (metin) filmYaz(diziEl('diziSahneUyari'), `${ikon('uyari')}<div>${vtKacis(metin)}</div>`);
  }

  function diziIlkKareyiYaz(i, s, mesgul) {
    const zincir = i > 0 && s.baglanti === 'zincir';
    const metin = s.baglanti === 'metin';
    const kare = diziSahneKaresi(i);
    diziKareGorseliYaz('diziIlkKare', kare && kare.url, `Sahne ${i + 1}, ilk kare`);
    const suruyor = diziKare.suren && diziKare.suren.hedef === 'hero' && diziKare.suren.sira === i;
    let not = '';
    if (zincir && !s.hero_url) not = 'Önceki sahnenin son karesi kullanılır.';
    else if (!s.hero_url) not = metin ? 'Bu geçişte ilk kare kullanılmaz.' : 'İlk kare yok.';
    diziMetin('diziIlkKareNotu', not);
    diziGoster('diziIlkKareNotu', !!not);
    diziGoster('btnDiziIlkKareCikar', !!s.hero_url);
    diziKapali('btnDiziIlkKareCikar', mesgul);
    diziGoster('diziIlkKareAlani', !!s.hero_url || (!zincir && !metin));
    diziDeger('diziIlkKareIstemi', s.hero_prompt);
    diziMetin('btnDiziIlkKareUret', suruyor ? 'İlk kare üretiliyor' : (s.hero_url ? 'İlk kareyi yeniden üret' : 'İlk kareyi üret'));
    diziKapali('btnDiziIlkKareUret', mesgul);
  }

  function diziKareGorseliYaz(kimlik, url, ad) {
    const kap = diziEl(kimlik);
    if (!kap) return;
    filmGoster(kap, !!url);
    const img = kap.querySelector('img');
    if (url && img.getAttribute('src') !== url) img.src = url;
    kap.dataset.ad = ad;
  }

  function diziSonKareyiYaz(s, mesgul) {
    diziKareGorseliYaz('diziSonKare', s.end_url && diziGorselAdresi(s.end_url), `Sahne ${diziMasa.sahne + 1}, son kare`);
    diziDeger('diziSonKareIstemi', s.end_prompt);
    diziMetin('diziSonKareDurumu', s.end_url ? 'hazır' : '');
    diziMetin('btnDiziSonKareUret', s.end_url ? 'Son kareyi yeniden üret' : 'Son kareyi üret');
    diziKapali('btnDiziSonKareUret', mesgul);
    diziGoster('btnDiziSonKareCikar', !!s.end_url);
    diziKapali('btnDiziSonKareCikar', mesgul);
  }

  // Sunucu ilk ya da son kareli sahneyi ve zinciri 192 karede keser; karttaki sınır daha küçükse o geçerlidir
  function diziKareSiniri(s) {
    const c = state.frameCaps || {};
    const kareli = s.hero_image || s.end_image || s.baglanti === 'zincir';
    return kareli ? Math.min(192, c.init || 192) : (c.t2v || 209);
  }

  function diziSureyiYaz(s) {
    const k = diziEl('diziSahneSuresi');
    if (!k) return;
    const uygun = FRAME_SEQUENCE.filter(x => x <= diziKareSiniri(s));
    const kare = Math.min(Number(s.frames) || 192, uygun[uygun.length - 1]);
    const sira = uygun.reduce((en, x, i) => (Math.abs(x - kare) < Math.abs(uygun[en] - kare) ? i : en), 0);
    k.max = uygun.length - 1;
    if (Number(k.value) !== sira) k.value = sira;
    k.setAttribute('aria-valuetext', vtSureKare(uygun[sira]));
    k.title = `Bu sahnede en çok ${vtSayi(uygun[uygun.length - 1] / 24)} sn`;
    filmDolu(k, uygun.length > 1 ? (100 * sira) / (uygun.length - 1) : 100);
    filmYaz(diziEl('diziSureYazi'), `<strong>${vtSayi(uygun[sira] / 24)} sn</strong> (${uygun[sira]} kare)`);
  }

  function diziGecisiYaz(i, s) {
    const sec = diziEl('diziGecis');
    if (!sec) return;
    diziMetin('diziGecisBaslik', i ? 'Geçiş' : 'Başlangıç');
    filmYaz(sec, (i ? DIZI_GECISLERI : DIZI_BASLANGICLAR).map(([v, ad]) => `<option value="${v}">${ad}</option>`).join(''));
    // İlk sahnede önceki sahne yoktur: zincir ve erime orada ilk kareli ya da ilk karesiz başlamak demektir
    const deger = i || ['kesme', 'metin'].includes(s.baglanti) ? (s.baglanti || 'kesme') : (s.hero_url ? 'kesme' : 'metin');
    if (sec.value !== deger) sec.value = deger;
    const gecisNotu = (s.transition_note_tr || '').trim();
    // Sunucu, ilk karesi olan sahneyi geçişi ne olursa olsun o kareden başlatır
    const kareli = s.hero_url && { zincir: i > 0 && 'Zincir için', metin: 'Yalnız istemden çekilsin isterseniz' }[deger];
    diziMetin('diziGecisNotu', kareli ? `Kendi ilk karesi olduğu için oradan başlar. ${kareli} ilk kareyi çıkarın.` : [DIZI_GECIS_NOTU[deger], gecisNotu && `Geçiş notu: ${gecisNotu}`].filter(Boolean).join(' '));
  }

  function diziSahnedekileriYaz(s) {
    const kadro = diziKadro();
    diziGoster('diziBolumSahnedekiler', kadro.length > 0);
    const kap = diziEl('diziSahnedekiler');
    if (!kap) return;
    const secili = new Set(s.cast_ids || []);
    filmYaz(kap, kadro.map(k => `<label class="kutu"><input type="checkbox" value="${vtKacis(k.id)}"><span>${vtKacis(k.name)}</span></label>`).join(''));
    kap.querySelectorAll('input').forEach(d => { d.checked = secili.has(d.value); });
  }

  // =========================================================================
  // 30d.3 SAHNE İŞLEMLERİ
  // =========================================================================
  // Sunucu ilk kareyi sahnenin numarasıyla adlandırır (sb_scene_3.png). Numarası değişen sahnenin görseli
  // ayrı bir dosyaya kopyalanır; yoksa yeni üretilen kare eskisinin üstüne yazılıp başka sahnede görünürdü.
  async function diziKareleriAyir(sahneler) {
    for (const [i, s] of sahneler.entries()) {
      for (const [yol, url] of [['hero_image', 'hero_url'], ['end_image', 'end_url']]) {
        const m = /sb_scene_(\d+)(_end)?\.png$/.exec(s[yol] || '');
        if (!m || Number(m[1]) === i + 1) continue;
        const yanit = await fetch(diziGorselAdresi(s[url]));
        if (!yanit.ok) throw new Error('Sahnenin ilk karesi okunamadı, sıra değiştirilmedi.');
        const kopya = await gorselYukle(new File([await yanit.blob()], `dizi_sahne_${i + 1}${m[2] || ''}.png`, { type: 'image/png' }), 'init');
        s[yol] = /^\/media\//.test(kopya.url) ? filmKareYolu(kopya.url) : kopya.yol;
        s[url] = kopya.url.split('?')[0];
      }
    }
  }

  // kur(kopya) yeni listeyi döndürür; seçilecek sahnenin sırası sec ile verilir
  function diziSahneleriDegistir(kur, sec) {
    return diziIstek('sahne', async () => {
      const b = diziBolum();
      const yeni = kur(JSON.parse(JSON.stringify(b.scenes || [])));
      await diziKareleriAyir(yeni);
      yeni.forEach((s, i) => { s.scene_no = i + 1; });
      b.scenes = yeni;
      diziMasa.sahne = Math.max(0, Math.min(sec, yeni.length - 1));
      diziMasa.izle = 'sahne';
      if (!yeni.length) diziMasa.sag = 'bolum';
      diziDegisti(b.episode_no);
      await diziKaydet();
      await diziSesleriAl();
    });
  }

  function diziBosSahne() {
    const adlar = new Set(diziSahneler().map(s => s.name));
    let no = diziSahneler().length + 1;
    while (adlar.has(`Sahne ${no}`)) no += 1;
    return { scene_no: no, name: `Sahne ${no}`, baglanti: 'kesme', transition_note_tr: '', frames: 192, camera_move: 'auto', use_flf: false, cast_ids: [], hero_prompt: '', hero_image: '', hero_url: '', end_prompt: '', end_image: '', end_url: '', prompt: '', anlatim_tr: { ozet: '', dilimler: [], sesler: '' } };
  }

  async function diziSahneEkle(yer = diziSahneler().length) {
    diziMasa.sag = 'sahne';
    await diziSahneleriDegistir(l => { l.splice(yer, 0, diziBosSahne()); return l; }, yer);
    const alan = diziEl('diziIlkKareIstemi');
    if (alan && alan.offsetParent) alan.focus();
  }

  function diziSahneTasi(i, hedef) {
    return diziSahneleriDegistir(l => { l.splice(hedef, 0, l.splice(i, 1)[0]); return l; }, hedef);
  }

  async function diziSahneCikar(i) {
    const s = diziSahne(i);
    const evet = await vtOnay({ baslik: `Sahne ${i + 1} çıkarılsın mı?`, metin: `${s.name || `Sahne ${i + 1}`} sahnesinin istemleri ve replikleri silinir, geri alınamaz. Üretilmiş videoları durur.`, onayMetni: 'Sahneyi çıkar', yikici: true });
    if (evet) await diziSahneleriDegistir(l => { l.splice(i, 1); return l; }, i);
  }

  // =========================================================================
  // 30d.4 OLAYLAR
  // =========================================================================
  // Yazılan her şey önce kayda, bir saniye içinde sunucuya geçer
  function diziSahneAlani(kimlik, olay, yaz) {
    diziDinle(kimlik, olay, (e) => {
      const s = diziSahne();
      if (!s) return;
      yaz(s, e.target);
      diziDegisti();
      if (olay === 'change') diziEkraniYaz();
    });
  }

  function initDiziSahnesi() {
    diziSekmeTuslari([['sahne', 'diziSekmeSahne'], ['bolum', 'diziSekmeBolum'], ['ses', 'diziSekmeSes']], diziSagSekmeAc);
    diziDinle('btnDiziSagKapat', 'click', () => { Object.assign(diziMasa, { ayar: false, sol: 'bolumler' }); diziKaydiKapat(); diziEkraniYaz(); });
    diziSahneAlani('diziSahneAdi', 'input', (s, d) => { s.name = d.value.slice(0, 80); diziBolumleriYaz(); });
    diziSahneAlani('diziIlkKareIstemi', 'input', (s, d) => { s.hero_prompt = d.value; });
    diziSahneAlani('diziVideoIstemi', 'input', (s, d) => { s.prompt = d.value; diziAyagiYaz(); });
    diziSahneAlani('diziSonKareIstemi', 'input', (s, d) => { s.end_prompt = d.value; s.use_flf = !!(d.value.trim() || s.end_image); });
    diziSahneAlani('diziSahneSuresi', 'input', (s, d) => { s.frames = FRAME_SEQUENCE.filter(x => x <= diziKareSiniri(s))[Number(d.value)] || s.frames; diziSureyiYaz(s); diziSeridiYaz(); diziSigmayiIste(); });
    diziSahneAlani('diziGecis', 'change', (s, d) => { s.baglanti = d.value; s.frames = Math.min(Number(s.frames) || 192, diziKareSiniri(s)); });
    diziSahneAlani('diziSahnedekiler', 'change', (s) => { s.cast_ids = [...document.querySelectorAll('#diziSahnedekiler input:checked')].map(x => x.value).slice(0, 8); });
    ['diziSahneAdi', 'diziIlkKareIstemi', 'diziVideoIstemi', 'diziSonKareIstemi'].forEach(k => diziDinle(k, 'blur', () => setTimeout(diziEkraniYaz, 0)));
    ['diziIlkKare', 'diziSonKare'].forEach(k => diziDinle(k, 'click', () => { const d = diziEl(k); diziBuyut(d.querySelector('img').src, d.dataset.ad); }));
    document.querySelectorAll('#diziSahneMenu [data-dizi-sahne-is]').forEach(d => d.addEventListener('click', () => {
      const i = diziMasa.sahne;
      ({ ekle: () => diziSahneEkle(i + 1), one: () => diziSahneTasi(i, i - 1), geri: () => diziSahneTasi(i, i + 1), cikar: () => diziSahneCikar(i) })[d.dataset.diziSahneIs]();
    }));
  }
