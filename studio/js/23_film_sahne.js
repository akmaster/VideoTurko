// VideoTurko Studio: 23e. Film masasının sağ bölmesi, "Sahne" sekmesi (ad, istem, tohum, süre, geçiş, ilk kare)
// Çekimler listesi ve yeniden çekme kararı 23_film_cekim.js'dedir.

  // =========================================================================
  // 23e.1 SEKMELER
  // =========================================================================
  // Sahne yokken yalnız "Film ayarları" vardır
  const filmAcikSekme = () => (state.autoFilmScenes.length && filmMasa.sekme !== 'ayar' ? 'sahne' : 'ayar');

  function filmSekmeAc(ad, odak = false) {
    filmMasa.sekme = ad;
    filmSekmeleriYaz();
    if (odak) (filmAcikSekme() === 'ayar' ? el.filmSekmeAyar : el.filmSekmeSahne).focus();
  }

  function filmSekmeleriYaz() {
    const acik = filmAcikSekme();
    [['sahne', el.filmSekmeSahne, el.filmPanelSahne], ['ayar', el.filmSekmeAyar, el.filmPanelAyar]].forEach(([ad, dugme, panel]) => {
      if (!dugme || !panel) return;
      dugme.setAttribute('aria-selected', String(ad === acik));
      dugme.tabIndex = ad === acik ? 0 : -1;
      panel.hidden = ad !== acik;
    });
    filmGoster(el.filmSekmeSahne, state.autoFilmScenes.length > 0);
    filmSahneAyagiYaz();
  }

  // =========================================================================
  // 23e.2 SEÇİLİ SAHNE
  // =========================================================================
  // Yazılan alanın değeri yalnız dışarıdan değiştiyse yazılır; imleç yerinde kalır, eski değerin uyarısı kalkar
  function filmDeger(girdi, deger) {
    if (!girdi || girdi.value === deger) return;
    girdi.value = deger;
    if (girdi.getAttribute('aria-invalid')) vtAlanHatasi(girdi, '');
  }

  function filmBolutSec(kap, ad, deger) {
    if (!kap) return;
    kap.querySelectorAll('button').forEach(b => {
      const secili = b.dataset[ad] === deger;
      b.classList.toggle('active', secili);
      b.setAttribute('aria-pressed', String(secili));
    });
  }

  function filmSahneyiYaz() {
    filmSekmeleriYaz();
    const i = filmMasa.secili;
    const s = filmSeciliSahne();
    if (!s) return;
    const kilitli = filmKilitli();
    const onayda = filmOnaydaMi(i);
    const n = state.autoFilmScenes.length;
    if (el.filmSahnePlaka) filmYaz(el.filmSahnePlaka, vtPlaka(i + 1, filmSahneDurumu(i), 'plaka-buyuk'));
    filmDeger(el.filmSahneAdi, s.name);
    if (el.filmSahneAdi) el.filmSahneAdi.readOnly = kilitli;

    if (el.filmSahneMenu) {
      const ac = { ekle: !kilitli && n < FILM_SAHNE_SINIRI, one: !kilitli && i > 0, geri: !kilitli && i < n - 1, indir: !!filmIzlenenCekimi(i), cikar: !kilitli };
      el.filmSahneMenu.querySelectorAll('[data-sahne-is]').forEach(b => { b.disabled = !ac[b.dataset.sahneIs]; });
    }

    filmDeger(el.filmSahneIstem, s.prompt);
    if (el.filmSahneIstem) {
      el.filmSahneIstem.readOnly = kilitli && !onayda;
      el.filmSahneIstem.title = kilitli && !onayda ? 'Film çekilirken istem değişmez.' : '';
    }
    filmGoster(el.btnFilmIstemCevir, !kilitli || onayda);
    filmGoster(el.btnFilmIstemGeri, (!kilitli || onayda) && filmGeriIstemi(i) !== null);

    filmTohumuYaz(i, kilitli && !onayda);
    filmSureyiYaz(s, kilitli);

    filmGoster(el.filmBolumGecis, i > 0);
    filmBolutSec(el.filmGecisSecimi, 'gecis', s.baglanti);
    if (el.filmGecisSecimi) el.filmGecisSecimi.querySelectorAll('button').forEach(b => { b.disabled = kilitli; });

    filmIlkKareyiYaz(s, kilitli);
    filmSahneUyarisiYaz(i);
    filmCekimleriYaz(i);
  }

  function filmSureyiYaz(s, kilitli) {
    const k = el.filmSahneSure;
    if (!k) return;
    const uygun = filmUygunKareler(s);
    const sira = uygun.includes(s.frames) ? uygun.indexOf(s.frames) : uygun.length - 1;
    k.max = uygun.length - 1;
    if (Number(k.value) !== sira) k.value = sira;
    k.disabled = kilitli;
    k.setAttribute('aria-valuetext', vtSureKare(s.frames));
    k.title = `Bu kartta en çok ${vtSayi(uygun[uygun.length - 1] / FILM_FPS)} sn${s.baglanti === 'zincir' ? ' (zincirde)' : ''}`;
    filmDolu(k, uygun.length > 1 ? (100 * sira) / (uygun.length - 1) : 100);
    filmYaz(el.filmSureYazi, `<strong>${vtSayi(filmSn(s))} sn</strong> (${s.frames} kare)`);
  }

  // =========================================================================
  // 23e.3 TOHUM
  // =========================================================================
  // yeni: rastgele, ayni: izlenen çekiminki, elle: s.seed. Çekimi olmayan sahnede "aynı" yoktur.
  function filmTohumKipi(i) {
    const s = state.autoFilmScenes[i];
    const kip = (s && s.tohumKip) || 'yeni';
    return kip === 'ayni' && !filmIzlenenCekimi(i) ? 'yeni' : kip;
  }

  function filmTohumuYaz(i, kilitli) {
    const s = state.autoFilmScenes[i];
    const f = filmdekiSahne(i);
    const c = filmIzlenenCekimi(i);
    const kip = filmTohumKipi(i);
    filmMetin(el.filmTohumYazi, c && c.tohum !== null && c.tohum !== undefined ? String(c.tohum) : (f && f.tohum !== null && f.tohum !== undefined ? String(f.tohum) : ''));
    filmBolutSec(el.filmTohumSecimi, 'tohum', kip);
    if (el.filmTohumSecimi) {
      el.filmTohumSecimi.querySelectorAll('button').forEach(b => {
        b.disabled = kilitli;
        if (b.dataset.tohum === 'ayni') b.hidden = !c;
      });
    }
    filmGoster(el.filmTohumElle, kip === 'elle');
    filmDeger(el.filmTohumElle, s.seed === undefined || s.seed === null ? '' : String(s.seed));
    if (el.filmTohumElle) el.filmTohumElle.readOnly = kilitli;
  }

  function filmTohumSec(kip, tohum) {
    const s = filmSeciliSahne();
    if (!s) return;
    s.tohumKip = kip;
    if (tohum !== undefined) s.seed = tohum;
    filmDegisti();
    if (kip === 'elle' && el.filmTohumElle && tohum === undefined) el.filmTohumElle.focus();
  }

  // Elle girilen tohum geçersizse alanın altında söyler ve false döner
  function filmTohumDenetle(i) {
    const s = state.autoFilmScenes[i];
    if (filmTohumKipi(i) !== 'elle' || filmTohumOku(s.seed) !== null) return true;
    if (i !== filmMasa.secili) filmSahneSec(i);
    filmSekmeAc('sahne');
    vtAlanHatasi(el.filmTohumElle, 'Tohum 0 ile 2147483647 arasında bir sayı olmalı.');
    return false;
  }

  // =========================================================================
  // 23e.4 İSTEM: geri alma ve çeviri
  // =========================================================================
  // Dönülecek istem: çeviriden önceki, yoksa filmdeki. Aynıysa null.
  function filmGeriIstemi(i) {
    const s = state.autoFilmScenes[i];
    if (s.geri !== undefined && s.geri !== null && s.geri !== s.prompt) return s.geri;
    return filmIstemDegisti(i) ? filmdekiIstem(i) : null;
  }

  function filmIstemiGeriAl() {
    const s = filmSeciliSahne();
    const geri = s ? filmGeriIstemi(filmMasa.secili) : null;
    if (geri === null) return;
    s.prompt = geri;
    delete s.geri;
    filmDegisti();
    if (el.filmSahneIstem) el.filmSahneIstem.focus();
  }

  // Çeviri penceresi (06_istem_ai.js) sonucu bu alana ve taslağa yazar
  function filmIstemiCevir() {
    const i = filmMasa.secili;
    const s = filmSeciliSahne();
    if (!s) return;
    const once = s.prompt;
    openAiPromptModal({
      type: 'scene',
      index: i,
      frames: s.frames,
      frameRef: s.baglanti === 'zincir' || filmIlkKaresi(s) ? 'init_only' : 'none',
      label: `Sahne ${i + 1}`,
      textarea: {
        get value() { return s.prompt; },
        set value(v) { s.prompt = v; if (once.trim() && v !== once) s.geri = once; filmDegisti(); },
      },
    });
  }

  function filmSahneleriCevir() {
    if (filmKilitli()) return;
    if (!state.autoFilmScenes.some(s => s.prompt.trim())) {
      vtBildir(state.autoFilmScenes.length ? 'Sahnelerin istemi boş. Önce istemleri yazın.' : 'Henüz sahne yok. Sahne ekleyin ya da senaryo yapıştırın.', 'dikkat');
      return;
    }
    const once = state.autoFilmScenes.map(s => ({ s, istem: s.prompt }));
    openAiPromptModal({ type: 'batch_scenes' });
    // Çevrilen istemler pencere kapanınca ekrana gelir; pencere erken kapatılırsa çeviri sürer, bitince de gelir
    const p = el.aiPromptModal;
    const d = el.btnAutoFilmBatchEnhance;
    if (!p || !d || typeof MutationObserver === 'undefined') return;
    const izle = new MutationObserver(() => {
      if (p.style.display !== 'none') return;
      if (!d.disabled) izle.disconnect();
      once.forEach(({ s, istem }) => { if (istem.trim() && s.prompt !== istem) s.geri = istem; });
      filmDegisti();
    });
    izle.observe(p, { attributes: true, attributeFilter: ['style'] });
    izle.observe(d, { attributes: true, attributeFilter: ['disabled'] });
  }

  // =========================================================================
  // 23e.5 İLK KARE (zincir sahnesi önceki sahnenin son karesinden başlar, orada seçilmez)
  // =========================================================================
  function filmIlkKareyiYaz(s, kilitli) {
    filmGoster(el.filmBolumKare, s.baglanti !== 'zincir' && (!kilitli || !!filmIlkKaresi(s)));
    const url = s.ilk_kare ? s.ilk_kare.url : '';
    filmGoster(el.filmKareBos, !url);
    filmGoster(el.filmKareGorsel, !!url);
    if (el.filmKareGorsel && url && el.filmKareGorsel.getAttribute('src') !== url) el.filmKareGorsel.setAttribute('src', url);
    if (el.filmKareYuva) {
      el.filmKareYuva.classList.toggle('dolu', !!url);
      el.filmKareYuva.setAttribute('aria-label', url ? 'İlk kare, değiştir' : 'İlk kare seç');
      el.filmKareYuva.setAttribute('aria-disabled', String(kilitli));
    }
    filmGoster(el.btnFilmKareCikar, !!url && !kilitli);
    filmGoster(el.btnFilmKareYapistir, !kilitli);
  }

  async function filmIlkKareYukle(dosya) {
    const s = filmSeciliSahne();
    if (!s || filmKilitli() || s.baglanti === 'zincir') return;
    el.filmKareYuva.setAttribute('aria-busy', 'true');
    try {
      const { yol, url } = await gorselYukle(dosya, 'init');
      s.ilk_kare = { path: filmKareYolu(/^\/media\//.test(url) ? url : yol), url };
      filmKareyiSinirla(s);
      filmDegisti();
    } catch (e) {
      gorselHatasi(e);
    } finally {
      el.filmKareYuva.removeAttribute('aria-busy');
    }
  }

  // =========================================================================
  // 23e.6 UYARI (denetim, kopuk geçiş, yeniden çekimin sonucu, "Filmi üret" gerektiren değişiklik)
  // =========================================================================
  function filmSahneUyarisi(i) {
    const f = filmMasa.film;
    const x = filmdekiSahne(i);
    if (!f || !x) return null;
    const r = f.son_islem;
    if (r && !filmMasa.etkin && ['korundu', 'hata', 'yarida_kaldi'].includes(r.sonuc) && r.sahne === x.sahne && r.tarih !== filmKapananSonuc()) {
      return { baslik: r.mesaj, metin: r.cozum || '', sonuc: r };
    }
    const c = filmIzlenenCekimi(i);
    if (filmOnaydaMi(i) && f.uyari) return { baslik: c && c.kapi === 'RED' ? 'Denetimden geçmedi' : '', metin: f.uyari };
    if (c && c.kapi === 'RED') return { baslik: 'Denetimden geçmedi', metin: 'İzleyip karar verin. Beğenmezseniz yeniden çekin.' };
    if (!filmMasa.etkin && filmSahneYapisiDegisti(i) && x.cekim_sayisi && filmUretimGerekli()) {
      return { bilgi: true, baslik: '', metin: 'Süre, geçiş, sıra ve ilk kare değişikliği filmi yeniden üretince uygulanır.' };
    }
    if (x.gecis_kopuk && !filmMasa.etkin) {
      return { bilgi: true, baslik: '', metin: 'Bu sahne, önceki sahnenin filmdeki çekiminin son karesinden başlamıyor. Geçişte görüntü sıçrayabilir.' };
    }
    return null;
  }

  function filmSahneUyarisiYaz(i) {
    const kutu = el.filmSahneUyari;
    if (!kutu) return;
    const u = filmSahneUyarisi(i);
    filmGoster(kutu, !!u);
    if (!u) return;
    kutu.className = `uyari film-uyari${u.bilgi ? ' uyari-bilgi' : ''}`;
    // Denetimden geçmeyen çekim listede seçili gelir; "Filmde kullan" orada, "Yeniden çek" ayaktadır.
    // Yarım kalan değişiklikte çekimler hazırdır, işi sunucu tamamlar: yinelemek boşuna yeni çekim başlatırdı.
    const yinelenir = u.sonuc && u.sonuc.sonuc !== 'korundu' && u.sonuc.hata_turu !== 'YARIM_DEGISIM';
    filmYaz(kutu, `${ikon(u.bilgi ? 'bilgi' : 'uyari')}<div>${u.baslik ? `<strong>${vtKacis(u.baslik)}</strong>` : ''}${vtKacis(u.metin)}
      ${yinelenir ? '<div class="arac film-uyari-arac"><button type="button" class="dugme dugme-dar" data-uyari-is="yeniden">Yeniden dene</button></div>' : ''}</div>
      ${u.sonuc ? `<button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar film-uyari-kapat" data-uyari-is="kapat" aria-label="Uyarıyı kapat" title="Uyarıyı kapat">${ikon('kapat')}</button>` : ''}`);
  }

  function filmKapananSonuc() {
    try { return localStorage.getItem('vt_film_kapanan_sonuc') || ''; } catch (e) { return ''; }
  }

  function filmSonucuKapat() {
    const r = filmMasa.film && filmMasa.film.son_islem;
    try { if (r) localStorage.setItem('vt_film_kapanan_sonuc', r.tarih || ''); } catch (e) { /* bu oturumda yeniden görünür */ }
    if (r) filmMasa.film.son_islem = null;
    filmEkraniYaz();
  }

  // =========================================================================
  // 23e.7 OLAYLAR
  // =========================================================================
  function initFilmSahnesi() {
    const dinle = (d, olay, is) => { if (d) d.addEventListener(olay, is); };
    dinle(el.filmSekmeSahne, 'click', () => filmSekmeAc('sahne'));
    dinle(el.filmSekmeAyar, 'click', () => filmSekmeAc('ayar'));
    [el.filmSekmeSahne, el.filmSekmeAyar].forEach(d => dinle(d, 'keydown', (e) => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      filmSekmeAc(filmAcikSekme() === 'sahne' ? 'ayar' : 'sahne', true);
    }));
    dinle(el.filmSahneAdi, 'input', () => {
      const s = filmSeciliSahne();
      if (!s || filmKilitli()) return;
      s.name = el.filmSahneAdi.value;
      filmDegisti();
    });
    dinle(el.filmSahneAdi, 'blur', () => {
      const s = filmSeciliSahne();
      if (s && !s.name.trim()) { s.name = `Sahne ${filmMasa.secili + 1}`; filmDegisti(); }
    });
    dinle(el.filmSahneMenu, 'click', (e) => {
      const b = e.target.closest('[data-sahne-is]');
      const i = filmMasa.secili;
      const is = b && { ekle: () => filmSahneEkle(i), one: () => filmSahneTasi(i, i - 1), geri: () => filmSahneTasi(i, i + 1), indir: filmIzleneniIndir, cikar: () => filmSahneCikar(i) }[b.dataset.sahneIs];
      if (is) is();
    });
    dinle(el.filmSahneIstem, 'input', () => {
      const s = filmSeciliSahne();
      if (!s || el.filmSahneIstem.readOnly) return;
      s.prompt = el.filmSahneIstem.value;
      filmDegisti();
    });
    dinle(el.btnFilmIstemGeri, 'click', filmIstemiGeriAl);
    dinle(el.btnFilmIstemCevir, 'click', filmIstemiCevir);
    dinle(el.filmTohumSecimi, 'click', (e) => { const b = e.target.closest('button'); if (b) filmTohumSec(b.dataset.tohum); });
    dinle(el.filmTohumElle, 'input', () => {
      const s = filmSeciliSahne();
      if (!s) return;
      s.seed = el.filmTohumElle.value.replace(/\D/g, '');
      if (el.filmTohumElle.value !== s.seed) el.filmTohumElle.value = s.seed;
      filmDegisti();
    });
    dinle(el.filmSahneSure, 'input', () => {
      const s = filmSeciliSahne();
      if (!s || filmKilitli()) return;
      s.frames = filmUygunKareler(s)[Number(el.filmSahneSure.value)] || s.frames;
      filmDegisti();
    });
    dinle(el.filmGecisSecimi, 'click', (e) => { const b = e.target.closest('button'); if (b) filmGecisDegistir(filmMasa.secili, b.dataset.gecis); });
    dinle(el.btnFilmKareCikar, 'click', () => {
      const s = filmSeciliSahne();
      if (!s) return;
      delete s.ilk_kare;
      filmDegisti();
      el.filmKareYuva.focus();
    });
    dinle(el.filmSahneUyari, 'click', (e) => {
      const b = e.target.closest('[data-uyari-is]');
      if (!b) return;
      if (b.dataset.uyariIs === 'kapat') filmSonucuKapat(); else filmSonucuYinele();
    });
    if (typeof yuklemeAlaniBagla === 'function') yuklemeAlaniBagla(el.filmKareYuva, el.filmKareDosya, filmIlkKareYukle);
    if (window.vtImageClipboard && el.filmKareYuva) {
      window.vtImageClipboard.registerZone({
        id: 'film_ilk_kare', label: 'İlk kare', container: el.filmKareYuva, pasteButton: el.btnFilmKareYapistir, priority: 60,
        isActive: () => vtAlan === 'film' && !filmKilitli(),
        isEmpty: () => !(filmSeciliSahne() || {}).ilk_kare,
        onFile: filmIlkKareYukle,
      });
    }
  }
