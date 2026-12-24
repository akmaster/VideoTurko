// VideoTurko Studio: 12.5. Video / fotoğraf modu ve fotoğraf modelleri
// Türe göre görünürlük css'tedir: .uret-ayar[data-tur] ile .yalniz-video ve .yalniz-foto (css/08).
// Modele göre değişen satırları updatePhotoControlsVisibility() gizler ya da açar.
  // =========================================================================
  // 12.5.1 MODEL YETENEKLERİ
  // =========================================================================
  function getPhotoCaps(engine) {
    const base = PHOTO_ENGINE_FALLBACK[engine] || PHOTO_ENGINE_FALLBACK.z_image_turbo;
    const fromServer = state.photoEngineParams && state.photoEngineParams[engine];
    const caps = Object.assign({}, base, (fromServer && typeof fromServer === 'object') ? fromServer : {});
    caps.refs = Number(caps.refs) || 0;
    // Qwen-Image-Edit başlangıç görselini ancak referans olarak kullanır, yerini referans yuvaları alır
    if (caps.refs > 0) caps.init_img = false;
    if (!caps.init_img) caps.strength = false;
    // MiniMax H3 fotoğrafı video hattından geçer: orada karolu VAE hiç sunulmaz
    if (engine === 'minimax_h3') caps.vae_tiling = false;
    return caps;
  }

  // Hangi model kurulu, hangisi hangi ayarı alıyor (GET /api/status)
  function applyPhotoEngineStatus(data) {
    if (!data || typeof data !== 'object') return;
    tekAsamaGoster(data);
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
        if (!opt.dataset.ad) opt.dataset.ad = opt.textContent;
        const kurulu = ready[opt.value] !== false;
        opt.disabled = !kurulu;
        opt.textContent = kurulu ? opt.dataset.ad : `${opt.dataset.ad}, kurulu değil`;
      });
    }
    const kuruluIlk = Object.keys(PHOTO_ENGINE_LABELS).find(k => ready[k] !== false);
    if (ready[state.photoEngine] === false && kuruluIlk) {
      if (state.mode === 'photo') {
        vtBildir(`${PHOTO_ENGINE_LABELS[state.photoEngine]} kurulu değil, ${PHOTO_ENGINE_LABELS[kuruluIlk]} seçildi.`, 'bilgi');
      }
      setPhotoEngine(kuruluIlk);
      return;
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

  // Model değişince boyut onun üretebildiği en yakın boyuta geçer
  function ensureEngineResolution(engine) {
    if (state.mode !== 'photo') return;
    const { width: w, height: h } = state;
    const liste = boyutListesi('photo', engine);
    if (liste.some(([bw, bh]) => bw === w && bh === h) || (state.customResActive && getPhotoCaps(engine).resolution)) {
      syncResolutionUI(w, h);
      return;
    }
    const oran = w / Math.max(1, h);
    const [yw, yh] = liste.slice().sort((a, b) => Math.abs(a[0] / a[1] - oran) - Math.abs(b[0] / b[1] - oran))[0];
    setResolution(yw, yh);
    syncResolutionUI(yw, yh);
  }

  function updatePhotoEngineUI() {
    const val = state.photoEngine;
    // Başlangıç görseli almayan modele geçince görsel kaybolmasın, ilk referans olur
    if (getPhotoCaps(val).refs > 0 && state.initImgPath && !state.qwenRefImages[0] && state.mode === 'photo') {
      setQwenRefSlot(0, state.initImgPath, state.initImgUrl || (el.initPreviewImg && el.initPreviewImg.src));
    }
    ensureEngineResolution(val);
    setGenerateButtonLabel();
    if (window.vtPhotoAdvanced && typeof window.vtPhotoAdvanced.refresh === 'function') window.vtPhotoAdvanced.refresh();
    updatePhotoControlsVisibility();
    setStrengthValue(state.strength);
  }

  // =========================================================================
  // 12.5.2 REFERANS GÖRSELLERİ (Qwen-Image-Edit, en çok 4)
  // =========================================================================
  function setQwenRefSlot(idx, dosya, url) {
    const path = medyaYolu(dosya);
    const kutu = document.getElementById(`qwenRefSlot${idx}`);
    const img = document.getElementById(`qwenRefPreview${idx}`);
    const bos = document.getElementById(`qwenRefEmpty${idx}`);
    state.qwenRefImages[idx] = path || '';
    state.qwenRefUrls[idx] = path ? (url || `/media/${path}`) : '';
    if (img) {
      if (path) img.src = state.qwenRefUrls[idx];
      else if (img.removeAttribute) img.removeAttribute('src');
      img.hidden = !path;
    }
    if (bos) bos.hidden = !!path;
    if (kutu) kutu.classList.toggle('dolu', !!path);
    const yuvalar = document.getElementById('qwenRefSlots');
    if (path && yuvalar && yuvalar.removeAttribute) vtAlanHatasi(yuvalar, '');
    savePersistedInputs();
  }

  async function referansYukle(file, idx) {
    const kutu = document.getElementById(`qwenRefSlot${idx}`);
    if (kutu && kutu.setAttribute) kutu.setAttribute('aria-busy', 'true');
    try {
      const { yol, url } = await gorselYukle(file, 'ref');
      setQwenRefSlot(idx, yol, url);
    } catch (e) {
      gorselHatasi(e);
    } finally {
      if (kutu && kutu.removeAttribute) kutu.removeAttribute('aria-busy');
    }
  }

  function initReferanslar() {
    [0, 1, 2, 3].forEach(idx => {
      const kutu = document.getElementById(`qwenRefSlot${idx}`);
      const cikar = document.getElementById(`qwenRefClear${idx}`);
      yuklemeAlaniBagla(kutu, document.getElementById(`qwenRefInput${idx}`), (f) => referansYukle(f, idx));
      if (cikar) cikar.addEventListener('click', () => { setQwenRefSlot(idx, '', ''); if (kutu) kutu.focus(); });
    });
    // Ctrl+V: odaktaki yuvaya, yoksa ilk boş yuvaya. Pencere açıkken pano pencerenindir.
    document.addEventListener('paste', (e) => {
      if (state.mode !== 'photo' || getPhotoCaps(state.photoEngine).refs < 1 || e.defaultPrevented) return;
      if (!el.qwenEditRefsBox || !el.qwenEditRefsBox.offsetParent || !window.vtImageClipboard) return;
      if ([...document.querySelectorAll('.modal-overlay')].some(p => p.style.display !== 'none' && p.offsetParent)) return;
      const f = window.vtImageClipboard.extractImageFromDataTransfer(e.clipboardData);
      if (!f) return;
      const odak = [0, 1, 2, 3].find(i => document.activeElement === document.getElementById(`qwenRefSlot${i}`));
      const bos = state.qwenRefImages.findIndex(x => !x);
      const hedef = odak !== undefined ? odak : bos;
      if (hedef < 0) return;
      e.preventDefault();
      window.vtImageClipboard.normalizeImageFile(f).then(g => referansYukle(g || f, hedef));
    });
  }

  // =========================================================================
  // 12.5.3 MOD
  // =========================================================================
  function setGenerateButtonLabel() {
    if (!el.btnGenerateText) return;
    const adet = state.zImageBatchCount || 1;
    el.btnGenerateText.textContent = state.mode !== 'photo' ? 'Videoyu üret'
      : (adet > 1 && getPhotoCaps(state.photoEngine).batch ? `${adet} fotoğraf üret` : 'Fotoğrafı üret');
  }

  function setZImageBatchCount(n) {
    state.zImageBatchCount = Math.max(1, Math.min(4, parseInt(n, 10) || 1));
    if (el.zImageBatchRow) {
      el.zImageBatchRow.querySelectorAll('[data-batch]').forEach(btn => {
        btn.classList.toggle('active', parseInt(btn.dataset.batch, 10) === state.zImageBatchCount);
      });
    }
    setGenerateButtonLabel();
    savePersistedInputs();
  }

  function initModeControls() {
    if (el.btnModeVideo) el.btnModeVideo.addEventListener('click', () => setProductionMode('video'));
    if (el.btnModePhoto) el.btnModePhoto.addEventListener('click', () => setProductionMode('photo'));
    if (el.zImageBatchRow) {
      el.zImageBatchRow.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-batch]');
        if (btn) setZImageBatchCount(btn.dataset.batch);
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

    let kayitli = null;
    try { kayitli = localStorage.getItem('vt_photo_engine'); } catch (e) { kayitli = null; }
    state.photoEngine = PHOTO_ENGINE_LABELS[kayitli] ? kayitli : 'z_image_turbo';
    if (el.photoEngineSelect) {
      el.photoEngineSelect.value = state.photoEngine;
      el.photoEngineSelect.addEventListener('change', () => setPhotoEngine(el.photoEngineSelect.value));
    }
    initReferanslar();
    document.querySelectorAll('[data-horror-preset]').forEach(btn => {
      btn.addEventListener('click', () => {
        const istem = HORROR_PRESETS[btn.dataset.horrorPreset];
        if (istem) istemiDegistir(istem, `${btn.textContent.trim()} istemi yazıldı.`);
      });
    });
    updatePhotoEngineUI();
  }

  function setProductionMode(mode) {
    if (state.mode === mode) return;
    const foto = mode === 'photo';
    if (foto) {
      state.savedVideoWidth = state.width || 640;
      state.savedVideoHeight = state.height || 384;
      state.savedVideoFrames = state.frames;
      state.mode = 'photo';
      if (el.photoEngineSelect && PHOTO_ENGINE_LABELS[el.photoEngineSelect.value]) state.photoEngine = el.photoEngineSelect.value;
      setFrameIndex(0);                       // fotoğraf isteği hep 56 kareyle gider
      setResolution(state.savedPhotoWidth || 768, state.savedPhotoHeight || 1344);
    } else {
      state.savedPhotoWidth = state.width || 768;
      state.savedPhotoHeight = state.height || 1344;
      state.mode = 'video';
      const profile = getActiveProfile();
      setResolution(profile ? profile.width : (state.savedVideoWidth || 640), profile ? profile.height : (state.savedVideoHeight || 384));
      const idx = FRAME_SEQUENCE.indexOf(state.savedVideoFrames);
      setFrameIndex(idx !== -1 ? idx : FRAME_SEQUENCE.indexOf(209));
    }
    syncResolutionUI(state.width, state.height);
    kareBoyutNotu('');
    if (el.btnModePhoto) el.btnModePhoto.classList.toggle('active', foto);
    if (el.btnModeVideo) el.btnModeVideo.classList.toggle('active', !foto);
    goruntuModu(foto);
    updatePhotoEngineUI();
    updateFlfCap();
    savePersistedInputs();
  }

  // Sağdaki görüntü alanı: videoda oynatıcı, fotoğrafta son fotoğraf
  function goruntuModu(foto) {
    if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = foto ? 'none' : 'block';
    if (!el.photoShowcaseBox) return;
    el.photoShowcaseBox.style.display = foto ? 'flex' : 'none';
    if (!foto) return;
    const varMi = !!(el.photoShowcaseImg && el.photoShowcaseImg.src && el.photoShowcaseImg.style.display !== 'none');
    if (el.photoActionBar) el.photoActionBar.style.display = varMi ? 'flex' : 'none';
  }

  // =========================================================================
  // 12.5.4 MODA VE MODELE GÖRE GÖRÜNÜRLÜK
  // =========================================================================
  function updatePhotoControlsVisibility() {
    const foto = state.mode === 'photo';
    const engine = state.photoEngine || 'z_image_turbo';
    const caps = getPhotoCaps(engine);
    const profile = foto ? null : getActiveProfile();
    const goster = (dugum, acik) => {
      const n = typeof dugum === 'string' ? document.getElementById(dugum) : dugum;
      if (n) n.hidden = !acik;
    };
    const kok = document.querySelector('.uret-ayar');
    if (kok && kok.dataset) kok.dataset.tur = foto ? 'foto' : 'video';
    // Fotoğrafta görünmeyen istem araçları kapatılır; aşağı ok ilk görünen satıra gider
    document.querySelectorAll('#istemMenusu .yalniz-video').forEach(b => { b.disabled = foto; });

    if (el.promptInput) {
      el.promptInput.placeholder = !foto ? 'Yağmurlu bir gece, kadın boş perona iner. Kamera yavaşça yaklaşır.'
        : (caps.refs > 0 ? 'the man from image 1 and the woman from image 2 in a warm cafe' : 'Yaşlı bir balıkçı, pencere kenarında, sabah ışığı');
    }

    // Kareler: videoda ilk ve son, fotoğrafta tek başlangıç görseli ya da referans yuvaları
    const ilkVar = foto ? !!caps.init_img : !profile;
    goster(el.flfGrid, ilkVar);
    goster(el.btnOpenCollageModal, ilkVar);
    goster(el.qwenEditRefsBox, foto && caps.refs > 0);
    goster('profileRefNote', !!profile);
    goster('flfSectionHint', foto);
    if (el.flfSectionTitle) {
      el.flfSectionTitle.textContent = !foto ? 'İlk ve son kare' : (caps.refs > 0 ? 'Referans görselleri' : 'Başlangıç görseli');
    }
    const gereklilik = document.getElementById('kareGerekliligi');
    if (gereklilik) gereklilik.textContent = foto && caps.refs > 0 ? 'en az bir' : 'isteğe bağlı';
    const ilkAd = document.getElementById('initKareAdi');
    if (ilkAd) ilkAd.textContent = foto ? 'Görsel ekleyin' : 'İlk kare';
    if (el.flfSectionHint) {
      el.flfSectionHint.textContent = caps.refs > 0 ? 'Her kişi için ayrı görsel ekleyin; istemde image 1, image 2 diye anın.'
        : (engine === 'minimax_h3' ? 'Fotoğraf bu görselden başlayan kısa videodan alınır.' : 'Fotoğraf bu görselden yola çıkar.');
    }

    // Fotoğraf modelinin aldığı ayarlar
    goster(el.photoStrengthCard, foto && caps.strength && !!state.initImgPath);
    goster(el.photoBatchBlock, !!caps.batch);
    goster(el.photoVramBlock, !!caps.vram_mode);
    goster(el.photoTilingBlock, !!caps.vae_tiling);
    goster('photoAdvancedBox', !!caps.advanced);
    goster('photoAdvNegativeWrap', !!caps.negative);
    goster(el.horrorPresetRow, caps.refs > 0);
    if (foto && el.photoPromptGuideList) {
      el.photoPromptGuideList.innerHTML = (PHOTO_ENGINE_TIPS[engine] || []).map(t => `<li>${vtKacis(t)}</li>`).join('');
    }

    goster(el.videoProfileRow, !!state.profilesAvailable);
    validateResolution();
    uretOzetYaz();
    updateGateWarning();
  }
