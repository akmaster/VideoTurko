// VideoTurko Studio — 12.5. Fotoğraf motorları ve üretim modu
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 12.5. PRODUCTION MODES (VIDEO vs PHOTO) & CHAINING & SNAPSHOT
  // =========================================================================
  function getPhotoCaps(engine) {
    const base = PHOTO_ENGINE_FALLBACK[engine] || PHOTO_ENGINE_FALLBACK.z_image_turbo;
    const fromServer = state.photoEngineParams && state.photoEngineParams[engine];
    const caps = Object.assign({}, base, (fromServer && typeof fromServer === 'object') ? fromServer : {});
    caps.refs = Number(caps.refs) || 0;
    // Qwen-Image-Edit: an init image only acts as a fallback reference, so the reference slots replace it.
    if (caps.refs > 0) { caps.init_img = false; caps.strength = false; }
    if (!caps.init_img) caps.strength = false;
    // MiniMax H3 photo runs the video pipeline: tiled VAE is never offered there.
    if (engine === 'minimax_h3') caps.vae_tiling = false;
    return caps;
  }

  function setGenerateButtonLabel() {
    if (!el.btnGenerateText) return;
    el.btnGenerateText.textContent = state.mode === 'photo'
      ? `Fotoğrafı Üret (${PHOTO_ENGINE_SHORT[state.photoEngine] || 'Z-Image'})`
      : 'Videoyu Üret';
  }

  function setZImageBatchCount(n) {
    const val = Math.max(1, Math.min(4, parseInt(n, 10) || 1));
    state.zImageBatchCount = val;
    if (el.zImageBatchRow) {
      el.zImageBatchRow.querySelectorAll('.btn-batch-pill').forEach(btn => {
        btn.classList.toggle('active', parseInt(btn.dataset.batch, 10) === val);
      });
    }
    if (el.zImageBatchBadge) el.zImageBatchBadge.textContent = `${val} Adet`;
    savePersistedInputs();
  }

  function setQwenRefSlot(idx, path, url) {
    const img = document.getElementById(`qwenRefPreview${idx}`);
    const emp = document.getElementById(`qwenRefEmpty${idx}`);
    const clr = document.getElementById(`qwenRefClear${idx}`);
    state.qwenRefImages[idx] = path || '';
    if (img) {
      img.src = path ? (url || `/media/${path}`) : '';
      img.style.display = path ? 'block' : 'none';
    }
    if (emp) emp.style.display = path ? 'none' : 'flex';
    if (clr) clr.style.display = path ? 'block' : 'none';
  }

  // Read engine readiness (+ optional per-engine params) from /api/status.
  function applyPhotoEngineStatus(data) {
    if (!data || typeof data !== 'object') return;
    const ready = {};
    if (Array.isArray(data.photo_engines) && data.photo_engines.length) {
      data.photo_engines.forEach(e => { if (e && e.id) ready[e.id] = !!e.ready; });
    } else {
      const flag = (k) => (k in data ? !!data[k] : undefined);
      ready.z_image_turbo = flag('z_image_ready');
      ready.qwen_edit = flag('qwen_edit_ready');
      ready.qwen_edit_2511 = flag('qwen_edit_2511_ready');
      ready.realvis_xl = flag('realvis_ready');
      ready.minimax_h3 = flag('models_ready');
    }
    const paramsChanged = !!(data.photo_engine_params && typeof data.photo_engine_params === 'object'
      && JSON.stringify(data.photo_engine_params) !== JSON.stringify(state.photoEngineParams));
    if (paramsChanged) state.photoEngineParams = data.photo_engine_params;
    const readyChanged = JSON.stringify(ready) !== JSON.stringify(state.photoEngineReady);
    state.photoEngineReady = ready;
    if (!readyChanged && !paramsChanged) return;

    const sel = el.photoEngineSelect;
    if (sel && sel.options) {
      Array.from(sel.options).forEach(opt => {
        if (!opt.dataset.label) opt.dataset.label = opt.textContent;
        const isReady = ready[opt.value] !== false;
        opt.disabled = !isReady;
        opt.textContent = isReady ? opt.dataset.label : `${opt.dataset.label} (kurulu değil)`;
      });
    }
    if (ready[state.photoEngine] === false) {
      const firstReady = Object.keys(PHOTO_ENGINE_LABELS).find(k => ready[k] !== false);
      if (firstReady && firstReady !== state.photoEngine) {
        appendLog(`[Fotoğraf] ${PHOTO_ENGINE_LABELS[state.photoEngine]} kurulu değil; ${PHOTO_ENGINE_LABELS[firstReady]} seçildi.`, 'warn');
        setPhotoEngine(firstReady);
        return;
      }
    }
    updatePhotoEngineUI();
  }

  function setPhotoEngine(engine) {
    const val = PHOTO_ENGINE_LABELS[engine] ? engine : 'z_image_turbo';
    state.photoEngine = val;
    if (el.photoEngineSelect && el.photoEngineSelect.value !== val) el.photoEngineSelect.value = val;
    try { localStorage.setItem('vt_photo_engine', val); } catch (e) {}
    updatePhotoEngineUI();
    savePersistedInputs();
  }

  // Pick a resolution the engine can use when switching engines in photo mode.
  function ensureEngineResolution(engine) {
    if (state.mode !== 'photo') return;
    const w = state.width, h = state.height;
    if (engine === 'minimax_h3') {
      const target = h > w ? [384, 640] : [640, 384];
      if (w !== target[0] || h !== target[1]) { setResolution(target[0], target[1]); syncResolutionUI(target[0], target[1]); }
      return;
    }
    if (state.customResActive) return;
    const presets = Array.from(document.querySelectorAll('.res-photo-only') || [])
      .filter(b => (b.dataset.engines || '').split(/\s+/).includes(engine))
      .map(b => [parseInt(b.dataset.w, 10), parseInt(b.dataset.h, 10)]);
    if (!presets.length || presets.some(([pw, ph]) => pw === w && ph === h)) return;
    const ar = w / Math.max(1, h);
    const best = presets.slice().sort((a, b) => Math.abs(a[0] / a[1] - ar) - Math.abs(b[0] / b[1] - ar))[0]
      || PHOTO_ENGINE_DEFAULT_RES[engine];
    if (best) { setResolution(best[0], best[1]); syncResolutionUI(best[0], best[1]); }
  }

  function updatePhotoEngineUI() {
    const val = state.photoEngine;
    const caps = getPhotoCaps(val);
    const notReady = state.photoEngineReady && state.photoEngineReady[val] === false;
    if (el.photoEngineBadge) {
      el.photoEngineBadge.textContent = notReady ? 'Kurulu değil' : (PHOTO_ENGINE_BADGES[val] || PHOTO_ENGINE_LABELS[val]);
      el.photoEngineBadge.className = notReady ? 'badge badge-warning' : 'badge badge-subtle';
    }
    if (el.photoRecipeNote) el.photoRecipeNote.innerHTML = `<span>${PHOTO_ENGINE_RECIPES[val] || ''}</span>`;
    if (el.modePhotoSubDesc) el.modePhotoSubDesc.textContent = PHOTO_ENGINE_LABELS[val] || 'Fotoğraf';
    // Do not lose an init image when switching to a reference-slot engine
    if (caps.refs > 0 && state.initImgPath && !state.qwenRefImages[0]) {
      setQwenRefSlot(0, state.initImgPath, el.initPreviewImg ? el.initPreviewImg.src : '');
      appendLog('[Referans] İlk kare görseli Referans 1 yuvasına taşındı (Qwen-Image-Edit ayrı ilk kare kullanmaz).');
    }
    refreshPhotoModelBadge();
    if (state.mode === 'photo') {
      ensureEngineResolution(val);
      setGenerateButtonLabel();
    }
    if (window.vtPhotoAdvanced && typeof window.vtPhotoAdvanced.refresh === 'function') window.vtPhotoAdvanced.refresh();
    updatePhotoControlsVisibility();
    if (state.mode === 'photo' && typeof setStrengthValue === 'function') setStrengthValue(state.strength);
  }

  function initModeControls() {
    if (el.btnModeVideo) {
      el.btnModeVideo.addEventListener('click', () => setProductionMode('video'));
    }
    if (el.btnModePhoto) {
      el.btnModePhoto.addEventListener('click', () => setProductionMode('photo'));
    }
    if (el.zImageBatchRow) {
      el.zImageBatchRow.querySelectorAll('.btn-batch-pill').forEach(btn => {
        btn.addEventListener('click', () => setZImageBatchCount(btn.dataset.batch));
      });
    }
    if (el.zImageVramSelect) {
      el.zImageVramSelect.addEventListener('change', () => {
        state.zImageVramMode = el.zImageVramSelect.value === 'full' ? 'full' : 'offload';
        savePersistedInputs();
      });
    }
    if (el.chkZImageVaeTiling) {
      el.chkZImageVaeTiling.addEventListener('change', () => {
        state.zImageVaeTiling = !!el.chkZImageVaeTiling.checked;
        savePersistedInputs();
      });
    }

    // Remember the last photo engine
    let savedEngine = null;
    try { savedEngine = localStorage.getItem('vt_photo_engine'); } catch (e) { savedEngine = null; }
    state.photoEngine = PHOTO_ENGINE_LABELS[savedEngine] ? savedEngine : 'z_image_turbo';
    if (el.photoEngineSelect) {
      el.photoEngineSelect.value = state.photoEngine;
      el.photoEngineSelect.addEventListener('change', () => setPhotoEngine(el.photoEngineSelect.value));
    }

    [0, 1, 2, 3].forEach(idx => {
      const slot = document.querySelector(`.qwen-ref-slot[data-ref-idx="${idx}"]`);
      const inp = document.getElementById(`qwenRefInput${idx}`);
      const clr = document.getElementById(`qwenRefClear${idx}`);
      if (!slot || !inp) return;
      slot.addEventListener('click', (ev) => {
        if (ev.target === clr) return;
        inp.click();
      });
      if (clr) {
        clr.addEventListener('click', (ev) => {
          ev.stopPropagation();
          inp.value = '';
          setQwenRefSlot(idx, '', '');
        });
      }
      inp.addEventListener('change', async () => {
        const file = inp.files && inp.files[0];
        if (!file) return;
        const fd = new FormData();
        fd.append('file', file);
        try {
          const res = await fetch('/api/upload', { method: 'POST', body: fd });
          const d = await res.json();
          if (d.success && d.path) {
            setQwenRefSlot(idx, d.path, d.url || `/media/${d.path}`);
          } else {
            appendLog(`[Hata] Referans ${idx + 1} yüklenemedi: ${d.error || 'Bilinmeyen hata'}`);
          }
        } catch (err) {
          appendLog(`[Hata] Referans ${idx + 1} yükleme hatası: ${err.message}`);
        }
      });
    });
    document.querySelectorAll('[data-horror-preset]').forEach(btn => {
      btn.addEventListener('click', () => {
        const preset = HORROR_PRESETS[btn.dataset.horrorPreset];
        const promptEl = document.getElementById('promptInput');
        if (!preset || !promptEl) return;
        promptEl.value = preset;
        promptEl.dispatchEvent(new Event('input', { bubbles: true }));
        appendLog(`[Şablon] Korku dönüşümü istemi yüklendi: ${btn.textContent.trim()}`);
      });
    });
    updatePhotoEngineUI();
  }

  function refreshPhotoModelBadge() {
    if (!el.qwenEditStatusBadge) return;
    const ready = state.photoEngineReady ? state.photoEngineReady[state.photoEngine] : undefined;
    if (ready === undefined) {
      el.qwenEditStatusBadge.textContent = 'Durum bilinmiyor';
      el.qwenEditStatusBadge.className = 'badge badge-subtle';
      return;
    }
    el.qwenEditStatusBadge.textContent = ready ? '✅ Model hazır' : '⏳ Model eksik / indiriliyor';
    el.qwenEditStatusBadge.className = ready ? 'badge badge-success' : 'badge badge-warning';
  }

  function setProductionMode(mode) {
    if (state.mode === mode) return;
    if (mode === 'photo') {
      state.savedVideoWidth = state.width || 640;
      state.savedVideoHeight = state.height || 384;
      state.mode = 'photo';
      if (el.photoEngineSelect && PHOTO_ENGINE_LABELS[el.photoEngineSelect.value]) state.photoEngine = el.photoEngineSelect.value;
      if (el.btnModePhoto) el.btnModePhoto.classList.add('active');
      if (el.btnModeVideo) el.btnModeVideo.classList.remove('active');
      state.savedVideoFrames = state.frames;
      setFrameIndex(0); // photo jobs always send 56 frames
      if (el.frameSlider) el.frameSlider.disabled = true;
      const pw = state.savedPhotoWidth || 768;
      const ph = state.savedPhotoHeight || 1344;
      setResolution(pw, ph);
      syncResolutionUI(pw, ph);
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
      if (el.photoShowcaseBox) {
        el.photoShowcaseBox.style.display = 'flex';
        if (!el.photoShowcaseImg.src || el.photoShowcaseImg.style.display === 'none') {
          if (el.photoEmptyState) el.photoEmptyState.style.display = 'block';
          if (el.photoActionBar) el.photoActionBar.style.display = 'none';
        } else if (el.photoActionBar) {
          el.photoActionBar.style.display = 'flex';
        }
      }
      updatePhotoEngineUI();
      appendLog(`[Mod] Fotoğraf modu: ${PHOTO_ENGINE_LABELS[state.photoEngine]}.`);
    } else {
      state.savedPhotoWidth = state.width || 768;
      state.savedPhotoHeight = state.height || 1344;
      state.mode = 'video';
      if (el.btnModeVideo) el.btnModeVideo.classList.add('active');
      if (el.btnModePhoto) el.btnModePhoto.classList.remove('active');
      if (el.frameSlider) el.frameSlider.disabled = false;
      let targetFrames = state.savedVideoFrames;
      if (!targetFrames || targetFrames === 56) {
        // Guarantee user doesn't get silently trapped in ultra-short 56-frame mode
        targetFrames = 209;
      }
      state.savedVideoFrames = targetFrames;
      const profile = getActiveProfile();
      const vw = profile ? profile.width : (state.savedVideoWidth || 640);
      const vh = profile ? profile.height : (state.savedVideoHeight || 384);
      setResolution(vw, vh);
      syncResolutionUI(vw, vh);
      const idx = FRAME_SEQUENCE.indexOf(targetFrames);
      setFrameIndex(idx !== -1 ? idx : 9);
      updateModeTabLabels();
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'block';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'none';
      appendLog('[Mod] Video modu: 17k+5 kare ızgarası.');
    }
    setGenerateButtonLabel();
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
  }

  function updatePhotoControlsVisibility() {
    const isPhoto = state.mode === 'photo';
    const engine = state.photoEngine || 'z_image_turbo';
    const caps = getPhotoCaps(engine);
    const profile = isPhoto ? null : getActiveProfile();
    const hasInit = !!state.initImgPath;
    const show = (node, on, disp = '') => { if (node && node.style) node.style.display = on ? disp : 'none'; };

    // Video-only cards & prompt tools
    show(el.cardFrameDuration, !isPhoto);
    show(el.cardAudioHub, !isPhoto);
    if (el.slicesContainer && isPhoto) el.slicesContainer.style.display = 'none';
    ['btnOptimizeAndDistributePrompt', 'btnToggleSlices', 'btnFormatPrompt', 'btnOpenPromptGuideModal'].forEach(id => {
      show(document.getElementById(id), !isPhoto);
    });

    // Prompt header & placeholder
    if (el.promptSectionTitle) {
      el.promptSectionTitle.textContent = isPhoto ? `Fotoğraf istemi · ${PHOTO_ENGINE_SHORT[engine] || ''}` : 'Video istemi';
    }
    if (el.promptInput) {
      el.promptInput.placeholder = !isPhoto
        ? 'Tek kesintisiz çekim, 4 eşit zaman dilimi ve ses katmanı içeren isteminizi buraya yazın...'
        : (caps.refs > 0
          ? 'Referanslarla ne yapılacağını İngilizce tarif edin (örn. "the man from image 1 and the woman from image 2 sitting together in a warm cafe")...'
          : (engine === 'minimax_h3'
            ? 'Kısa bir sahne tarif edin; 56 karelik videonun orta karesi fotoğraf olur...'
            : 'Fotoğraf sahnenizi doğal dille tarif edin (özne, ışık, kadraj, lens, doku)...'));
    }

    // Reference images: start/end (video), single I2I image (Z-Image, RealVisXL, MiniMax), reference slots (Qwen)
    const showInit = isPhoto ? !!caps.init_img : !profile;
    const showEnd = !isPhoto && !profile;
    show(el.initDropzone, showInit);
    show(el.endDropzone, showEnd);
    show(el.flfGrid, showInit || showEnd);
    if (el.flfGrid && el.flfGrid.classList) el.flfGrid.classList.toggle('flf-grid-single', !(showInit && showEnd));
    show(el.btnOpenCollageModal, showInit || showEnd);
    show(el.qwenEditRefsBox, isPhoto && caps.refs > 0, 'block');
    show(el.profileRefNote, !!profile);
    if (el.flfSectionTitle) {
      el.flfSectionTitle.textContent = !isPhoto
        ? 'İlk ve son kare'
        : (caps.refs > 0 ? 'Referans görselleri' : (engine === 'minimax_h3' ? 'İlk kare' : 'Referans görsel (I2I)'));
    }
    if (el.flfSectionHint) {
      el.flfSectionHint.textContent = !isPhoto
        ? (profile ? 'Hız profili seçiliyken ilk/son kare kullanılmaz.' : 'İsteğe bağlı. Yüklenen ilk ve son kareler arasında akıcı hareket üretilir.')
        : (caps.refs > 0
          ? 'Kişileri veya nesneleri ayrı yuvalara yükleyin; istemde "image 1", "image 2" diye anın.'
          : (engine === 'minimax_h3'
            ? 'İsteğe bağlı: 56 karelik video bu kareden başlar.'
            : 'İsteğe bağlı: mevcut bir fotoğrafı stil, ışık veya sahne için dönüştürün.'));
    }

    // Photo-only cards
    show(el.cardZImageSettings, isPhoto, 'flex');
    show(el.photoPromptGuide, isPhoto, 'block');
    if (isPhoto && el.photoPromptGuideList) {
      el.photoPromptGuideList.innerHTML = (PHOTO_ENGINE_TIPS[engine] || []).map(t => `<li>${t}</li>`).join('');
    }
    show(el.photoStrengthCard, isPhoto && caps.strength && hasInit, 'block');
    if (el.photoAspectBanner && (!isPhoto || !hasInit || !caps.init_img)) el.photoAspectBanner.style.display = 'none';
    show(document.getElementById('photoAdvNegativeWrap'), isPhoto && !!caps.negative);
    show(document.getElementById('photoNegRealvisNote'), engine === 'realvis_xl');
    show(document.getElementById('photoNegQwenNote'), caps.refs > 0);

    // Size presets by mode / engine
    document.querySelectorAll('.res-video-only').forEach(btn => { btn.style.display = (!isPhoto && !profile) ? '' : 'none'; });
    document.querySelectorAll('.res-photo-only').forEach(btn => {
      const engines = (btn.dataset.engines || '').split(/\s+/);
      btn.style.display = (isPhoto && engines.includes(engine)) ? '' : 'none';
    });
    show(el.customResBlock, isPhoto ? !!caps.resolution : !profile);
    if (el.resEngineHint) {
      let hint = '';
      if (profile) hint = `Hız profili boyutu sabitler: ${profile.width} × ${profile.height}.`;
      else if (isPhoto && engine === 'realvis_xl') hint = 'SDXL kovaları. 1024 px altındaki boyutlar sunucuda en yakın SDXL kovasına büyütülür.';
      else if (isPhoto && engine === 'minimax_h3') hint = '56 kare 640×384 veya 384×640 üretilir; yalnız yön seçilir.';
      el.resEngineHint.textContent = hint;
      show(el.resEngineHint, !!hint, 'block');
    }

    // Rule chips
    show(el.videoRulesSummary, !isPhoto);
    show(el.photoRulesSummary, isPhoto);
    if (isPhoto && el.photoRulesSummary) {
      el.photoRulesSummary.innerHTML = (PHOTO_ENGINE_CHIPS[engine] || [])
        .map(c => `<span class="rule-chip${c.startsWith('Tiled') ? ' chip-safe' : ''}">${c}</span>`).join('');
    }

    // Advanced panel blocks
    document.querySelectorAll('.adv-video-only').forEach(n => { n.style.display = isPhoto ? 'none' : ''; });
    document.querySelectorAll('.adv-photo-only').forEach(n => { n.style.display = isPhoto ? '' : 'none'; });
    if (isPhoto) {
      show(el.photoBatchBlock, !!caps.batch);
      show(el.photoVramBlock, !!caps.vram_mode);
      show(el.photoTilingBlock, !!caps.vae_tiling, 'flex');
      show(el.advPhotoRunBlock, !!(caps.batch || caps.vram_mode || caps.vae_tiling));
      show(document.getElementById('photoAdvancedBox'), !!caps.advanced);
      show(el.horrorPresetRow, caps.refs > 0);
    }
    if (el.advancedSummaryHint) {
      el.advancedSummaryHint.textContent = isPhoto
        ? 'Varyasyon, VRAM, motor ayarları, tohum, şablon'
        : 'FPS, turbo, tohum, özel boyut, şablon';
    }
    show(el.videoProfileRow, !isPhoto && state.profilesAvailable);
    show(el.videoProfileUnavailable, false); // reason lives in the size card title tooltip
    updateGateWarning();
  }

  function syncResolutionUI(w, h) {
    if (!el.resButtons || !el.resButtons.length) return;
    let matchedPreset = false;
    el.resButtons.forEach((btn) => {
      const bw = parseInt(btn.dataset.w, 10);
      const bh = parseInt(btn.dataset.h, 10);
      if (btn.dataset.custom !== 'true' && bw === w && bh === h) {
        btn.classList.add('active');
        matchedPreset = true;
      } else {
        btn.classList.remove('active');
      }
    });
    if (matchedPreset) {
      if (el.customResInputs) el.customResInputs.style.display = 'none';
    } else {
      const customBtn = Array.from(el.resButtons).find((b) => b.dataset.custom === 'true');
      if (customBtn) customBtn.classList.add('active');
      if (el.customResInputs) el.customResInputs.style.display = 'grid';
      if (el.inputCustomW) el.inputCustomW.value = w;
      if (el.inputCustomH) el.inputCustomH.value = h;
      if (el.customResDisplay) el.customResDisplay.textContent = `${w} × ${h}`;
    }
  }

  function checkAndApplyAspectMatch(src) {
    if (!src) return;
    const img = new Image();
    img.onload = () => {
      const nw = img.naturalWidth;
      const nh = img.naturalHeight;
      if (!nw || !nh) return;

      const isVertical = nh > nw;
      const isHorizontal = nw > nh;
      const isSquare = nw === nh;

      if (state.mode === 'photo') {
        // Pick the engine's preset with the same orientation and the closest aspect ratio
        const engine = state.photoEngine || 'z_image_turbo';
        const orient = (w, h) => (w === h ? 0 : (h > w ? 1 : -1));
        const imgOrient = isSquare ? 0 : (isVertical ? 1 : -1);
        const all = Array.from(document.querySelectorAll('.res-photo-only') || [])
          .filter(btn => (btn.dataset.engines || '').split(/\s+/).includes(engine))
          .map(btn => [parseInt(btn.dataset.w, 10), parseInt(btn.dataset.h, 10)]);
        const same = all.filter(([w, h]) => orient(w, h) === imgOrient);
        const pool = same.length ? same : all;
        const ar = nw / nh;
        const best = pool.slice().sort((p1, p2) => (Math.abs(p1[0] / p1[1] - ar) - Math.abs(p2[0] / p2[1] - ar)) || (p2[0] * p2[1] - p1[0] * p1[1]))[0];
        if (best && (best[0] !== state.width || best[1] !== state.height)) {
          state.customResActive = false;
          setResolution(best[0], best[1]);
          syncResolutionUI(best[0], best[1]);
          if (el.photoAspectBanner && getPhotoCaps(engine).init_img) {
            el.photoAspectBanner.style.display = 'flex';
            if (el.aspectMatchTitle) el.aspectMatchTitle.textContent = `📐 ${isSquare ? 'Kare' : (isVertical ? 'Dikey' : 'Yatay')} görsel algılandı (${nw}×${nh})`;
            if (el.aspectMatchDesc) el.aspectMatchDesc.textContent = `Yüzün basılmaması için boyut ${best[0]}×${best[1]} olarak uyarlandı.`;
          }
          appendLog(`[Otomatik Oran] Referans ${nw}x${nh}; fotoğraf boyutu ${best[0]}x${best[1]} olarak uyarlandı.`);
        }
        updatePhotoControlsVisibility();
      } else if (!getActiveProfile()) {
        if (isVertical && (state.width !== 384 || state.height !== 640)) {
          setResolution(384, 640);
          syncResolutionUI(384, 640);
          appendLog(`[Otomatik Oran] Dikey referans görsel algılandı (${nw}×${nh}). Kırpılmayı önlemek için video çözünürlüğü 384×640 (Dikey) olarak uyarlandı.`, 'info');
        } else if (isHorizontal && (state.width !== 640 || state.height !== 384)) {
          setResolution(640, 384);
          syncResolutionUI(640, 384);
          appendLog(`[Otomatik Oran] Yatay referans görsel algılandı (${nw}×${nh}). Kırpılmayı önlemek için video çözünürlüğü 640×384 (Yatay) olarak uyarlandı.`, 'info');
        } else if (isSquare && (state.width !== 512 || state.height !== 512)) {
          setResolution(512, 512);
          syncResolutionUI(512, 512);
          appendLog(`[Otomatik Oran] Kare referans görsel algılandı (${nw}×${nh}). Kırpılmayı önlemek için video çözünürlüğü 512×512 (Kare) olarak uyarlandı.`, 'info');
        }
      }
    };
    img.src = src;
  }
