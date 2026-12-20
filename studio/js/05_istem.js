// VideoTurko Studio — 6. İstem ve 4 zaman dilimi
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 6. PROMPT & 4 TIME SLICES BUILDER
  // =========================================================================
  function initPromptEvents() {
    el.promptInput.addEventListener('input', () => {
      updatePromptCounters();
      savePersistedInputs();
    });

    el.btnToggleSlices.addEventListener('click', () => {
      const isVisible = el.slicesContainer.style.display !== 'none';
      el.slicesContainer.style.display = isVisible ? 'none' : 'block';
      if (!isVisible) {
        updateTimeSliceLabels();
        el.slicesContainer.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    });

    el.btnFormatPrompt.addEventListener('click', formatPromptStandard);
    if (el.btnAiEnhancePrompt) {
      el.btnAiEnhancePrompt.addEventListener('click', () => openAiPromptModal({ type: 'main' }));
    }
    initAiPromptModalListeners();
    if (el.btnOptimizeAndDistributePrompt) {
      el.btnOptimizeAndDistributePrompt.addEventListener('click', optimizeAndDistributePrompt);
    }
    
    el.btnClearPrompt.addEventListener('click', () => {
      if (confirm('İstemi temizlemek istediğinize emin misiniz?')) {
        el.promptInput.value = '';
        updatePromptCounters();
        savePersistedInputs();
      }
    });

    el.btnApplySlices.addEventListener('click', composeSlicesIntoPrompt);
  }

  function updatePromptCounters() {
    const text = el.promptInput.value.trim();
    const chars = text.length;
    // Approximated token counter (~4 chars per token for English text)
    const tokens = chars > 0 ? Math.ceil(chars / 3.8) : 0;
    
    el.charCount.textContent = `${chars} karakter`;
    el.tokenApprox.textContent = `~${tokens} jeton`;
  }

  function updateTimeSliceLabels() {
    const totalSec = getFrameDuration(state.frames);
    const t1 = (totalSec / 4).toFixed(1);
    const t2 = (totalSec * 2 / 4).toFixed(1);
    const t3 = (totalSec * 3 / 4).toFixed(1);
    const t4 = totalSec.toFixed(1);

    el.sliceLabel1.textContent = `[0 to ${t1} s]`;
    el.sliceLabel2.textContent = `[${t1} to ${t2} s]`;
    el.sliceLabel3.textContent = `[${t2} to ${t3} s]`;
    el.sliceLabel4.textContent = `[${t3} to ${t4} s]`;
  }

  function composeSlicesIntoPrompt() {
    const s1 = el.sliceInput1.value.trim() || 'subject begins initial movement smoothly facing forward';
    const s2 = el.sliceInput2.value.trim() || 'subject advances closer in steady pace with growing expression';
    const s3 = el.sliceInput3.value.trim() || 'subject reaches front foreground engaging directly with the camera';
    const s4 = el.sliceInput4.value.trim() || 'subject holds final confident posture with subtle natural motions';
    const desc = el.sliceDesc.value.trim() || 'a character in cozy ambient lighting; photorealistic cinematic style, 35mm grain, realistic physics';

    const l1 = el.sliceLabel1.textContent;
    const l2 = el.sliceLabel2.textContent;
    const l3 = el.sliceLabel3.textContent;
    const l4 = el.sliceLabel4.textContent;

    let composed = `One continuous shot with no cuts, no edits and no transitions, static camera at eye level: ${l1} ${s1}. ${l2} ${s2}. ${l3} ${s3}. ${l4} ${s4}. ${desc};`;

    if (state.audioEnabled) {
      const voice = el.audioVoice.value.trim();
      const action = el.audioAction.value.trim();
      const ambience = el.audioAmbience.value.trim() || 'quiet cozy room tone';

      let audioParts = [];
      if (voice) audioParts.push(`foreground ${voice}`);
      if (action) audioParts.push(`mid ${action}`);
      audioParts.push(`background ${ambience}`);

      composed += ` audio: ${audioParts.join(', ')}; no music`;
    } else {
      composed += ` audio: no speech, no music`;
    }

    el.promptInput.value = composed;
    updatePromptCounters();
    savePersistedInputs();
    appendLog(`[İstem] 4 zaman dilimi birleştirilerek istem alanına yazıldı (${state.frames} kare).`);
  }

  function formatPromptStandard() {
    let p = el.promptInput.value.trim();
    if (!p) return;

    // Check mandatory continuous shot prefix
    const prefix = 'One continuous shot with no cuts, no edits and no transitions, static camera at eye level:';
    if (!p.toLowerCase().includes('one continuous shot')) {
      p = `${prefix} ${p}`;
    }

    // Ensure audio section exists
    if (!p.toLowerCase().includes('audio:')) {
      if (state.audioEnabled) {
        p += `; audio: foreground clear voice, mid subtle footsteps, background quiet room tone; no music`;
      } else {
        p += `; audio: no speech, no music`;
      }
    }

    // Ensure no music suffix
    if (!p.toLowerCase().includes('no music')) {
      p += `; no music`;
    }

    el.promptInput.value = p.replace(/\s+/g, ' ');
    updatePromptCounters();
    savePersistedInputs();
    appendLog(`[Format] İstem VideoTurko standartlarına hizalandı.`);
  }

