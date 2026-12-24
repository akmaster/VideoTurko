// VideoTurko Studio: 23c. Film masasının sol bölmesi (sahne listesi, ayak) ve film şeridi

  // Aynı içerik yeniden yazılmaz: yoklama sürerken odak, kaydırma ve basılı düğme yerinde kalır
  function filmYaz(kap, html) {
    if (!kap || kap.filmHtml === html) return false;
    kap.innerHTML = html;
    kap.filmHtml = html;
    return true;
  }

  function filmMetin(oge, metin) {
    if (oge && oge.textContent !== metin) oge.textContent = metin;
  }

  function filmGoster(oge, evet) {
    if (oge) oge.hidden = !evet;
  }

  function filmDolu(oge, yuzde) {
    if (oge && oge.style && oge.style.setProperty) oge.style.setProperty('--dolu', `${yuzde}%`);
  }

  // =========================================================================
  // 23c.1 SAHNE LİSTESİ
  // =========================================================================
  function filmSahneBilgisi(i) {
    const s = state.autoFilmScenes[i];
    const f = filmdekiSahne(i);
    const p = filmUretimGerekli() ? filmPlanSatiri(i) : null;
    const parcalar = [`${vtSayi(filmSn(s))} sn`];
    if (f && f.cekim_sayisi > 1) parcalar.push(`${f.cekim_sayisi} çekim`);
    if (f && f.durum === 'hata') parcalar.push('çekilemedi');
    // Neden çekilecek: "istem değişti"
    if (p && !p.hazir && filmMasa.id && !['yok', 'rastgele', 'kapali'].includes(p.neden_kodu) && p.neden) {
      parcalar.push(p.neden.replace(/\.$/, '').replace(/^./, x => x.toLocaleLowerCase('tr')));
    }
    return parcalar.join(', ');
  }

  function filmSahneIpucu(i) {
    const p = filmUretimGerekli() ? filmPlanSatiri(i) : null;
    if (p) return p.hazir ? 'Hiçbir şeyi değişmediği için yeniden çekilmez.' : (p.neden || '');
    return '';
  }

  function filmSahneGorseli(i) {
    const f = filmdekiSahne(i);
    if (f && f.thumb_url && f.cekim_sayisi) return f.thumb_url;
    const s = state.autoFilmScenes[i];
    return s.ilk_kare && s.baglanti !== 'zincir' ? (s.ilk_kare.url || '') : '';
  }

  function filmListesiYaz() {
    const liste = el.autoFilmScenesList;
    if (!liste) return;
    const sahneler = state.autoFilmScenes;
    const kilitli = filmKilitli();
    const html = sahneler.map((s, i) => {
      const gorsel = filmSahneGorseli(i);
      return `
      <li class="sahne" data-sira="${i}"${kilitli ? '' : ' draggable="true"'}>
        ${i ? `<span class="sahne-gecis" title="${VT_GECIS_IPUCU[s.baglanti] || ''}">${ikon(`gecis-${s.baglanti}`)}</span>` : ''}
        <button type="button" class="satir" data-sira="${i}"${i === filmMasa.secili ? ' aria-current="true"' : ' tabindex="-1"'} title="${vtKacis(filmSahneIpucu(i))}">
          ${vtPlaka(i + 1, filmSahneDurumu(i))}
          ${gorsel ? `<img class="satir-gorsel" src="${vtKacis(gorsel)}" alt="" loading="lazy" draggable="false">` : '<span class="satir-gorsel"></span>'}
          <span class="satir-govde"><span class="satir-ad">${vtKacis(s.name)}</span>
          <span class="satir-bilgi">${vtKacis(filmSahneBilgisi(i))}</span></span>
        </button>
      </li>`;
    }).join('');
    const odakta = typeof liste.contains === 'function' && liste.contains(document.activeElement);
    if (filmYaz(liste, html) && odakta) filmListeOdakla(filmMasa.secili);
    filmGoster(el.btnAutoFilmAddScene, sahneler.length > 0 && !kilitli);
    if (el.btnAutoFilmAddScene) el.btnAutoFilmAddScene.disabled = sahneler.length >= FILM_SAHNE_SINIRI;
    filmGoster(el.filmBos, !sahneler.length);
    filmSonlariYaz();
  }

  function filmListeOdakla(i) {
    const d = el.autoFilmScenesList.querySelector(`.satir[data-sira="${i}"]`);
    if (d) d.focus();
  }

  function initFilmListesi() {
    const liste = el.autoFilmScenesList;
    if (!liste) return;
    liste.addEventListener('click', (e) => {
      const b = e.target.closest('.satir');
      if (b) filmSahneSec(Number(b.dataset.sira));
    });
    liste.addEventListener('keydown', (e) => {
      const yon = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      const b = yon && e.target.closest('.satir');
      if (!b || e.ctrlKey || e.metaKey) return;
      const i = Number(b.dataset.sira);
      const hedef = i + yon;
      if (hedef < 0 || hedef >= state.autoFilmScenes.length) return;
      e.preventDefault();
      if (e.altKey) filmSahneTasi(i, hedef); else filmSahneSec(hedef);
      filmListeOdakla(hedef);
    });
    initFilmSurukleme(liste);
    if (el.btnAutoFilmAddScene) el.btnAutoFilmAddScene.addEventListener('click', () => filmSahneEkle());
    if (el.btnFilmIlkSahne) el.btnFilmIlkSahne.addEventListener('click', () => filmSahneEkle());
  }

  // Sahneyi tutup sürükleyerek sıralama; aynı iş menüde ve Alt + ok tuşlarında da var
  function initFilmSurukleme(liste) {
    let alinan = -1;
    let hedef = -1;
    const temizle = () => {
      liste.querySelectorAll('.sahne').forEach(x => { delete x.dataset.birak; x.classList.remove('suruklenen'); });
      alinan = -1;
      hedef = -1;
    };
    liste.addEventListener('dragstart', (e) => {
      const li = e.target.closest('.sahne');
      if (!li || filmKilitli()) return;
      alinan = Number(li.dataset.sira);
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('text/plain', state.autoFilmScenes[alinan].name);
      li.classList.add('suruklenen');
    });
    liste.addEventListener('dragover', (e) => {
      const li = alinan !== -1 && e.target.closest('.sahne');
      if (!li) return;
      e.preventDefault();
      const k = li.getBoundingClientRect();
      const alta = e.clientY > k.top + k.height / 2;
      hedef = Number(li.dataset.sira) + (alta ? 1 : 0);
      liste.querySelectorAll('.sahne').forEach(x => { delete x.dataset.birak; });
      li.dataset.birak = alta ? 'alt' : 'ust';
    });
    liste.addEventListener('drop', (e) => {
      if (alinan === -1 || hedef === -1) return;
      e.preventDefault();
      const nereden = alinan;
      const nereye = hedef > alinan ? hedef - 1 : hedef;
      temizle();
      filmSahneTasi(nereden, nereye);
    });
    liste.addEventListener('dragend', temizle);
  }

  // =========================================================================
  // 23c.2 FİLM ŞERİDİ
  // =========================================================================
  let filmSeridi = { yaz() {}, imlec() {} };

  function initFilmSeridi() {
    filmSeridi = vtSerit(el.filmSerit, {
      sec: (i) => filmSahneSec(i),
      git: (sn) => filmSeritteGit(sn),
    });
  }

  function filmSeridiYaz() {
    const s = state.autoFilmScenes;
    filmGoster(el.filmSerit, s.length > 0);
    filmSeridi.yaz(s.map((x, i) => {
      const durum = filmSahneDurumu(i);
      return {
        no: i + 1, ad: x.name, sn: filmSn(x), durum, gorsel: filmSahneGorseli(i),
        gecis: i ? x.baglanti : 'acilis', oran: durum === 'cekiliyor' ? filmCekimOrani() : 0,
      };
    }), filmMasa.secili);
  }

  // Uzun filmde şerit yana kayar: seçilen klip ve oynatma imleci görünür kalır
  function filmSeridindeGoster(oge) {
    const kap = el.filmSerit;
    if (!kap || !oge || kap.scrollWidth <= kap.clientWidth) return;
    const k = kap.getBoundingClientRect();
    const o = oge.getBoundingClientRect();
    if (o.left < k.left || o.right > k.right) kap.scrollLeft += o.left - k.left - k.width / 4;
  }

  let filmGosterilen = -1;

  // Şeritten ya da filmin kendisinden gelen seçim listede de görünür
  function filmSeciliyiGoster(zorla = false) {
    if (!el.filmSolGovde || (filmGosterilen === filmMasa.secili && !zorla)) return;
    filmGosterilen = filmMasa.secili;
    const govde = el.filmSolGovde;
    const satir = el.autoFilmScenesList.querySelector('.satir[aria-current="true"]');
    if (satir && govde.scrollHeight > govde.clientHeight) {
      const g = govde.getBoundingClientRect();
      const s = satir.getBoundingClientRect();
      if (s.top < g.top) govde.scrollTop += s.top - g.top;
      else if (s.bottom > g.bottom) govde.scrollTop += s.bottom - g.bottom;
    }
    filmSeridindeGoster(el.filmSerit.querySelector('.klip[aria-current="true"]'));
  }

  // =========================================================================
  // 23c.3 AYAK: üret, devam et ya da durdur
  // =========================================================================
  // Dönen değer: 'uret' | 'devam' | '' (kırmızı düğme solda mı, sağda mı buna göre belirlenir)
  function filmSolEylem() {
    if (!state.autoFilmScenes.length || filmMasa.etkin) return '';
    if (filmUretimGerekli()) return 'uret';
    const f = filmMasa.film;
    if (!f || !Array.isArray(f.sahneler)) return '';
    return f.durum === 'tamamlandi' && f.video_url ? '' : 'devam';
  }

  let filmAyakOdagi = false;     // basılan düğme odaktayken kapandı; yerine gelen düğme odağı alır

  function filmAyagiYaz() {
    if (!el.filmAyak) return;
    const f = filmMasa.film;
    const n = state.autoFilmScenes.length;
    const eylem = filmSolEylem();
    const hepsi = (f && f.toplam_sahne) || n;
    const baska = filmCalisan.id && filmCalisan.id !== filmMasa.id ? filmCalisan.film : null;
    const dugmeler = [[el.btnAutoFilmStart, eylem === 'uret'], [el.btnAutoFilmResume, eylem === 'devam'], [el.btnAutoFilmCancel, filmMasa.etkin]];
    const odaktaki = dugmeler.map(([d]) => d).find(d => d && d === document.activeElement);
    filmGoster(el.filmAyak, n > 0 || !!baska);
    dugmeler.forEach(([d, acik]) => filmGoster(d, acik));

    let not = '';
    if (filmMasa.etkin) {
      not = f ? `${filmHazirSayisi()}/${hepsi} sahne hazır${f.durum === 'onay_bekliyor' ? ', onayınız bekleniyor' : ''}` : '';
    } else if (eylem === 'uret') {
      not = filmPlanCumlesi();
      const yalnizBirlesir = !!(filmMasa.plan && filmMasa.plan.imza === filmPlanImzasi() && filmMasa.plan.cekilecek_sayisi === 0);
      el.btnAutoFilmStart.className = `${yalnizBirlesir ? 'dugme dugme-acik' : 'dugme-ana'} dugme-buyuk dugme-tam`;
      el.btnAutoFilmStart.title = filmMasa.id ? 'Yeni bir film olarak kaydedilir; ekrandaki film olduğu gibi durur.' : '';
    } else if (eylem === 'devam') {
      const kalan = f.tahmin && f.tahmin.kalan_sn ? vtSureMetni(f.tahmin.kalan_sn) : '';
      const hazir = filmHazirSayisi();
      not = hazir >= hepsi ? 'Bütün sahneler hazır, yalnız birleştirilecek' : `Film yarım kaldı, ${hazir}/${hepsi} sahne hazır${kalan ? `, ${kalan}` : ''}`;
    } else if (n && f) {
      not = `${n} sahne, ${vtSayac(f.net_sure_sn || filmToplamSn())}. Hepsi hazır.`;
    } else if (n) {
      not = `${n} sahne, ${vtSayac(filmToplamSn())}`;
    }
    filmMetin(el.filmAyakNotu, not);
    [el.btnAutoFilmStart, el.btnAutoFilmResume].forEach(b => { if (b) b.disabled = filmMasa.istek || !!baska; });
    if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.disabled = filmMasa.istek || filmCalisan.duruyor;
    filmMetin(el.btnAutoFilmCancelText, filmCalisan.duruyor ? 'Durduruluyor' : 'Durdur');
    if (odaktaki && (odaktaki.hidden || odaktaki.disabled)) filmAyakOdagi = true;
    const yerine = filmAyakOdagi && dugmeler.find(([d, acik]) => d && acik && !d.disabled);
    if (yerine) {
      filmAyakOdagi = false;
      if ([null, document.body, odaktaki].includes(document.activeElement)) yerine[0].focus();
    }

    filmGoster(el.filmBaska, !!baska);
    if (baska) filmMetin(el.filmBaskaMetni, `${baska.baslik || 'Başka bir film'} çekiliyor.${n ? ' Bitince bu filmi üretebilirsiniz.' : ''}`);
  }

  // =========================================================================
  // 23c.4 SON FİLMLER (boş masada listede, doluyken menüden pencerede)
  // =========================================================================
  const FILM_DURUM_ADI = { tamamlandi: 'hazır', hata: 'yarım kaldı', durduruldu: 'yarım kaldı', onay_bekliyor: 'onay bekliyor', calisiyor: 'yarım kaldı', birlestiriliyor: 'yarım kaldı' };
  let filmSonListe = null;

  async function filmSonlariAl() {
    try {
      const data = await filmIste('/api/film/list');
      filmSonListe = Array.isArray(data.films) ? data.films : [];
    } catch (e) {
      filmSonListe = filmSonListe || [];
    }
    filmSonlariYaz();
    return filmSonListe;
  }

  function filmSatiriHtml(f, deger = '') {
    const durum = f.is_active ? 'çekiliyor' : (FILM_DURUM_ADI[f.durum] || '');
    const bilgi = [f.sahne_sayisi ? `${f.sahne_sayisi} sahne` : '', f.sure_sn ? vtSayac(f.sure_sn) : '', durum, vtTarih(f.bitis_zamani || f.baslama_zamani)].filter(Boolean).join(', ');
    return `<button type="${deger ? 'submit' : 'button'}" class="satir film-satiri" data-film="${vtKacis(f.film_id)}"${deger ? ` value="${vtKacis(deger)}"` : ''}>
      ${f.thumb_url ? `<img class="satir-gorsel" src="${vtKacis(f.thumb_url)}" alt="" loading="lazy">` : '<span class="satir-gorsel"></span>'}
      <span class="satir-govde"><span class="satir-ad">${vtKacis(f.baslik || 'Adsız film')}</span><span class="satir-bilgi">${vtKacis(bilgi)}</span></span>
    </button>`;
  }

  function filmSonlariYaz() {
    const goster = !state.autoFilmScenes.length && !!(filmSonListe && filmSonListe.length);
    filmGoster(el.filmSonlar, goster);
    if (goster) filmYaz(el.filmSonlarListe, filmSonListe.slice(0, 6).map(f => filmSatiriHtml(f)).join(''));
  }
