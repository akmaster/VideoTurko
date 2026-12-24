// VideoTurko Studio: 5. Süre (kare sayısı), kare hızı, tek aşama
// Model hep 24 fps üretir; 30 ve 60 fps yalnız sonradan eklenen ara karedir, süreyi değiştirmez.
  // =========================================================================
  // 5.1 SÜRE
  // =========================================================================
  function getFrameDuration(frames) {
    return frames / 24;
  }

  // Şu anki girdilerle üretilebilen en uzun kare sayısı (sınırlar sunucudan: /api/status max_frames)
  function getMaxAllowedFrames() {
    const profile = getActiveProfile();
    if (profile && Array.isArray(profile.frames) && profile.frames.length) {
      return Math.max(...profile.frames);
    }
    const caps = state.frameCaps || { t2v: 209, init: 192, end: 175 };
    let cap = caps.t2v || 209;
    if (state.endImgPath) cap = Math.min(cap, caps.end || 175);
    if (state.initImgPath) cap = Math.min(cap, caps.init || 192);
    return cap;
  }

  function isFrameAllowed(frames) {
    const profile = getActiveProfile();
    if (profile && Array.isArray(profile.frames) && profile.frames.length) {
      return profile.frames.includes(frames);
    }
    return frames <= getMaxAllowedFrames();
  }

  // Sınırı koyan girdi; yoksa boş
  function sureSiniriNedeni() {
    const caps = state.frameCaps || {};
    if (state.endImgPath && getMaxAllowedFrames() < (caps.t2v || 209)) {
      return (!state.initImgPath || (caps.end || 175) <= (caps.init || 192)) ? 'Son kare' : 'İlk kare';
    }
    return state.initImgPath && getMaxAllowedFrames() < (caps.t2v || 209) ? 'İlk kare' : '';
  }

  // Cetveldeki sürelerin ipucu: ne kadar süreceği, kapalıysa neden kapalı olduğu
  function sureBasamaklariniYaz() {
    if (!el.frameStepsRow) return;
    const enCok = getMaxAllowedFrames();
    const neden = sureSiniriNedeni();
    const tablo = vtSureTablosu.kareler || {};
    el.frameStepsRow.querySelectorAll('[data-index]').forEach(btn => {
      const kare = FRAME_SEQUENCE[parseInt(btn.dataset.index, 10)];
      const acik = isFrameAllowed(kare);
      const secili = kare === state.frames;
      btn.classList.toggle('active', secili);
      btn.setAttribute('aria-pressed', secili ? 'true' : 'false');
      btn.setAttribute('aria-disabled', acik ? 'false' : 'true');
      const tahmin = tablo[kare] && tablo[kare].yazi && tablo[kare].yazi.gorunen;
      if (acik) btn.title = `${vtSureKare(kare)}${tahmin ? `, ${tahmin}` : ''}`;
      else if (getActiveProfile()) btn.title = 'Seçili hazır ayar bu süreyi üretmez.';
      else btn.title = `${neden ? `${neden} kullanılınca bu` : 'Bu'} kartta en çok ${vtSureKare(enCok)} üretilir.`;
    });
  }

  function setFrameIndex(index) {
    index = Math.max(0, Math.min(FRAME_SEQUENCE.length - 1, parseInt(index, 10) || 0));
    const profile = getActiveProfile();
    if (!isFrameAllowed(FRAME_SEQUENCE[index])) {
      if (profile && Array.isArray(profile.frames) && profile.frames.length) {
        const hedef = FRAME_SEQUENCE[index];
        const yakin = profile.frames.slice().sort((a, b) => Math.abs(a - hedef) - Math.abs(b - hedef))[0];
        const i = FRAME_SEQUENCE.indexOf(yakin);
        if (i !== -1) index = i;
      } else {
        const cap = getMaxAllowedFrames();
        while (index > 0 && FRAME_SEQUENCE[index] > cap) index -= 1;
      }
    }
    state.frames = FRAME_SEQUENCE[index];
    if (el.frameSlider) {
      el.frameSlider.value = index;
      if (el.frameSlider.style.setProperty) el.frameSlider.style.setProperty('--dolu', `${index / (FRAME_SEQUENCE.length - 1) * 100}%`);
      if (el.frameSlider.setAttribute) el.frameSlider.setAttribute('aria-valuetext', vtSureKare(state.frames));
    }
    if (el.valFrames) el.valFrames.textContent = state.frames;
    if (el.valSeconds) el.valSeconds.textContent = vtSayi(getFrameDuration(state.frames));
    sureBasamaklariniYaz();
    updateTimeSliceLabels();
    savePersistedInputs();
  }

  // İlk ya da son kare eklenince sınır düşer: satırda söylenir, süre gerekiyorsa kısaltılır
  function updateFlfCap() {
    if (!el.flfCapWarning) return;
    const neden = (getActiveProfile() || state.mode === 'photo') ? '' : sureSiniriNedeni();
    el.flfCapWarning.hidden = !neden;
    if (neden) {
      const enCok = getMaxAllowedFrames();
      el.flfCapWarning.textContent = `${neden} kullanılınca bu kartta en çok ${enCok}\u00a0kare (${vtSayi(getFrameDuration(enCok))}\u00a0sn) üretilir.`;
      if (state.frames > enCok) {
        setFrameIndex(FRAME_SEQUENCE.indexOf(state.frames));
        if (state.persistReady) vtBildir(`Süre ${state.frames} kareye indirildi.`, 'bilgi');
        return;
      }
    }
    sureBasamaklariniYaz();
  }

  // ---- Her sürenin tahmini üretim süresi: cetvelin üstüne gelince istenir ----
  const vtSureTablosu = { imza: '', zaman: 0, kareler: null };

  async function sureTablosuTazele(tekrar = false) {
    const q = new URLSearchParams({
      genislik: state.width, yukseklik: state.height,
      tek_asama: state.singleProcess === false ? 0 : 1,
      ilk_kare: state.initImgPath ? 1 : 0, son_kare: state.endImgPath ? 1 : 0,
    });
    if (state.activeProfileId) q.set('profil', state.activeProfileId);
    const imza = q.toString();
    if (!tekrar && imza === vtSureTablosu.imza && Date.now() - vtSureTablosu.zaman < 60000) return;
    Object.assign(vtSureTablosu, { imza, zaman: Date.now() });
    try {
      const res = await fetch(`/api/estimate/table?${imza}`);
      const data = await res.json();
      if (!res.ok || !data.kareler || imza !== vtSureTablosu.imza) return;
      vtSureTablosu.kareler = data.kareler;
      sureBasamaklariniYaz();
      if (data.taraniyor && !tekrar) setTimeout(() => sureTablosuTazele(true), 2000);
    } catch (e) {
      vtSureTablosu.kareler = null;    // tahmin yoksa ipucunda yalnız süre yazar
    }
  }

  function initFrameSelector() {
    if (el.frameStepsRow) {
      // Klavyede süre sürgüden seçilir, on iki basamak ayrıca sekme durağı olmaz
      el.frameStepsRow.innerHTML = FRAME_SEQUENCE.map((kare, i) =>
        `<button type="button" tabindex="-1" data-index="${i}" aria-label="${vtSureKare(kare)}">${vtSayi(getFrameDuration(kare))}</button>`).join('');
      el.frameStepsRow.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-index]');
        if (btn) setFrameIndex(parseInt(btn.dataset.index, 10));
      });
    }
    if (el.frameSlider) {
      el.frameSlider.addEventListener('input', () => setFrameIndex(parseInt(el.frameSlider.value, 10)));
    }
    if (el.cardFrameDuration) {
      ['pointerenter', 'focusin'].forEach(ad => el.cardFrameDuration.addEventListener(ad, () => sureTablosuTazele()));
    }
  }

  // =========================================================================
  // 5.2 KARE HIZI
  // =========================================================================
  function setFps(fps) {
    state.fps = [24, 30, 60].includes(fps) ? fps : 24;
    if (el.fpsPillsRow) {
      el.fpsPillsRow.querySelectorAll('[data-fps]').forEach(b => {
        b.classList.toggle('active', parseInt(b.dataset.fps, 10) === state.fps);
      });
    }
    uretOzetYaz();
    savePersistedInputs();
  }

  function initFpsSelector() {
    if (!el.fpsPillsRow) return;
    el.fpsPillsRow.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-fps]');
      if (btn) setFps(parseInt(btn.dataset.fps, 10));
    });
  }

  // =========================================================================
  // 5.3 TEK AŞAMADA ÜRETİM
  // =========================================================================
  function initTurboMode() {
    const saved = localStorage.getItem('vt_single_process');
    state.singleProcess = (saved !== null) ? (saved === 'true') : true;
    if (!el.checkSingleProcess) return;
    el.checkSingleProcess.checked = !!state.singleProcess;
    updateTurboCardUI();
    el.checkSingleProcess.addEventListener('change', () => {
      state.singleProcess = el.checkSingleProcess.checked;
      try { localStorage.setItem('vt_single_process', state.singleProcess ? 'true' : 'false'); } catch (e) {}
      updateTurboCardUI();
    });
  }

  function updateTurboCardUI() {
    if (el.checkSingleProcess) el.checkSingleProcess.disabled = !!getActiveProfile();
    uretOzetYaz();
  }

  // "stock" motorda video zaten tek aşamada üretilir (uret.ps1), anahtarın etkisi yoktur: satır gösterilmez
  function tekAsamaGoster(durum) {
    const satir = document.getElementById('tekAsamaSatiri');
    const motor = durum && durum.profiles && durum.profiles.engine_type;
    if (satir) satir.hidden = !motor || motor === 'stock';
  }
