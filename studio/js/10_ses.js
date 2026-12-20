// VideoTurko Studio — 9. Ses ve dublaj
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 9. AUDIO CONTROLS (FB-0082: Auto-Dubbing & SFX Hub)
  // =========================================================================
  async function runQuickVoiceOnVideo(targetPath = null) {
    // FB-0083: If Ses, Dublaj & Efekt Merkezi is closed/muted, do not generate AI voice
    if (!state.audioEnabled || (el.audioToggle && !el.audioToggle.checked)) {
      if (!targetPath) {
        showFloatingToast('Ses Merkezi Kapalı', 'Ses, Dublaj & Efekt Merkezi kapalı olduğu için ses eklenemez. Lütfen önce anahtarı açın.', 'warn');
      }
      return;
    }

    const rawVoice = el.audioVoice ? el.audioVoice.value.trim() : '';
    const rawAction = el.audioAction ? el.audioAction.value.trim() : '';
    const rawAmbience = el.audioAmbience ? el.audioAmbience.value.trim() : '';

    if (!rawVoice && !rawAction && !rawAmbience) {
      showFloatingToast('Eksik Metin', 'Lütfen en az bir Konuşma/Replik veya Aksiyon/Ortam sesi girin.', 'warn');
      if (el.audioVoice) el.audioVoice.focus();
      return;
    }

    let videoPath = targetPath;
    if (!videoPath) {
      if (el.activeVideoPlayer && el.activeVideoPlayer.src) {
        videoPath = el.activeVideoPlayer.dataset.videoPath || el.activeVideoPlayer.getAttribute('src') || el.activeVideoPlayer.src;
      }
    }

    if (!videoPath) {
      showFloatingToast('Video Bulunamadı', 'Lütfen önce bir video üretin veya oynatıcıya video yükleyin.', 'warn');
      return;
    }

    // UI Loading state
    if (el.btnQuickVoiceVideo) el.btnQuickVoiceVideo.disabled = true;
    if (el.quickAudioStatusArea) el.quickAudioStatusArea.style.display = 'flex';
    if (el.quickAudioProgressBar) el.quickAudioProgressBar.style.width = '10%';
    if (el.quickAudioPercentBadge) el.quickAudioPercentBadge.textContent = '10%';
    if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = 'AI seslendirme ve efekt hazırlanıyor...';

    const ttsText = rawVoice;
    const sfxPrompt = [rawAction, rawAmbience].filter(Boolean).join(', ');
    const pitch = el.quickVoiceTone ? el.quickVoiceTone.value : 'natural';
    const emotion = parseFloat(el.quickVoiceEmotion ? el.quickVoiceEmotion.value : '0.65');
    const mixMode = el.quickVoiceMixMode ? el.quickVoiceMixMode.value : 'mix';

    appendLog(`[AI Dublaj] Başlatılıyor: Konuşma="${ttsText || 'Yok'}", SFX="${sfxPrompt || 'Yok'}", Perde=${pitch}, Mod=${mixMode}`);

    try {
      const res = await fetch('/api/audio/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: videoPath,
          tts_text: ttsText,
          sfx_prompt: sfxPrompt,
          tts_lang: 'tr',
          tts_engine: 'chatterbox',
          exaggeration: emotion,
          voice_pitch: pitch,
          mix_mode: mixMode,
          async: true
        })
      });

      const initData = await res.json();
      if (!res.ok || !initData.success) {
        throw new Error(initData.error || 'AI seslendirme başlatılamadı');
      }

      let resultData = initData;
      if (initData.async && initData.task_id) {
        while (true) {
          await new Promise(r => setTimeout(r, 1000));
          const sr = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(initData.task_id)}`);
          const st = await sr.json();
          if (!sr.ok || !st.success) throw new Error(st.error || 'Durum alınamadı');

          const pct = Math.max(10, st.percent || 0);
          if (el.quickAudioProgressBar) el.quickAudioProgressBar.style.width = `${pct}%`;
          if (el.quickAudioPercentBadge) el.quickAudioPercentBadge.textContent = `${pct}%`;
          if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = st.message || 'Ses işleniyor...';

          if (st.status === 'done') {
            resultData = st.result;
            break;
          }
          if (st.status === 'error') {
            throw new Error(st.error || 'AI seslendirme işlemi başarısız');
          }
        }
      }

      if (el.quickAudioProgressBar) el.quickAudioProgressBar.style.width = '100%';
      if (el.quickAudioPercentBadge) el.quickAudioPercentBadge.textContent = '100%';
      if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = '✅ AI Dublaj tamamlandı ve videoya eklendi!';

      if (resultData && resultData.url) {
        if (el.activeVideoPlayer) {
          el.activeVideoPlayer.src = resultData.url;
          el.activeVideoPlayer.dataset.videoPath = resultData.output_path || resultData.url;
          el.activeVideoPlayer.load();
          el.activeVideoPlayer.play().catch(() => {});
        }
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = resultData.url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
        appendLog(`[AI Dublaj] Tamamlandı: ${resultData.filename || 'voiced.mp4'}`);
        showFloatingToast('🎙️ AI Dublaj Eklendi', 'Video başarıyla seslendirildi ve oynatıcı güncellendi.', 'success', 5000);
      }
    } catch (err) {
      appendLog(`[AI Dublaj Hata] ${err.message}`, 'error');
      showFloatingToast('AI Dublaj Hatası', err.message, 'error');
      if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = `Hata: ${err.message}`;
    } finally {
      if (el.btnQuickVoiceVideo) el.btnQuickVoiceVideo.disabled = false;
      setTimeout(() => {
        if (el.quickAudioStatusArea) el.quickAudioStatusArea.style.display = 'none';
      }, 4000);
    }
  }

  function initAudioControls() {
    el.audioToggle.addEventListener('change', () => {
      state.audioEnabled = el.audioToggle.checked;
      el.audioModeLabel.textContent = state.audioEnabled ? 'Sesli Üretim' : 'Sessiz / Mute';
      el.audioFieldsContainer.style.display = state.audioEnabled ? 'flex' : 'none';
      if (!state.audioEnabled) {
        // FB-0083: If turned OFF / Muted, ensure no AI speech is attached to prompt
        let p = el.promptInput.value;
        if (p.toLowerCase().includes('audio:')) {
          p = p.replace(/;\s*audio:[^;\n]+;?/gi, '; audio: no narration, no speech, no music;').replace(/;\s*;/g, ';');
          el.promptInput.value = p;
          updatePromptCounters();
        }
        showFloatingToast('🔇 Ses Kapalı', 'Ses & Dublaj merkezi kapatıldı; yapay zeka sesleri ve otomatik dublaj devre dışı.', 'info', 3000);
      } else {
        showFloatingToast('🔊 Ses Açık', 'Ses & Dublaj merkezi aktif; diyalog ve efekt katmanları üretilecek.', 'info', 3000);
      }
      savePersistedInputs();
    });

    function insertSpeakerTag(tag) {
      if (!el.audioVoice) return;
      const cur = el.audioVoice.value;
      const prefix = cur.length > 0 && !cur.endsWith('\n') ? '\n' : '';
      el.audioVoice.value = cur + prefix + `[${tag}]: `;
      el.audioVoice.focus();
      el.audioVoice.selectionStart = el.audioVoice.selectionEnd = el.audioVoice.value.length;
      savePersistedInputs();
    }

    if (el.btnAddMaleTag) {
      el.btnAddMaleTag.addEventListener('click', () => insertSpeakerTag('Erkek'));
    }
    if (el.btnAddFemaleTag) {
      el.btnAddFemaleTag.addEventListener('click', () => insertSpeakerTag('Kadın'));
    }
    if (el.btnSampleDialogue) {
      el.btnSampleDialogue.addEventListener('click', () => {
        if (!el.audioVoice) return;
        el.audioVoice.value = "[Erkek]: Kapıyı kilitledin mi? Dışarıda sesler var.\n[Kadın]: Evet, her yer kilitli. Sistem kayıtları güvende.";
        el.audioVoice.focus();
        savePersistedInputs();
        showFloatingToast('💬 Örnek Diyalog', '2 karakterli karşılıklı diyalog şablonu yerleştirildi.', 'info', 3000);
      });
    }

    if (el.chkAutoVoiceAfterGen) {
      el.chkAutoVoiceAfterGen.addEventListener('change', savePersistedInputs);
    }
    if (el.quickVoiceTone) {
      el.quickVoiceTone.addEventListener('change', savePersistedInputs);
    }
    if (el.quickVoiceEmotion) {
      el.quickVoiceEmotion.addEventListener('change', savePersistedInputs);
    }
    if (el.quickVoiceMixMode) {
      el.quickVoiceMixMode.addEventListener('change', savePersistedInputs);
    }

    if (el.btnQuickVoiceVideo) {
      el.btnQuickVoiceVideo.addEventListener('click', () => {
        runQuickVoiceOnVideo();
      });
    }

    el.btnApplyAudio.addEventListener('click', () => {
      let prompt = el.promptInput.value.trim();
      // Remove any existing audio string
      prompt = prompt.replace(/;\s*audio:[^;]*;?\s*(no music)?/gi, '').trim();

      if (state.audioEnabled) {
        const v = el.audioVoice.value.trim();
        const a = el.audioAction.value.trim();
        const amb = el.audioAmbience.value.trim() || 'quiet cozy room tone';
        const parts = [];
        if (v) {
          const cleanVoice = v
            .replace(/\[Erkek\]\s*:/gi, 'male voice:')
            .replace(/\[Kad[ıi]n\]\s*:/gi, 'female voice:')
            .replace(/\n+/g, ' ');
          parts.push(`foreground ${cleanVoice}`);
        }
        if (a) parts.push(`mid ${a}`);
        parts.push(`background ${amb}`);

        prompt += `; audio: ${parts.join(', ')}; no music`;
      } else {
        prompt += `; audio: no speech, no music`;
      }

      el.promptInput.value = prompt;
      updatePromptCounters();
      savePersistedInputs();
      appendLog(`[Ses] Ses katmanı isteme eklendi.`);
    });
  }

