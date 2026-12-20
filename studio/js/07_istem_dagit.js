// VideoTurko Studio — 6b. İstemi alanlara dağıtma
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 6b. SMART OPTIMIZE & DISTRIBUTE PROMPT TO FIELDS (FB-0058 / AI Outputs)
  // =========================================================================
  async function optimizeAndDistributePrompt() {
    let rawText = el.promptInput.value.trim();
    if (!rawText) {
      // Try to read from clipboard if prompt is empty
      try {
        if (navigator.clipboard && navigator.clipboard.readText) {
          const clip = await navigator.clipboard.readText();
          if (clip && (clip.includes('One continuous shot') || clip.includes('[DIRECT GENERATION PROMPT]') || clip.includes('[VIDEOTURKO STUDIO FORM FIELDS]'))) {
            rawText = clip.trim();
            el.promptInput.value = rawText;
          }
        }
      } catch (_) {}
    }

    if (!rawText) {
      alert('Lütfen önce istem kutusuna yapay zekâdan aldığınız çıktıyı yapıştırın.');
      el.promptInput.focus();
      return;
    }

    let directPrompt = '';
    let formFieldsBlock = '';

    // Check if output contains [DIRECT GENERATION PROMPT]
    if (rawText.includes('[DIRECT GENERATION PROMPT]')) {
      const parts = rawText.split('[VIDEOTURKO STUDIO FORM FIELDS]');
      const promptPart = parts[0].replace('[DIRECT GENERATION PROMPT]', '').trim();
      directPrompt = promptPart.replace(/^```[a-z]*\s*/i, '').replace(/```\s*$/i, '').trim();
      if (parts.length > 1) {
        formFieldsBlock = parts[1].trim();
      }
    } else if (rawText.includes('[VIDEOTURKO STUDIO FORM FIELDS]')) {
      const parts = rawText.split('[VIDEOTURKO STUDIO FORM FIELDS]');
      directPrompt = parts[0].trim();
      formFieldsBlock = parts[1].trim();
    } else {
      // Pure prompt or unstructured
      directPrompt = rawText.replace(/^```[a-z]*\s*/i, '').replace(/```\s*$/i, '').trim();
    }

    const reportDetails = [];

    // 1. Parse Frame Count
    let detectedFrames = null;
    const frameMatch = formFieldsBlock.match(/(?:Hedef\s*Kare|Kare|Frames?)[^:\d]*[:=]?\s*(\d{2,3})/i) ||
                       rawText.match(/(?:Hedef\s*Kare|Kare|Frames?)[^:\d]*[:=]?\s*(\d{2,3})/i);
    if (frameMatch) {
      const fVal = parseInt(frameMatch[1], 10);
      if (FRAME_SEQUENCE.includes(fVal)) {
        detectedFrames = fVal;
      }
    }
    // Fallback: estimate from time slices if not in form fields
    if (!detectedFrames) {
      const allSlices = [...directPrompt.matchAll(/\[[0-9.]+\s*to\s*([0-9.]+)\s*s\]/gi)];
      if (allSlices.length > 0) {
        const lastSec = parseFloat(allSlices[allSlices.length - 1][1]);
        if (lastSec >= 8.5) detectedFrames = 209;
        else if (lastSec >= 7.5) detectedFrames = 192;
        else if (lastSec >= 5.5) detectedFrames = 141;
        else if (lastSec >= 4.0) detectedFrames = 107;
        else if (lastSec >= 2.0) detectedFrames = 56;
      }
    }
    if (detectedFrames) {
      const fIdx = FRAME_SEQUENCE.indexOf(detectedFrames);
      if (fIdx !== -1) {
        setFrameIndex(fIdx);
        reportDetails.push(`${detectedFrames} Kare`);
      }
    }

    // 2. Parse FPS
    let detectedFps = null;
    const fpsMatch = formFieldsBlock.match(/FPS(?:[^\d]*)\s*[:=]?\s*(\d{2})/i) ||
                     rawText.match(/FPS(?:[^\d]*)\s*[:=]?\s*(\d{2})/i);
    if (fpsMatch) {
      const fpsVal = parseInt(fpsMatch[1], 10);
      if ([24, 30, 60].includes(fpsVal)) {
        detectedFps = fpsVal;
      }
    }
    if (detectedFps) {
      setFps(detectedFps);
      reportDetails.push(`${detectedFps} FPS (${getFrameDuration(state.frames).toFixed(1)}s)`);
    }

    // 3. Parse Audio Fields (Voice, Action, Ambience)
    let voiceText = '';
    let actionText = '';
    let ambienceText = '';

    // First try formFieldsBlock
    if (formFieldsBlock) {
      const vM = formFieldsBlock.match(/(?:Konuşma|Replik|Voice)[^:]*:\s*([^\r\n]+)/i);
      if (vM) voiceText = vM[1].trim();

      const aM = formFieldsBlock.match(/(?:Aksiyon|Hareket|Action)[^:]*:\s*([^\r\n]+)/i);
      if (aM) actionText = aM[1].trim();

      const ambM = formFieldsBlock.match(/(?:Oda\s*Akustiği|Ambiyans|Ambience)[^:]*:\s*([^\r\n]+)/i);
      if (ambM) ambienceText = ambM[1].trim();
    }

    // Fallback: parse from prompt's "audio: foreground ..., mid ..., background ..."
    if (!voiceText || !actionText || !ambienceText) {
      const audioMatch = directPrompt.match(/audio:\s*(?:foreground\s+([^,;]+))?(?:,\s*mid\s+([^,;]+))?(?:,\s*background\s+([^;]+))?/i);
      if (audioMatch) {
        if (!voiceText && audioMatch[1]) voiceText = audioMatch[1].trim();
        if (!actionText && audioMatch[2]) actionText = audioMatch[2].trim();
        if (!ambienceText && audioMatch[3]) ambienceText = audioMatch[3].trim();
      }
    }

    if (voiceText || actionText || ambienceText) {
      if (voiceText && el.audioVoice) el.audioVoice.value = voiceText;
      if (actionText && el.audioAction) el.audioAction.value = actionText;
      if (ambienceText && el.audioAmbience) el.audioAmbience.value = ambienceText;

      // Enable Audio Toggle
      state.audioEnabled = true;
      if (el.audioToggle) el.audioToggle.checked = true;
      if (el.audioModeLabel) el.audioModeLabel.textContent = 'Sesli Üretim';
      if (el.audioFieldsContainer) el.audioFieldsContainer.style.display = 'flex';
      reportDetails.push('Ses Katmanları');
    }

    // 4. Parse the 4 Time Slices into the Slice Builder Inputs
    const sliceRegex = /\[([0-9.]+)\s*to\s*([0-9.]+)\s*s\]\s*([^;\[\.\n]+(?:;[^;\[\.\n]+)?)/gi;
    const slicesFound = [...directPrompt.matchAll(sliceRegex)];
    if (slicesFound.length >= 4) {
      if (el.sliceInput1) el.sliceInput1.value = slicesFound[0][3].trim().replace(/;$/, '');
      if (el.sliceInput2) el.sliceInput2.value = slicesFound[1][3].trim().replace(/;$/, '');
      if (el.sliceInput3) el.sliceInput3.value = slicesFound[2][3].trim().replace(/;$/, '');
      if (el.sliceInput4) el.sliceInput4.value = slicesFound[3][3].trim().replace(/;$/, '');

      if (el.sliceLabel1) el.sliceLabel1.textContent = `[${slicesFound[0][1]} to ${slicesFound[0][2]} s]`;
      if (el.sliceLabel2) el.sliceLabel2.textContent = `[${slicesFound[1][1]} to ${slicesFound[1][2]} s]`;
      if (el.sliceLabel3) el.sliceLabel3.textContent = `[${slicesFound[2][1]} to ${slicesFound[2][2]} s]`;
      if (el.sliceLabel4) el.sliceLabel4.textContent = `[${slicesFound[3][1]} to ${slicesFound[3][2]} s]`;

      // Extract subject/style description after slice 4 before audio
      const afterSlice4 = directPrompt.substring(slicesFound[3].index + slicesFound[3][0].length);
      const descPart = afterSlice4.split(/;\s*audio:/i)[0].replace(/^[;, ]+/, '').trim();
      if (descPart && el.sliceDesc) {
        el.sliceDesc.value = descPart;
      }

      if (el.slicesContainer) {
        el.slicesContainer.style.display = 'block';
      }
      reportDetails.push('4 Zaman Dilimi Düzenleyicisi');
    }

    // 5. Clean up Direct Prompt: ensure strict VideoTurko continuous single paragraph
    let cleanPrompt = directPrompt;
    // Remove duplicate audio or fix missing no music
    if (cleanPrompt.toLowerCase().includes('audio:') && !cleanPrompt.toLowerCase().includes('no music')) {
      cleanPrompt = cleanPrompt.replace(/;?\s*$/, '; no music');
    }
    // Clean multiple newlines and spaces into a solid single paragraph
    cleanPrompt = cleanPrompt.replace(/\r?\n+/g, ' ').replace(/\s{2,}/g, ' ').trim();

    el.promptInput.value = cleanPrompt;
    updatePromptCounters();
    savePersistedInputs();

    // 6. UI Feedback
    const summary = reportDetails.length > 0 ? reportDetails.join(' • ') : 'Standart Format';
    showFloatingToast('✨ Akıllı Dağıtım Tamamlandı', `İstem optimize edildi ve stüdyo alanlarına aktarıldı: ${summary}`, 'success');
    appendLog(`[Optimizasyon] Yapay zekâ çıktısı başarıyla ayrıştırıldı: ${summary}`);
  }

