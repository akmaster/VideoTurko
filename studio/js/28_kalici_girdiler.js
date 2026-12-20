// VideoTurko Studio — 16. Girdilerin tarayıcıda saklanması
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 16. LOCAL STORAGE PERSISTENCE
  // =========================================================================
  function savePersistedInputs() {
    // Ignore saves fired by init code before the stored inputs were loaded
    if (!state.persistReady) return;
    const payload = {
      mode: state.mode || 'video',
      photoEngine: state.photoEngine || 'z_image_turbo',
      customResActive: !!state.customResActive,
      zImageBatchCount: state.zImageBatchCount || 1,
      zImageVaeTiling: !!state.zImageVaeTiling,
      zImageVramMode: state.zImageVramMode || 'offload',
      savedVideoWidth: state.savedVideoWidth || 640,
      savedVideoHeight: state.savedVideoHeight || 384,
      savedPhotoWidth: state.savedPhotoWidth || 768,
      savedPhotoHeight: state.savedPhotoHeight || 1344,
      strength: state.strength !== undefined ? state.strength : 0.60,
      prompt: el.promptInput ? el.promptInput.value : '',
      frames: state.frames,
      fps: state.fps || 24,
      width: state.width,
      height: state.height,
      seed: state.seed,
      isSeedLocked: state.isSeedLocked,
      audioEnabled: state.audioEnabled,
      voice: el.audioVoice ? el.audioVoice.value : '',
      action: el.audioAction ? el.audioAction.value : '',
      ambience: el.audioAmbience ? el.audioAmbience.value : '',
      autoVoiceAfterGen: el.chkAutoVoiceAfterGen ? el.chkAutoVoiceAfterGen.checked : true,
      voiceTone: el.quickVoiceTone ? el.quickVoiceTone.value : 'natural',
      voiceEmotion: el.quickVoiceEmotion ? el.quickVoiceEmotion.value : '0.65',
      voiceMixMode: el.quickVoiceMixMode ? el.quickVoiceMixMode.value : 'mix'
    };
    try {
      localStorage.setItem('vt_studio_inputs', JSON.stringify(payload));
    } catch (e) {}
  }

  function loadPersistedInputs() {
    try {
      const saved = localStorage.getItem('vt_studio_inputs');
      if (saved) {
        const d = JSON.parse(saved);
        if (d.savedVideoWidth && d.savedVideoHeight) {
          state.savedVideoWidth = d.savedVideoWidth;
          state.savedVideoHeight = d.savedVideoHeight;
        }
        if (d.savedPhotoWidth && d.savedPhotoHeight) {
          state.savedPhotoWidth = d.savedPhotoWidth;
          state.savedPhotoHeight = d.savedPhotoHeight;
        }
        if (d.zImageBatchCount) setZImageBatchCount(d.zImageBatchCount);
        if (d.zImageVramMode && el.zImageVramSelect) {
          state.zImageVramMode = d.zImageVramMode === 'full' ? 'full' : 'offload';
          el.zImageVramSelect.value = state.zImageVramMode;
        }
        if (d.zImageVaeTiling !== undefined && el.chkZImageVaeTiling) {
          state.zImageVaeTiling = !!d.zImageVaeTiling;
          el.chkZImageVaeTiling.checked = state.zImageVaeTiling;
        }
        if (d.photoEngine && PHOTO_ENGINE_LABELS[d.photoEngine] && !localStorage.getItem('vt_photo_engine')) {
          state.photoEngine = d.photoEngine;
          if (el.photoEngineSelect) el.photoEngineSelect.value = d.photoEngine;
        }
        state.customResActive = !!d.customResActive;
        if (d.mode && (d.mode === 'photo' || d.mode === 'video')) {
          setProductionMode(d.mode);
        }
        if (d.strength !== undefined) {
          setStrengthValue(d.strength);
        }
        if (d.prompt && el.promptInput) el.promptInput.value = d.prompt;
        if (d.frames && state.mode !== 'photo') {
          const idx = FRAME_SEQUENCE.indexOf(d.frames);
          if (idx !== -1) setFrameIndex(idx);
        }
        if (d.fps && state.mode !== 'photo') {
          const savedFps = parseInt(d.fps, 10);
          const validFps = [24, 30, 60].includes(savedFps) ? savedFps : 24;
          state.fps = validFps;
          if (el.fpsPillsRow) {
            el.fpsPillsRow.querySelectorAll('.btn-fps-pill').forEach(b => {
              b.classList.toggle('active', parseInt(b.dataset.fps, 10) === validFps);
            });
          }
          if (el.fpsBadge) {
            el.fpsBadge.textContent = getFpsBadgeText(validFps);
          }
          if (el.fpsChip) {
            el.fpsChip.textContent = `${validFps} FPS`;
          }
          el.valSeconds.textContent = getFrameDuration(state.frames).toFixed(1);
          updateFrameStepLabels();
          updateTimeSliceLabels();
          updateModeTabLabels();
        }
        if (d.width && d.height) {
          setResolution(d.width, d.height);
          syncResolutionUI(d.width, d.height);
        }
        if (d.isSeedLocked && d.seed !== undefined && d.seed !== null && d.seed !== -1) {
          applySeedLockState(true, d.seed);
        } else {
          applySeedLockState(false);
        }
        if (d.audioEnabled !== undefined && el.audioToggle) {
          el.audioToggle.checked = d.audioEnabled;
          state.audioEnabled = d.audioEnabled;
          if (el.audioModeLabel) el.audioModeLabel.textContent = d.audioEnabled ? 'Sesli Üretim' : 'Sessiz / Mute';
          if (el.audioFieldsContainer) el.audioFieldsContainer.style.display = d.audioEnabled ? 'flex' : 'none';
        }
        if (d.voice && el.audioVoice) el.audioVoice.value = d.voice;
        if (d.action && el.audioAction) el.audioAction.value = d.action;
        if (d.ambience && el.audioAmbience) el.audioAmbience.value = d.ambience;
        if (d.autoVoiceAfterGen !== undefined && el.chkAutoVoiceAfterGen) {
          el.chkAutoVoiceAfterGen.checked = d.autoVoiceAfterGen;
        }
        if (d.voiceTone && el.quickVoiceTone) el.quickVoiceTone.value = d.voiceTone;
        if (d.voiceEmotion && el.quickVoiceEmotion) el.quickVoiceEmotion.value = d.voiceEmotion;
        if (d.voiceMixMode && el.quickVoiceMixMode) el.quickVoiceMixMode.value = d.voiceMixMode;
        if (d.action && el.audioAction) el.audioAction.value = d.action;
        if (d.ambience && el.audioAmbience) el.audioAmbience.value = d.ambience;

        updatePromptCounters();
        updateModeTabLabels();
      } else {
        // Initialize default empty state (Seed unlocked/random by default)
        setFrameIndex(0); // 56 frames default
        applySeedLockState(false);
        updatePromptCounters();
        updateModeTabLabels();
      }
    } catch (e) {}
  }
