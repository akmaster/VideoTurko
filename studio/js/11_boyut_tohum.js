// VideoTurko Studio — 10-11. Boyut ve tohum
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 10. RESOLUTION & ASPECT RATIO
  // =========================================================================
  function initResolutionControls() {
    el.resButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        el.resButtons.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');

        if (btn.dataset.custom === 'true') {
          state.customResActive = true;
          el.customResInputs.style.display = 'grid';
          validateCustomRes();
        } else {
          state.customResActive = false;
          el.customResInputs.style.display = 'none';
          setResolution(parseInt(btn.dataset.w, 10), parseInt(btn.dataset.h, 10));
          // keep every preset with the same size highlighted (photo engines share sizes)
          syncResolutionUI(state.width, state.height);
        }
      });
    });

    el.inputCustomW.addEventListener('input', validateCustomRes);
    el.inputCustomH.addEventListener('input', validateCustomRes);
  }

  function setResolution(w, h) {
    state.width = w;
    state.height = h;
    validateResolution();
    savePersistedInputs();
  }

  function validateCustomRes() {
    const w = parseInt(el.inputCustomW.value, 10) || 640;
    const h = parseInt(el.inputCustomH.value, 10) || 384;
    el.customResDisplay.textContent = `${w} × ${h}`;
    setResolution(w, h);
  }

  function validateResolution() {
    const w = state.width;
    const h = state.height;
    const isW32 = w % 32 === 0;
    const isH32 = h % 32 === 0;
    const isPhoto = state.mode === 'photo';
    const isBoundsValid = isPhoto ? (w >= 256 && h >= 256 && w <= 2048 && h <= 2048) : ((w * h) >= (640 * 384));

    if (isW32 && isH32 && isBoundsValid) {
      el.resValidBadge.className = 'badge badge-success';
      el.resValidBadge.textContent = '32 Katı Doğrulandı';
      return true;
    } else {
      el.resValidBadge.className = 'badge badge-danger';
      if (!isW32 || !isH32) el.resValidBadge.textContent = 'HATA: 32 Katı Değil';
      else if (isPhoto) el.resValidBadge.textContent = 'HATA: 256..2048 px Arası';
      else el.resValidBadge.textContent = 'HATA: Alan < 640x384';
      return false;
    }
  }

  // =========================================================================
  // 11. SEED CONTROLS & DYNAMIC LOCKING
  // =========================================================================
  function applySeedLockState(locked, specificSeed = null) {
    state.isSeedLocked = !!locked;
    if (state.isSeedLocked) {
      if (specificSeed !== null && specificSeed !== undefined && specificSeed !== -1 && specificSeed !== '') {
        state.seed = parseInt(specificSeed, 10);
        if (el.seedInput) el.seedInput.value = state.seed;
      } else {
        const val = el.seedInput ? parseInt(el.seedInput.value.trim(), 10) : NaN;
        state.seed = (!isNaN(val) && val >= 0) ? val : (state.currentSeed || 42);
        if (el.seedInput) el.seedInput.value = state.seed;
      }
      if (el.lockIcon) el.lockIcon.textContent = '🔒';
      if (el.btnLockSeed) {
        el.btnLockSeed.classList.add('locked');
        el.btnLockSeed.title = 'Tohum Kilitli (Tıkla ve serbest bırak)';
      }
      if (el.seedModeBadge) {
        el.seedModeBadge.textContent = '🔒 Sabit Tohum';
        el.seedModeBadge.classList.add('locked');
      }
      if (el.seedInput) {
        el.seedInput.classList.remove('seed-input-unlocked');
        el.seedInput.classList.add('seed-input-locked');
        el.seedInput.placeholder = 'Sabit tohum girin';
      }
    } else {
      state.seed = null;
      if (el.seedInput) el.seedInput.value = '';
      if (el.lockIcon) el.lockIcon.textContent = '🔓';
      if (el.btnLockSeed) {
        el.btnLockSeed.classList.remove('locked');
        el.btnLockSeed.title = 'Tohum Serbest (Tıkla ve kilitle)';
      }
      if (el.seedModeBadge) {
        el.seedModeBadge.textContent = '🎲 Her Seferinde Rastgele';
        el.seedModeBadge.classList.remove('locked');
      }
      if (el.seedInput) {
        el.seedInput.classList.remove('seed-input-locked');
        el.seedInput.classList.add('seed-input-unlocked');
        el.seedInput.placeholder = 'Rastgele (Her üretimde yeni)';
      }
    }
  }

  function initSeedControls() {
    // Default to unlocked / random unless explicitly locked in persisted storage
    applySeedLockState(false);

    if (el.btnLockSeed) {
      el.btnLockSeed.addEventListener('click', () => {
        if (state.isSeedLocked) {
          applySeedLockState(false);
          appendLog('[Tohum Kilidi] Tohum serbest bırakıldı: Artık her üretimde rastgele yeni tohum seçilecek.');
        } else {
          const s = (el.seedInput && el.seedInput.value.trim())
            ? parseInt(el.seedInput.value.trim(), 10)
            : (state.currentSeed || 42);
          applySeedLockState(true, s);
          appendLog(`[Tohum Kilidi] Tohum sabitlendi: ${state.seed}. Yeni üretimler bu tohumla yapılacak.`);
        }
        savePersistedInputs();
      });
    }

    if (el.btnDiceSeed) {
      el.btnDiceSeed.addEventListener('click', () => {
        const randSeed = Math.floor(Math.random() * 2147483647) + 1;
        applySeedLockState(true, randSeed);
        appendLog(`[Rastgele Tohum] Yeni tohum üretildi ve sabitlendi: ${randSeed}`);
        savePersistedInputs();
      });
    }

    if (el.seedInput) {
      el.seedInput.addEventListener('input', () => {
        const val = el.seedInput.value.trim();
        if (!val) {
          applySeedLockState(false);
        } else {
          const num = parseInt(val, 10);
          if (!isNaN(num) && num >= 0) {
            applySeedLockState(true, num);
          }
        }
        savePersistedInputs();
      });
    }

    if (el.btnUseCurrentSeed) {
      el.btnUseCurrentSeed.addEventListener('click', () => {
        const s = state.currentSeed || parseInt(el.playerSeedVal?.textContent, 10);
        if (s && !isNaN(s)) {
          applySeedLockState(true, s);
          appendLog(`[Tohum Sabitlendi] Bu videonun tohumu (${s}) kilitlendi ve sonraki üretimler için ayarlandı (Gelişmiş › Tohum).`, 'info');
          openAdvanced();
          if (el.seedInput) el.seedInput.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          savePersistedInputs();
        }
      });
    }
  }

