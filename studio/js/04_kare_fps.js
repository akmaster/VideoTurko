// VideoTurko Studio — 5. Kare/süre seçimi ve FPS
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 5. FRAME & SLIDER MANAGEMENT (17k + 5) & FPS SELECTION
  // =========================================================================
  function getFrameDuration(frames, fps = 24) {
    // MiniMax H3 yapay zeka modeli daima 24 FPS doğal zaman frekansında üretir.
    // 30 veya 60 FPS seçenekleri süreyi yavaşlatmadan hareket enterpolasyonu uygular.
    return frames / 24.0;
  }

  function getFpsBadgeText(fps) {
    switch (fps) {
      case 24: return '24 FPS (MiniMax H3 Model Standardı)';
      case 30: return '30 FPS (Standart Web Akıcılığı • Ses Korunur)';
      case 60: return '60 FPS (Ultra Akıcı Enterpolasyon • Ses Korunur)';
      default: return '24 FPS (Doğal MiniMax H3)';
    }
  }

  function updateModeTabLabels() {
    const descEl = document.getElementById('modeVideoDesc');
    if (!descEl) return;
    const dur = getFrameDuration(state.frames).toFixed(1);
    const fps = state.fps || 24;
    descEl.textContent = `${state.frames} kare • ${dur} sn${fps !== 24 ? ` • ${fps} FPS` : ''}`;
  }

  function updateFrameStepLabels() {
    if (!el.frameStepsRow) return;
    el.frameStepsRow.querySelectorAll('.btn-frame-step').forEach((btn, idx) => {
      const f = FRAME_SEQUENCE[idx];
      const sec = getFrameDuration(f).toFixed(1);
      btn.innerHTML = `${f}f<br><span style="font-size:8px; opacity:0.75">${sec}s</span>`;
    });
  }

  function setFps(chosenFps) {
    if (!chosenFps || ![24, 30, 60].includes(chosenFps)) chosenFps = 24;
    state.fps = chosenFps;
    if (el.fpsPillsRow) {
      el.fpsPillsRow.querySelectorAll('.btn-fps-pill').forEach(b => {
        b.classList.toggle('active', parseInt(b.dataset.fps, 10) === chosenFps);
      });
    }
    if (el.fpsBadge) {
      el.fpsBadge.textContent = getFpsBadgeText(chosenFps);
    }
    if (el.fpsChip) {
      el.fpsChip.textContent = `${chosenFps} FPS`;
    }
    if (el.valSeconds) {
      el.valSeconds.textContent = getFrameDuration(state.frames).toFixed(1);
    }
    updateFrameStepLabels();
    updateTimeSliceLabels();
    updateModeTabLabels();
    savePersistedInputs();
  }

  function initFpsSelector() {
    if (!el.fpsPillsRow) return;
    el.fpsPillsRow.querySelectorAll('.btn-fps-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        const chosenFps = parseInt(btn.dataset.fps, 10);
        if (!chosenFps) return;
        setFps(chosenFps);
        appendLog(`[Ayar] Video kare hızı seçildi: ${chosenFps} FPS (${state.frames} kare = ${getFrameDuration(state.frames).toFixed(1)} sn).`);
      });
    });
  }

  function initFrameSelector() {
    // Create step buttons for each 17k+5 value
    el.frameStepsRow.innerHTML = '';
    FRAME_SEQUENCE.forEach((f, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `btn-frame-step ${idx === 9 ? 'active' : ''}`;
      btn.dataset.index = idx;
      btn.innerHTML = `${f}f<br><span style="font-size:8px; opacity:0.75">${getFrameDuration(f).toFixed(1)}s</span>`;
      btn.addEventListener('click', () => {
        setFrameIndex(idx);
      });
      el.frameStepsRow.appendChild(btn);
    });

    el.frameSlider.addEventListener('input', (e) => {
      setFrameIndex(parseInt(e.target.value, 10));
    });
  }

  // Highest frame count the current inputs allow (server limits: /api/status max_frames).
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

  function updateFrameStepAvailability() {
    if (!el.frameStepsRow) return;
    el.frameStepsRow.querySelectorAll('.btn-frame-step').forEach((btn, idx) => {
      const allowed = isFrameAllowed(FRAME_SEQUENCE[idx]);
      btn.classList.toggle('is-locked', !allowed);
      btn.title = allowed ? '' : 'Bu kare sayısı mevcut ayarlarla (GPU tavanı, ilk/son kare veya hız profili) kullanılamaz';
    });
  }

  function updateStageBanner() {
    if (!el.stageTitle) return;
    // The turbo switch already explains single-process mode; the banner only describes 1 / 2 stages
    if (el.stageBanner && el.stageBanner.style) el.stageBanner.style.display = (state.singleProcess && !getActiveProfile()) ? 'none' : '';
    if (state.singleProcess && !getActiveProfile()) {
      el.stageIcon.textContent = '⚡';
      el.stageTitle.textContent = 'Tek süreç (turbo)';
      el.stageDesc.textContent = 'Video ve ses tek süreçte bellekte üretilir. 8 GB ve üstü kartlar içindir; kalite ayarları aynıdır.';
      el.stageBanner?.classList?.remove('stage-safe');
    } else if (state.frames <= 107) {
      el.stageIcon.textContent = '⚡';
      el.stageTitle.textContent = '1 aşama (≤ 107 kare)';
      el.stageDesc.textContent = 'DiT ve VAE aynı süreçte çözümlenir.';
      el.stageBanner?.classList?.remove('stage-safe');
    } else {
      el.stageIcon.textContent = '🛡️';
      el.stageTitle.textContent = '2 aşama, bellek yalıtımlı (≥ 124 kare)';
      el.stageDesc.textContent = 'Önce DiT çalışır, latent diske yazılır; bellek boşaltılıp ayrı VAE sürecine geçilir (4 GB kartlar için).';
      el.stageBanner?.classList?.add('stage-safe');
    }
  }

  function setFrameIndex(index) {
    index = Math.max(0, Math.min(FRAME_SEQUENCE.length - 1, parseInt(index, 10) || 0));
    const profile = getActiveProfile();
    if (!isFrameAllowed(FRAME_SEQUENCE[index])) {
      if (profile && Array.isArray(profile.frames) && profile.frames.length) {
        // Snap to the closest frame count the profile accepts
        const target = FRAME_SEQUENCE[index];
        const best = profile.frames.slice().sort((a, b) => Math.abs(a - target) - Math.abs(b - target))[0];
        const bi = FRAME_SEQUENCE.indexOf(best);
        if (bi !== -1) index = bi;
      } else {
        const cap = getMaxAllowedFrames();
        while (index > 0 && FRAME_SEQUENCE[index] > cap) index -= 1;
      }
    }

    el.frameSlider.value = index;
    state.frames = FRAME_SEQUENCE[index];

    // Update active button state
    document.querySelectorAll('.btn-frame-step').forEach((btn, idx) => {
      btn.classList.toggle('active', idx === index);
    });
    updateFrameStepAvailability();

    // Update displays
    el.valFrames.textContent = state.frames;
    el.valSeconds.textContent = getFrameDuration(state.frames).toFixed(1);
    updateFrameEstBadge();
    updateStageBanner();
    updateTimeSliceLabels();
    updateModeTabLabels();
    savePersistedInputs();
  }

  function updateFlfCap() {
    const profile = getActiveProfile();
    const hasImg = !!(state.initImgPath || state.endImgPath);
    if (hasImg && !profile && state.mode !== 'photo') {
      const maxCap = getMaxAllowedFrames();
      const maxSec = getFrameDuration(maxCap).toFixed(1);
      const which = state.endImgPath ? (state.initImgPath ? 'İlk ve son kare' : 'Son kare (-EndImg)') : 'İlk kare (-InitImg)';
      el.flfCapWarning.style.display = 'flex';
      el.flfCapWarningText.textContent = `${which} referansıyla bu GPU'da en fazla ${maxCap} kare (${maxSec} sn) üretilebilir.`;
      if (state.frames > maxCap) {
        const cur = state.frames;
        setFrameIndex(parseInt(el.frameSlider.value, 10));
        if (state.frames !== cur) {
          showFloatingToast('Kare sayısı düşürüldü', `${which} referansı için ${cur} → ${state.frames} kare yapıldı.`, 'info', 4500);
        }
      } else {
        updateFrameStepAvailability();
      }
    } else {
      el.flfCapWarning.style.display = 'none';
      updateFrameStepAvailability();
    }
  }

  function initTurboMode() {
    const saved = localStorage.getItem('vt_single_process');
    // Default to true on 8GB+ GPU like RTX 3070 Ti unless user explicitly turned it off
    state.singleProcess = (saved !== null) ? (saved === 'true') : true;

    if (el.checkSingleProcess) {
      el.checkSingleProcess.checked = !!state.singleProcess;
      updateTurboCardUI();

      el.checkSingleProcess.addEventListener('change', () => {
        state.singleProcess = el.checkSingleProcess.checked;
        localStorage.setItem('vt_single_process', state.singleProcess ? 'true' : 'false');
        updateTurboCardUI();
        updateStageBanner();
        if (state.singleProcess) {
          showFloatingToast('⚡ Tek süreç (turbo) açık', 'Video ve ses tek süreçte üretilir. Yalnız 8 GB ve üstü kartlar için.', 'success');
        } else {
          showFloatingToast('🛡️ 2 aşama açık', 'Önce DiT, sonra ayrı VAE süreci çalışır (4 GB koruma modu).', 'info');
        }
      });
    }
  }

  function updateTurboCardUI() {
    if (!el.turboModeCard) return;
    const profileLocked = !!getActiveProfile();
    if (el.checkSingleProcess) el.checkSingleProcess.disabled = profileLocked;
    el.turboModeCard.classList.toggle('turbo-inactive', !state.singleProcess || profileLocked);
    if (el.turboBadge) {
      if (profileLocked) {
        el.turboBadge.textContent = 'Hız profili seçili';
        el.turboBadge.className = 'badge badge-outline';
      } else if (state.singleProcess) {
        el.turboBadge.textContent = 'Açık';
        el.turboBadge.className = 'badge badge-success';
      } else {
        el.turboBadge.textContent = 'Kapalı (2 aşama)';
        el.turboBadge.className = 'badge badge-outline';
      }
    }
    updateFrameEstBadge();
    updateStageBanner();
  }

  function updateFrameEstBadge() {
    if (!el.frameEstDurationBadge) return;
    const f = state.frames || 209;
    if (state.singleProcess && !getActiveProfile()) {
      const est = TURBO_ESTIMATED_TIMES[f] || '~3.0 Dk';
      el.frameEstDurationBadge.textContent = `⚡ ${est}`;
      el.frameEstDurationBadge.className = 'badge badge-success';
      el.frameEstDurationBadge.title = `Kaba tahmin (tek süreç, 8 GB kart): ~${est}. Video uzunluğu ${FRAME_DURATIONS[f] || 8.7} sn (${f} kare). Süre karta göre değişir.`;
    } else {
      const est = STANDARD_ESTIMATED_TIMES[f] || '~13.0 Dk';
      el.frameEstDurationBadge.textContent = `🛡️ ${est}`;
      el.frameEstDurationBadge.className = 'badge badge-outline';
      el.frameEstDurationBadge.title = `Kaba tahmin (2 aşama, 8 GB kart): ~${est}. 4 GB kartta çok daha uzun sürer (209 kare GTX 1050 Ti'de ~57 dk ölçüldü). Video uzunluğu ${FRAME_DURATIONS[f] || 8.7} sn (${f} kare).`;
    }
  }

