// VideoTurko Studio: 0b. Çalışma alanları, durum cümlesi, açılır menü
// Üst çubuktaki altı alan (Üret, Film, Mini dizi, Karakter, Montaj, Galeri) ve hepsinden görünen üretim durumu.

  // =========================================================================
  // 0.7 ÇALIŞMA ALANLARI
  // =========================================================================
  const VT_ALANLAR = ['uret', 'film', 'dizi', 'karakter', 'montaj', 'galeri'];
  const VT_ALAN_ADI = { uret: 'Üret', film: 'Film', dizi: 'Mini dizi', karakter: 'Karakter', montaj: 'Montaj', galeri: 'Galeri' };
  const VT_ALAN_KABI = { film: 'autoFilmContainer', montaj: 'manualStitchContainer', dizi: 'miniSeriesContainer' };
  let vtAlan = 'uret';

  // alanAc('film'). secenek.odak: gezinme düğmesine odak ver; secenek.adres: false ise adres çubuğuna yazma.
  function alanAc(ad, secenek = {}) {
    if (!VT_ALANLAR.includes(ad)) return;
    const degisti = ad !== vtAlan;
    vtAlan = ad;

    document.querySelectorAll('.calisma[data-alan]').forEach(b => {
      const acik = b.dataset.alan === ad;
      b.classList.toggle('active', acik);
      if (!acik) b.querySelectorAll('video').forEach(v => { if (!v.paused) v.pause(); });
    });
    document.querySelectorAll('.gezinme-dugme[data-alan]').forEach(d => {
      const secili = d.dataset.alan === ad;
      d.setAttribute('aria-selected', secili ? 'true' : 'false');
      d.tabIndex = secili ? 0 : -1;
      if (secili && secenek.odak) d.focus();
    });
    Object.entries(VT_ALAN_KABI).forEach(([alan, kimlik]) => {
      const kap = document.getElementById(kimlik);
      if (kap && ad in VT_ALAN_KABI) kap.style.display = alan === ad ? 'block' : 'none';
    });

    if (degisti && secenek.adres !== false && typeof history !== 'undefined' && typeof location !== 'undefined') {
      history.pushState(null, '', `#${ad}`);
    }
    vtBaslikYaz();
    if (degisti && (ad === 'galeri' || ad === 'montaj')) fetchRuns();
    if (typeof CustomEvent === 'function') document.dispatchEvent(new CustomEvent('vt:alan', { detail: { alan: ad } }));
  }

  function initCalismaAlanlari() {
    const dugmeler = [...document.querySelectorAll('.gezinme-dugme[data-alan]')];
    dugmeler.forEach((d, i) => {
      d.addEventListener('click', () => alanAc(d.dataset.alan));
      d.addEventListener('keydown', (e) => {
        const adim = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        const hedef = e.key === 'Home' ? 0 : (e.key === 'End' ? dugmeler.length - 1 : (adim ? (i + adim + dugmeler.length) % dugmeler.length : -1));
        if (hedef < 0) return;
        e.preventDefault();
        alanAc(dugmeler[hedef].dataset.alan, { odak: true });
      });
    });

    document.addEventListener('keydown', (e) => {
      if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      const no = parseInt((e.code || '').replace('Digit', ''), 10);
      if (no >= 1 && no <= VT_ALANLAR.length) { e.preventDefault(); alanAc(VT_ALANLAR[no - 1], { odak: true }); }
    });

    if (typeof location !== 'undefined' && typeof window.addEventListener === 'function') {
      const adrestenAc = () => {
        const ad = (location.hash || '').replace('#', '');
        alanAc(VT_ALANLAR.includes(ad) ? ad : 'uret', { adres: false });
      };
      window.addEventListener('popstate', adrestenAc);
      window.addEventListener('hashchange', adrestenAc);
      adrestenAc();
    }
  }

  // Süren işi düzenli sorar: alanı ekrandayken her turda, başka alandayken ya da sekme arkadayken üç turda bir.
  // Dönen zamanlayıcı clearInterval ile durdurulur.
  function vtYokla(alan, is, ms) {
    let tur = 0;
    const z = setInterval(() => {
      tur += 1;
      if ((vtAlan === alan && !document.hidden) || tur % 3 === 0) is();
    }, ms);
    if (z && typeof z.unref === 'function') z.unref();       // testler Node'da çalışır
    return z;
  }

  // =========================================================================
  // 0.8 DURUM CÜMLESİ (üst çubuk, her alandan görünür)
  // =========================================================================
  // vtDurum('film', { metin: 'Sahne 3/12 çekiliyor', kalan_sn: 840, oran: 0.22, durum: 'cekiliyor', alan: 'film' })
  // vtDurum('film', null) kaynağı kaldırır. Kaynak yoksa "Boşta" yazar; bilinmeyen süre ve oran hiç gösterilmez.
  const vtDurumlar = {};
  const VT_DURUM_SIRASI = ['cekiliyor', 'onay_bekliyor', 'hata', 'bos'];

  function vtDurum(kaynak, bilgi) {
    if (bilgi) vtDurumlar[kaynak] = { durum: 'cekiliyor', ...bilgi };
    else delete vtDurumlar[kaynak];
    vtDurumYaz();
  }

  function vtEtkinDurum() {
    const sira = (d) => (d.yedek ? 1.5 : VT_DURUM_SIRASI.indexOf(d.durum));      // yedek: işin kendi cümlesi ve onay isteği önce gelir
    return Object.values(vtDurumlar).sort((a, b) => sira(a) - sira(b))[0] || null;
  }

  function vtDurumYaz() {
    const d = vtEtkinDurum();
    const kap = document.getElementById('ustDurum');
    if (!kap) return;
    const durum = d ? d.durum : 'bos';
    const kalan = d && vtKisaSure(d.kalan_sn);
    kap.dataset.durum = durum;
    kap.title = d && d.alan ? `${VT_ALAN_ADI[d.alan]} alanını aç` : '';
    const lamba = document.getElementById('ustLamba');
    if (lamba) lamba.dataset.durum = durum;
    const yazi = document.getElementById('ustDurumMetni');
    const metin = d ? `${d.metin}${kalan ? `, ${kalan} kaldı` : ''}` : 'Boşta';
    if (yazi && yazi.textContent !== metin) yazi.textContent = metin;
    const cizgi = document.getElementById('ustIlerleme');
    if (cizgi) {
      const var_ = !!(d && d.durum === 'cekiliyor' && d.oran > 0);
      cizgi.hidden = !var_;
      if (var_ && cizgi.style.setProperty) cizgi.style.setProperty('--dolu', `${Math.min(100, d.oran * 100).toFixed(1)}%`);
    }
    vtBaslikYaz();
  }

  // Tarayıcı sekmesi: beklerken başka işe geçen kullanıcı kalan süreyi buradan görür
  function vtBaslikYaz() {
    const d = vtEtkinDurum();
    const kalan = d && d.durum === 'cekiliyor' ? vtKisaSure(d.kalan_sn) : '';
    const on = kalan ? `${kalan} kaldı - ` : (d && d.durum === 'onay_bekliyor' ? 'Onay bekliyor - ' : '');
    document.title = `${on}VideoTurko Studio`;
  }

  function initDurum() {
    const kap = document.getElementById('ustDurum');
    if (kap) kap.addEventListener('click', () => { const d = vtEtkinDurum(); if (d && d.alan) alanAc(d.alan); });
    vtDurumYaz();
  }

  // =========================================================================
  // 0.9 AÇILIR MENÜ: <button popovertarget="ID"> + <div class="menu" id="ID" popover>
  // Dışına tıklayınca ve Esc ile kapanma tarayıcıdan; yer ve ok tuşları buradan.
  // =========================================================================
  function vtMenuYerlestir(menu, dugme) {
    const k = dugme.getBoundingClientRect();
    menu.style.margin = '0';
    menu.style.position = 'fixed';
    const g = menu.offsetWidth;
    const y = menu.offsetHeight;
    const sol = Math.max(8, Math.min(menu.dataset.hiza === 'sol' ? k.left : k.right - g, innerWidth - g - 8));
    const altaSigar = k.bottom + 4 + y <= innerHeight - 8;
    menu.style.left = `${sol}px`;
    menu.style.top = `${altaSigar ? k.bottom + 4 : Math.max(8, k.top - y - 4)}px`;
  }

  function initMenuler() {
    document.addEventListener('toggle', (e) => {
      const menu = e.target;
      if (!menu.classList || !menu.classList.contains('menu')) return;
      const dugme = document.querySelector(`[popovertarget="${menu.id}"]`);
      if (!dugme) return;
      const acik = e.newState === 'open';
      dugme.setAttribute('aria-expanded', acik ? 'true' : 'false');
      if (acik) vtMenuYerlestir(menu, dugme);
    }, true);
    document.addEventListener('keydown', (e) => {
      const menu = e.target.closest && e.target.closest('.menu');
      const dugme = !menu && e.target.closest && e.target.closest('[popovertarget]');
      if (dugme && e.key === 'ArrowDown') {
        const m = document.getElementById(dugme.getAttribute('popovertarget'));
        if (!m || !m.classList.contains('menu')) return;
        e.preventDefault();
        if (!m.matches(':popover-open')) m.showPopover();
        const ilk = [...m.querySelectorAll('.menu-oge:not(:disabled)')].find(x => x.offsetParent !== null);   // gizli satırlar atlanır
        if (ilk) ilk.focus();
      } else if (menu && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
        const liste = [...menu.querySelectorAll('.menu-oge:not(:disabled)')].filter(x => x.offsetParent !== null);
        const i = liste.indexOf(document.activeElement);
        e.preventDefault();
        if (liste.length) liste[(i + (e.key === 'ArrowDown' ? 1 : -1) + liste.length) % liste.length].focus();
      }
    });
    // Menüdeki bir işlem seçilince menü kapanır; ayar (anahtar) satırları açık kalır
    document.addEventListener('click', (e) => {
      const oge = e.target.closest && e.target.closest('.menu .menu-oge:not([data-acik-kal])');
      const menu = oge && oge.closest('.menu');
      if (menu && menu.matches(':popover-open')) menu.hidePopover();
    });
  }
