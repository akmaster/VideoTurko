// VideoTurko Studio: 16. Girdilerin tarayıcıda saklanması (sayfa yenilenince yazılanlar durur)
  // =========================================================================
  // 16. GİRDİLERİ SAKLA, GERİ YÜKLE
  // =========================================================================
  function savePersistedInputs() {
    if (!state.persistReady) return;        // açılıştaki çağrılar saklı girdileri boşla ezmesin
    const foto = state.mode === 'photo';
    const payload = {
      mode: state.mode || 'video',
      photoEngine: state.photoEngine || 'z_image_turbo',
      zImageBatchCount: state.zImageBatchCount || 1,
      zImageVaeTiling: !!state.zImageVaeTiling,
      zImageVramMode: state.zImageVramMode || 'offload',
      // Açık olmayan modun boyutu ve süresi
      savedVideoWidth: foto ? state.savedVideoWidth : state.width,
      savedVideoHeight: foto ? state.savedVideoHeight : state.height,
      savedVideoFrames: foto ? state.savedVideoFrames : state.frames,
      savedPhotoWidth: foto ? state.width : state.savedPhotoWidth,
      savedPhotoHeight: foto ? state.height : state.savedPhotoHeight,
      strength: state.strength !== undefined ? state.strength : 0.60,
      prompt: el.promptInput ? el.promptInput.value : '',
      slices: [1, 2, 3, 4].map(i => (el[`sliceInput${i}`] || {}).value || ''),
      sliceDesc: el.sliceDesc ? el.sliceDesc.value : '',
      frames: state.frames,
      frameCaps: state.frameCaps,         // kartın sınırı; sunucu yanıt vermeden de bilinsin
      fps: state.fps || 24,
      width: state.width,
      height: state.height,
      profilOncesi: state.preProfileRes,  // hazır ayar kaldırılınca dönülecek boyut
      fotoIsi: state.fotoIsi || null,     // süren fotoğraf işi; sayfa yenilenince türü bilinsin
      seed: state.seed,
      isSeedLocked: state.isSeedLocked,
      audioEnabled: state.audioEnabled,
      voice: el.audioVoice ? el.audioVoice.value : '',
      action: el.audioAction ? el.audioAction.value : '',
      ambience: el.audioAmbience ? el.audioAmbience.value : '',
      autoVoiceAfterGen: el.chkAutoVoiceAfterGen ? el.chkAutoVoiceAfterGen.checked : true,
      voiceTone: el.quickVoiceTone ? el.quickVoiceTone.value : 'natural',
      voiceEmotion: el.quickVoiceEmotion ? el.quickVoiceEmotion.value : '0.65',
      voiceMixMode: el.quickVoiceMixMode ? el.quickVoiceMixMode.value : 'mix',
      ilkKare: state.initImgPath ? { yol: state.initImgPath, url: state.initImgUrl } : null,
      sonKare: state.endImgPath ? { yol: state.endImgPath, url: state.endImgUrl } : null,
      referanslar: state.qwenRefImages.map((yol, i) => (yol ? { yol, url: state.qwenRefUrls[i] } : null)),
    };
    try {
      localStorage.setItem('vt_studio_inputs', JSON.stringify(payload));
    } catch (e) { /* depolama dolu ya da kapalı */ }
  }

  function loadPersistedInputs() {
    let d = null;
    try { d = JSON.parse(localStorage.getItem('vt_studio_inputs') || 'null'); } catch (e) { d = null; }
    if (!d) {
      setFrameIndex(0);
      syncResolutionUI(state.width, state.height);
      applySeedLockState(false);
      updatePromptCounters();
      return;
    }
    const yaz = (girdi, deger) => { if (girdi && deger) girdi.value = deger; };

    // Fotoğraf ayarları moddan önce: mod açılırken bunları okur
    ['savedVideoWidth', 'savedVideoHeight', 'savedPhotoWidth', 'savedPhotoHeight'].forEach(k => { if (d[k]) state[k] = d[k]; });
    if (d.zImageBatchCount) setZImageBatchCount(d.zImageBatchCount);
    if (el.zImageVramSelect) {
      state.zImageVramMode = d.zImageVramMode === 'full' ? 'full' : 'offload';
      el.zImageVramSelect.value = state.zImageVramMode;
    }
    if (el.chkZImageVaeTiling) {
      state.zImageVaeTiling = !!d.zImageVaeTiling;
      el.chkZImageVaeTiling.checked = state.zImageVaeTiling;
    }
    if (d.strength !== undefined) setStrengthValue(d.strength);

    // Metinler
    yaz(el.promptInput, d.prompt);
    (d.slices || []).forEach((m, i) => yaz(el[`sliceInput${i + 1}`], m));
    yaz(el.sliceDesc, d.sliceDesc);
    yaz(el.audioVoice, d.voice);
    yaz(el.audioAction, d.action);
    yaz(el.audioAmbience, d.ambience);
    if (d.autoVoiceAfterGen !== undefined && el.chkAutoVoiceAfterGen) el.chkAutoVoiceAfterGen.checked = d.autoVoiceAfterGen;
    yaz(el.quickVoiceTone, d.voiceTone);
    yaz(el.quickVoiceEmotion, d.voiceEmotion);
    yaz(el.quickVoiceMixMode, d.voiceMixMode);
    if (d.audioEnabled !== undefined) sesiAc(d.audioEnabled);

    // Mod, süre, boyut
    if (d.frameCaps && d.frameCaps.t2v) state.frameCaps = d.frameCaps;
    state.fotoIsi = d.fotoIsi || null;
    if (d.profilOncesi && d.profilOncesi.w) state.preProfileRes = d.profilOncesi;
    const kare = FRAME_SEQUENCE.indexOf(d.mode === 'photo' ? (d.savedVideoFrames || 209) : d.frames);
    if (kare !== -1) setFrameIndex(kare);
    setFps(parseInt(d.fps, 10) || 24);
    if (d.savedVideoWidth && d.mode === 'photo') Object.assign(state, { width: d.savedVideoWidth, height: d.savedVideoHeight });
    if (d.mode === 'photo') setProductionMode('photo');
    if (d.width && d.height) {
      setResolution(d.width, d.height);
      syncResolutionUI(d.width, d.height);
    }
    const sabit = d.isSeedLocked && d.seed !== undefined && d.seed !== null && d.seed !== -1;
    applySeedLockState(!!sabit, sabit ? d.seed : null);

    kareleriGeriYukle(d);
    updatePromptCounters();
    updatePhotoControlsVisibility();
    updateFlfCap();
  }

  // Dosya bu arada silindiyse (görsel açılmazsa) kare geri konmaz
  function kareleriGeriYukle(d) {
    if (typeof Image === 'undefined') return;
    const dene = (k, koy) => {
      if (!k || !k.yol || !k.url || String(k.url).startsWith('blob:')) return;
      const img = new Image();
      img.onload = () => koy(k);
      img.src = k.url;
    };
    dene(d.ilkKare, k => { if (!state.initImgPath) kareyiYaz('init', k.yol, k.url, false); });
    dene(d.sonKare, k => { if (!state.endImgPath) kareyiYaz('end', k.yol, k.url, false); });
    (d.referanslar || []).forEach((k, i) => dene(k, () => { if (!state.qwenRefImages[i]) setQwenRefSlot(i, k.yol, k.url); }));
  }
