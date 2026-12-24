// VideoTurko Studio: 23j. Film açma (sayfa açılışı, son filmler, mini dizinin bölümü)

  // Sunucudaki filmin sahneleri ve ayarları masadaki taslak olur
  function filmdenTaslak(cekimler) {
    const a = cekimler.ayarlar || {};
    return {
      sahneler: cekimler.sahneler.map((x, i) => {
        const s = filmSahneKur({ name: x.ad, frames: x.kare, baglanti: x.baglanti, prompt: x.istem }, i);
        s.film_no = x.sahne;
        if (x.ilk_kare) s.ilk_kare = { path: x.ilk_kare, url: x.ilk_kare_url };
        return s;
      }),
      ayar: {
        ad: cekimler.baslik || '',
        en: a.genislik || FILM_AYAR_ILK.en,
        boy: a.yukseklik || FILM_AYAR_ILK.boy,
        fps: a.fps || FILM_FPS,
        onay: !!a.onayli_mod,
        ses: a.ses_esitle !== false,
        onbellek: a.onbellek !== false,
        tekAsama: a.tek_asama !== false,
      },
    };
  }

  // sahneler, baslik: film sunucudan henüz okunamıyorsa (yeni başladı) gösterilecek hâl
  async function filmAc(id, { sahneler = null, baslik = '' } = {}) {
    const onceki = state.autoFilmScenes.length && filmMasa.id !== id && (!filmMasa.id || filmUretimGerekli()) ? filmTaslagiAl() : null;
    const kimlik = encodeURIComponent(id);
    let data = null;
    let cekimler = null;
    try {
      [data, cekimler] = await Promise.all([filmIste(`/api/film/status?film_id=${kimlik}`), filmIste(`/api/film/takes?film_id=${kimlik}`)]);
    } catch (e) {
      if (!sahneler) { vtBildir(e.message, 'dikkat'); return; }
    }
    const taslak = cekimler ? filmdenTaslak(cekimler) : {
      sahneler: sahneler.map((s, i) => Object.assign(filmSahneKur({ ...s, frames: s.frames || 192, baglanti: s.baglanti || 'kesme' }, i), { film_no: i + 1 })),
      ayar: { ad: baslik },
    };
    filmTaslagiKoy({ ...taslak, not: el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value : '', id });
    Object.assign(filmMasa, { film: data && data.film, etkin: !!(data && data.is_active), cekimler, sekme: 'sahne' });
    if (!data || data.is_active) {
      filmCalisan.takip = true;
      await filmIzlemeyeBasla(id);
    } else {
      filmAcilaniGoster(data.film);
    }
    filmEkraniYaz();
    if (onceki) vtBildir('Masadaki taslak saklandı.', 'bilgi', { sure: 12000, eylem: { metin: 'Önceki taslağa dön', calistir: () => filmTaslagaDon(onceki) } });
  }

  // Açılan filmde ilk görünen: karar bekleyen sonuç, hatalı sahne, yoksa filmin kendisi
  function filmAcilaniGoster(film) {
    if (!film) return;
    filmTamamlanmayiBekle(film);
    const r = film.son_islem;
    const hatali = (film.sahneler || []).find(x => x.durum === 'hata');
    if (r && r.sahne && ['korundu', 'hata', 'yarida_kaldi'].includes(r.sonuc) && r.tarih !== filmKapananSonuc()) {
      filmSahneyeGec(filmSirasi(r.sahne), r.sonuc === 'korundu' ? (r.cekimler || {})[String(r.sahne)] || null : null);
    } else if (hatali) {
      filmSahneyeGec(filmSirasi(hatali.sahne));
    } else if (film.video_url || film.durum === 'kismen_tamamlandi') {
      filmMasa.izle = 'film';
    }
  }

  // Masadaki filmin durumunu ve çekimlerini yeniden okur. Film silinmişse taslak filmsiz kalır.
  async function filmiTazele() {
    const id = filmMasa.id;
    if (!id) return;
    try {
      const data = await filmIste(`/api/film/status?film_id=${encodeURIComponent(id)}`);
      if (id !== filmMasa.id || !data.film) return;
      Object.assign(filmMasa, { film: data.film, etkin: !!data.is_active });
      await filmCekimleriAl();
      if (data.is_active) {
        filmCalisan.takip = true;
        await filmIzlemeyeBasla(id);
      } else {
        filmAcilaniGoster(data.film);
      }
    } catch (e) {
      if (e.kod === 404 && id === filmMasa.id) filmBagla(null);
    }
  }

  // Sunucuda süren film varsa izlemeye başlar (başka sekmeden ya da mini diziden başlatılmış olabilir)
  async function filmSureniBul() {
    if (filmCalisan.id) return;
    try {
      const data = await filmIste('/api/film/status');
      if (!data.is_active || !data.film || filmCalisan.id) return;
      if (!state.autoFilmScenes.length) await filmAc(data.film.film_id);
      else await filmIzlemeyeBasla(data.film.film_id);
    } catch (e) { /* film yok */ }
  }

  async function filmAcilis() {
    if (filmMasa.id) await filmiTazele();
    await filmSureniBul();
    if (!state.autoFilmScenes.length) filmSonlariAl();
    filmEkraniYaz();
    filmPlaniIste();
  }
