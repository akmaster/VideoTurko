// VideoTurko Studio — 12. Üretim sonucu, kalite kapısı, iptal
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  function finishGeneration(status, jobData = {}) {
    state.isGenerating = false;
    clearInterval(state.pollTimer);
    clearInterval(state.elapsedTimer);

    el.btnGenerate.disabled = false;
    el.btnCancel.disabled = true;
    el.genSpinner.style.display = 'none';
    el.genIcon.style.display = 'inline-block';
    setGenerateButtonLabel();
    el.hudBanner.classList.remove('running');

    const isSuccess = status === 'done' || status === 'dry_run_done';
    if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = isSuccess || status === 'rejected' ? '100%' : '0%';
    if (el.hudStepProgressLabel) el.hudStepProgressLabel.textContent = isSuccess || status === 'rejected' ? '100% (bitti)' : '--';

    state.lastLoadedJobId = jobData.job_id || state.activeJobId;
    if (jobData.video_url) {
      state.lastLoadedVideoPath = jobData.video_url;
    }

    // All markers active only when the run actually reached the end
    if (isSuccess || status === 'rejected') {
      [el.markerP1, el.markerP2, el.markerP3, el.markerP4].forEach(m => { if (m) m.className = 'p-marker active'; });
    }

    if (status === 'dry_run_done') {
      if (el.hudPctNum) el.hudPctNum.textContent = '100';
      el.hudProgressBar.style.width = '100%';
      if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = '0';
      if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = state.frames;
      if (el.hudEta) el.hudEta.textContent = '00:00';
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = 'Kuru Test Tamamlandı';

      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-cyan)';
      el.hudStatePill.textContent = 'KURU TEST OK';
      el.hudStatusText.textContent = `Komut parametreleri ve ortam başarıyla doğrulandı (${state.frames} kare). GPU kullanılmadı. Gerçek üretim için 'Videoyu Üret' butonuna basabilirsiniz.`;
      return;
    }

    if (status === 'done') {
      if (el.hudPctNum) el.hudPctNum.textContent = '100';
      el.hudProgressBar.style.width = '100%';
      if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = '0';
      if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = jobData.frames || state.frames;
      if (el.hudEta) el.hudEta.textContent = '00:00';
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = state.mode === 'photo' ? 'Fotoğraf Hazır' : 'Üretim Tamamlandı';

      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-emerald)';
      el.hudStatePill.textContent = 'TAMAMLANDI';
      el.hudStatusText.textContent = state.mode === 'photo'
        ? (jobData.photo_url ? `Fotoğraf hazır (${PHOTO_ENGINE_LABELS[state.photoEngine] || 'fotoğraf motoru'}).` : `Fotoğraf üretimi tamamlandı; en net orta kare çıkarılıyor...`)
        : `Video başarıyla üretildi ve kalite kapısından geçti! (${jobData.frames || state.frames} kare)`;

      // Quality Gate Display
      showQualityGateResult(true, jobData);

      // Load Video & Pafta (Prefer MP4 for smooth web playback and mobile sharing)
      const playSource = jobData.mp4_url || jobData.video_url;
      if (playSource) {
        el.videoEmptyState.style.display = 'none';
        el.activeVideoPlayer.src = playSource;
        el.activeVideoPlayer.load();

        // Auto-Voice Dubbing if enabled and fields have content (FB-0082, FB-0083)
        const isAudioActive = state.audioEnabled && (!el.audioToggle || el.audioToggle.checked);
        if (state.mode !== 'photo' && isAudioActive && el.chkAutoVoiceAfterGen && el.chkAutoVoiceAfterGen.checked) {
          const vText = el.audioVoice ? el.audioVoice.value.trim() : '';
          const aText = el.audioAction ? el.audioAction.value.trim() : '';
          const ambText = el.audioAmbience ? el.audioAmbience.value.trim() : '';
          if (vText || aText || ambText) {
            appendLog('[Otomatik Dublaj] Video tamamlandı; Konuşma ve efektler üretilip videoyla birleştiriliyor...', 'info');
            setTimeout(() => {
              runQuickVoiceOnVideo(playSource);
            }, 600);
          }
        }
      }
      if (jobData.mp4_url) {
        state.lastLoadedMp4Url = jobData.mp4_url;
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = jobData.mp4_url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
        if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
      } else {
        state.lastLoadedMp4Url = null;
        if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
        if (el.btnConvertToMp4 && jobData.video_url) el.btnConvertToMp4.style.display = 'inline-flex';
      }
      if (jobData.video_url && el.downloadVideoBtn) {
        el.downloadVideoBtn.style.display = 'inline-flex';
        el.downloadVideoBtn.href = jobData.video_url;
      }
      if (jobData.pafta_url) {
        el.paftaBox.style.display = 'flex';
        el.paftaThumbImg.src = jobData.pafta_url;
        el.modalPaftaImg.src = jobData.pafta_url;
      }

      if (el.btnOpenEnhanceModal && (jobData.mp4_url || jobData.video_url)) {
        el.btnOpenEnhanceModal.style.display = 'inline-flex';
      }
      const btnEd1 = document.getElementById('btnOpenMediaEditor');
      if (btnEd1 && (jobData.mp4_url || jobData.video_url)) btnEd1.style.display = 'inline-flex';

      // Seed update in Player Action Bar
      const actualSeed = jobData.seed !== undefined ? jobData.seed : (state.seed || 42);
      state.currentSeed = actualSeed;
      if (el.playerSeedVal) el.playerSeedVal.textContent = actualSeed;
      if (el.btnUseCurrentSeed) el.btnUseCurrentSeed.style.display = 'inline-flex';

      // If in photo mode, automatically extract and showcase the middle frame or direct photo
      if (state.mode === 'photo') {
        if (jobData.photo_url) {
          displayDirectPhoto(jobData.photo_url, jobData.photo_path, jobData.photo_urls || []);
        } else if (jobData.video_url) {
          extractAndShowPhoto(state.lastLoadedJobId, jobData.video_url);
        }
      }

      appendLog(`[Başarılı] ${state.mode === 'photo' ? 'Fotoğraf' : 'Video'} üretimi tamamlandı ve KAPI GECTI.`, 'success');
      fetchRuns(); // refresh gallery
      fetchQueue(); // update queue status
    } else if (status === 'rejected') {
      if (el.hudPctNum) el.hudPctNum.textContent = '100';
      el.hudProgressBar.style.width = '100%';
      if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = '0';
      if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = jobData.frames || state.frames;
      if (el.hudEta) el.hudEta.textContent = '00:00';
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = state.mode === 'photo' ? 'Fotoğraf Hazır (Kapı Uyarısı)' : 'Kalite Kapısı Uyarısı';

      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-amber, #f59e0b)';
      el.hudStatePill.textContent = 'KAPI UYARISI';
      el.hudStatusText.textContent = state.mode === 'photo'
        ? 'Hızlı fotoğraf üretildi! (Dikey format/dokulu sahnede kapı eşik uyarısı; karar sizindir).'
        : `Video üretildi ancak kalite kapısı eşiğini aştı (${jobData.frames || state.frames} kare; Karar kullanıcınındır, gözle izleyin).`;
      showQualityGateResult(false, jobData);

      // Load Video & Pafta anyway if physical file exists! Karar kullanıcınındır.
      const playSource = jobData.mp4_url || jobData.video_url;
      if (playSource) {
        el.videoEmptyState.style.display = 'none';
        el.activeVideoPlayer.src = playSource;
        el.activeVideoPlayer.load();
      }
      if (jobData.mp4_url) {
        state.lastLoadedMp4Url = jobData.mp4_url;
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = jobData.mp4_url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
        if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
      } else {
        state.lastLoadedMp4Url = null;
        if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
        if (el.btnConvertToMp4 && jobData.video_url) el.btnConvertToMp4.style.display = 'inline-flex';
      }
      if (jobData.video_url && el.downloadVideoBtn) {
        el.downloadVideoBtn.style.display = 'inline-flex';
        el.downloadVideoBtn.href = jobData.video_url;
      }
      if (jobData.pafta_url) {
        el.paftaBox.style.display = 'flex';
        el.paftaThumbImg.src = jobData.pafta_url;
        el.modalPaftaImg.src = jobData.pafta_url;
      }
      if (el.btnOpenEnhanceModal && (jobData.mp4_url || jobData.video_url)) {
        el.btnOpenEnhanceModal.style.display = 'inline-flex';
      }
      const btnEd1 = document.getElementById('btnOpenMediaEditor');
      if (btnEd1 && (jobData.mp4_url || jobData.video_url)) btnEd1.style.display = 'inline-flex';
      const actualSeed = jobData.seed !== undefined ? jobData.seed : (state.seed || 42);
      state.currentSeed = actualSeed;
      if (el.playerSeedVal) el.playerSeedVal.textContent = actualSeed;
      if (el.btnUseCurrentSeed) el.btnUseCurrentSeed.style.display = 'inline-flex';

      // If in photo mode, automatically showcase photo even on rejected!
      if (state.mode === 'photo') {
        if (jobData.photo_url) {
          displayDirectPhoto(jobData.photo_url, jobData.photo_path, jobData.photo_urls || []);
        } else if (jobData.video_url) {
          extractAndShowPhoto(state.lastLoadedJobId, jobData.video_url);
        }
      }

      appendLog(`[KAPI UYARISI] Çıktı üretildi (${jobData.frames || state.frames} kare). Dikey format veya sahne dokusu nedeniyle kapı uyarısı verildi (Karar kullanıcınındır).`, 'warn');
      fetchRuns(); // refresh gallery
      fetchQueue(); // update queue status
    } else if (status === 'cancelled') {
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = 'İptal Edildi';
      if (el.hudPctNum) el.hudPctNum.textContent = '0';
      el.hudProgressBar.style.width = '0%';
      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--text-muted)';
      el.hudStatePill.textContent = 'İPTAL';
      el.hudStatusText.textContent = `Üretim kullanıcı tarafından durduruldu.`;
      appendLog(`[İptal] Video üretimi durduruldu.`, 'warn');
    } else {
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = 'Hata Oluştu';
      if (el.hudPctNum) el.hudPctNum.textContent = '0';
      el.hudProgressBar.style.width = '0%';
      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-red)';
      el.hudStatePill.textContent = 'HATA';
      el.hudStatusText.textContent = `Üretim sırasında hata meydana geldi (Çıkış kodu: ${jobData.exit_code || 'Bilinmiyor'}).`;
      appendLog(`[Hata] Video üretilemedi. Günlük detaylarını inceleyin.`, 'error');
    }

    // Send Desktop Notification & Audio Chime
    if (status === 'done') {
      sendDesktopNotification('Üretim Tamamlandı!', `${state.mode === 'photo' ? 'Fotoğraf' : 'Video'} üretimi başarıyla tamamlandı (${jobData.frames || state.frames} kare).`, 'success');
    } else if (status === 'rejected') {
      sendDesktopNotification('Kalite Kapısı Uyarısı', `Çıktı üretildi (${jobData.frames || state.frames} kare). Kalite kapısı uyarısı mevcut (Karar sizindir).`, 'warn');
    } else if (status === 'failed') {
      sendDesktopNotification('Üretim Hatası', `Üretim sırasında hata meydana geldi (Çıkış kodu: ${jobData.exit_code || 'Bilinmiyor'}).`, 'error');
    } else if (status === 'cancelled') {
      sendDesktopNotification('Üretim İptal Edildi', 'Üretim kullanıcı tarafından durduruldu.', 'info');
    }

    // Inform user if next queue items are pending
    if (Array.isArray(state.queue)) {
      const pendingCount = state.queue.filter(q => q.status === 'pending').length;
      if (pendingCount > 0) {
        appendLog(`[Kuyruk Otomatik Geçiş] Sırada ${pendingCount} bekleyen görev var. Sıradaki göreve otomatik geçiliyor...`, 'info');
        showFloatingToast('Kuyruk Otomatik Geçiş', `Kuyruktaki görev otomatik olarak devralınıyor (${pendingCount} görev bekliyor)...`, 'info', 4000);
      }
    }
    setTimeout(fetchQueue, 2000);
  }

  function showQualityGateResult(passed, job) {
    el.gateResultCard.style.display = 'block';
    el.gateResultCard.className = `gate-result-card ${passed ? '' : 'rejected'}`;
    el.gateBadge.textContent = passed ? 'KAPI GECTI' : 'KAPI RED';
    el.gateSubinfo.textContent = passed
      ? 'Kalite kapısı eşikleri karşılandı (gürültü ≤ 1.5, orta akış > 0.05). Hareket tutarlılığını kapı ölçmez: videoyu baştan sona izleyin.'
      : 'Kapı eşiği aşıldı: çıktı kabul edilmiş sayılmaz, karar sizindir. Videoyu ve paftayı gözle inceleyin.';

    // Show only measured values; never invent numbers when the gate did not report them
    const fmt = (v) => (v === undefined || v === null || v === '' ? '—' : v);
    el.valGateNoise.textContent = fmt(job.noise);
    el.valGateFlow.textContent = fmt(job.flow);
    el.valGateTexture.textContent = fmt(job.texture);
  }

  async function cancelGeneration() {
    if (!confirm('Devam eden üretimi durdurmak (DUR) istiyor musunuz?')) return;
    appendLog(`[İptal] Durdurma sinyali gönderiliyor...`, 'warn');
    try {
      await fetch('/api/cancel', { method: 'POST' });
      appendLog(`[DUR] Sinyal gönderildi. Motor kapatılıyor...`, 'warn');
    } catch (err) {
      appendLog(`[Hata] İptal sinyali gönderilemedi: ${err.message}`, 'error');
    }
  }

  function startElapsedTimer() {
    if (state.elapsedTimer) clearInterval(state.elapsedTimer);
    el.hudElapsed.textContent = '00:00';
    state.elapsedTimer = setInterval(() => {
      const sec = Math.floor((Date.now() - state.startTime) / 1000);
      const m = String(Math.floor(sec / 60)).padStart(2, '0');
      const s = String(sec % 60).padStart(2, '0');
      el.hudElapsed.textContent = `${m}:${s}`;
    }, 1000);
  }

