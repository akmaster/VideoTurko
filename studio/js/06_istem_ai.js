// VideoTurko Studio — 6a. Qwen istem iyileştirme modalı
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 6a. QWEN 2.5 7B AI PROMPT ENHANCE & TRANSLATE MODAL (MULTI-MODE)
  // =========================================================================
  function loadAiPromptPrefs() {
    try {
      const raw = localStorage.getItem('vt_ai_prompt_prefs');
      if (!raw) return;
      const prefs = JSON.parse(raw);
      if (prefs.modelVariant === 'censored' || prefs.modelVariant === 'uncensored') {
        state.aiModelVariant = prefs.modelVariant;
      }
      if (prefs.mode && AI_MODE_LABELS[prefs.mode]) state.aiPromptMode = prefs.mode;
      if (prefs.frameRef) state.aiPromptFrameRef = prefs.frameRef;
      if (prefs.style) state.aiPromptStyle = prefs.style;
      if (typeof prefs.includeAudio === 'boolean') state.aiPromptIncludeAudio = prefs.includeAudio;
    } catch (_) {}
  }

  function saveAiPromptPrefs() {
    try {
      localStorage.setItem('vt_ai_prompt_prefs', JSON.stringify({
        modelVariant: state.aiModelVariant,
        mode: state.aiPromptMode,
        frameRef: state.aiPromptFrameRef,
        style: state.aiPromptStyle,
        includeAudio: state.aiPromptIncludeAudio,
      }));
    } catch (_) {}
  }

  function formatAiEnhanceBtnLabel() {
    const base = AI_MODE_LABELS[state.aiPromptMode] || '✨ TR ➔ Sinematik EN ▾';
    if (state.aiModelVariant === 'uncensored') {
      return base.replace(/^[^\s]+/, '🔓');
    }
    return base;
  }

  function syncAiPromptModalControls() {
    document.querySelectorAll('#aiModelVariantGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiVariant === state.aiModelVariant);
    });

    document.querySelectorAll('#aiModeGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiMode === state.aiPromptMode);
    });
    document.querySelectorAll('#aiFrameRefGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiRef === state.aiPromptFrameRef);
    });
    document.querySelectorAll('#aiVisualStyleGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiStyle === state.aiPromptStyle);
    });

    const isPhoto = state.aiPromptMode === 'photo';
    if (el.aiFrameRefGroup) {
      el.aiFrameRefGroup.classList.toggle('ai-group-disabled', isPhoto);
    }
    if (el.aiAudioToggleRow) {
      el.aiAudioToggleRow.classList.toggle('ai-group-disabled', isPhoto);
    }
    if (el.chkAiIncludeAudio) {
      el.chkAiIncludeAudio.disabled = isPhoto;
      el.chkAiIncludeAudio.checked = isPhoto ? false : Boolean(state.aiPromptIncludeAudio);
    }
    if (el.btnAiEnhanceText) {
      el.btnAiEnhanceText.textContent = formatAiEnhanceBtnLabel();
    }
  }

  function openAiPromptModal(customTarget = null) {
    loadAiPromptPrefs();
    const target = (customTarget && customTarget.type) ? customTarget : { type: 'main' };
    state.aiPromptTarget = target;

    const sourceGroup = (el.aiModalSourceInput && typeof el.aiModalSourceInput.closest === 'function')
      ? el.aiModalSourceInput.closest('.form-group')
      : null;
    if (target.type === 'batch_scenes') {
      if (sourceGroup) sourceGroup.style.display = 'none';
      if (el.aiFrameRefGroup) el.aiFrameRefGroup.classList.add('ai-group-disabled');
      if (el.aiFrameRefHint) {
        el.aiFrameRefHint.textContent = 'Her sahnenin bağlantı türüne göre (Metin / -InitImg) otomatik seçilir';
      }
      if (el.btnConfirmAiEnhanceText) {
        el.btnConfirmAiEnhanceText.textContent = '✨ Tüm Sahneleri Sırayla Çevir';
      }
    } else {
      if (sourceGroup) sourceGroup.style.display = '';
      if (el.btnConfirmAiEnhanceText) {
        el.btnConfirmAiEnhanceText.textContent = '✨ Dönüştür ve Uygula';
      }
      if (el.aiModalSourceInput) {
        if (target.type === 'scene') {
          el.aiModalSourceInput.value = target.textarea ? target.textarea.value : (state.autoFilmScenes[target.index]?.prompt || '');
        } else if (target.type === 'approval') {
          el.aiModalSourceInput.value = el.approvalPromptInput ? el.approvalPromptInput.value : '';
        } else {
          el.aiModalSourceInput.value = el.promptInput ? el.promptInput.value : '';
        }
      }

      if (target.type === 'scene' || target.type === 'approval') {
        state.aiPromptFrameRef = target.frameRef || 'none';
        if (el.aiFrameRefHint) {
          el.aiFrameRefHint.textContent = `🎬 ${target.label || 'Sahne'} (${state.aiPromptFrameRef === 'init_only' ? '-InitImg Zincir' : 'Metinden'}) için ayarlandı`;
        }
      } else if (state.initImgPath && state.endImgPath) {
        state.aiPromptFrameRef = 'flf_both';
        if (el.aiFrameRefHint) el.aiFrameRefHint.textContent = '💡 İlk ve Son Kare görselleri algılandı (FLF)';
      } else if (state.initImgPath) {
        state.aiPromptFrameRef = 'init_only';
        if (el.aiFrameRefHint) el.aiFrameRefHint.textContent = '💡 İlk Kare görseli algılandı (-InitImg)';
      } else if (state.endImgPath) {
        state.aiPromptFrameRef = 'end_only';
        if (el.aiFrameRefHint) el.aiFrameRefHint.textContent = '💡 Son Kare görseli algılandı (-EndImg)';
      } else if (el.aiFrameRefHint) {
        el.aiFrameRefHint.textContent = 'Birebir Çeviri dahil tüm video modlarıyla çalışır';
      }
    }

    syncAiPromptModalControls();
    if (target.type === 'batch_scenes' && el.aiFrameRefGroup) {
      el.aiFrameRefGroup.classList.add('ai-group-disabled');
    }
    if (el.aiPromptModal) {
      el.aiPromptModal.style.display = 'flex';
      if (target.type !== 'batch_scenes' && el.aiModalSourceInput && !el.aiModalSourceInput.value.trim()) {
        el.aiModalSourceInput.focus();
      } else if (el.btnConfirmAiEnhance) {
        el.btnConfirmAiEnhance.focus();
      }
    }
  }

  function closeAiPromptModal() {
    if (el.aiPromptModal) {
      el.aiPromptModal.style.display = 'none';
    }
  }

  function initAiPromptModalListeners() {
    loadAiPromptPrefs();
    if (el.btnAiEnhanceText) {
      el.btnAiEnhanceText.textContent = formatAiEnhanceBtnLabel();
    }

    document.querySelectorAll('#aiModelVariantGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiModelVariant = btn.dataset.aiVariant === 'uncensored' ? 'uncensored' : 'censored';
        syncAiPromptModalControls();
      });
    });

    document.querySelectorAll('#aiModeGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiPromptMode = btn.dataset.aiMode || 'cinematic';
        if (state.aiPromptMode === 'translate_only') {
          state.aiPromptIncludeAudio = false;
        } else if (state.aiPromptMode !== 'photo') {
          state.aiPromptIncludeAudio = true;
        }
        if (state.aiPromptMode === 'realistic_raw' && state.aiPromptStyle === 'auto') {
          state.aiPromptStyle = 'zero_fx';
        }
        syncAiPromptModalControls();
      });
    });

    document.querySelectorAll('#aiFrameRefGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiPromptFrameRef = btn.dataset.aiRef || 'none';
        syncAiPromptModalControls();
      });
    });

    document.querySelectorAll('#aiVisualStyleGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiPromptStyle = btn.dataset.aiStyle || 'auto';
        syncAiPromptModalControls();
      });
    });

    if (el.chkAiIncludeAudio) {
      el.chkAiIncludeAudio.addEventListener('change', () => {
        state.aiPromptIncludeAudio = el.chkAiIncludeAudio.checked;
      });
    }

    if (el.btnCloseAiPromptModal) {
      el.btnCloseAiPromptModal.addEventListener('click', closeAiPromptModal);
    }
    if (el.btnCancelAiPromptModal) {
      el.btnCancelAiPromptModal.addEventListener('click', closeAiPromptModal);
    }
    if (el.aiPromptModal) {
      el.aiPromptModal.addEventListener('click', (e) => {
        if (e.target === el.aiPromptModal) closeAiPromptModal();
      });
    }
    if (el.btnConfirmAiEnhance) {
      el.btnConfirmAiEnhance.addEventListener('click', enhancePromptWithQwen);
    }
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && el.aiPromptModal && el.aiPromptModal.style.display !== 'none') {
        closeAiPromptModal();
      }
    });
  }

  async function enhancePromptWithQwen() {
    const target = state.aiPromptTarget || { type: 'main' };
    saveAiPromptPrefs();

    const confirmBtn = el.btnConfirmAiEnhance;
    const confirmText = el.btnConfirmAiEnhanceText;
    const toolbarBtn = el.btnAiEnhancePrompt;
    const toolbarText = el.btnAiEnhanceText;
    const originalConfirmLabel = confirmText ? confirmText.textContent : '✨ Dönüştür ve Uygula';
    const originalToolbarLabel = formatAiEnhanceBtnLabel();
    const charNote = el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value.trim() : '';

    // Toplu sahne sırası (VRAM güvenli sıralı döngü)
    if (target.type === 'batch_scenes') {
      const scenes = state.autoFilmScenes || [];
      const nonEmptyIndices = scenes
        .map((sc, i) => ((sc.prompt || '').trim() ? i : -1))
        .filter((i) => i !== -1);
      if (nonEmptyIndices.length === 0) {
        showFloatingToast('İstem Gerekli', 'Çevrilecek dolu bir sahne kutusu bulunamadı.', 'error');
        return;
      }

      const activeMode = state.aiPromptMode === 'photo' ? 'slices' : state.aiPromptMode;
      let updatedCount = 0;
      try {
        if (confirmBtn) confirmBtn.disabled = true;
        if (el.btnAutoFilmBatchEnhance) el.btnAutoFilmBatchEnhance.disabled = true;

        for (let step = 0; step < nonEmptyIndices.length; step++) {
          const idx = nonEmptyIndices[step];
          const sc = scenes[idx];
          const isChain = idx > 0 && sc.baglanti === 'zincir';
          const scFrames = sc.frames || (isChain ? 192 : 209);
          if (confirmText) {
            confirmText.textContent = `⏳ Sahne ${idx + 1} (${step + 1}/${nonEmptyIndices.length})...`;
          }

          const resp = await fetch('/api/prompt/enhance', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              prompt: sc.prompt.trim(),
              model_variant: state.aiModelVariant || 'censored',
              mode: activeMode,
              frame_ref: isChain ? 'init_only' : 'none',
              visual_style: state.aiPromptStyle,
              include_audio: state.aiPromptIncludeAudio,
              frames: scFrames,
              character_context: charNote,
            }),
          });
          const data = await resp.json();
          if (!resp.ok || !data.success) {
            showFloatingToast(
              `Sahne ${idx + 1} Durdu`,
              data.error || 'Çeviri sırasında hata oluştu.',
              resp.status === 409 ? 'warning' : 'error',
              6000
            );
            return;
          }
          sc.prompt = data.enhanced_prompt;
          updatedCount += 1;
          try {
            localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes));
          } catch (_) {}
          if (typeof el.btnAutoFilmBatchEnhance?.dispatchEvent === 'function' && el.autoFilmScenesList) {
            const taList = el.autoFilmScenesList.querySelectorAll('.film-scene-textarea');
            if (taList[idx]) taList[idx].value = sc.prompt;
          }
        }

        closeAiPromptModal();
        showFloatingToast(
          '✨ Tüm Sahneler Hazır',
          `${updatedCount} sahne sırayla İngilizceye çevrildi ve VRAM sıfırlandı.`,
          'success',
          5000
        );
      } catch (err) {
        showFloatingToast('Bağlantı Hatası', 'Sunucu ile iletişim kurulamadı: ' + err.message, 'error');
      } finally {
        if (confirmBtn) confirmBtn.disabled = false;
        if (confirmText) confirmText.textContent = originalConfirmLabel;
        if (el.btnAutoFilmBatchEnhance) el.btnAutoFilmBatchEnhance.disabled = false;
      }
      return;
    }

    const sourceEl = el.aiModalSourceInput || el.promptInput;
    const prompt = sourceEl ? sourceEl.value.trim() : '';
    if (!prompt) {
      showFloatingToast('İstem Gerekli', 'Lütfen dönüştürmek veya zenginleştirmek istediğiniz Türkçe sahne fikrini girin.', 'error');
      if (sourceEl) sourceEl.focus();
      return;
    }

    const reqFrames = target.frames || state.frames || 209;
    const reqCharCtx = (target.type === 'scene' || target.type === 'approval') ? charNote : '';

    try {
      if (confirmBtn) confirmBtn.disabled = true;
      if (confirmText) confirmText.textContent = '⏳ Qwen 2.5 İşliyor...';
      if (toolbarBtn) toolbarBtn.disabled = true;
      if (toolbarText) toolbarText.textContent = '⏳ Qwen 2.5 İşliyor...';

      const resp = await fetch('/api/prompt/enhance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: prompt,
          model_variant: state.aiModelVariant || 'censored',
          mode: state.aiPromptMode,
          frame_ref: state.aiPromptMode === 'photo' ? 'none' : state.aiPromptFrameRef,
          visual_style: state.aiPromptStyle,
          include_audio: state.aiPromptMode === 'photo' ? false : state.aiPromptIncludeAudio,
          frames: reqFrames,
          character_context: reqCharCtx,
        }),
      });

      const data = await resp.json();

      if (!resp.ok || !data.success) {
        const errMsg = data.error || 'Dönüştürme işlemi tamamlanamadı.';
        showFloatingToast('Dönüştürme Uyarısı', errMsg, resp.status === 409 ? 'warning' : 'error', 6000);
        return;
      }

      const enhanced = data.enhanced_prompt;
      if (enhanced) {
        if (target.type === 'scene' && state.autoFilmScenes[target.index]) {
          state.autoFilmScenes[target.index].prompt = enhanced;
          if (target.textarea) target.textarea.value = enhanced;
          try {
            localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes));
          } catch (_) {}
        } else if (target.type === 'approval' && el.approvalPromptInput) {
          el.approvalPromptInput.value = enhanced;
        } else if (el.promptInput) {
          el.promptInput.value = enhanced;
          updatePromptCounters();
          savePersistedInputs();
        }
        closeAiPromptModal();

        showFloatingToast(
          '✨ İngilizce İstem Hazır',
          `${target.label ? target.label + ' için ' : ''}${data.duration ? data.duration + 's içinde ' : ''}hazırlandı ve uygulandı. VRAM sıfırlandı.`,
          'success',
          5000
        );
      }
    } catch (err) {
      showFloatingToast('Bağlantı Hatası', 'Sunucu ile iletişim kurulamadı: ' + err.message, 'error');
    } finally {
      if (confirmBtn) confirmBtn.disabled = false;
      if (confirmText) confirmText.textContent = originalConfirmLabel;
      if (toolbarBtn) toolbarBtn.disabled = false;
      if (toolbarText) toolbarText.textContent = originalToolbarLabel;
    }
  }

