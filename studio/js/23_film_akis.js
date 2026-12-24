// VideoTurko Studio: 23g. Üretimin akışı (üret, devam et, durdur, durumu izleme, bitince ne olur)
// Uzun işler sunucuda arka planda sürer; ekran /api/film/status yanıtından çizilir.

  const FILM_YOKLAMA_MS = 1500;
  const FILM_TAMAMLANMA_MS = 15000;

  // Sunucuda süren film; ekrandakinden farklı olabilir (mini dizi, başka sekme). O zaman sol altta söylenir.
  const filmCalisan = {
    id: null,
    film: null,
    duruyor: false,     // durdurma istendi, sahne kapanıyor
    takip: true,        // ekran çekilen sahneyi gösteriyor; kullanıcı başka sahne seçince kapanır
    onaydan: '',        // gönderilen onay kararının ait olduğu an; durum bundan ayrılınca düğmeler açılır
    tamamlanma: null,   // yarım kalan değişikliği bekleyen zamanlayıcı
  };
  const filmOranlar = { is: '', film: 0, sahne: '', cekim: 0 };   // gösterilen en büyük yüzdeler: tahmin geri gitmez
  let filmSoruluyor = false;

  // =========================================================================
  // 23g.1 DURUMU İZLEME
  // =========================================================================
  function filmIzlemeyeBasla(id) {
    if (filmCalisan.id !== id) Object.assign(filmCalisan, { id, film: null, duruyor: false });
    filmOranlar.is = '';
    clearInterval(state.filmPollInterval);
    state.filmPollInterval = vtYokla('film', filmYokla, FILM_YOKLAMA_MS);
    return filmYokla();
  }

  function filmIzlemeyiBirak() {
    clearInterval(state.filmPollInterval);
    state.filmPollInterval = null;
    Object.assign(filmCalisan, { id: null, film: null, duruyor: false, onaydan: '' });
    state.isFilmGenerating = false;
    vtDurum('film', null);
    if (typeof fetchStatus === 'function') fetchStatus();   // yoksa üst çubuk ortak sorguya kadar "Film üretiliyor" der
  }

  async function filmYokla() {
    const id = filmCalisan.id;
    if (!id || filmSoruluyor) return;
    filmSoruluyor = true;
    try {
      const data = await filmIste(`/api/film/status?film_id=${encodeURIComponent(id)}`);
      if (id === filmCalisan.id && data.film) await filmDurumuAl(data.film, !!data.is_active);
    } catch (e) {
      // Bağlantı kesilirse üstteki şerit söyler, sorgu sürer. Film silindiyse izleme biter.
      if (e.kod === 404 && id === filmCalisan.id) {
        filmIzlemeyiBirak();
        if (filmMasa.id === id) filmBagla(null);
        filmEkraniYaz();
      }
    } finally {
      filmSoruluyor = false;
    }
  }

  // Yüzde tahminden gelir ve azalabilir; ekranda hep gösterilen en büyük değer kalır
  function filmYuzdeyiKoru(film) {
    const yc = film.yeniden_cekim;
    const c = film.canli;
    const is = `${film.film_id} ${yc ? `${yc.sahne} ${yc.tohum}` : ''}`;
    if (filmOranlar.is !== is) Object.assign(filmOranlar, { is, film: 0, sahne: '', cekim: 0 });
    if (film.tahmin) film.tahmin.yuzde = filmOranlar.film = Math.max(filmOranlar.film, film.tahmin.yuzde || 0);
    if (!c || !c.sahne) return;
    const x = (film.sahneler || []).find(s => s.sahne === c.sahne);
    const sahne = `${c.sahne} ${x ? x.cekim_sayisi : 0} ${!!c.ikinci_deneme}`;
    if (filmOranlar.sahne !== sahne) Object.assign(filmOranlar, { sahne, cekim: 0 });
    c.yuzde = filmOranlar.cekim = Math.max(filmOranlar.cekim, c.yuzde || 0);
  }

  // Üst çubuktaki cümle bütün alanlardan görünür
  function filmUstDurum(film) {
    const onay = film.durum === 'onay_bekliyor';
    const t = film.tahmin || {};
    vtDurum('film', {
      metin: filmDurumCumlesi(film),
      kalan_sn: onay || (film.canli && film.canli.asildi) ? null : t.kalan_sn,
      oran: (t.yuzde || 0) / 100,
      durum: onay ? 'onay_bekliyor' : 'cekiliyor',
      alan: 'film',
    });
  }

  async function filmDurumuAl(film, etkin) {
    const ekranda = film.film_id === filmMasa.id;
    const onceki = ekranda ? filmMasa.film : filmCalisan.film;
    filmYuzdeyiKoru(film);
    filmCalisan.film = film;
    state.isFilmGenerating = etkin;
    if (ekranda) Object.assign(filmMasa, { film, etkin });
    if (filmCalisan.onaydan && filmOnayAni(film) !== filmCalisan.onaydan) {
      filmCalisan.onaydan = '';
      filmMasa.istek = false;
    }
    if (!etkin) { await filmBitti(film, onceki); return; }
    filmUstDurum(film);
    if (film.durum === 'onay_bekliyor' && filmOnayAni(film) !== filmOnayAni(onceki)) await filmOnayaGec(film, ekranda);
    else if (ekranda) {
      if (film.durum === 'calisiyor' && filmCalisan.takip) filmSahneyeGec(filmSirasi((film.canli && film.canli.sahne) || film.aktif_sahne));
      if (!filmMasa.cekimler || filmCekimToplami(film) !== filmCekimToplami(onceki)) await filmCekimleriAl();
    }
    filmEkraniYaz();
  }

  const filmSirasi = (sahneNo) => state.autoFilmScenes.findIndex(s => s.film_no === sahneNo);
  const filmCekimToplami = (f) => ((f && f.sahneler) || []).map(x => x.cekim_sayisi).join(' ');

  // Seçimi kullanıcı değil film değiştiriyor: takip sürer, sekme yerinde kalır
  function filmSahneyeGec(i, cekim = null) {
    if (i < 0 || i >= state.autoFilmScenes.length) return;
    if (i === filmMasa.secili && filmMasa.izle === 'sahne' && filmMasa.izlenenCekim === cekim) return;
    filmSiraliBitir();
    Object.assign(filmMasa, { secili: i, izle: 'sahne', izlenenCekim: cekim, kapsam: 'yalniz' });
    filmKaydet();
  }

  async function filmCekimleriAl() {
    const id = filmMasa.id;
    if (!id) return;
    try {
      const data = await filmIste(`/api/film/takes?film_id=${encodeURIComponent(id)}`);
      if (id !== filmMasa.id) return;
      filmMasa.cekimler = data;
    } catch (e) { return; }
    // Elle girilen tohum çekime dönüştüyse seçim "Yeni tohum"a döner; yoksa sonraki çekim aynısını verirdi
    state.autoFilmScenes.forEach((s, i) => {
      const t = filmdekiCekimler(i);
      const c = t && t.cekimler.find(x => x.etkin);
      if (c && s.tohumKip === 'elle' && filmTohumOku(s.seed) === c.tohum) { delete s.tohumKip; delete s.seed; }
    });
    filmKaydet();
  }

  // =========================================================================
  // 23g.2 ONAY ANI VE BİTİŞ
  // =========================================================================
  // Film alanı açıksa kutu bildirimi; başka alandaysa "Göster" düğmeli bildirim. Ses ve masaüstü bildirimi ikisinde de var.
  // ekranda: aynı cümle ortada zaten yazıyor, kutu açılmaz.
  function filmHaberVer(baslik, metin, tur, { ekranda = false } = {}) {
    if (vtAlan === 'film' && !document.hidden && !ekranda) vtBildir(metin || baslik, tur, { baslik: metin ? baslik : '' });
    if (typeof sendDesktopNotification === 'function') sendDesktopNotification(baslik, metin, tur, 'film');
  }

  async function filmOnayaGec(film, ekranda) {
    const no = film.bekleyen_sahne;
    if (ekranda) {
      await filmCekimleriAl();
      filmSahneyeGec(filmSirasi(no));
      if (filmMasa.sekme === 'ayar') filmMasa.sekme = 'sahne';
      filmEkraniYaz();
      filmIzleneniYukle({ oynat: vtAlan === 'film' && !document.hidden });
    }
    if (typeof sendDesktopNotification === 'function') {
      sendDesktopNotification(`Sahne ${no} onay bekliyor`, 'Sahneyi izleyin. Yeniden çekerseniz bu çekim de saklanır.', 'info', 'film');
    }
  }

  async function filmBitti(film, onceki) {
    const ekranda = film.film_id === filmMasa.id;
    const duruyordu = filmCalisan.duruyor;
    filmIzlemeyiBirak();
    filmMasa.istek = false;
    filmSureleri.clear();
    if (typeof window.vtRefreshSeriesList === 'function') window.vtRefreshSeriesList();
    if (ekranda) await filmCekimleriAl();
    filmTamamlanmayiBekle(film);
    if (film.son_islem) filmIslemSonucunuGoster(film, ekranda);
    else filmUretimSonucunuGoster(film, ekranda, duruyordu || (onceki && onceki.durum !== film.durum));
    filmEkraniYaz();
    filmPlaniIste();
    filmSonlariAl();
    filmSureniBul();
  }

  // Yeni çekimler yerleşirken bir dosya kilitliyse ya da disk dolduysa değişiklik yarım kalır. Engel kalkınca sunucu
  // işi durum isteği sırasında tamamlar: film ekrandayken arada bir sorulur, sayfayı yenilemek gerekmez.
  function filmTamamlanmayiBekle(film) {
    clearTimeout(filmCalisan.tamamlanma);
    if (!film || !film.son_islem || film.son_islem.hata_turu !== 'YARIM_DEGISIM') return;
    const bekliyor = () => film.film_id === filmMasa.id && !filmMasa.etkin;
    const sor = async () => {
      if (!bekliyor()) return;
      if (vtAlan === 'film' && !document.hidden) {
        try {
          const { film: simdi } = await filmIste(`/api/film/status?film_id=${encodeURIComponent(film.film_id)}`);
          if (!bekliyor()) return;
          if (!simdi.son_islem || simdi.son_islem.hata_turu !== 'YARIM_DEGISIM') {
            filmMasa.film = simdi;
            await filmBitti(simdi, film);
            return;
          }
        } catch (e) { /* bağlantı kesikse üst şerit söyler */ }
      }
      filmCalisan.tamamlanma = setTimeout(sor, FILM_TAMAMLANMA_MS);
    };
    filmCalisan.tamamlanma = setTimeout(sor, FILM_TAMAMLANMA_MS);
  }

  // Yeniden çekme, çekim seçme, sürüme dönme, yeniden birleştirme bitti. Cümleler sunucudan gelir.
  function filmIslemSonucunuGoster(film, ekranda) {
    const r = film.son_islem;
    const tamam = r.sonuc === 'tamam';
    if (ekranda && r.sahne) filmSahneyeGec(filmSirasi(r.sahne), !tamam && r.cekimler && r.cekimler[String(r.sahne)] ? r.cekimler[String(r.sahne)] : null);
    if (ekranda && tamam && !r.sahne) { filmIslenmisiBirak(); filmMasa.izle = 'film'; }
    // O sahnenin uyarı kutusunda yazan cümle bildirimde yinelenmez
    const kutuda = ekranda && !!r.sahne && ['korundu', 'hata', 'yarida_kaldi'].includes(r.sonuc);
    if (kutuda) filmMasa.sekme = 'sahne';
    const ek = tamam && r.tur === 'birlestir' ? 'Önceki hâli Sürümler listesinde.' : (film.uyari && tamam ? film.uyari : (r.cozum || ''));
    filmHaberVer(r.mesaj, ek, tamam ? 'success' : (r.sonuc === 'durduruldu' ? 'info' : 'warn'), { ekranda: kutuda });
    // Uyarı kutusu ancak o sahne ekrandaysa görünür; durdurma ve başarı için kutu gerekmez
    if (ekranda && !r.sahne && !tamam) film.son_islem = null;
  }

  function filmUretimSonucunuGoster(film, ekranda, haber) {
    const ad = film.baslik || 'Film';
    const hazir = (film.sahneler || []).filter(x => x.durum === 'hazir').length;
    if (film.durum === 'tamamlandi') {
      if (ekranda && film.video_url) { filmIslenmisiBirak(); filmSiraliBitir(); filmMasa.izle = 'film'; }
      filmHaberVer(`${ad} hazır, ${vtSayac(film.net_sure_sn)}`, film.uyari || '', film.uyari ? 'warn' : 'success');
    } else if (film.durum === 'hata' || film.durum === 'kismen_tamamlandi') {
      const birlesme = film.durum === 'kismen_tamamlandi' || film.hata_turu === 'BIRLESTIRME';
      const sahne = (film.sahneler || []).find(x => x.durum === 'hata');
      const no = sahne ? sahne.sahne : film.aktif_sahne;
      if (ekranda && !birlesme) filmSahneyeGec(filmSirasi(no));
      if (ekranda && birlesme) filmMasa.izle = 'film';
      const baslik = birlesme ? 'Film birleştirilemedi' : `Sahne ${no} çekilemedi`;
      filmHaberVer(baslik, film.hata_aciklama || vtMotorHatasi(film.hata), 'error', { ekranda });
      if (vtAlan !== 'film') vtDurum('film', { metin: baslik, durum: 'hata', alan: 'film' });
    } else if (haber) {
      filmHaberVer('Film durduruldu', hazir ? `Hazır ${hazir} sahne duruyor, devam edebilirsiniz.` : '', 'info');
    }
  }

  // =========================================================================
  // 23g.3 İSTEKLER
  // =========================================================================
  // Ekrandaki filmde bir iş başlatır; sunucunun yanıtını, olmadıysa null döndürür.
  // hafif: ekran kartı kullanmaz, birkaç saniye sürer; görüntü yerinde kalır.
  async function filmIsYolla(yol, govde, { onaydan = '', hafif = false } = {}) {
    if (filmMasa.istek) return null;
    filmMasa.istek = true;
    filmEkraniYaz();
    try {
      const data = await filmIste(yol, govde);
      filmCalisan.onaydan = onaydan;
      filmCalisan.takip = !hafif;
      if (onaydan) setTimeout(() => { if (filmCalisan.onaydan === onaydan) { filmCalisan.onaydan = ''; filmMasa.istek = false; filmEkraniYaz(); } }, 8000);
      await filmIzlemeyeBasla(data.film_id || filmMasa.id);
      return data;
    } catch (e) {
      vtBildir(e.message, 'dikkat');
      return null;
    } finally {
      if (!filmCalisan.onaydan) filmMasa.istek = false;
      filmEkraniYaz();
    }
  }

  async function filmUret() {
    const s = state.autoFilmScenes;
    if (filmMasa.istek || filmMasa.etkin) return;
    if (!s.length) { vtBildir('Henüz sahne yok. Sahne ekleyin ya da senaryo yapıştırın.', 'dikkat'); return; }
    const bos = s.findIndex(x => !x.prompt.trim());
    if (bos !== -1) {
      filmSahneSec(bos);
      filmSekmeAc('sahne');
      vtAlanHatasi(el.filmSahneIstem, `Sahne ${bos + 1} istemi boş.`);
      return;
    }
    if (!s.every((_, i) => filmTohumDenetle(i))) return;
    filmMasa.istek = true;
    filmEkraniYaz();
    try {
      const data = await filmIste('/api/film/start', filmGovdesi());
      s.forEach((x, i) => { x.film_no = i + 1; });
      filmBagla(data.film_id);
      filmCalisan.takip = true;
      await filmIzlemeyeBasla(data.film_id);
    } catch (e) {
      vtBildir(e.message, 'dikkat');
    } finally {
      filmMasa.istek = false;
      filmEkraniYaz();
    }
  }

  // Yarım filmi sürdürür; bütün sahneleri hazır ama birleşmemiş filmi yeniden birleştirir
  function filmDevamEt() {
    const f = filmMasa.film;
    if (!f || filmMasa.etkin) return;
    if (f.durum === 'kismen_tamamlandi') filmIsYolla('/api/film/restitch', { film_id: filmMasa.id, ses_esitle: filmAyar.ses });
    else filmIsYolla('/api/film/resume', { film_id: filmMasa.id });
  }

  function filmYenidenBirlestir() {
    if (filmMasa.id && !filmMasa.etkin) filmIsYolla('/api/film/restitch', { film_id: filmMasa.id, ses_esitle: filmAyar.ses }, { hafif: true });
  }

  async function filmDurdur() {
    const f = filmMasa.film;
    if (!f || !filmMasa.etkin || filmCalisan.duruyor) return;
    const hazir = filmHazirSayisi();
    const yarim = 'Şu an çekilen sahne yarım kalır.';
    const evet = await vtOnay({
      baslik: f.yeniden_cekim ? 'Yeniden çekim durdurulsun mu?' : 'Film durdurulsun mu?',
      metin: f.yeniden_cekim ? 'Film eski hâliyle kalır, süren çekim kaydedilmez.'
        : (hazir ? `Hazır ${hazir} sahne durur, sonra devam edebilirsiniz.${f.durum === 'onay_bekliyor' ? '' : ` ${yarim}`}` : `Sonra devam edebilirsiniz. ${yarim}`),
      onayMetni: 'Durdur',
      vazgecMetni: 'Devam etsin',
    });
    if (!evet || !filmMasa.etkin) return;
    filmCalisan.duruyor = true;
    filmEkraniYaz();
    try {
      await filmIste('/api/film/cancel', {});
    } catch (e) {
      filmCalisan.duruyor = false;
      vtBildir(e.message, 'dikkat');
    }
    await filmYokla();
    filmEkraniYaz();
  }

  function initFilmAkisi() {
    const tikla = (d, is) => { if (d) d.addEventListener('click', is); };
    tikla(el.btnAutoFilmStart, filmUret);
    tikla(el.btnAutoFilmResume, filmDevamEt);
    tikla(el.btnAutoFilmCancel, filmDurdur);
    tikla(el.btnFilmBaskaAc, () => { if (filmCalisan.id) filmAc(filmCalisan.id); });
    // Hata ekranındaki düğme: taslak değiştiyse yeni hâliyle üretir, değişmediyse kaldığı yerden sürdürür
    tikla(el.btnAutoFilmRetry, () => (filmUretimGerekli() ? filmUret() : filmDevamEt()));
    document.addEventListener('visibilitychange', () => { if (!document.hidden) filmYokla(); });
    document.addEventListener('vt:alan', (e) => {
      if (e.detail.alan !== 'film') return;
      if (!filmCalisan.id) vtDurum('film', null);
      filmSeciliyiGoster(true);
    });
  }
