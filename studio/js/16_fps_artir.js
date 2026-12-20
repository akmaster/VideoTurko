// VideoTurko Studio — FPS artırma ve hareket ara karesi
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // FPS BOOST & MOTION INTERPOLATION (FREE FFMPEG TOOLS)
  // =========================================================================
  let currentBoostSource = { type: 'job', id: null, path: null, targetPlayer: 'main' };

  function getMainBoostSource() {
    const jobId = state.lastLoadedJobId || state.activeJobId;
    const rawSrc = el.activeVideoPlayer?.getAttribute('src') || el.activeVideoPlayer?.src;
    const bestPath = state.lastLoadedMp4Url || state.lastLoadedVideoPath || rawSrc;
    if (!jobId && !bestPath) return null;
    const usePathOnly = !state.lastLoadedJobId || (bestPath && (bestPath.includes('/montaj/') || bestPath.includes('/enhanced/') || bestPath.includes('enhanced_') || bestPath.includes('fps.mp4')));
    return (usePathOnly && bestPath)
      ? { type: 'path', id: null, path: bestPath, targetPlayer: 'main' }
      : { type: 'job', id: jobId, path: bestPath, targetPlayer: 'main' };
  }

  function getStitchedBoostSource() {
    const stitchedPath = el.stitchedVideoPlayer?.dataset.videoPath || el.stitchedVideoPlayer?.getAttribute('src') || el.stitchedVideoPlayer?.src;
    if (!state.activeFilmId && !stitchedPath) return null;
    const sourceType = el.stitchedVideoPlayer?.dataset.sourceType || (stitchedPath && stitchedPath.includes('/montaj/') ? 'stitch' : (state.activeFilmId ? 'film' : 'path'));
    return (sourceType === 'film' && state.activeFilmId)
      ? { type: 'film', id: state.activeFilmId, path: stitchedPath, targetPlayer: 'stitched' }
      : { type: 'path', id: null, path: stitchedPath, targetPlayer: 'stitched' };
  }

  function initFpsBoostEvents() {
    if (el.btnBoostFps) {
      el.btnBoostFps.addEventListener('click', () => {
        const src = getMainBoostSource();
        if (!src) {
          alert('Lütfen önce oynatıcıda bir video açın veya video üretin.');
          return;
        }
        openFpsBoostModal(src);
      });
    }

    if (el.btnBoostStitchedFps) {
      el.btnBoostStitchedFps.addEventListener('click', () => {
        const src = getStitchedBoostSource();
        if (!src) {
          alert('Lütfen önce bir montaj filmi oluşturun.');
          return;
        }
        openFpsBoostModal(src);
      });
    }

    if (el.fpsTargetPills) {
      el.fpsTargetPills.querySelectorAll('.btn-target-fps').forEach(btn => {
        btn.addEventListener('click', () => {
          el.fpsTargetPills.querySelectorAll('.btn-target-fps').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
        });
      });
    }

    if (el.fpsAlgoCards) {
      el.fpsAlgoCards.querySelectorAll('.algo-card').forEach(card => {
        card.addEventListener('click', () => {
          el.fpsAlgoCards.querySelectorAll('.algo-card').forEach(c => c.classList.remove('active'));
          card.classList.add('active');
          const radio = card.querySelector('input[type="radio"]');
          if (radio) radio.checked = true;
        });
      });
    }

    if (el.btnExecuteFpsBoost) {
      el.btnExecuteFpsBoost.addEventListener('click', executeFpsBoost);
    }
  }

  // The FPS boost lives in the "İyileştir" modal (Akıcılık tab).
  function openFpsBoostModal(source) {
    currentBoostSource = source;
    if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'none';
    if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.disabled = false;
    if (typeof window.vtOpenEnhanceForSource === 'function') {
      window.vtOpenEnhanceForSource(source.targetPlayer === 'stitched' ? source.path : null, source.targetPlayer, 'fps', true);
    }
  }

  function closeFpsBoostModal() {
    if (el.enhanceModal) el.enhanceModal.style.display = 'none';
  }

  function formatEtaSeconds(sec) {
    if (sec === null || sec === undefined || Number.isNaN(sec)) return 'hesaplanıyor...';
    const s = Math.max(0, Math.round(sec));
    if (s < 60) return `${s} sn`;
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${m} dk ${rem} sn`;
  }

  async function pollPostprocessTask(taskId, { onProgress, logPrefix }) {
    let lastLoggedPct = -10;
    while (true) {
      await new Promise(r => setTimeout(r, 1000));
      const res = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(taskId)}`);
      const st = await res.json();
      if (!res.ok || !st.success) {
        throw new Error(st.error || 'İşlem durumu alınamadı.');
      }
      if (typeof onProgress === 'function') {
        onProgress(st);
      }
      const pct = st.percent || 0;
      if (st.status === 'running' && (pct - lastLoggedPct >= 10 || (lastLoggedPct < 0 && st.frame > 0))) {
        lastLoggedPct = pct;
        appendLog(
          `[${logPrefix}] ⏳ %${pct} | Kare: ${st.frame || 0}/${st.total_frames || '?'} | Süre: ${st.out_sec || 0}s/${st.duration_sec || '?'}s | Hız: ${st.fps || 0} fps (${st.speed || '-'}) | Geçen: ${formatEtaSeconds(st.elapsed_sec)} | Kalan: ${formatEtaSeconds(st.eta_sec)}`
        );
      }
      if (st.status === 'done') {
        return st.result;
      }
      if (st.status === 'error') {
        throw new Error(st.error || 'İşlem başarısız oldu.');
      }
    }
  }

  async function executeFpsBoost() {
    const activeTargetBtn = el.fpsTargetPills?.querySelector('.btn-target-fps.active');
    const targetFps = parseInt(activeTargetBtn?.dataset.fps || '60', 10);
    const checkedAlgo = document.querySelector('input[name="fpsAlgo"]:checked')?.value || 'mci';

    if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'flex';
    if (el.fpsBoostStatusText) el.fpsBoostStatusText.textContent = `FFmpeg ${checkedAlgo.toUpperCase()} başlatılıyor (${targetFps} FPS)...`;
    if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.disabled = true;

    if (el.fpsBoostBarFill) el.fpsBoostBarFill.style.width = '2%';
    if (el.fpsBoostPercentText) el.fpsBoostPercentText.textContent = '2%';

    const payload = {
      target_fps: targetFps,
      mode: checkedAlgo,
      async: true,
    };
    if (currentBoostSource.type === 'job') {
      if (currentBoostSource.id) payload.job_id = currentBoostSource.id;
      else if (currentBoostSource.path) payload.video_path = currentBoostSource.path;
    } else if (currentBoostSource.type === 'film') {
      if (currentBoostSource.id) payload.film_id = currentBoostSource.id;
      else if (currentBoostSource.path) payload.video_path = currentBoostSource.path;
    } else if (currentBoostSource.type === 'path') {
      payload.video_path = currentBoostSource.path;
    }

    try {
      appendLog(`[FPS Boost] ${targetFps} FPS akıcılaştırma başlatıldı (${checkedAlgo.toUpperCase()} modu)...`);
      const res = await fetch('/api/fps_boost', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const initData = await res.json();
      if (!res.ok || !initData.success) {
        throw new Error(initData.error || 'FPS artırma başarısız oldu.');
      }

      const data = initData.async && initData.task_id
        ? await pollPostprocessTask(initData.task_id, {
            logPrefix: 'FPS Boost',
            onProgress: (st) => {
              const pct = Math.max(2, st.percent || 0);
              if (el.fpsBoostBarFill) el.fpsBoostBarFill.style.width = `${pct}%`;
              if (el.fpsBoostPercentText) el.fpsBoostPercentText.textContent = `${pct}%`;
              if (el.fpsBoostStatusText) {
                el.fpsBoostStatusText.textContent = `Kare: ${st.frame || 0}/${st.total_frames || '?'} • Hız: ${st.fps || 0} fps • Kalan: ${formatEtaSeconds(st.eta_sec)}`;
              }
            }
          })
        : initData;

      if (el.fpsBoostBarFill) el.fpsBoostBarFill.style.width = '100%';
      if (el.fpsBoostPercentText) el.fpsBoostPercentText.textContent = '100%';
      if (el.fpsBoostStatusText) el.fpsBoostStatusText.textContent = `Tamamlandı! ${targetFps} FPS video hazır.`;

      appendLog(`[FPS Boost Başarılı] ${data.message || 'Video hazırlandı.'}`, 'success');
      setTimeout(closeFpsBoostModal, 600);

      // Load boosted video into player
      if ((currentBoostSource.targetPlayer === 'stitched' || currentBoostSource.type === 'film') && el.stitchedVideoPlayer) {
        el.stitchedVideoPlayer.src = data.url;
        el.stitchedVideoPlayer.dataset.videoPath = data.output_path || data.url;
        el.stitchedVideoPlayer.load();
        el.stitchedVideoPlayer.play().catch(() => {});
        if (el.downloadStitchedBtn) {
          el.downloadStitchedBtn.href = data.url;
          el.downloadStitchedBtn.download = data.filename || `film_${targetFps}fps.mp4`;
        }
      } else if (el.activeVideoPlayer) {
        el.activeVideoPlayer.src = data.url;
        el.activeVideoPlayer.load();
        el.activeVideoPlayer.play().catch(() => {});
        state.lastLoadedMp4Url = data.url;
        state.lastLoadedVideoPath = data.output_path || data.url;
        state.lastLoadedJobId = null;
        if (el.downloadVideoBtn) {
          el.downloadVideoBtn.href = data.url;
          el.downloadVideoBtn.download = data.filename || `video_${targetFps}fps.mp4`;
        }
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = data.url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
      }
    } catch (err) {
      appendLog(`[FPS Boost Hatası] ${err.message}`, 'error');
      alert(`Hata: ${err.message}`);
    } finally {
      if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'none';
      if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.disabled = false;
    }
  }

  function displayDirectPhoto(photoUrl, photoPath, photoUrls = []) {
    if (!el.photoShowcaseBox) return;
    state.lastPhotoPath = photoPath || photoUrl;
    if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
    el.photoShowcaseBox.style.display = 'flex';
    if (el.photoEmptyState) el.photoEmptyState.style.display = 'none';
    el.photoShowcaseImg.style.display = 'block';
    el.photoShowcaseImg.src = photoUrl;
    if (el.downloadPhotoBtn) {
      el.downloadPhotoBtn.href = photoUrl;
      el.downloadPhotoBtn.download = (photoPath || 'photo.png').split(/[\\/]/).pop();
    }
    if (el.photoBatchStrip) {
      el.photoBatchStrip.innerHTML = '';
      const list = Array.isArray(photoUrls) && photoUrls.length > 1 ? photoUrls : [];
      if (list.length > 1) {
        if (el.photoBatchCountBadge) el.photoBatchCountBadge.textContent = `${list.length} Fotoğraf`;
        list.forEach((u, idx) => {
          const itemBtn = document.createElement('button');
          itemBtn.type = 'button';
          itemBtn.className = 'photo-batch-item' + (idx === 0 ? ' active' : '');
          itemBtn.title = `Varyasyon #${idx + 1} görselini büyüt`;

          const thumb = document.createElement('img');
          thumb.src = u;
          thumb.alt = `Varyasyon ${idx + 1}`;
          thumb.className = 'photo-batch-thumb';

          const badge = document.createElement('span');
          badge.className = 'photo-batch-label';
          badge.textContent = `#${idx + 1}`;

          itemBtn.appendChild(thumb);
          itemBtn.appendChild(badge);
          itemBtn.addEventListener('click', () => {
            el.photoShowcaseImg.src = u;
            if (el.downloadPhotoBtn) {
              el.downloadPhotoBtn.href = u;
              el.downloadPhotoBtn.download = u.split('/').pop() || `photo_${idx}.png`;
            }
            state.lastPhotoPath = u;
            el.photoBatchStrip.querySelectorAll('.photo-batch-item').forEach(t => t.classList.remove('active'));
            itemBtn.classList.add('active');
          });
          el.photoBatchStrip.appendChild(itemBtn);
        });
        if (el.photoBatchWrap) el.photoBatchWrap.style.display = 'block';
        el.photoBatchStrip.style.display = 'grid';
      } else {
        if (el.photoBatchWrap) el.photoBatchWrap.style.display = 'none';
        el.photoBatchStrip.style.display = 'none';
      }
    }
    if (el.photoActionBar) el.photoActionBar.style.display = 'flex';
    appendLog(`[Fotoğraf Vitrini] 🎉 Z-Image-Turbo fotoğrafı başarıyla oluşturuldu ve vitrinde görüntülendi.`, 'success');
    el.photoShowcaseBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  async function extractAndShowPhoto(jobId, videoUrl) {
    if (!el.photoShowcaseBox) return;
    appendLog('[Fotoğraf Modu] En net orta kare çıkarılıyor...');

    try {
      const res = await fetch('/api/extract_frame', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          video_path: videoUrl,
          frame_type: 'middle'
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      }

      const data = await res.json();
      if (!data.success || !data.filepath) {
        throw new Error(data.error || 'Orta kare çıkarılamadı');
      }

      state.lastPhotoPath = data.filepath;
      el.photoShowcaseBox.style.display = 'flex';
      if (el.photoEmptyState) el.photoEmptyState.style.display = 'none';
      el.photoShowcaseImg.style.display = 'block';
      el.photoShowcaseImg.src = data.preview_url;
      if (el.downloadPhotoBtn) {
        el.downloadPhotoBtn.href = data.preview_url;
        el.downloadPhotoBtn.download = data.filepath.split(/[\\/]/).pop();
      }
      if (el.photoActionBar) el.photoActionBar.style.display = 'flex';

      appendLog(`[Fotoğraf Vitrini] Orta kare (${data.frame_index + 1}/${data.total_frames}) hazırlandı (${data.width}x${data.height}).`, 'success');
      el.photoShowcaseBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (err) {
      appendLog(`[Hata] Fotoğraf karesi çıkarılamadı: ${err.message}`, 'error');
    }
  }

