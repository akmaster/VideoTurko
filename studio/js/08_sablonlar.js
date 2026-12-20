// VideoTurko Studio — 7. Hızlı şablonlar
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 7. PRESET BUTTONS (CUSTOM LOCAL PRESETS)
  // =========================================================================
  async function loadPresets() {
    try {
      const res = await fetch('/api/presets');
      if (!res.ok) return;
      const data = await res.json();
      if (data.success && Array.isArray(data.presets)) {
        state.presets = data.presets;
        renderPresetButtons();
      }
    } catch (e) {
      console.warn('Şablonlar yüklenemedi:', e);
    }
  }

  function renderPresetButtons() {
    if (!el.presetButtons) return;
    el.presetButtons.innerHTML = '';

    if (!state.presets || state.presets.length === 0) {
      el.presetButtons.innerHTML = '<span class="empty-hint">Henüz yok — Gelişmiş › Şablon olarak kaydet</span>';
      return;
    }

    state.presets.forEach(p => {
      const btn = document.createElement('div');
      btn.className = 'btn-preset';
      btn.innerHTML = `
        <span class="btn-preset-title" title="${escapeHtml(p.prompt)}">📌 ${escapeHtml(p.name)}</span>
        <span class="btn-preset-del" title="Şablonu Sil">✕</span>
      `;
      btn.addEventListener('click', (e) => {
        if (e.target.classList.contains('btn-preset-del')) {
          e.stopPropagation();
          deletePreset(p.id, p.name);
          return;
        }
        applyPreset(p);
      });
      el.presetButtons.appendChild(btn);
    });
  }

  function applyPreset(preset) {
    if (!preset) return;
    if (el.promptInput) el.promptInput.value = preset.prompt;

    const pw = preset.width || 640;
    const ph = preset.height || 384;
    const profile = getActiveProfile();
    if (profile && (profile.width !== pw || profile.height !== ph)) setVideoProfile('');

    const fIdx = FRAME_SEQUENCE.indexOf(preset.frames);
    if (fIdx !== -1) {
      setFrameIndex(fIdx);
    }

    state.customResActive = false;
    setResolution(pw, ph);
    syncResolutionUI(pw, ph);

    if (preset.voice !== undefined && el.audioVoice) el.audioVoice.value = preset.voice;
    if (preset.action !== undefined && el.audioAction) el.audioAction.value = preset.action;
    if (preset.ambience !== undefined && el.audioAmbience) el.audioAmbience.value = preset.ambience;

    updatePromptCounters();
    updateTimeSliceLabels();
    savePersistedInputs();
    showFloatingToast('📌 Şablon Yüklendi', `"${preset.name}" şablonu yüklendi (${preset.frames} kare).`, 'success');
    appendLog(`[Şablon] "${preset.name}" şablonu yüklendi (${preset.frames} kare).`);
  }

  async function deletePreset(presetId, presetName) {
    if (!confirm(`"${presetName}" şablonunu silmek istediğinizden emin misiniz?`)) return;
    try {
      const res = await fetch('/api/presets/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: presetId })
      });
      const data = await res.json();
      if (data.success) {
        state.presets = data.presets;
        renderPresetButtons();
        showFloatingToast('🗑️ Şablon Silindi', `"${presetName}" başarıyla silindi.`, 'info');
        appendLog(`[Şablon] "${presetName}" silindi.`);
      }
    } catch (e) {
      alert('Şablon silinemedi: ' + e);
    }
  }

  function initPresetButtons() {
    loadPresets();
    initSavePresetModal();
  }

  function initSavePresetModal() {
    if (el.btnOpenSavePresetModal) {
      el.btnOpenSavePresetModal.addEventListener('click', () => {
        const prompt = (el.promptInput ? el.promptInput.value : '').trim();
        if (!prompt) {
          alert('Lütfen önce bir istem (prompt) yazın.');
          return;
        }
        if (el.presetPromptPreview) el.presetPromptPreview.value = prompt;
        if (el.presetTitleInput) {
          el.presetTitleInput.value = '';
          setTimeout(() => el.presetTitleInput.focus(), 100);
        }
        if (el.savePresetModal) el.savePresetModal.style.display = 'flex';
      });
    }

    if (el.btnCloseSavePresetModal) {
      el.btnCloseSavePresetModal.addEventListener('click', () => {
        if (el.savePresetModal) el.savePresetModal.style.display = 'none';
      });
    }

    if (el.btnCancelSavePresetModal) {
      el.btnCancelSavePresetModal.addEventListener('click', () => {
        if (el.savePresetModal) el.savePresetModal.style.display = 'none';
      });
    }

    if (el.savePresetModal) {
      el.savePresetModal.addEventListener('click', (e) => {
        if (e.target === el.savePresetModal) {
          el.savePresetModal.style.display = 'none';
        }
      });
    }

    if (el.btnConfirmSavePreset) {
      el.btnConfirmSavePreset.addEventListener('click', async () => {
        const title = (el.presetTitleInput ? el.presetTitleInput.value : '').trim();
        if (!title) {
          alert('Lütfen şablon için bir başlık yazın.');
          if (el.presetTitleInput) el.presetTitleInput.focus();
          return;
        }
        const prompt = (el.promptInput ? el.promptInput.value : '').trim();
        if (!prompt) {
          alert('İstem boş olamaz.');
          return;
        }

        const payload = {
          name: title,
          prompt: prompt,
          frames: state.frames || 209,
          width: state.width || 640,
          height: state.height || 384,
          voice: el.audioVoice ? el.audioVoice.value : '',
          action: el.audioAction ? el.audioAction.value : '',
          ambience: el.audioAmbience ? el.audioAmbience.value : ''
        };

        try {
          const res = await fetch('/api/presets', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (data.success) {
            state.presets = data.presets;
            renderPresetButtons();
            if (el.savePresetModal) el.savePresetModal.style.display = 'none';
            showFloatingToast('💾 Şablon Kaydedildi', `"${title}" başarıyla kaydedildi.`, 'success');
            appendLog(`[Şablon] "${title}" şablon kütüphanesine kaydedildi.`);
          } else {
            alert(data.error || 'Kaydedilemedi');
          }
        } catch (e) {
          alert('Şablon kaydedilirken hata oluştu: ' + e);
        }
      });
    }
  }

