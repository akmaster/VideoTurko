// VideoTurko Studio: 13. Galeri: liste, süzme, klavyeyle gezinme
// Veri yardımcıları 17_galeri_veri.js, sağdaki ayrıntı bölmesi 17_galeri_ayrinti.js dosyasındadır.
  // =========================================================================
  // 13. GALERİ
  // =========================================================================
  const GALERI_PARCA = 60;              // bir seferde çizilen öğe; kaydırdıkça sürer
  const vtGaleri = { tur: '', secili: '', liste: [], cizilen: 0, imza: '', suzgec: '', kuruldu: false, hata: false };
  let galeriIstegi = null;
  let galeriSonraki = null;

  function fetchRuns() {
    if (!vtGaleri.imza && (state.allRuns || []).length) renderGallery(state.allRuns);      // alan yeni açıldı: eldeki liste hemen görünür
    // Süren isteğin yanıtı biten işi içermeyebilir: ardından bir kez daha sorulur
    if (galeriIstegi) return (galeriSonraki = galeriSonraki || galeriIstegi.then(() => { galeriSonraki = null; return fetchRuns(); }));
    galeriIstegi = (async () => {
      try {
        const res = await fetch('/api/runs');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const runs = (await res.json()).runs || [];
        vtGaleri.hata = false;
        state.allRuns = runs;
        renderGallery(runs);
        renderStoryboardPicker(runs);
        sonUretimleriYaz(runs);
      } catch (err) {
        console.warn('Galeri okunamadı:', err);
        vtGaleri.hata = !state.allRuns.length;
        renderGallery(state.allRuns);
      } finally {
        galeriIstegi = null;
      }
    })();
    return galeriIstegi;
  }

  const galeriRun = (anahtar) => (state.allRuns || []).find(r => uretimAnahtari(r) === anahtar);

  // ---- Çizim ----------------------------------------------------------------
  function galeriOgesi(run) {
    const sn = uretimSuresi(run);
    const sure = uretimFotoMu(run) || !sn ? '' : (sn < 60 ? `${vtSayi(sn)} sn` : vtSayac(sn));
    const ad = uretimAdi(run);
    const bilgi = uretimBilgisi(run);
    return `<li class="izgara-oge" data-anahtar="${vtKacis(uretimAnahtari(run))}">
      <button type="button" class="izgara-gorsel" tabindex="-1" aria-label="${vtKacis([ad, sure, vtTarih(run.timestamp), uretimGecmedi(run) ? 'denetimden geçmedi' : ''].filter(Boolean).join(', '))}">
        <img src="${vtKacis(uretimKucukResmi(run))}" alt="" loading="lazy" decoding="async">
        ${sure ? `<span class="izgara-sure">${sure}</span>` : ''}
        ${uretimGecmedi(run) ? '<span class="plaka plaka-genis" data-durum="hata">Denetimden geçmedi</span>' : ''}
      </button>
      <span class="satir-ad" title="${vtKacis(ad)}">${vtKacis(ad)}</span>
      <span class="satir-bilgi">${vtKacis(bilgi)}</span></li>`;
  }

  // Sıradaki öğeleri günlerine göre ekler; her günün kendi başlığı ve ızgarası vardır
  function galeriDevamEt(kadar = vtGaleri.cizilen + GALERI_PARCA) {
    const son = Math.min(kadar, vtGaleri.liste.length);
    let bolum = el.runsGrid.lastElementChild;
    for (let i = vtGaleri.cizilen; i < son;) {
      const gun = uretimGunu(vtGaleri.liste[i]);
      let j = i;
      while (j < son && uretimGunu(vtGaleri.liste[j]) === gun) j += 1;
      if (!bolum || bolum.dataset.gun !== gun) {
        bolum = document.createElement('section');
        bolum.className = 'galeri-gun';
        bolum.dataset.gun = gun;
        bolum.innerHTML = `<h3>${gun}</h3><ul class="izgara"></ul>`;
        el.runsGrid.appendChild(bolum);
      }
      bolum.querySelector('.izgara').insertAdjacentHTML('beforeend', vtGaleri.liste.slice(i, j).map(galeriOgesi).join(''));
      i = j;
    }
    vtGaleri.cizilen = son;
    galeriSecimiYaz();
  }

  function galeriBosYaz() {
    const kap = el.runsGrid;
    const arama = !!(state.gallerySearch || vtGaleri.tur);
    const [baslik, metin, dugme, is] = vtGaleri.hata
      ? ['Galeri yüklenemedi. Yenileyin.', '', 'Yenile', fetchRuns]
      : (state.allRuns || []).length
        ? ['Aramaya uyan üretim yok.', '', 'Hepsini göster', galeriSuzgeciSil]
        : ['Henüz üretim yok.', 'İlk videoyu Üret alanında üretin.', 'Üret alanına geç', () => alanAc('uret')];
    kap.innerHTML = `<div class="bos"><strong>${baslik}</strong>${metin ? `<p>${metin}</p>` : ''}
      ${arama || vtGaleri.hata || !(state.allRuns || []).length ? `<button type="button" class="dugme">${dugme}</button>` : ''}</div>`;
    const d = kap.querySelector('.dugme');
    if (d) d.addEventListener('click', is);
  }

  function galeriSuzgeciSil() {
    state.gallerySearch = '';
    if (el.gallerySearchInput) el.gallerySearchInput.value = '';
    galeriTuruSec('');
  }

  function galeriTuruSec(tur) {
    vtGaleri.tur = tur;
    document.querySelectorAll('#galeriTur button').forEach(b => b.classList.toggle('active', b.dataset.tur === tur));
    renderGallery(state.allRuns || []);
  }

  // Galeri kapalıyken yalnız sayaç yazılır; alan açılınca çizilir. Liste değişmediyse yerinde kalır.
  function renderGallery(allRuns) {
    if (!el.runsGrid) return;
    const runs = allRuns || [];
    if (vtAlan !== 'galeri') return;
    galeriKur();
    const suzgec = `${vtGaleri.tur}|${state.gallerySearch || ''}`;
    const liste = uretimleriSuz(runs, vtGaleri.tur, state.gallerySearch);
    const imza = JSON.stringify([suzgec, vtGaleri.hata, runs.length, uretimGunu({ timestamp: Date.now() }), liste.map(r => [uretimAnahtari(r), r.surum, uretimAdi(r)])]);
    vtGaleri.liste = liste;
    el.runsCountBadge.textContent = liste.length || '';
    document.getElementById('galeriMasa').toggleAttribute('data-bos', !runs.length);

    if (imza !== vtGaleri.imza) {
      const govde = document.getElementById('galeriGovde');
      const ayniSuzgec = suzgec === vtGaleri.suzgec;
      const kadar = ayniSuzgec ? Math.max(GALERI_PARCA, vtGaleri.cizilen) : GALERI_PARCA;
      const kaydirma = ayniSuzgec ? govde.scrollTop : 0;
      const odakta = el.runsGrid.contains(document.activeElement);
      Object.assign(vtGaleri, { imza, suzgec, cizilen: 0 });
      el.runsGrid.innerHTML = '';
      if (liste.length) galeriDevamEt(kadar); else galeriBosYaz();
      govde.scrollTop = kaydirma;
      if (odakta) galeriOdakla(vtGaleri.secili);
    }
    const secili = galeriRun(vtGaleri.secili);
    if (secili) galeriAyrintiYaz(secili);
    else if (liste.length) galeriSec(uretimAnahtari(liste[0]));
  }

  // ---- Seçim ----------------------------------------------------------------
  const galeriDugmeleri = () => [...el.runsGrid.querySelectorAll('.izgara-gorsel')];
  const galeriOgeBul = (anahtar) => [...el.runsGrid.querySelectorAll('.izgara-oge')].find(o => o.dataset.anahtar === anahtar);

  // Tab tuşu ızgaraya bir kez girer: seçili öğeye, o listede yoksa ilkine
  function galeriSecimiYaz() {
    const secili = galeriOgeBul(vtGaleri.secili);
    el.runsGrid.querySelectorAll('.izgara-oge[aria-current]').forEach(o => { if (o !== secili) o.removeAttribute('aria-current'); });
    el.runsGrid.querySelectorAll('.izgara-gorsel[tabindex="0"]').forEach(d => { d.tabIndex = -1; });
    if (secili) secili.setAttribute('aria-current', 'true');
    const d = secili ? secili.querySelector('.izgara-gorsel') : el.runsGrid.querySelector('.izgara-gorsel');
    if (d) d.tabIndex = 0;
  }

  function galeriSec(anahtar, { oynat = false } = {}) {
    const run = galeriRun(anahtar);
    if (!run) return;
    vtGaleri.secili = anahtar;
    galeriSecimiYaz();
    galeriAyrintiYaz(run, { oynat });
  }

  function galeriOdakla(anahtar) {
    const oge = galeriOgeBul(anahtar);
    const d = oge && oge.querySelector('.izgara-gorsel');
    if (!d) return;
    d.focus({ preventScroll: true });
    oge.scrollIntoView({ block: 'nearest' });
  }

  // Yeni üretilen dosyayı seçer: pencereler bittiğinde çağırır. Akıcılaştırılan kopyada aslı seçilir, o sürüm açılır.
  async function galeridenGoster(adres, secenek = {}) {
    await fetchRuns();
    const anahtar = adresinAnahtari(adres);
    if (galeriRun(anahtar)) { galeriSec(anahtar, secenek); return; }
    const asil = state.allRuns.find(r => (r.ek_surumler || []).some(s => adresinAnahtari(s.url) === anahtar));
    if (!asil) return;
    galeriSec(uretimAnahtari(asil));
    galeriSurumuAc(adres, !!secenek.oynat);
  }

  // Yukarı ve aşağı ok, gün başlıklarını atlayıp en yakın sütundaki öğeye gider
  function galeriKomsu(dugmeler, i, yon) {
    if (yon === 'sag' || yon === 'sol') return dugmeler[i + (yon === 'sag' ? 1 : -1)];
    const adim = yon === 'alt' ? 1 : -1;
    const ben = dugmeler[i].getBoundingClientRect();
    let aday = null;
    let satir = null;
    for (let j = i + adim; dugmeler[j]; j += adim) {
      const k = dugmeler[j].getBoundingClientRect();
      if (Math.abs(k.top - ben.top) < 4) continue;
      if (satir === null) satir = k.top;
      if (Math.abs(k.top - satir) >= 4) break;
      const uzaklik = Math.abs(k.left - ben.left);
      if (!aday || uzaklik < aday.uzaklik) aday = { uzaklik, d: dugmeler[j] };
    }
    return aday && aday.d;
  }

  function galeriTus(e) {
    const d = e.target.closest('.izgara-gorsel');
    if (!d || e.altKey || e.ctrlKey || e.metaKey) return;
    const yon = { ArrowRight: 'sag', ArrowLeft: 'sol', ArrowDown: 'alt', ArrowUp: 'ust' }[e.key];
    if (!yon && e.key !== 'Home' && e.key !== 'End') return;
    e.preventDefault();
    let dugmeler = galeriDugmeleri();
    let hedef;
    if (e.key === 'Home') hedef = dugmeler[0];
    else if (e.key === 'End') {
      galeriDevamEt(vtGaleri.liste.length);
      dugmeler = galeriDugmeleri();
      hedef = dugmeler[dugmeler.length - 1];
    } else {
      const i = dugmeler.indexOf(d);
      if ((yon === 'alt' || yon === 'sag') && i > dugmeler.length - 12 && vtGaleri.cizilen < vtGaleri.liste.length) {
        galeriDevamEt();
        dugmeler = galeriDugmeleri();
      }
      hedef = galeriKomsu(dugmeler, i, yon);
    }
    if (!hedef) return;
    const anahtar = hedef.closest('.izgara-oge').dataset.anahtar;
    galeriSec(anahtar);
    galeriOdakla(anahtar);
  }

  // ---- Kurulum: galeri ilk açıldığında ----------------------------------------
  function galeriKur() {
    if (vtGaleri.kuruldu) return;
    vtGaleri.kuruldu = true;
    el.runsGrid.addEventListener('click', (e) => {
      const oge = e.target.closest('.izgara-oge');
      if (!oge) return;
      document.getElementById('galeriMasa').setAttribute('data-ayrinti', '');
      if (oge.dataset.anahtar === vtGaleri.secili && galeriOynuyor()) galeriDuraklat();
      else galeriSec(oge.dataset.anahtar, { oynat: true });
    });
    el.runsGrid.addEventListener('keydown', galeriTus);
    kareGezdir(el.runsGrid);
    document.getElementById('galeriTur').addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (b) galeriTuruSec(b.dataset.tur);
    });
    // Listenin sonuna yaklaşınca sıradaki parça çizilir (dar ekranda liste değil sayfa kayar)
    const surer = () => {
      const devam = document.getElementById('galeriDevam');
      while (vtGaleri.cizilen < vtGaleri.liste.length && devam.offsetParent && devam.getBoundingClientRect().top < innerHeight + 800) galeriDevamEt();
    };
    document.getElementById('galeriGovde').addEventListener('scroll', surer, { passive: true });
    window.addEventListener('scroll', surer, { passive: true });
    window.addEventListener('resize', surer);
    galeriAyrintiKur();
  }

  // ---- Üret alanına yükleme ---------------------------------------------------
  function loadRunToPlayer(run) {
    alanAc('uret');
    if (uretimFotoMu(run)) {
      displayDirectPhoto(run.photo_url, run.photo_path || '', run.photo_urls || []);
      return;
    }
    // İş kimliği yalnız Üret'in kendi işleri için geçerlidir; ötekiler dosya yoluyla işlenir
    state.lastLoadedJobId = String(run.anahtar || '').startsWith('studio_jobs/') || !run.anahtar ? run.id : null;
    state.lastLoadedVideoPath = run.video_url;
    state.lastLoadedMp4Url = run.mp4_url || null;
    state.currentSeed = run.seed;

    const goster = (d, gorunur) => { if (d) d.style.display = gorunur ? 'inline-flex' : 'none'; };
    const tohumVar = run.seed !== null && run.seed !== undefined;
    if (el.playerSeedVal) el.playerSeedVal.textContent = tohumVar ? run.seed : '';
    goster(el.btnUseCurrentSeed, tohumVar);
    goster(el.btnOpenEnhanceModal, !!run.video_url);
    goster(document.getElementById('btnOpenMediaEditor'), !!run.video_url);
    const avi = /\.avi$/i.test(run.video_url || '');
    goster(el.downloadVideoBtn, avi);
    if (avi && el.downloadVideoBtn) Object.assign(el.downloadVideoBtn, { href: run.video_url, download: uretimDosyaAdi(run, '', 'avi') });
    if (el.paftaBox) el.paftaBox.style.display = run.pafta_url ? 'flex' : 'none';
    if (run.pafta_url) {
      el.paftaThumbImg.src = run.pafta_url;
      el.modalPaftaImg.src = run.pafta_url;
    }

    const mp4Yaz = (adres) => {
      goster(el.downloadMp4Btn, !!adres);
      if (adres && el.downloadMp4Btn) Object.assign(el.downloadMp4Btn, { href: adres, download: uretimDosyaAdi(run, '', 'mp4') });
      goster(el.btnConvertToMp4, !adres && avi);
    };
    const oynat = (adres) => {
      el.activeVideoPlayer.dataset.fps = run.fps || 24;
      el.activeVideoPlayer.src = adres;
      el.activeVideoPlayer.play().catch(() => {});
    };
    mp4Yaz(run.mp4_url);
    uretimOynat(run).then((adres) => {
      if (state.lastLoadedVideoPath !== run.video_url) return;      // bu sırada başka video açıldı
      state.lastLoadedMp4Url = run.mp4_url;
      mp4Yaz(run.mp4_url);
      oynat(adres);
    }).catch((hata) => vtBildir(`Video açılamadı. ${hata.message}`, 'dikkat'));
    appendLog(`[Galeri] "${uretimAdi(run)}" açıldı.`);
  }

  // İstem, tür, süre, boyut, kare hızı ve tohum
  function loadRunToEditor(run) {
    const foto = uretimFotoMu(run);
    if (typeof setProductionMode === 'function') setProductionMode(foto ? 'photo' : 'video');
    if (run.prompt) {
      el.promptInput.value = run.prompt;
      updatePromptCounters();
    }
    if (!foto && run.frames) {
      const yakin = FRAME_SEQUENCE.reduce((en, k, i) => (Math.abs(k - run.frames) < Math.abs(FRAME_SEQUENCE[en] - run.frames) ? i : en), 0);
      setFrameIndex(yakin);
      if (run.fps && typeof setFps === 'function') setFps(Math.round(run.fps));
    }
    if (run.width && run.height) {
      setResolution(run.width, run.height);
      syncResolutionUI(run.width, run.height);
    }
    if (run.seed !== undefined && run.seed !== null) applySeedLockState(true, run.seed);
    savePersistedInputs();
    appendLog(`[Galeri] "${uretimAdi(run)}" ayarları Üret alanına yazıldı.`);
  }
