// VideoTurko Studio: 30c. Mini dizi masasının orta bölmesi (ne izleniyor, oynatıcı, sahne şeridi, bekleme, hata, alttaki eylemler)
// #diziGoruntu[data-durum]: bos | cekim | hazir | hata; data-tur: video | foto (ilk kare)

  const diziOynatici = { anahtar: '', istek: 0, adres: '', hata: '', oynat: false, sn: null };
  let diziSeridi = { yaz() {}, imlec() {} };
  let diziBeklemeZamani = null;

  // =========================================================================
  // 30c.1 NE İZLENİYOR
  // =========================================================================
  // Seslendirilmiş bölüm yalnız açık bölümün şimdiki filmine aitse gösterilir
  const diziSesliFilm = () => (diziSes.durum && diziSes.durum.film_url && diziSes.durum.film_id === diziFilm.id ? diziSes.durum.film_url : '');
  const diziSesliSahne = (i) => ((diziSes.durum && diziSes.durum.film_id === diziFilm.id && diziSes.durum.sahneler) || []).find(x => x.sahne === i + 1 && x.durum === 'hazir' && x.video_url) || null;
  const diziSesliIstenen = () => diziMasa.gorunum === 'sesli';

  function diziFilmAdresi() {
    return (diziSesliIstenen() && diziSesliFilm()) || (diziFilm.film && diziFilm.film.video_url) || '';
  }

  // Sahnenin başlayacağı görüntü: kendi ilk karesi, zincirde önceki sahnenin son karesi
  function diziSahneKaresi(i) {
    const s = diziSahne(i);
    if (!s) return null;
    if (s.hero_url) return { url: diziGorselAdresi(s.hero_url), ad: 'İlk kare' };
    if (!diziZincirMi(i)) return null;
    const onceki = diziFilmSahnesi(i - 1);
    return onceki && onceki.cekim_sayisi && onceki.thumb_url ? { url: onceki.thumb_url, ad: 'Önceki sahnenin son karesi' } : null;
  }

  function diziBeklenen() {
    if (['senaryo', 'uret'].includes(diziMasa.istek)) return diziMasa.istek;
    if (diziMasa.izle === 'sahne' && diziKare.suren && diziKare.suren.bolum === diziBolum() && diziKare.suren.sira === diziMasa.sahne) return 'kare';
    if (diziFilm.etkin && diziFilm.film && diziFilm.film.durum !== 'onay_bekliyor' && (diziMasa.izle === 'bolum' ? !diziFilmAdresi() : diziCalisan.takip)) return 'film';
    if (diziFilm.etkin && !diziFilm.film) return 'uret';
    if (diziSes.suruyor && diziSesliIstenen() && !diziSesliFilm() && diziMasa.izle === 'bolum') return 'ses';
    return '';
  }

  function diziGoruntuHali() {
    if (!diziSeri() || !diziBolum()) return 'bos';
    if (diziBeklenen()) return 'cekim';
    if (diziMasa.izle === 'bolum') {
      if (diziFilmAdresi()) return 'hazir';
      return diziFilm.film && diziFilm.film.durum === 'kismen_tamamlandi' ? 'hata' : 'bos';
    }
    const x = diziFilmSahnesi(diziMasa.sahne);
    if (x && x.durum === 'hata' && !diziFilm.etkin) return 'hata';
    return (x && x.preview_url && x.cekim_sayisi) || diziSahneKaresi(diziMasa.sahne) ? 'hazir' : 'bos';
  }

  function diziOrtayiYaz() {
    const kap = diziEl('diziGoruntu');
    if (!kap) return;
    const hal = diziGoruntuHali();
    const x = diziFilmSahnesi(diziMasa.sahne);
    const foto = hal === 'hazir' && diziMasa.izle === 'sahne' && !(x && x.preview_url && x.cekim_sayisi);
    kap.dataset.durum = hal;
    kap.dataset.tur = foto ? 'foto' : 'video';
    const video = diziEl('seriesEpisodeVideoPlayer');
    const kare = diziEl('diziKareGorseli');
    filmGoster(video, !foto);
    filmGoster(kare, foto);
    if (foto && kare) {
      const { url, ad } = diziSahneKaresi(diziMasa.sahne);
      if (kare.getAttribute('src') !== url) kare.src = url;
      kare.alt = `Sahne ${diziMasa.sahne + 1}, ${ad.toLocaleLowerCase('tr')}`;
    }
    if (hal !== 'hazir' || foto) diziOynaticiyiBosalt();
    if (hal === 'bos') diziBosYaz();
    if (hal === 'hata') diziHatayiYaz();
    diziBasligiYaz(hal, foto);
    diziBeklemeyiBaslat(hal === 'cekim');
    if (hal === 'hazir' && !foto) diziIzleneniYukle();
    diziSeridiYaz();
    diziEylemleriYaz(hal, foto);
    diziImleci();
  }

  function diziBosYaz() {
    const s = diziSeri();
    const kadraj = diziEl('diziKadraj');
    if (kadraj && kadraj.style && kadraj.style.setProperty) {
      kadraj.style.setProperty('--en', (s && s.width) || 640);
      kadraj.style.setProperty('--boy', (s && s.height) || 384);
    }
    const sahneVar = diziSahneler().length > 0;
    let baslik = 'Mini dizi';
    let not = 'Bölümler üretildikçe burada izlenir.';
    if (s && !sahneVar) {
      baslik = `Bölüm ${diziBolum().episode_no}`;
      not = 'Özeti yazıp senaryoyu yazdırın ya da hazır bir senaryo yapıştırın.';
    } else if (s && diziMasa.izle === 'bolum') {
      baslik = `Bölüm ${diziBolum().episode_no}`;
      not = 'Bölüm üretilince burada izlenir.';
    } else if (s) {
      baslik = `Sahne ${diziMasa.sahne + 1}`;
      not = diziZincirMi(diziMasa.sahne) ? 'Önceki sahnenin son karesinden başlar.' : (diziSahne().baglanti === 'metin' ? 'Henüz çekilmedi. İlk kare kullanılmaz.' : 'İlk kare yok.');
      if (diziFilm.etkin) not = 'Sırada. Önceki sahneler bitince çekilir.';
      else if (diziSahneDurumu(diziMasa.sahne) === 'hazir') not = 'Aynısı daha önce çekildi. Bölümü üretince yeniden çekilmez.';
    }
    diziMetin('diziKadrajBaslik', baslik);
    diziMetin('diziKadrajNot', not);
  }

  function diziBasligiYaz(hal, foto) {
    const bolum = diziMasa.izle === 'bolum';
    const f = diziFilm.film;
    const sesli = bolum ? !!diziSesliFilm() || diziSes.suruyor : !!diziSesliSahne(diziMasa.sahne);
    diziGoster('diziGoruntuBas', diziSahneler().length > 0 && (hal === 'hazir' || !!diziFilmAdresi() || diziFilm.etkin));
    diziMetin('diziIzleSahne', `Sahne ${diziMasa.sahne + 1}`);
    diziMetin('diziIzleBolum', diziFilm.etkin && !diziFilmAdresi() ? 'İlerleme' : 'Bölüm');
    diziKapali('diziIzleBolum', !diziFilmAdresi() && !diziFilm.etkin);
    [['diziIzleBolum', bolum], ['diziIzleSahne', !bolum]].forEach(([k, acik]) => { const d = diziEl(k); if (d) d.setAttribute('aria-pressed', String(acik)); });
    let yazi = '';
    if (hal === 'hazir') {
      if (bolum) yazi = f && f.net_sure_sn ? vtSayac(f.net_sure_sn) : '';
      else yazi = foto ? diziSahneKaresi(diziMasa.sahne).ad : String((diziSahne() || {}).name || '');
    }
    diziMetin('diziIzlenen', diziOynatici.hata || yazi);
    diziGoster('diziGorunum', sesli && !foto);
    document.querySelectorAll('#diziGorunum button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.gorunum === diziMasa.gorunum)));
    diziGoster('btnDizi12Kare', hal === 'hazir' && !bolum && !foto);
  }

  // =========================================================================
  // 30c.2 OYNATICI
  // =========================================================================
  function diziIzleneniYukle(secenek = {}) {
    if (diziMasa.izle === 'bolum') {
      const adres = diziFilmAdresi();
      diziVideoYukle(`bolum ${adres}`, async () => adres, secenek);
      return;
    }
    const x = diziFilmSahnesi(diziMasa.sahne);
    if (!x || !x.preview_url || !x.cekim_sayisi) return;
    const sesli = diziSesliIstenen() && diziSesliSahne(diziMasa.sahne);
    if (sesli) { diziVideoYukle(`sahne ${sesli.video_url}`, async () => sesli.video_url, secenek); return; }
    diziVideoYukle(`sahne ${x.preview_url}`, async () => (await filmIste(x.preview_url)).video_url, secenek);
  }

  async function diziVideoYukle(anahtar, adresAl, { oynat = false, sn = null } = {}) {
    const v = diziEl('seriesEpisodeVideoPlayer');
    if (!v) return;
    if (anahtar === diziOynatici.anahtar) {
      if (!diziOynatici.adres) { Object.assign(diziOynatici, { oynat: oynat || diziOynatici.oynat, sn: sn !== null ? sn : diziOynatici.sn }); return; }
      if (sn !== null) diziKonumla(v, sn);
      if (oynat) diziOynat(v);
      return;
    }
    const istek = ++diziOynatici.istek;
    Object.assign(diziOynatici, { anahtar, adres: '', hata: '', oynat, sn });
    v.dataset.fps = 24;
    // Sahnenin videosu ilk açılışta hazırlanır, birkaç saniye sürebilir: bu arada önceki sahne değil, bunun karesi durur
    const bekle = setTimeout(() => {
      if (istek !== diziOynatici.istek || diziMasa.izle !== 'sahne') return;
      v.pause();
      vtKapak(v, (diziSahneKaresi(diziMasa.sahne) || {}).url || (diziFilmSahnesi(diziMasa.sahne) || {}).thumb_url);
      v.removeAttribute('src');
      v.load();
    }, 200);
    let adres = '';
    try { adres = await adresAl(); } catch (e) { /* aşağıda söylenir */ }
    clearTimeout(bekle);
    if (istek !== diziOynatici.istek) return;
    if (!adres) {
      diziOynatici.hata = 'Bu sahne burada açılmadı. Film alanında deneyin.';
      v.removeAttribute('src');
      if (v.load) v.load();
      diziMetin('diziIzlenen', diziOynatici.hata);
      return;
    }
    diziOynatici.adres = adres;
    // Başlık kartı karanlıktan açılır: oynatılana kadar bölümün ilk karesi durur
    vtKapak(v, anahtar.startsWith('bolum') ? diziBolumGorseli(diziBolum()) : '');
    v.src = adres;
    if (v.load) v.load();
    if (diziOynatici.sn) diziKonumla(v, diziOynatici.sn);
    if (diziOynatici.oynat) diziOynat(v);
  }

  function diziKonumla(v, sn) {
    if (isFinite(v.duration)) v.currentTime = Math.min(sn, v.duration);
    else v.addEventListener('loadedmetadata', () => { v.currentTime = Math.min(sn, v.duration || sn); }, { once: true });
  }

  function diziOynat(v) {
    const s = v.play ? v.play() : null;
    if (s && s.catch) s.catch(() => {});      // tarayıcı sesli oynatmaya izin vermezse duraklı kalır
  }

  function diziOynaticiyiBosalt() {
    if (!diziOynatici.anahtar) return;
    const v = diziEl('seriesEpisodeVideoPlayer');
    Object.assign(diziOynatici, { anahtar: '', adres: '', hata: '' });
    diziOynatici.istek += 1;
    if (!v) return;
    if (v.pause) v.pause();
    v.removeAttribute('src');
    if (v.load) v.load();
  }

  // Aynı anda kalarak seslendirilmiş ile asıl arasında geçiş
  function diziGorunumSec(ad) {
    const v = diziEl('seriesEpisodeVideoPlayer');
    const sn = v && diziOynatici.adres ? v.currentTime : null;
    const oynuyor = !!v && !v.paused && !v.ended;
    diziMasa.gorunum = ad;
    diziEkraniYaz();
    if (sn !== null && diziEl('diziGoruntu').dataset.durum === 'hazir') diziIzleneniYukle({ sn: sn || 0.01, oynat: oynuyor });
  }

  function diziSahneSec(i, secenek = {}) {
    diziMasa.sahne = Math.max(0, Math.min(i, diziSahneler().length - 1));
    diziMasa.izle = 'sahne';
    diziMasa.ayar = false;
    diziKaydiKapat();
    diziMasa.sol = 'bolumler';
    if (diziMasa.sag !== 'ses' || secenek.sahnede) diziMasa.sag = 'sahne';
    const f = diziFilm.film;
    diziCalisan.takip = diziFilm.etkin && !!f && ((f.bekleyen_sahne || (f.canli && f.canli.sahne) || f.aktif_sahne) === diziMasa.sahne + 1);
    diziSonuSakla();
    diziEkraniYaz();
    if (secenek.oynat || secenek.sn) diziIzleneniYukle(secenek);
  }

  // =========================================================================
  // 30c.3 SAHNE ŞERİDİ
  // =========================================================================
  function diziSeritKlipleri() {
    const canli = diziFilm.etkin && diziFilm.film && diziFilm.film.canli;
    return diziSahneler().map((s, i) => {
      const x = diziFilmSahnesi(i);
      return {
        no: i + 1,
        ad: s.name || `Sahne ${i + 1}`,
        sn: diziSn(s),
        durum: diziSahneDurumu(i),
        gorsel: s.hero_url ? diziGorselAdresi(s.hero_url) : (x && x.cekim_sayisi && x.thumb_url) || '',
        gecis: s.baglanti === 'metin' ? 'kesme' : (s.baglanti || 'kesme'),
        oran: canli && canli.sahne === i + 1 ? (canli.yuzde || 0) / 100 : 0,
      };
    });
  }

  function diziSeridiYaz() {
    const kap = diziEl('seriesScenesBoard');
    if (!kap) return;
    const klipler = diziSeritKlipleri();
    filmGoster(kap, klipler.length > 0);
    diziSeridi.yaz(klipler, diziMasa.kayit || diziMasa.ayar ? -1 : diziMasa.sahne);
  }

  const diziBaslangic = (i) => diziToplamSn(diziSahneler().slice(0, i));

  function diziFilmParcalari() {
    const f = diziFilm.film;
    const rapor = f && f.rapor && Array.isArray(f.rapor.sahneler) ? f.rapor.sahneler.filter(x => x.son_sn > 0) : [];
    if (rapor.length) return rapor.map(x => ({ no: x.no, bas: x.bas_sn, son: x.son_sn }));
    let t = 0;
    return ((f && f.sahneler) || []).map(x => { const bas = t; t += x.kare / 24; return { no: x.sahne, bas, son: t }; });
  }

  function diziImleci() {
    const v = diziEl('seriesEpisodeVideoPlayer');
    if (!v || diziEl('diziGoruntu').dataset.durum !== 'hazir' || !diziOynatici.adres) { diziSeridi.imlec(null); return; }
    const sn = v.currentTime || 0;
    if (diziMasa.izle === 'sahne') { diziSeridi.imlec(diziBaslangic(diziMasa.sahne) + sn); return; }
    const parca = diziFilmUyumlu() ? diziFilmParcalari().filter(p => p.bas <= sn + 0.001).pop() : null;
    diziSeridi.imlec(parca ? diziBaslangic(parca.no - 1) + (sn - parca.bas) : null);
  }

  // Cetvelde sürükleme: bölümün filmi varsa filmde, yoksa sahnenin kendi videosunda o ana gider
  function diziSeritteGit(sn) {
    let i = 0;
    while (i < diziSahneler().length - 1 && sn >= diziBaslangic(i + 1)) i += 1;
    const icinde = Math.max(0, sn - diziBaslangic(i));
    const parca = diziFilmAdresi() && diziFilmUyumlu() ? diziFilmParcalari().find(p => p.no === i + 1) : null;
    if (parca) {
      if (diziMasa.izle !== 'bolum') { diziMasa.izle = 'bolum'; diziEkraniYaz(); }
      diziIzleneniYukle({ sn: Math.min(parca.son - 0.02, parca.bas + icinde) });
    } else {
      diziSahneSec(i, { sn: icinde || 0.01 });
    }
  }

  // =========================================================================
  // 30c.4 BEKLERKEN VE HATADA
  // =========================================================================
  // Geçen süre her saniye ilerler
  function diziBeklemeyiBaslat(evet) {
    clearInterval(diziBeklemeZamani);
    diziBeklemeZamani = null;
    if (!evet) return;
    diziBeklemeYaz();
    diziBeklemeZamani = setInterval(diziBeklemeYaz, 1000);
    if (diziBeklemeZamani && diziBeklemeZamani.unref) diziBeklemeZamani.unref();
  }

  function diziBeklemeYaz() {
    const ne = diziBeklenen();
    if (!ne) return;
    const b = diziBolum();
    const f = diziFilm.film;
    const gecen = (bas) => { const sn = Math.floor((Date.now() - bas) / 1000); return sn > 2 ? `${vtSayac(sn)} geçti` : ''; };
    const x = { plaka: `Bölüm ${b.episode_no}`, ayrinti: diziBolumAdi(b) === `Bölüm ${b.episode_no}` ? '' : diziBolumAdi(b), kalan: '', evre: '', gecen: '', bitis: '', oran: null, canli: null };
    if (ne === 'senaryo') Object.assign(x, { kalan: 'Senaryo yazılıyor', evre: 'Özet sahnelere bölünüyor, istemler yazılıyor.', gecen: gecen(diziMasa.istekBasi) });
    if (ne === 'uret') {
      const turkce = diziSahneler().some(s => /[çğıöşüÇĞİÖŞÜ]/.test(s.prompt || ''));
      Object.assign(x, { kalan: 'Üretim başlıyor', evre: turkce && diziCeviri ? `Türkçe istemler İngilizceye çevriliyor, sahne ${diziCeviri.sira}/${diziCeviri.toplam}.` : 'Model yükleniyor.', gecen: gecen(diziMasa.istekBasi || Date.now()) });
    }
    if (ne === 'kare') {
      const { hedef, toplam, biten, bas } = diziKare.suren;
      Object.assign(x, { plaka: `Sahne ${diziMasa.sahne + 1}`, ayrinti: (diziSahne() || {}).name || '', kalan: hedef === 'end' ? 'Son kare üretiliyor' : 'İlk kare üretiliyor', evre: toplam > 1 ? `Sırada ${toplam - biten - 1} sahne daha var.` : '', oran: toplam > 1 ? (100 * biten) / toplam : null, gecen: gecen(bas) });
      if (toplam > 1 && biten + 1 === toplam) x.evre = 'Son sahne.';
    }
    if (ne === 'ses') Object.assign(x, { plaka: 'Seslendirme', kalan: diziSes.durum.mesaj || 'Seslendirme başlıyor', oran: diziSes.durum.yuzde || 0 });
    if (ne === 'film') {
      const c = f.canli || { evre: 'hazirlik', adim: 0, toplam_adim: 6, yuzde: 0 };
      const t = f.tahmin || {};
      const birlesme = c.evre === 'birlestirme';
      const evre = birlesme ? '' : (c.ikinci_deneme ? `Bellek yetmedi, sahne ${c.sahne} bir kez daha deneniyor.` : GORUNTU_EVRE[c.evre] || GORUNTU_EVRE.hazirlik);
      const adim = c.evre === 'ornekleme' && !c.ikinci_deneme && c.adim ? `, adım ${c.adim}/${c.toplam_adim}` : '';
      const kalan = c.asildi ? 'Beklenenden uzun sürüyor' : (t.kalan_yazi || '');
      const s = c.sahne && (f.sahneler || []).find(k => k.sahne === c.sahne);
      Object.assign(x, {
        plaka: filmDurumCumlesi(f).replace(/^Film/, 'Bölüm'),
        ayrinti: s ? `${s.ad}, ${vtSureKare(s.kare)}` : x.ayrinti,
        kalan: birlesme ? 'Sahneler birleştiriliyor' : (kalan || evre),
        evre: birlesme ? '' : (kalan ? `${evre}${adim}` : ''),
        gecen: c.gecen_sn ? `${vtSayac(c.gecen_sn)} geçti` : '',
        bitis: !birlesme && !c.asildi && t.kalan_sn >= 60 ? `Bitiş yaklaşık ${new Date(Date.now() + t.kalan_sn * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })}` : '',
        canli: birlesme ? null : c,
      });
    }
    diziMetin('diziBeklemeNe', x.plaka);
    diziMetin('diziBeklemeAyrinti', x.ayrinti);
    diziMetin('diziBeklemeKalan', x.kalan);
    diziMetin('diziBeklemeEvre', x.evre);
    diziMetin('diziBeklemeGecen', x.gecen);
    diziMetin('diziBeklemeBitis', x.bitis);
    diziGoster('diziBeklemeCizgi', x.oran !== null);
    filmDolu(diziEl('diziBeklemeCizgi'), Math.round(x.oran || 0));
    diziGoster('diziBeklemeSerit', !!x.canli);
    if (x.canli) diziBeklemeSeridiYaz(x.canli);
  }

  // Film alanındaki şeridin aynısı: istem, altı adım, yazma, denetim; genişlikler ölçülen sürelerin payı (css/30_dizi_izle.css)
  function diziBeklemeSeridiYaz(c) {
    const serit = diziEl('diziBeklemeSerit');
    if (!serit) return;
    const adim = c.toplam_adim || 6;
    filmYaz(serit, '<span class="bekleme-kare"></span>'.repeat(adim + 3) + ['İstem', 'Görüntü', 'Video ve ses', 'Denetim'].map(a => `<span class="bekleme-ad">${a}</span>`).join(''));
    const etkin = { hazirlik: 0, metin: 0, ornekleme: 1 + Math.min(c.adim || 0, adim - 1), cozme: 1 + adim, kapi: 2 + adim }[c.evre] || 0;
    const [bas, boy] = etkin === 0 ? [0, 27] : (etkin <= adim ? [27 + (57 / adim) * (etkin - 1), 57 / adim] : (c.evre === 'cozme' ? [84, 12] : [96, 4]));
    serit.querySelectorAll('.bekleme-kare').forEach((k, i) => {
      k.dataset.hal = i < etkin ? 'bitti' : (i === etkin ? 'simdi' : 'bekliyor');
      filmDolu(k, i === etkin ? Math.round(100 * Math.min(0.97, Math.max(0.04, ((c.yuzde || 0) - bas) / boy))) : 0);
    });
  }

  function diziHatayiYaz() {
    const f = diziFilm.film;
    const x = diziFilmSahnesi(diziMasa.sahne);
    const birlesme = diziMasa.izle === 'bolum' || f.hata_turu === 'BIRLESTIRME';
    diziMetin('diziHataBaslik', birlesme ? 'Bölüm birleştirilemedi' : `Sahne ${x ? x.sahne : f.aktif_sahne} çekilemedi`);
    diziMetin('diziHataMetni', f.hata_aciklama || vtMotorHatasi(f.hata));
    diziMetin('diziHataCozum', f.hata_cozum || '');
    diziKapali('btnDiziYenidenDene', !!diziMasa.istek || diziFilm.etkin);
  }

  // =========================================================================
  // 30c.5 GÖRÜNTÜNÜN ALTINDAKİ EYLEMLER
  // =========================================================================
  function diziEylemleriYaz(hal, foto) {
    const f = diziFilm.film;
    const adres = diziFilmAdresi();
    const goster = hal === 'hazir' && !foto && !!f;
    diziGoster('diziEylem', goster);
    if (!goster) return;
    const hazir = (f.sahneler || []).filter(x => x.durum === 'hazir').length;
    const sesli = diziSesliIstenen() && !!diziSesliFilm();
    let yazi = `Bölüm hazır, ${vtSayac(f.net_sure_sn)}`;
    if (diziFilm.etkin) yazi = f.durum === 'onay_bekliyor' ? `Sahne ${f.bekleyen_sahne} onay bekliyor` : filmDurumCumlesi(f);
    else if (!f.video_url) yazi = `Bölüm yarım kaldı, ${hazir}/${f.toplam_sahne} sahne hazır`;
    else if (sesli) yazi = diziSes.durum.guncel === false && (diziSes.durum.guncel_degil || []).length ? 'Seslendirme güncel değil' : 'Seslendirilmiş bölüm hazır';
    diziMetin('diziOzet', yazi);
    const indir = diziEl('btnDownloadEpisodeMp4');
    filmGoster(indir, !!adres);
    if (indir && adres) {
      indir.href = adres;
      indir.download = `${filmDosyaAdi(`${diziSeri().title} - ${diziBolumAdi(diziBolum())}${sesli ? ' (sesli)' : ''}`)}.mp4`;
    }
  }

  function initDiziIzleme() {
    const v = diziEl('seriesEpisodeVideoPlayer');
    diziSeridi = vtSerit(diziEl('seriesScenesBoard'), { sec: (i) => diziSahneSec(i), git: diziSeritteGit });
    if (v && v.dataset) {
      vtOynatici(v, diziEl('diziCubuk'));
      const dongu = () => { diziImleci(); if (!v.paused && !v.ended) requestAnimationFrame(dongu); };
      v.addEventListener('play', dongu);
      ['timeupdate', 'seeked', 'loadedmetadata'].forEach(o => v.addEventListener(o, diziImleci));
    }
    diziDinle('diziIzleBolum', 'click', () => {
      if (diziFilm.etkin && !diziFilmAdresi()) {
        const f = diziFilm.film;
        diziCalisan.takip = true;
        if (f) diziTakipEt(f.bekleyen_sahne || (f.canli && f.canli.sahne) || f.aktif_sahne);
      } else diziMasa.izle = 'bolum';
      diziEkraniYaz();
    });
    diziDinle('diziIzleSahne', 'click', () => { diziMasa.izle = 'sahne'; diziEkraniYaz(); });
    diziDinle('diziGorunum', 'click', (e) => { const b = e.target.closest('[data-gorunum]'); if (b) diziGorunumSec(b.dataset.gorunum); });
    diziDinle('btnDizi12Kare', 'click', () => {
      const x = diziFilmSahnesi(diziMasa.sahne);
      if (x && x.thumb_url) openPaftaModal(x.thumb_url.replace(/devir_kare_\d+\.png/, 'pafta_video.png'));
    });
    diziDinle('diziKareGorseli', 'click', () => { const k = diziSahneKaresi(diziMasa.sahne); if (k) diziBuyut(k.url, `Sahne ${diziMasa.sahne + 1}, ${k.ad.toLocaleLowerCase('tr')}`); });
    diziDinle('btnDiziFilmde', 'click', () => {
      const b = diziBolum();
      if (b && b.film_id) window.vtOpenSeriesFilmMonitor(b.film_id, diziSahneler(), `${diziSeri().title} - ${diziBolumAdi(b)}`);
    });
  }
