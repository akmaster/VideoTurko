// VideoTurko Studio: Akıcılaştırma (ara kare) ve üretilen fotoğrafı gösterme
// Akıcılaştırma penceresi "İyileştir" penceresinin Akıcılık sekmesidir (modal_iyilestir.html, js/24).
  // =========================================================================
  // AKICILAŞTIRMA
  // =========================================================================
  let currentBoostSource = { type: 'job', id: null, path: null, targetPlayer: 'main' };

  function getMainBoostSource() {
    const jobId = state.lastLoadedJobId || state.activeJobId;
    const src = el.activeVideoPlayer?.getAttribute('src') || '';
    const yol = state.lastLoadedMp4Url || state.lastLoadedVideoPath || src;
    if (!jobId && !yol) return null;
    // Montaj ya da iyileştirme çıktısı bir işe ait değildir, dosyanın kendisi verilir
    const dosya = !state.lastLoadedJobId || /\/montaj\/|\/enhanced\/|enhanced_|fps\.mp4/.test(yol || '');
    return dosya && yol
      ? { type: 'path', id: null, path: yol, targetPlayer: 'main' }
      : { type: 'job', id: jobId, path: yol, targetPlayer: 'main' };
  }

  function getStitchedBoostSource() {
    const v = el.stitchedVideoPlayer;
    const yol = v?.dataset.videoPath || v?.getAttribute('src') || '';
    return yol ? { type: 'path', id: null, path: yol, targetPlayer: 'stitched' } : null;
  }

  function initFpsBoostEvents() {
    const ac = (dugme, kaynakBul) => {
      if (!dugme) return;
      dugme.addEventListener('click', () => {
        const kaynak = kaynakBul();
        if (kaynak) openFpsBoostModal(kaynak);
        else vtBildir('Önce bir video açın.', 'bilgi');
      });
    };
    ac(el.btnBoostFps, getMainBoostSource);
    ac(el.btnBoostStitchedFps, getStitchedBoostSource);
  }

  // İşi pencere yürütür (js/24): kaynağı currentBoostSource'tan okur, sonucu aynı oynatıcıya getirir
  function openFpsBoostModal(source) {
    currentBoostSource = source;
    if (typeof window.vtOpenEnhanceForSource === 'function') {
      window.vtOpenEnhanceForSource(source.targetPlayer === 'stitched' ? source.path : null, source.targetPlayer, 'fps', true);
    }
  }

  // =========================================================================
  // ÜRETİLEN FOTOĞRAF
  // =========================================================================
  function fotografiAc(url, yol) {
    state.lastPhotoPath = medyaYolu(yol || url);
    if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
    el.photoShowcaseBox.style.display = 'flex';
    el.photoShowcaseImg.style.display = 'block';
    el.photoShowcaseImg.src = url;
    if (el.photoActionBar) el.photoActionBar.style.display = 'flex';
    if (el.downloadPhotoBtn) {
      el.downloadPhotoBtn.href = url;
      el.downloadPhotoBtn.download = String(yol || url).split(/[\\/]/).pop() || 'fotograf.png';
    }
  }

  // Birden çok fotoğraf istendiyse altındaki şeritten geçilir
  function displayDirectPhoto(photoUrl, photoPath, photoUrls = []) {
    if (!el.photoShowcaseBox) return;
    fotografiAc(photoUrl, photoPath);
    const liste = Array.isArray(photoUrls) && photoUrls.length > 1 ? photoUrls : [];
    if (el.photoBatchWrap) el.photoBatchWrap.style.display = liste.length ? 'block' : 'none';
    if (!el.photoBatchStrip) return;
    el.photoBatchStrip.style.display = liste.length ? 'flex' : 'none';
    if (el.photoBatchCountBadge) el.photoBatchCountBadge.textContent = liste.length ? `${liste.length} fotoğraf` : '';
    el.photoBatchStrip.innerHTML = liste.map((u, i) =>
      `<button type="button" class="foto-deneme" data-sira="${i}" aria-pressed="${i === 0}" aria-label="Fotoğraf ${i + 1}"><img src="${vtKacis(u)}" alt=""></button>`).join('');
    el.photoBatchStrip.querySelectorAll('.foto-deneme').forEach(btn => {
      btn.addEventListener('click', () => {
        fotografiAc(liste[btn.dataset.sira]);
        el.photoBatchStrip.querySelectorAll('.foto-deneme').forEach(b => b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'));
      });
    });
  }

  // MiniMax H3 fotoğrafı: 56 karelik videonun ortadaki karesi
  async function extractAndShowPhoto(jobId, videoUrl) {
    if (!el.photoShowcaseBox) return;
    try {
      const res = await fetch('/api/extract_frame', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: jobId, video_path: videoUrl, frame_type: 'middle' })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success || !data.filepath) throw new Error(data.error || `HTTP ${res.status}`);
      displayDirectPhoto(data.preview_url, data.filepath);
    } catch (e) {
      appendLog(`Hata: videodan kare alınamadı: ${e.message}`);
      vtBildir('Videodan kare alınamadı. Video galeride duruyor.', 'dikkat');
    }
  }
