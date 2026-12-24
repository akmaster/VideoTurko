// VideoTurko Studio: 30a. Mini dizi: durum, seçim, kendiliğinden kayıt, seçenek listeleri
// Parçalar: 30_dizi_liste (sol bölme), 30_dizi_izle (orta), 30_dizi_sahne, 30_dizi_bolum, 30_dizi_kadro (sağ), 30_dizi_kare (ilk ve son kare),
// 30_dizi_akis (bölümün üretimi), 30_dizi_replik ve 30_dizi_ses (replikler, ses, seslendirme); pencereler kökteki series*.js dosyalarındadır.

  const diziMasa = {
    liste: [],            // /api/series
    id: null,             // açık dizi
    bolumNo: 1,
    sahne: 0,             // seçili sahnenin sırası (0'dan)
    kayit: null,          // açık kadro kaydı: { id: '' (yeni) | 'char_...', ... }; null kapalı
    sol: 'bolumler',      // 'bolumler' | 'kadro'
    sag: 'bolum',         // 'sahne' | 'bolum' | 'ses'
    ayar: false,          // sağda dizi ayarları açık
    izle: 'sahne',        // 'bolum' | 'sahne'
    yuklendi: false,      // liste en az bir kez alındı
    gorunum: 'sesli',     // 'sesli' | 'asil': seslendirilmiş bölüm varken hangisi
    istek: '',            // süren istek: 'kare' | 'senaryo' | 'uret' | 'kayit' ...
    istekBasi: 0,
  };

  const DIZI_SECENEKLERI = {
    stil: [['auto', 'Modele bırak'], ['zero_fx', 'Doğal'], ['cinema_35mm', '35 mm film'], ['cyberpunk', 'Siberpunk'], ['animation_3d', '3D animasyon'], ['documentary', 'Belgesel']],
    bicim: [['landscape', 'Yatay 640x384'], ['portrait', 'Dikey 384x640']],
    senaryo: [['censored', 'Standart'], ['uncensored', 'Sansürsüz']],
    gorsel: [['z_image_turbo', 'Z-Image-Turbo'], ['realvis_xl', 'RealVisXL'], ['qwen_edit', 'Qwen-Image-Edit 2509 (referansla)'],
      ['qwen_edit_2511', 'Qwen-Image-Edit 2511 (referansla)'], ['minimax_h3', 'MiniMax H3 (videodan kare)']],
  };

  // Düğümler her seferinde aranır: pencereler ve masa aynı kodu kullanır, eksik sayfada (birim test) null gelir
  const diziEl = (kimlik) => document.getElementById(kimlik);
  // Pencere açılırken odak önce açan düğmeye bırakılır (menüden açıldıysa menünün düğmesine): kapanınca oraya döner
  const diziPencere = (kimlik, acik, odak) => {
    const p = diziEl(kimlik);
    if (!p) return;
    const etkin = document.activeElement;
    const menu = acik && etkin && etkin.closest && etkin.closest('.menu');
    const acan = menu && document.querySelector(`[popovertarget="${menu.id}"]`);
    if (acan) acan.focus();
    p.style.display = acik ? 'flex' : 'none';
    if (acik && odak) Promise.resolve().then(() => { const d = diziEl(odak); if (d && d.focus) d.focus(); });
  };
  const diziDinle = (kimlik, olay, is) => { const d = typeof kimlik === 'string' ? diziEl(kimlik) : kimlik; if (d) d.addEventListener(olay, is); };
  const diziMasasiVar = () => { const m = diziEl('diziMasasi'); return !!(m && m.toggleAttribute); };

  // =========================================================================
  // 30a.1 SEÇİLİ OLAN
  // =========================================================================
  const diziSeri = () => diziMasa.liste.find(s => s.series_id === diziMasa.id) || null;
  const diziBolumler = () => (diziSeri() || {}).episodes || [];
  const diziBolum = () => diziBolumler().find(b => Number(b.episode_no) === Number(diziMasa.bolumNo)) || diziBolumler()[0] || null;
  const diziSahneler = () => (diziBolum() || {}).scenes || [];
  const diziSahne = (i = diziMasa.sahne) => diziSahneler()[i] || null;
  const diziKadro = () => (diziSeri() || {}).cast || [];
  const diziKarakterler = () => diziKadro().filter(k => k.kind === 'character');
  const diziBolumAdi = (b) => (b && b.title && b.title.trim()) || `Bölüm ${b ? b.episode_no : 1}`;
  const diziSn = (s) => (Number(s.frames) || 192) / 24;
  const diziToplamSn = (sahneler) => sahneler.reduce((t, s) => t + diziSn(s), 0);

  function diziSonuSakla() {
    try { localStorage.setItem('vt_dizi_son', JSON.stringify({ id: diziMasa.id, bolum: diziMasa.bolumNo, sahne: diziMasa.sahne })); } catch (e) { /* depolama kapalı */ }
  }

  function diziSonuOku() {
    try { return JSON.parse(localStorage.getItem('vt_dizi_son') || 'null') || {}; } catch (e) { return {}; }
  }

  // Seçim değişince açık bölümün filmi ve seslendirmesi yeniden sorulur
  function diziAc(id, bolumNo = 1, sahne = 0) {
    diziKaydiKapat();
    diziKaydet().catch(() => {});
    Object.assign(diziMasa, { id, bolumNo: Number(bolumNo) || 1, sahne, ayar: false, sag: 'bolum' });
    diziBolumuAc(diziMasa.bolumNo, { sahne });
  }

  function diziBolumuAc(no, { sahne = 0, sag = null } = {}) {
    diziKaydet().catch(() => {});
    const b = diziBolumler().find(x => Number(x.episode_no) === Number(no)) || diziBolumler()[0];
    diziMasa.bolumNo = b ? Number(b.episode_no) : 1;
    diziMasa.sahne = Math.max(0, Math.min(sahne, ((b && b.scenes) || []).length - 1));
    if (sag) diziMasa.sag = sag;
    diziSonuSakla();
    diziFilmiAl();
    diziSesleriAl();
    diziMasa.izle = b && b.film_id ? 'bolum' : 'sahne';
    diziEkraniYaz();
  }

  // Sunucudan gelen güncel kayıt ekrandakinin yerine geçer; o arada yazılıp henüz kaydedilmemiş alanlar korunur
  function diziYerineKoy(seri) {
    if (!seri || !seri.series_id) return;
    const i = diziMasa.liste.findIndex(s => s.series_id === seri.series_id);
    if (i === -1) diziMasa.liste.unshift(seri);
    else diziMasa.liste[i] = diziUstuneYaz(seri, diziMasa.liste[i]);
  }

  const DIZI_AYAR_ALANLARI = ['title', 'logline', 'visual_style', 'aspect', 'width', 'height', 'model_variant', 'storyboard_engine', 'include_title_card'];
  const DIZI_SAHNE_SUNUCUNUN = ['hero_image', 'hero_url', 'end_image', 'end_url'];

  function diziUstuneYaz(yeni, eski) {
    const kirli = (ne) => diziKayit.kirli.has(`${eski.series_id}|${ne}`);
    if (kirli('dizi')) DIZI_AYAR_ALANLARI.forEach(a => { yeni[a] = eski[a]; });
    (yeni.episodes || []).forEach(b => {
      const e = (eski.episodes || []).find(x => x.episode_no === b.episode_no);
      if (!e) return;
      if (!kirli(b.episode_no)) { diziBosReplikleriKoru(b.scenes || [], e.scenes || []); return; }
      b.title = e.title;
      b.premise_tr = e.premise_tr;
      const sunucudaki = b.scenes || [];
      b.scenes = (e.scenes || []).map((s, i) => {
        const kopya = { ...s };
        DIZI_SAHNE_SUNUCUNUN.forEach(a => { if (sunucudaki[i]) kopya[a] = sunucudaki[i][a]; });
        return kopya;
      });
    });
    return yeni;
  }

  // Sunucu metni boş replik satırını atar; ekranda yeni eklenen satır metni yazılana kadar kalır
  function diziBosReplikleriKoru(yeniler, eskiler) {
    const dolu = (l) => JSON.stringify((l || []).filter(r => (r.metin || '').trim()).map(r => [r.karakter_id || '', r.metin.trim().replace(/\s+/g, ' ')]));
    yeniler.forEach((s, i) => {
      const e = eskiler[i];
      if (e && (e.replikler || []).some(r => !(r.metin || '').trim()) && dolu(e.replikler) === dolu(s.replikler)) s.replikler = e.replikler;
    });
  }

  // =========================================================================
  // 30a.2 KENDİLİĞİNDEN KAYIT
  // =========================================================================
  // Yazınca bir saniye içinde, her üretimden ve her seçim değişikliğinden önce hemen kaydedilir.
  const diziKayit = { kirli: new Set(), zaman: null, suren: null, uyarildi: false };

  // ne: 'dizi' (ayarlar) ya da bölüm numarası
  function diziDegisti(ne = diziMasa.bolumNo) {
    if (!diziMasa.id) return;
    diziKayit.kirli.add(`${diziMasa.id}|${ne}`);
    clearTimeout(diziKayit.zaman);
    diziKayit.zaman = setTimeout(() => diziKaydet().catch(() => {}), 900);
    if (diziKayit.zaman && diziKayit.zaman.unref) diziKayit.zaman.unref();
  }

  function diziKayitGovdesi(anahtar) {
    const [id, ne] = anahtar.split('|');
    const s = diziMasa.liste.find(x => x.series_id === id);
    if (!s) return null;
    if (ne === 'dizi') {
      const govde = { series_id: id };
      DIZI_AYAR_ALANLARI.forEach(a => { if (a !== 'width' && a !== 'height') govde[a] = s[a]; });
      return govde;
    }
    const b = (s.episodes || []).find(x => Number(x.episode_no) === Number(ne));
    return b ? { series_id: id, episode_no: b.episode_no, episode_title: b.title, premise_tr: b.premise_tr, scenes: b.scenes || [] } : null;
  }

  // Bekleyen değişiklikleri sırayla yazar. Yazılamazsa hata verir, değişiklik ekranda ve sırada kalır.
  async function diziKaydet() {
    clearTimeout(diziKayit.zaman);
    while (diziKayit.suren) await diziKayit.suren.catch(() => {});
    if (!diziKayit.kirli.size) return;
    diziKayit.suren = diziKirlileriYaz();
    try {
      await diziKayit.suren;
      diziKayit.uyarildi = false;
    } catch (e) {
      if (!diziKayit.uyarildi) {
        diziKayit.uyarildi = true;
        vtBildir(`Son değişiklikler kaydedilmedi. ${diziHataMetni(e)}`, 'dikkat', { eylem: { metin: 'Yeniden dene', calistir: () => { diziKayit.uyarildi = false; diziKaydet().catch(() => {}); } } });
      }
      throw e;
    } finally {
      diziKayit.suren = null;
    }
  }

  async function diziKirlileriYaz() {
    for (const anahtar of [...diziKayit.kirli]) {
      diziKayit.kirli.delete(anahtar);
      const govde = diziKayitGovdesi(anahtar);
      if (!govde) continue;
      try {
        const data = await filmIste('/api/series/update', govde);
        diziYerineKoy(data.series);
      } catch (e) {
        diziKayit.kirli.add(anahtar);
        throw e;
      }
    }
    diziPlaniIste();
    diziSigmayiIste();
    diziSesiTazele();
  }

  // Sayfa kapanırken bekleyen son değişiklik de gider
  function diziSonHaliYolla() {
    [...diziKayit.kirli].forEach(anahtar => {
      const govde = diziKayitGovdesi(anahtar);
      if (!govde) return;
      try {
        fetch('/api/series/update', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde), keepalive: true }).catch(() => {});
      } catch (e) { /* tarayıcı büyük gövdeyi kapanırken almaz */ }
    });
  }

  // =========================================================================
  // 30a.3 HATA METNİ VE İSTEK
  // =========================================================================
  // Sunucunun eski sözcüklü iletileri kullanıcının diline çevrilir; ötekiler olduğu gibi gösterilir
  const DIZI_HATALARI = [
    [/en az 1 bölüm/i, 'Dizide en az 1 bölüm kalmalı.'],
    [/referans(sız| görsel)/i, 'Qwen-Image-Edit için en az 1 referans görseli ekleyin.'],
    [/render edilecek sahne|sahne bulunamadı/i, 'Bölümde sahne yok. Önce senaryoyu yazın ya da yapıştırın.'],
    [/(qwen|llm|senarist).*(bulunamad|kurulu|hazır değil)|llm_hazirla/i, 'Senaryo modeli kurulu değil. Kurmak için: py -3 scripts/llm_hazirla.py'],
    [/(alloc|bellek|memory).*(buffer|yetmedi|yetersiz)|out of memory|\bVRAM\b/i, 'Ekran kartı belleği (VRAM) yetmedi. Oyunları, tarayıcıdaki videoları ve kartı kullanan diğer programları kapatıp yeniden deneyin.'],
    [/zaman aşımı/i, '3 dakikada bitmedi, metni kısaltıp yeniden deneyin.'],
  ];

  function diziHataMetni(e) {
    const metin = String((e && e.message) || e || '');
    const kurulu = metin.match(/^(.+?) modeli bulunamadı \((.+)\)/);
    if (kurulu) return `${kurulu[1]} kurulu değil. Başka bir görsel modeli seçin ya da kurun: ${kurulu[2].replace(/ ile indirin\.?$/, '')}`;
    const bulunan = DIZI_HATALARI.find(([kalip]) => kalip.test(metin)) || VT_MOTOR_HATALARI.find(([kalip]) => kalip.test(metin));
    if (bulunan) return bulunan[1];
    // Motorun ham çıktısı kullanıcıya bir şey söylemez
    if (/ggml|cuda|traceback|exception|sd-cli|\.cpp|0x[0-9a-f]{4}/i.test(metin)) return 'Model beklenmedik biçimde kapandı. Yeniden deneyin; yinelenirse günlüğe bakın.';
    return metin.replace(/Storyboard/g, 'İlk kare').replace(/çizil/g, 'üretil').replace(/\bklip/g, 'sahne');
  }

  // Ekran kartını kullanan istekler üst çubukta da görünür
  const DIZI_ISTEK_YAZISI = { taslak: 'Dizi taslağı kuruluyor', senaryo: 'Senaryo yazılıyor', ceviri: 'İstem İngilizceye çevriliyor', uret: 'Bölüm başlıyor' };

  // Aynı anda tek uzun istek. is() bitince ekran yeniden çizilir; olmadıysa null döner ve hata bildirilir.
  async function diziIstek(ad, is, { hata = null } = {}) {
    if (diziMasa.istek) return null;
    diziMasa.istek = ad;
    diziMasa.istekBasi = Date.now();
    if (DIZI_ISTEK_YAZISI[ad]) vtDurum('dizi', { metin: DIZI_ISTEK_YAZISI[ad], durum: 'cekiliyor', alan: 'dizi' });
    diziEkraniYaz();
    try {
      await diziKaydet();
      return await is();
    } catch (e) {
      if (hata) hata(e); else vtBildir(diziHataMetni(e), 'dikkat');
      return null;
    } finally {
      diziMasa.istek = '';
      if (DIZI_ISTEK_YAZISI[ad] && !diziCalisan.id) vtDurum('dizi', null);
      diziEkraniYaz();
    }
  }

  // =========================================================================
  // 30a.4 ÇİZİM YARDIMCILARI
  // =========================================================================
  // Kullanıcının o anda yazdığı alana dokunulmaz: kayıt baştaki ve sondaki boşluğu atar, boş adı eskisiyle değiştirir
  function diziDeger(kimlik, deger) {
    const d = typeof kimlik === 'string' ? diziEl(kimlik) : kimlik;
    if (!d) return;
    const yeni = deger === undefined || deger === null ? '' : String(deger);
    if (d === document.activeElement && (diziKayit.kirli.size || !d.value.trim() || d.value.trim() === yeni.trim())) return;
    filmDeger(d, yeni);
  }

  const diziMetin = (kimlik, metin) => filmMetin(diziEl(kimlik), metin);
  const diziGoster = (kimlik, evet) => filmGoster(diziEl(kimlik), evet);
  const diziKapali = (kimlik, evet) => { const d = diziEl(kimlik); if (d) d.disabled = !!evet; };

  // Üretilen görsel aynı adrese yeniden yazılabilir: adrese kaydın son değişme anı eklenir
  const diziGorselleri = {};
  function diziGorselAdresi(url) {
    if (!url) return '';
    return `${url}${url.includes('?') ? '&' : '?'}s=${diziGorselleri[url] || 0}`;
  }

  function diziGorselYenilendi(url) {
    if (url) diziGorselleri[url] = Date.now();
  }

  function diziSecenekleriDoldur() {
    if (typeof document.querySelectorAll !== 'function') return;
    document.querySelectorAll('[data-dizi-secenek]').forEach(d => {
      const ilk = d.dataset.ilk;
      d.innerHTML = (DIZI_SECENEKLERI[d.dataset.diziSecenek] || []).map(([v, ad]) => `<option value="${v}">${ad}</option>`).join('');
      if (ilk) d.value = ilk;
    });
  }

  // Masanın tamamını diziMasa'dan çizer. Değişmeyen parçaya dokunulmaz, sık çağrılabilir.
  function diziEkraniYaz() {
    if (!diziMasasiVar()) return;
    diziMasa.sahne = Math.max(0, Math.min(diziMasa.sahne, diziSahneler().length - 1));
    diziSoluYaz();
    diziSagiYaz();
    diziOrtayiYaz();
  }
