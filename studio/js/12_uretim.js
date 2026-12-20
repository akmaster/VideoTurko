// VideoTurko Studio — 12. Üretim düğmeleri, istek ve izleme
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 12. ACTION BUTTONS & GENERATION PIPELINE
  // =========================================================================
  function initActionButtons() {
    el.btnGenerate.addEventListener('click', () => startGeneration(false));
    el.btnDryRun.addEventListener('click', () => startGeneration(true));
    el.btnCancel.addEventListener('click', cancelGeneration);
  }

  // Shared request fields for /api/generate and /api/queue/add.
  // Only fields the selected engine / profile actually uses are sent, so hidden
  // inputs (e.g. an end frame left over from video mode) never reach a job.
  // Returns { error } when the inputs cannot be sent as they are (nothing is dropped silently).
  function buildJobFields() {
    const isPhoto = state.mode === 'photo';
    const engine = state.photoEngine || 'z_image_turbo';
    const caps = isPhoto ? getPhotoCaps(engine) : null;
    const profile = isPhoto ? null : getActiveProfile();
    const frames = isPhoto ? 56 : state.frames;
    const fields = {
      frames,
      width: state.width,
      height: state.height,
      mode: state.mode || 'video',
      photo_model: engine,
      single_process: !isPhoto && !profile && !!state.singleProcess,
      fps: isPhoto ? 24 : (state.fps || 24)
    };

    if (profile) {
      if (Array.isArray(profile.frames) && profile.frames.length && !profile.frames.includes(frames)) {
        return { error: `"${profile.label || profile.id}" hız profili yalnız şu kare sayılarını kabul eder: ${profile.frames.join(', ')}.` };
      }
      fields.profile = profile.id;
      if (profile.width && profile.height) {
        fields.width = profile.width;
        fields.height = profile.height;
      }
      return { fields };
    }

    const caps2 = state.frameCaps || { init: 192, end: 175 };
    const useInit = !!state.initImgPath && (!isPhoto || (caps.init_img && !(caps.refs > 0)));
    if (useInit) {
      if (!isPhoto && frames > caps2.init) {
        return { error: `İlk kare (-InitImg) referansıyla bu GPU'da en fazla ${caps2.init} kare üretilebilir. Kare sayısını düşürün veya ilk kareyi kaldırın.` };
      }
      fields.init_img = state.initImgPath;
      if (isPhoto && caps.strength) {
        fields.strength = state.strength !== undefined ? state.strength : 0.60;
      }
    }
    if (!isPhoto && state.endImgPath) {
      const endCap = Math.min(caps2.end, state.initImgPath ? caps2.init : caps2.end);
      if (frames > endCap) {
        return { error: `Son kare (-EndImg) referansıyla bu GPU'da en fazla ${endCap} kare üretilebilir. Kare sayısını düşürün veya son kareyi kaldırın.` };
      }
      fields.end_img = state.endImgPath;
    }

    if (isPhoto) {
      fields.batch_count = caps.batch ? (state.zImageBatchCount || 1) : 1;
      fields.vae_tiling = caps.vae_tiling ? !!state.zImageVaeTiling : false;
      if (caps.vram_mode) fields.vram_mode = state.zImageVramMode || 'offload';
      if (caps.refs > 0) fields.ref_images = (state.qwenRefImages || []).filter(Boolean).slice(0, caps.refs);
      if (caps.advanced || caps.negative || caps.flow_shift) {
        Object.assign(fields, window.vtPhotoAdvanced?.payload(engine) || {});
      }
    }
    return { fields };
  }

  function getSeedForRequest() {
    if (state.isSeedLocked && el.seedInput && el.seedInput.value.trim()) {
      const parsed = parseInt(el.seedInput.value.trim(), 10);
      if (!isNaN(parsed) && parsed >= 0) return parsed;
    }
    return -1;
  }

  async function startGeneration(isDryRun = false) {
    let prompt = el.promptInput.value.trim();
    if (!prompt) {
      alert('Lütfen bir istem (prompt) girin.');
      el.promptInput.focus();
      return;
    }
    const isPhotoMode = (state.mode === 'photo');

    // Auto-sync audio layer if user filled the audio fields but prompt doesn't have audio: yet
    if (!isPhotoMode && state.audioEnabled && el.audioVoice) {
      const v = el.audioVoice.value.trim();
      const a = el.audioAction ? el.audioAction.value.trim() : '';
      const amb = el.audioAmbience ? el.audioAmbience.value.trim() : '';
      if ((v || a || amb) && !prompt.toLowerCase().includes('audio:')) {
        const parts = [];
        if (v) parts.push(`foreground ${v}`);
        if (a) parts.push(`mid ${a}`);
        parts.push(`background ${amb || 'quiet cozy room tone'}`);
        prompt += `; audio: ${parts.join(', ')}; no music`;
        el.promptInput.value = prompt;
        updatePromptCounters();
        appendLog('[Ses] Ses katmanları (ön/orta/arka plan) otomatik olarak isteme eklendi.');
      }
    } else if (!isPhotoMode && !state.audioEnabled) {
      // FB-0083: If audio is explicitly disabled, ensure prompt contains no speech
      if (prompt.toLowerCase().includes('audio:') && !prompt.toLowerCase().includes('no speech') && !prompt.toLowerCase().includes('no narration')) {
        prompt = prompt.replace(/;\s*audio:[^;\n]+;?/gi, '; audio: no narration, no speech, no music;').replace(/;\s*;/g, ';');
        el.promptInput.value = prompt;
        updatePromptCounters();
        appendLog('[Ses Koruması] Ses merkezi kapalı olduğu için istemdeki ses katmanı "no narration, no speech" olarak ayarlandı.');
      }
    }

    if (!validateResolution()) {
      alert('Seçilen çözünürlük 32\'nin katı olmalı ve en az 640x384 piksel alanı sağlamalıdır.');
      return;
    }

    const built = buildJobFields();
    if (built.error) {
      alert(built.error);
      appendLog(`[Durduruldu] ${built.error}`, 'warn');
      return;
    }

    if (isPhotoMode && state.photoEngineReady && state.photoEngineReady[state.photoEngine] === false) {
      alert(`${PHOTO_ENGINE_LABELS[state.photoEngine] || state.photoEngine} kurulu değil. Başka bir fotoğraf motoru seçin veya modeli indirin.`);
      return;
    }

    // Switch to Live Monitor tab
    switchTab('liveMonitor');

    const engineLabel = PHOTO_ENGINE_LABELS[state.photoEngine] || 'Fotoğraf';
    const targetFrames = built.fields.frames;

    // UI Loading state
    state.isGenerating = true;
    el.btnGenerate.disabled = true;
    el.btnCancel.disabled = false;
    el.genSpinner.style.display = 'inline-block';
    el.genIcon.style.display = 'none';
    el.btnGenerateText.textContent = isDryRun
      ? 'Kuru test çalışıyor...'
      : (isPhotoMode ? 'Fotoğraf üretiliyor...' : 'Üretiliyor...');

    // HUD Update
    el.hudBanner.classList.add('running');
    el.hudStatePill.className = 'hud-state-pill running';
    el.hudStatePill.style.color = '';
    el.hudStatePill.textContent = isDryRun ? 'Kuru Test' : (isPhotoMode ? 'Fotoğraf Üretimi' : 'Üretim Sürüyor');
    if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = isDryRun ? 'Kuru test başlatıldı' : 'Model hazırlığı';
    el.hudStatusText.textContent = isPhotoMode
      ? `${engineLabel} ile fotoğraf üretimi başlatıldı...`
      : `${targetFrames} kare (${FRAME_DURATIONS[targetFrames]} sn) ${built.fields.width}x${built.fields.height} video üretimi başlatıldı...`;

    // Progress & Frame Counters init
    if (el.hudPctNum) el.hudPctNum.textContent = '0';
    el.hudProgressBar.style.width = '0%';
    if (el.hudTotalFrames) el.hudTotalFrames.textContent = targetFrames;
    if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = '0';
    if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = targetFrames;
    if (el.hudEta) el.hudEta.textContent = 'Hesaplanıyor...';
    if (el.hudStepText) el.hudStepText.textContent = '0 / 6';
    if (el.hudStageText) el.hudStageText.textContent = targetFrames > 107 && !built.fields.single_process ? 'Aşama 1 (2 aşamalı)' : '1 aşama';
    if (el.hudPeakVram) el.hudPeakVram.textContent = '-- MB';

    // Stepper markers
    if (el.markerP1) el.markerP1.className = 'p-marker active';
    if (el.markerP2) el.markerP2.className = 'p-marker';
    if (el.markerP3) el.markerP3.className = 'p-marker';
    if (el.markerP4) el.markerP4.className = 'p-marker';

    // Step / layer progress
    state.currentSegment = 0;
    state.totalSegments = 52;
    state.currentBlockName = '';
    state.currentStepRate = '';
    if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = '0%';
    if (el.hudStepProgressLabel) el.hudStepProgressLabel.textContent = '--';

    el.gateResultCard.style.display = 'none';

    // Reset video & pafta & photo
    el.videoEmptyState.style.display = 'flex';
    el.activeVideoPlayer.src = '';
    el.paftaBox.style.display = 'none';
    if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
    if (el.downloadVideoBtn) el.downloadVideoBtn.style.display = 'none';
    if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
    if (isPhotoMode) {
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'flex';
      if (!el.photoShowcaseImg.src || el.photoShowcaseImg.style.display === 'none') {
        if (el.photoEmptyState) el.photoEmptyState.style.display = 'block';
        if (el.photoActionBar) el.photoActionBar.style.display = 'none';
      }
    } else {
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'block';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'none';
    }

    // Reset log state and terminal
    state.logOffset = 0;
    state.rawLogLines = [];
    state.friendlyLogLines = [];
    el.logOutput.textContent = '';

    // Start timer
    state.startTime = Date.now();
    startElapsedTimer();

    const usedSeed = getSeedForRequest();

    // Fail-safe read: if an FPS pill is visually active, guarantee state.fps matches it
    const activeFpsPill = el.fpsPillsRow?.querySelector('.btn-fps-pill.active');
    if (!isPhotoMode && activeFpsPill && activeFpsPill.dataset.fps) {
      const parsedPillFps = parseInt(activeFpsPill.dataset.fps, 10);
      if (parsedPillFps) {
        state.fps = parsedPillFps;
        built.fields.fps = parsedPillFps;
      }
    }

    const actionText = isDryRun
      ? 'Kuru Test (-Kuru)'
      : (isPhotoMode ? `Fotoğraf üretimi (${engineLabel})` : 'Video üretimi');
    const profileText = built.fields.profile ? `, Profil=${built.fields.profile}` : '';
    appendLog(`[Başlat] ${actionText} isteği gönderiliyor: Kare=${targetFrames}, FPS=${built.fields.fps}, Boyut=${built.fields.width}x${built.fields.height}${profileText}, Tohum=${usedSeed === -1 ? '🎲 Rastgele (Otomatik)' : usedSeed}`);

    const payload = Object.assign({
      prompt: prompt,
      seed: usedSeed,
      audio_enabled: state.audioEnabled,
      dry_run: isDryRun
    }, built.fields);

    try {
      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`HTTP ${res.status}: ${errText}`);
      }

      const data = await res.json();

      if (isDryRun || data.dry_run) {
        appendLog(`[Kuru Test Başarılı] Komut ve donanım parametreleri doğrulandı.`);
        if (data.output) {
          data.output.split('\n').forEach(line => {
            const clean = line.trim();
            if (clean) appendLog(clean);
          });
        }
        finishGeneration('dry_run_done', data);
        return;
      }

      state.activeJobId = data.job_id || 'active_job';
      appendLog(`[İş Kaydedildi] Görev ID: ${state.activeJobId}. Durum takip ediliyor...`);

      // Start polling
      startPolling(state.activeJobId);
    } catch (err) {
      appendLog(`[Hata] Üretim başlatılamadı: ${err.message}`, 'error');
      finishGeneration('failed');
    }
  }

  function startPolling(jobId) {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(() => pollJobStatus(jobId), 1500);
  }

  async function pollJobStatus(jobId) {
    try {
      const offset = state.logOffset || 0;
      const res = await fetch(`/api/job/${jobId}?offset=${offset}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const job = await res.json();

      updateHudWithJob(job);

      if (job.log_tail && Array.isArray(job.log_tail) && job.log_tail.length > 0) {
        appendLog(job.log_tail, 'raw');
      }
      if (job.log_offset !== undefined) {
        state.logOffset = job.log_offset;
      }

      if (job.status === 'done') {
        if (job.job_id === 'dry_run') {
          finishGeneration('dry_run_done', job);
        } else {
          finishGeneration('done', job);
        }
      } else if (job.status === 'rejected') {
        finishGeneration('rejected', job);
      } else if (job.status === 'failed' || job.status === 'cancelled') {
        finishGeneration(job.status, job);
      }
    } catch (err) {
      // Backend may be temporarily busy writing logs
      console.warn('Poll error:', err);
    }
  }

  // Header readout (GPU name, VRAM, CPU/RAM) + the VRAM line of the live strip.
  function applyTelemetry(t) {
    if (!t) return;

    if (el.headerCpuRam && t.cpu_pct !== undefined && t.ram_load_pct !== undefined) {
      el.headerCpuRam.textContent = `${t.cpu_pct}% / ${t.ram_load_pct}%`;
    }
    if (t.gpu_util_pct !== undefined) {
      state.lastGpuPct = t.gpu_util_pct;
    }
    if (t.gpu_vram_used_mb !== undefined) {
      state.lastVramMb = t.gpu_vram_used_mb;
      if (el.hudVramUsedText) el.hudVramUsedText.textContent = t.gpu_vram_used_mb;
      const total = t.gpu_vram_total_mb || 0;
      if (el.gpuVram && total) el.gpuVram.textContent = `${t.gpu_vram_used_mb} / ${total} MB`;
    }
    if (t.gpu_vram_pct !== undefined && el.vramMiniBar) {
      el.vramMiniBar.style.width = `${Math.min(100, Math.max(0, t.gpu_vram_pct))}%`;
    }
    if (t.gpu_name && el.gpuName) {
      el.gpuName.textContent = t.gpu_util_pct !== undefined ? `${t.gpu_name} • %${t.gpu_util_pct}` : t.gpu_name;
    }
  }

  // Second bar of the live monitor: current DiT step / layer progress.
  function updateDualProgressBars(job) {
    if (!job) return;
    let stepPct = 0;
    if (job.status === 'done' || job.status === 'rejected') {
      stepPct = 100;
    } else if (job.stage === 2) {
      stepPct = Math.min(100, Math.max(15, Math.round(((job.elapsed_sec % 45) / 45.0) * 100)));
    } else if (job.step > 0 || (job.segment && job.total_segments)) {
      const curSeg = job.segment || state.currentSegment || 0;
      const totSeg = job.total_segments || state.totalSegments || 52;
      stepPct = totSeg > 0 ? Math.min(100, Math.round((curSeg / totSeg) * 100)) : 0;
    }
    if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = `${stepPct}%`;
    if (el.hudStepProgressLabel) {
      let segInfo = '--';
      if (job.stage === 2) segInfo = 'VAE çözümleme';
      else if (job.segment) segInfo = `blok ${job.segment}/${job.total_segments || 52}`;
      else if (job.step) segInfo = `adım ${job.step}/6`;
      const rate = job.step_rate || state.currentStepRate;
      el.hudStepProgressLabel.textContent = `${stepPct}% (${segInfo})${rate && job.stage !== 2 ? ` • ${rate}` : ''}`;
    }
  }

  function updateHudWithJob(job) {
    // 1. Phase and Status descriptions
    if (job.phase_title && el.hudPhaseTitle) {
      el.hudPhaseTitle.textContent = job.phase_title;
    }
    if (job.phase_desc && el.hudStatusText) {
      el.hudStatusText.textContent = job.phase_desc;
    }

    // 2. Stage and Step counters
    if (job.stage && el.hudStageText) {
      el.hudStageText.textContent = `Aşama ${job.stage} (${job.stage === 1 ? 'DiT' : 'VAE'})`;
    }
    if (job.step !== undefined && el.hudStepText) {
      el.hudStepText.textContent = `${job.step} / 6`;
    }

    // 3. Progress Percentage & Bar
    const pct = job.progress_pct !== undefined ? job.progress_pct : Math.min(98, Math.max(5, (job.step / 6) * 75 + (job.stage === 2 ? 20 : 0)));
    if (el.hudPctNum) {
      el.hudPctNum.textContent = pct;
    }
    el.hudProgressBar.style.width = `${pct}%`;

    // 4. Frames Counter (Remaining, Processed, Total)
    const totFrames = job.total_frames || job.frames || state.frames;
    if (el.hudTotalFrames) el.hudTotalFrames.textContent = totFrames;
    if (el.hudProcessedFrames && job.processed_frames !== undefined) {
      el.hudProcessedFrames.textContent = job.processed_frames;
    }
    if (el.hudRemainingFrames && job.remaining_frames !== undefined) {
      el.hudRemainingFrames.textContent = job.remaining_frames;
    }

    // 5. ETA
    if (el.hudEta && job.eta_str) {
      el.hudEta.textContent = job.eta_str;
    }

    // 6. Stepper Markers
    if (el.markerP1) el.markerP1.className = 'p-marker active';
    if (el.markerP2 && job.step > 0) el.markerP2.className = 'p-marker active';
    if (el.markerP3 && job.stage === 2) el.markerP3.className = 'p-marker active';
    if (el.markerP4 && (job.status === 'done' || job.status === 'rejected')) el.markerP4.className = 'p-marker active';

    // 7. Telemetry & VRAM Peak
    if (job.telemetry) {
      applyTelemetry(job.telemetry);
    }
    if (job.vram_peak_mb && el.hudPeakVram) {
      el.hudPeakVram.textContent = `${job.vram_peak_mb} MB`;
    }

    updateDualProgressBars(job);
  }
