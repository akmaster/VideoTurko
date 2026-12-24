// VideoTurko Studio: 23d. Film masasının orta bölmesi (ne izleniyor, oynatıcı, bekleme, hata, alttaki eylemler)
// #filmGoruntu[data-durum]: bos | cekim | hazir | hata. İzlenen şey filmMasa.izle, .secili ve .izlenenCekim ile bellidir.

  const filmOynatici = {
    anahtar: '',      // yüklü videonun kimliği; aynıysa oynatıcıya dokunulmaz
    istek: 0,         // yarışan yüklemelerde yalnız sonuncusu yazar
    adres: '',
    hata: '',
    oynat: false,     // adres beklenirken istenenler; video yüklenince yapılır
    sn: null,
    sirali: false,    // hazır sahneler art arda oynuyor
  };
  let filmIslenmis = null;   // iyileştirme, akıcılaştırma ya da düzenlemeden çıkan film: { url, path, dosya }

  // =========================================================================
  // 23d.1 NE İZLENİYOR
  // =========================================================================
  const filmIzlenenSurum = () => ((filmMasa.cekimler && filmMasa.cekimler.surumler) || []).find(x => x.no === filmMasa.izlenenSurum) || null;

  function filmAdresi() {
    if (filmIslenmis) return filmIslenmis.url;
    const surum = filmIzlenenSurum();
    return (surum && surum.video_url) || (filmMasa.film && filmMasa.film.video_url) || '';
  }

  // Seçili sahnenin izlenen çekimi; çekim listesi gelmediyse durum yanıtındaki adres kullanılır
  function filmIzlenenCekimi(i = filmMasa.secili) {
    const t = filmdekiCekimler(i);
    const liste = (t && t.cekimler) || [];
    const istenen = i === filmMasa.secili && filmMasa.izlenenCekim !== null ? liste.find(c => c.no === filmMasa.izlenenCekim) : null;
    const c = istenen || liste.find(x => x.etkin);
    if (c) return c;
    const f = filmdekiSahne(i);
    return f && f.preview_url && f.cekim_sayisi ? { no: f.etkin_cekim, etkin: true, tohum: f.tohum, preview_url: f.preview_url, preview_mp4_url: '', kapi: f.kapi, sure_sn: f.cekim_sn } : null;
  }

  function filmGoruntuHali() {
    const f = filmMasa.film;
    const x = filmdekiSahne(filmMasa.secili);
    if (!state.autoFilmScenes.length) return 'bos';
    if (filmMasa.izle === 'film') {
      if (filmAdresi()) return 'hazir';
      if (filmMasa.etkin && f && f.durum !== 'onay_bekliyor') return 'cekim';
      return f && f.durum === 'kismen_tamamlandi' ? 'hata' : 'bos';
    }
    if (filmMasa.izlenenCekim !== null && filmIzlenenCekimi()) return 'hazir';
    if (filmMasa.etkin && f && f.durum === 'calisiyor' && filmCalisan.takip) return 'cekim';
    if (x && x.durum === 'hata') return 'hata';
    return filmIzlenenCekimi() ? 'hazir' : 'bos';
  }

  function filmGoruntuYaz() {
    if (!el.filmGoruntu) return;
    const hal = filmGoruntuHali();
    const f = filmMasa.film;
    el.filmGoruntu.dataset.durum = hal;
    filmGoster(el.filmGoruntuBas, hal === 'hazir' || (hal !== 'bos' && !!filmAdresi()));
    if (hal !== 'hazir') filmOynaticiyiBosalt();
    filmBasligiYaz(hal);
    if (hal === 'bos') filmBosYaz();
    if (hal === 'cekim') filmBeklemeYaz();
    if (hal === 'hata') filmHataYaz();
    if (hal === 'hazir') filmIzleneniYukle();
    filmEylemYaz(hal, f);
    filmImleci();
  }

  function filmBosYaz() {
    const s = filmSeciliSahne();
    const f = filmdekiSahne(filmMasa.secili);
    if (el.filmKadraj && el.filmKadraj.style && el.filmKadraj.style.setProperty) {
      el.filmKadraj.style.setProperty('--en', filmAyar.en);
      el.filmKadraj.style.setProperty('--boy', filmAyar.boy);
    }
    filmMetin(el.filmKadrajBaslik, s ? `Sahne ${filmMasa.secili + 1}` : 'Yeni film');
    let not = s ? 'İstemi yazıp filmi üretin.' : 'Sahneler çekildikçe burada izlenir.';
    if (filmMasa.etkin && f) not = 'Sırada. Önceki sahneler bitince çekilir.';
    else if (s && filmSahneDurumu(filmMasa.secili) === 'hazir') not = 'Aynısı daha önce çekildi. Filmi üretince yeniden çekilmez.';
    else if (s && s.prompt.trim()) not = filmMasa.id && f ? 'Bu sahne henüz çekilmedi.' : 'Henüz çekilmedi. Filmi üretince burada izlenir.';
    filmMetin(el.filmKadrajNot, not);
  }

  function filmBasligiYaz(hal = el.filmGoruntu.dataset.durum) {
    const f = filmMasa.film;
    const film = filmMasa.izle === 'film';
    const c = film || hal !== 'hazir' ? null : filmIzlenenCekimi();
    filmMetin(el.filmIzleSahne, `Sahne ${filmMasa.secili + 1}`);
    filmMetin(el.filmIzleFilm, filmMasa.etkin && !filmAdresi() ? 'İlerleme' : 'Film');
    [[el.filmIzleFilm, film], [el.filmIzleSahne, !film]].forEach(([d, acik]) => { if (d) d.setAttribute('aria-pressed', String(acik)); });
    if (el.filmIzleFilm) el.filmIzleFilm.disabled = !filmAdresi() && !filmMasa.etkin;

    let yazi = '';
    if (film) {
      const surum = filmIzlenenSurum() || ((filmMasa.cekimler && filmMasa.cekimler.surumler) || []).find(x => x.etkin);
      const sn = (surum && surum.sure_sn) || (f && f.net_sure_sn);
      if (hal === 'hazir') yazi = filmIslenmis ? 'İşlenmiş hâli' : [surum ? `Sürüm ${surum.no}` : '', sn ? vtSayac(sn) : ''].filter(Boolean).join(', ');
    } else if (c) {
      yazi = [c.no ? `Çekim ${c.no}` : '', c.tarih ? vtTarih(c.tarih) : ''].filter(Boolean).join(', ');
    }
    filmMetin(el.filmIzlenen, filmOynatici.hata || yazi);
    const denetim = c && { GECTI: ['hazir', 'Denetimden geçti'], RED: ['hata', 'Denetimden geçmedi'], CALISMADI: ['hata', 'Denetim çalışmadı'] }[c.kapi];
    filmGoster(el.filmIzlenenDenetim, !!denetim);
    if (denetim) filmYaz(el.filmIzlenenDenetim, `<span class="lamba" data-durum="${denetim[0]}"></span>${denetim[1]}`);
    filmGoster(el.btnFilmPafta, !!(c && c.video_url));
  }

  // =========================================================================
  // 23d.2 OYNATICI
  // =========================================================================
  function filmIzleneniYukle(secenek = {}) {
    if (filmMasa.izle === 'film') {
      const adres = filmAdresi();
      filmVideoYukle(`film ${adres}`, async () => adres, secenek);
      return;
    }
    const c = filmIzlenenCekimi();
    if (!c) return;
    filmVideoYukle(`sahne ${filmMasa.id} ${(filmSeciliSahne() || {}).film_no} ${c.no || c.preview_url}`, async () => {
      if (c.preview_mp4_url) return c.preview_mp4_url;
      const data = await filmIste(c.preview_url);
      c.preview_mp4_url = data.video_url;
      return data.video_url;
    }, secenek);
  }

  async function filmVideoYukle(anahtar, adresAl, { oynat = false, sn = null } = {}) {
    const v = el.filmVideo;
    if (!v) return;
    if (anahtar === filmOynatici.anahtar) {
      if (!filmOynatici.adres) {
        Object.assign(filmOynatici, { oynat: oynat || filmOynatici.oynat, sn: sn !== null ? sn : filmOynatici.sn });
        return;
      }
      if (sn !== null) filmKonumla(sn);
      if (oynat) filmOynat();
      return;
    }
    const istek = ++filmOynatici.istek;
    Object.assign(filmOynatici, { anahtar, adres: '', hata: '', oynat, sn });
    v.dataset.fps = filmMasa.izle === 'film' ? filmAyar.fps : FILM_FPS;
    let adres = '';
    try { adres = await adresAl(); } catch (e) { /* aşağıda söylenir */ }
    if (istek !== filmOynatici.istek) return;
    if (!adres) {
      filmOynatici.hata = 'Bu sahne burada açılmadı. İndirip izleyebilirsiniz.';
      v.removeAttribute('src');
      if (typeof v.load === 'function') v.load();
      filmBasligiYaz();
      return;
    }
    filmOynatici.adres = adres;
    v.src = adres;
    if (typeof v.load === 'function') v.load();
    if (filmOynatici.sn) filmKonumla(filmOynatici.sn);
    if (filmOynatici.oynat) filmOynat();
  }

  function filmKonumla(sn) {
    const v = el.filmVideo;
    if (isFinite(v.duration)) v.currentTime = Math.min(sn, v.duration);
    else v.addEventListener('loadedmetadata', () => { v.currentTime = Math.min(sn, v.duration || sn); }, { once: true });
  }

  function filmOynat() {
    const v = el.filmVideo;
    const s = v && typeof v.play === 'function' ? v.play() : null;
    if (s && typeof s.catch === 'function') s.catch(() => {});   // tarayıcı sesli oynatmaya izin vermezse duraklı kalır
  }

  function filmOynaticiyiBosalt() {
    const v = el.filmVideo;
    if (!filmOynatici.anahtar) return;
    Object.assign(filmOynatici, { anahtar: '', adres: '', hata: '' });
    filmOynatici.istek += 1;
    if (!v) return;
    if (typeof v.pause === 'function') v.pause();
    v.removeAttribute('src');
    if (typeof v.load === 'function') v.load();
  }

  // Sahne seçimi: listeden, şeritten, sıradaki sahneye geçerken
  function filmSahneSec(i, secenek = {}) {
    const n = state.autoFilmScenes.length;
    const yeni = Math.max(0, Math.min(i, n - 1));
    if (!secenek.sirali) filmSiraliBitir();
    filmMasa.secili = yeni;
    filmMasa.izle = 'sahne';
    filmMasa.izlenenCekim = null;
    filmMasa.kapsam = 'yalniz';
    filmCalisan.takip = filmMasa.etkin && filmCekilenSira() === yeni;
    if (!secenek.ayarda && filmMasa.sekme === 'ayar') filmSekmeAc('sahne');
    filmKaydet();
    filmEkraniYaz();
    filmPlaniIste();
    if (secenek.oynat || secenek.sn) filmIzleneniYukle(secenek);
  }

  // Şu an çekilen ya da onay bekleyen sahnenin sırası
  function filmCekilenSira() {
    const f = filmMasa.film;
    if (!f || !filmMasa.etkin) return -1;
    const no = f.bekleyen_sahne || (f.canli && f.canli.sahne) || f.aktif_sahne;
    return state.autoFilmScenes.findIndex(s => s.film_no === no);
  }

  function filmiIzle(secenek = {}) {
    if (filmMasa.etkin && !filmAdresi()) {      // "İlerleme": çekilen (ya da onay bekleyen) sahneye dön
      const i = filmCekilenSira();
      if (i !== -1) filmSahneSec(i);
      return;
    }
    filmSiraliBitir();
    filmCalisan.takip = false;
    filmMasa.izle = 'film';
    filmMasa.izlenenSurum = secenek.surum || null;
    if (secenek.surum) filmIslenmisiBirak();
    filmEkraniYaz();
    if (secenek.oynat || secenek.sn) filmIzleneniYukle(secenek);
  }

  // =========================================================================
  // 23d.3 ŞERİTTEKİ İMLEÇ
  // =========================================================================
  // Şerit taslağın sürelerini, film kendi zamanını kullanır: zincirde ilk kare atılır, erimede film kısalır.
  const filmBaslangici = (i) => state.autoFilmScenes.slice(0, i).reduce((t, s) => t + filmSn(s), 0);

  function filmParcalari() {
    const f = filmMasa.film;
    const rapor = f && f.rapor && Array.isArray(f.rapor.sahneler) ? f.rapor.sahneler.filter(x => x.son_sn > 0) : [];
    if (rapor.length) return rapor.map(x => ({ no: x.no, bas: x.bas_sn, son: x.son_sn }));
    let t = 0;
    return ((f && f.sahneler) || []).map(x => { const bas = t; t += x.kare / FILM_FPS; return { no: x.sahne, bas, son: t }; });
  }

  function filmImleci() {
    const v = el.filmVideo;
    if (!v || el.filmGoruntu.dataset.durum !== 'hazir' || !filmOynatici.adres) { filmSeridi.imlec(null); return; }
    const sn = v.currentTime || 0;
    if (filmMasa.izle === 'sahne') { filmSeridi.imlec(filmBaslangici(filmMasa.secili) + sn); return; }
    const parca = filmParcalari().filter(p => p.bas <= sn + 0.001).pop();
    const i = parca ? state.autoFilmScenes.findIndex(s => s.film_no === parca.no) : -1;
    filmSeridi.imlec(i === -1 || filmIslenmis || filmIzlenenSurum() ? null : filmBaslangici(i) + (sn - parca.bas));
  }

  // Cetvelde sürükleme: film varsa filmde, yoksa sahnenin kendi videosunda o ana gider
  function filmSeritteGit(sn) {
    let i = 0;
    while (i < state.autoFilmScenes.length - 1 && sn >= filmBaslangici(i + 1)) i += 1;
    const icinde = Math.max(0, sn - filmBaslangici(i));
    const s = state.autoFilmScenes[i];
    const parca = filmMasa.film && filmMasa.film.video_url && !filmIslenmis && s && s.film_no ? filmParcalari().find(p => p.no === s.film_no) : null;
    if (parca) {
      const yer = Math.min(parca.son - 0.02, parca.bas + icinde);
      if (filmMasa.izle !== 'film' || filmIzlenenSurum()) filmiIzle({ sn: yer });
      else filmIzleneniYukle({ sn: yer });
    } else if (filmIzlenenCekimi(i)) {
      if (i !== filmMasa.secili || filmMasa.izle !== 'sahne') filmSahneSec(i, { sn: icinde || 0.01 });
      else filmIzleneniYukle({ sn: icinde });
    }
  }

  function initFilmOynatici() {
    const v = el.filmVideo;
    if (!v) return;
    vtOynatici(v, el.filmCubuk);
    const dongu = () => { filmImleci(); if (!v.paused && !v.ended) requestAnimationFrame(dongu); };
    v.addEventListener('play', dongu);
    ['timeupdate', 'seeked', 'loadedmetadata'].forEach(o => v.addEventListener(o, filmImleci));
    v.addEventListener('timeupdate', () => { if (!v.paused) filmSeridindeGoster(el.filmSerit.querySelector('.serit-imlec:not([hidden])')); });
    v.addEventListener('ended', filmSiradaki);
    if (el.filmIzleFilm) el.filmIzleFilm.addEventListener('click', () => filmiIzle());
    if (el.filmIzleSahne) el.filmIzleSahne.addEventListener('click', () => {
      filmMasa.izle = 'sahne';
      filmCalisan.takip = filmCekilenSira() === filmMasa.secili;
      filmEkraniYaz();
    });
    if (el.btnFilmPafta) el.btnFilmPafta.addEventListener('click', () => {
      const c = filmIzlenenCekimi();
      if (c && c.video_url) openPaftaModal(c.video_url.replace(/video\.avi/, 'pafta_video.png'));
    });
  }

  // =========================================================================
  // 23d.4 ÇEKİM SÜRERKEN VE HATADA
  // =========================================================================
  // "Sahne 4/6 çekiliyor", "Sahne 4 yeniden çekiliyor (2/3)", "Film birleştiriliyor"
  function filmDurumCumlesi(f) {
    const c = f.canli || {};
    const no = c.sahne || f.aktif_sahne || 1;
    const yc = f.yeniden_cekim;
    if (f.durum === 'onay_bekliyor') return `Sahne ${f.bekleyen_sahne} onay bekliyor`;
    if (c.evre === 'birlestirme' || f.asama === 'birlestiriliyor' || f.durum === 'birlestiriliyor') return 'Film birleştiriliyor';
    if (yc) return `Sahne ${no} yeniden çekiliyor${yc.hedefler && yc.hedefler.length > 1 ? ` (${Math.min(yc.biten + 1, yc.hedefler.length)}/${yc.hedefler.length})` : ''}`;
    return `Sahne ${no}/${f.toplam_sahne} çekiliyor`;
  }

  const filmCekimOrani = () => { const c = filmMasa.film && filmMasa.film.canli; return c ? (c.yuzde || 0) / 100 : 0; };

  function filmBeklemeYaz() {
    const f = filmMasa.film;
    const c = (f && f.canli) || { evre: 'hazirlik', adim: 0, toplam_adim: 6, yuzde: 0 };
    const t = (f && f.tahmin) || {};
    const birlesme = c.evre === 'birlestirme';
    const x = f && c.sahne ? (f.sahneler || []).find(s => s.sahne === c.sahne) : null;
    filmMetin(el.filmBeklemeSahne, f ? filmDurumCumlesi(f) : 'Film başlıyor');
    filmMetin(el.filmBeklemeIs, x ? `${x.ad}, ${vtSureKare(x.kare)}` : filmAdi());
    const evre = birlesme ? '' : (c.ikinci_deneme ? `Bellek yetmedi, sahne ${c.sahne} bir kez daha deneniyor.` : GORUNTU_EVRE[c.evre] || GORUNTU_EVRE.hazirlik);
    const adim = c.evre === 'ornekleme' && !c.ikinci_deneme && c.adim ? `, adım ${c.adim}/${c.toplam_adim}` : '';
    const kalan = c.asildi ? 'Beklenenden uzun sürüyor' : (t.kalan_yazi || '');
    filmMetin(el.filmBeklemeKalan, birlesme ? 'Film birleştiriliyor' : (kalan || evre));
    filmMetin(el.filmBeklemeEvre, birlesme ? 'Sahneler tek videoda toplanıyor.' : (kalan ? `${evre}${adim}` : ''));
    filmMetin(el.filmBeklemeGecen, c.gecen_sn ? `${vtSayac(c.gecen_sn)} geçti` : '');
    filmMetin(el.filmBeklemeBitis, !birlesme && !c.asildi && t.kalan_sn >= 60
      ? `Bitiş yaklaşık ${new Date(Date.now() + t.kalan_sn * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })}` : '');
    filmGoster(el.filmBeklemeSerit, !birlesme);
    filmBeklemeSeridiYaz(c);
  }

  function filmBeklemeSeridiYaz(c) {
    const serit = el.filmBeklemeSerit;
    if (!serit) return;
    const adim = c.toplam_adim || 6;
    filmYaz(serit, '<span class="bekleme-kare"></span>'.repeat(adim + 3)
      + ['İstem', 'Görüntü', 'Video ve ses', 'Denetim'].map(a => `<span class="bekleme-ad">${a}</span>`).join(''));
    const kareler = [...serit.querySelectorAll('.bekleme-kare')];
    const etkin = { hazirlik: 0, metin: 0, ornekleme: 1 + Math.min(c.adim || 0, adim - 1), cozme: 1 + adim, kapi: 2 + adim }[c.evre] || 0;
    // Evrelerin payı bu kartta ölçülen süreler: istem %27, görüntü %57, yazma %12, denetim %4
    const bas = etkin === 0 ? 0 : (etkin <= adim ? 27 + (57 / adim) * (etkin - 1) : (c.evre === 'cozme' ? 84 : 96));
    const boy = etkin === 0 ? 27 : (etkin <= adim ? 57 / adim : (c.evre === 'cozme' ? 12 : 4));
    kareler.forEach((k, i) => {
      k.dataset.hal = i < etkin ? 'bitti' : (i === etkin ? 'simdi' : 'bekliyor');
      filmDolu(k, i === etkin ? Math.round(100 * Math.min(0.97, Math.max(0.04, ((c.yuzde || 0) - bas) / boy))) : 0);
    });
  }

  function filmHataYaz() {
    const f = filmMasa.film;
    const x = filmdekiSahne(filmMasa.secili);
    const birlesme = f.durum === 'kismen_tamamlandi' || f.hata_turu === 'BIRLESTIRME';
    filmMetin(el.filmHataBaslik, birlesme ? 'Film birleştirilemedi' : `Sahne ${x ? x.sahne : f.aktif_sahne} çekilemedi`);
    filmMetin(el.filmHataMetni, f.hata_aciklama || vtMotorHatasi(f.hata));
    filmMetin(el.filmHataCozum, f.hata_cozum || '');
    if (el.btnAutoFilmRetry) el.btnAutoFilmRetry.disabled = filmMasa.istek || filmMasa.etkin;
  }

  // =========================================================================
  // 23d.5 GÖRÜNTÜNÜN ALTINDAKİ EYLEMLER
  // =========================================================================
  function filmEylemYaz(hal, f) {
    const adres = filmAdresi();
    const hazir = f ? filmHazirSayisi() : 0;
    const goster = hal === 'hazir' && !!f;
    filmGoster(el.filmEylem, goster);
    if (!goster) return;
    const sirali = !f.video_url && hazir > 1;
    let yazi = `${f.baslik || 'Film'} hazır, ${vtSayac(f.net_sure_sn)}`;
    if (filmIslenmis) yazi = 'Filmin işlenmiş hâli hazır.';
    else if (filmMasa.etkin && !f.video_url) yazi = f.durum === 'onay_bekliyor' ? `Sahne ${f.bekleyen_sahne} onay bekliyor` : filmDurumCumlesi(f);
    else if (!f.video_url) yazi = `Film yarım kaldı, ${hazir}/${f.toplam_sahne} sahne hazır`;
    filmMetin(el.filmOzetYazi, yazi);
    filmGoster(el.btnFilmAsil, !!filmIslenmis);
    filmGoster(el.btnFilmSirali, sirali);
    if (el.btnFilmSirali) el.btnFilmSirali.setAttribute('aria-pressed', String(filmOynatici.sirali));
    filmGoster(el.filmFilmEylem, !!adres);
    if (el.btnFilmIndir && adres) {
      el.btnFilmIndir.href = adres;
      el.btnFilmIndir.download = (filmIslenmis && filmIslenmis.dosya) || `${filmDosyaAdi(f.baslik)}.mp4`;
    }
  }

  function filmDosyaAdi(ad) {
    return String(ad || 'film').replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'film';
  }
