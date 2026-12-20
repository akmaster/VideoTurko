// VideoTurko Studio — 13. Sekmeler ve galeri
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 13. TABS & GALLERY MANAGEMENT
  // =========================================================================
  function initTabs() {
    el.tabButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        switchTab(btn.dataset.tab);
      });
    });
  }

  function switchTab(tabId) {
    el.tabButtons.forEach(b => {
      b.classList.toggle('active', b.dataset.tab === tabId);
    });

    el.tabLiveMonitor.classList.toggle('active', tabId === 'liveMonitor');
    el.tabRunsGallery.classList.toggle('active', tabId === 'runsGallery');
    if (el.tabStoryboardTimeline) {
      el.tabStoryboardTimeline.classList.toggle('active', tabId === 'storyboardTimeline');
    }

    if (tabId === 'runsGallery' || tabId === 'storyboardTimeline') {
      fetchRuns();
    }
  }

  async function fetchRuns() {
    try {
      const res = await fetch('/api/runs');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const runs = data.runs || [];
      state.allRuns = runs;
      el.runsCountBadge.textContent = runs.length;
      renderGallery(runs);
      renderStoryboardPicker(runs);
    } catch (err) {
      console.warn('Runs fetch error:', err);
      el.runsGrid.innerHTML = `<div class="runs-loading">Geçmiş üretimler yüklenemedi (${err.message}).</div>`;
    }
  }

  // Gallery badge from the run's gate result. A run without a gate result is NOT shown as passed.
  function getRunGateBadge(run) {
    if (run.is_photo) return { cls: 'run-badge-photo', text: '📸 Fotoğraf' };
    const g = String(run.gate_status || '').toUpperCase();
    if (g.includes('GECTI') || g.includes('GEÇTİ')) return { cls: 'run-badge-pass', text: 'KAPI GECTI' };
    if (g.includes('RED')) return { cls: 'run-badge-red', text: 'KAPI RED' };
    return { cls: 'run-badge-none', text: 'Kapı sonucu yok' };
  }

  function renderGallery(allRuns) {
    const q = state.gallerySearch || '';
    const runs = q
      ? allRuns.filter(r => `${r.id || ''} ${r.name || ''} ${r.prompt || ''} ${r.photo_model || ''}`.toLocaleLowerCase('tr').includes(q))
      : allRuns;
    if (runs.length === 0) {
      el.runsGrid.innerHTML = allRuns.length
        ? `<div class="runs-loading">"${escapeHtml(q)}" ile eşleşen üretim yok.</div>`
        : `<div class="runs-loading">Henüz kayıtlı bir üretim bulunmuyor.</div>`;
      return;
    }

    el.runsGrid.innerHTML = '';
    runs.forEach(run => {
      const card = document.createElement('div');
      card.className = 'run-card';

      const isPhoto = !!run.is_photo;
      const badge = getRunGateBadge(run);
      const hasSeed = run.seed !== undefined && run.seed !== null && run.seed !== -1;
      const seedText = hasSeed ? ` • 🎲 ${run.seed}` : '';
      const thumbSrc = run.pafta_url || (isPhoto && run.photo_url) || 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120" fill="%23111"><rect width="200" height="120"/></svg>';
      const metaText = isPhoto
        ? `${escapeHtml(run.photo_model || 'Fotoğraf')} • ${(run.photo_urls && run.photo_urls.length) ? run.photo_urls.length : 1} varyasyon${seedText}`
        : `${run.frames || '?'} kare (${run.duration_s || '?'} sn) • ${run.mp4_url ? 'MP4 + AVI' : 'AVI'}${seedText}`;

      card.innerHTML = `
        <div class="run-thumb-wrap">
          <img src="${thumbSrc}" alt="Önizleme" loading="lazy">
          <span class="run-badge-gate ${badge.cls}">${badge.text}</span>
        </div>
        <div class="run-card-body">
          <div class="run-card-title">${escapeHtml(run.id || run.name)}</div>
          <div class="run-meta-row">
            <span>${metaText}</span>
            <span>${run.timestamp || ''}</span>
          </div>
          <p class="run-prompt-preview">${escapeHtml(run.prompt || 'İstem detayı bulunamadı.')}</p>
          <div class="run-actions">
            <button type="button" class="btn-run-action btn-play">${isPhoto ? 'Görüntüle' : 'Oynat'}</button>
            <button type="button" class="btn-run-action btn-inspect">${isPhoto ? 'Tam Boyut' : 'Pafta'}</button>
            <button type="button" class="btn-run-action btn-run-load btn-load">İstemi Yükle</button>
            ${hasSeed ? `<button type="button" class="btn-run-action btn-lock-seed-item" title="Bu tohumu (${run.seed}) sabitle">🔒 Tohum</button>` : ''}
            ${isPhoto ? '' : '<button type="button" class="btn-run-action btn-add-sb" title="Kurgu zaman çizelgesine ekle">+ Kurgu</button>'}
          </div>
        </div>
      `;

      // Event listeners for actions
      card.querySelector('.btn-play').addEventListener('click', () => {
        loadRunToPlayer(run);
      });

      card.querySelector('.btn-inspect').addEventListener('click', () => {
        const src = isPhoto ? (run.photo_url || run.pafta_url) : run.pafta_url;
        if (src) openPaftaModal(src);
      });

      card.querySelector('.btn-load').addEventListener('click', () => {
        loadRunToEditor(run);
      });

      const seedBtn = card.querySelector('.btn-lock-seed-item');
      if (seedBtn) {
        seedBtn.addEventListener('click', () => {
          applySeedLockState(true, run.seed);
          savePersistedInputs();
          appendLog(`[Galeri ➔ Tohum] "${run.id}" tohumu (${run.seed}) sabitlendi (Gelişmiş › Tohum).`);
          openAdvanced();
          if (el.seedInput) el.seedInput.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        });
      }

      const addSbBtn = card.querySelector('.btn-add-sb');
      if (addSbBtn) {
        addSbBtn.addEventListener('click', () => {
          addClipToStoryboard(buildClipFromRun(run));
          switchTab('storyboardTimeline');
          switchMontajSubmode('manual_stitch');
        });
      }

      el.runsGrid.appendChild(card);
    });
  }

  function loadRunToPlayer(run) {
    switchTab('liveMonitor');
    if (run.is_photo) {
      displayDirectPhoto(run.photo_url, run.photo_path || '', run.photo_urls || []);
      return;
    }
    state.lastLoadedJobId = run.id || run.name;
    state.lastLoadedVideoPath = run.video_url;
    state.lastLoadedMp4Url = run.mp4_url || null;

    const runSeed = run.seed !== undefined ? run.seed : 42;
    state.currentSeed = runSeed;
    if (el.playerSeedVal) el.playerSeedVal.textContent = runSeed;
    if (el.btnUseCurrentSeed) el.btnUseCurrentSeed.style.display = 'inline-flex';

    const playSrc = run.mp4_url || run.video_url;
    if (playSrc) {
      el.videoEmptyState.style.display = 'none';
      el.activeVideoPlayer.src = playSrc;
      el.activeVideoPlayer.play().catch(() => {});
    }

    if (run.mp4_url) {
      if (el.downloadMp4Btn) {
        el.downloadMp4Btn.href = run.mp4_url;
        el.downloadMp4Btn.style.display = 'inline-flex';
      }
      if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
    } else {
      if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
      if (el.btnConvertToMp4 && run.video_url) el.btnConvertToMp4.style.display = 'inline-flex';
    }

    if (el.btnOpenEnhanceModal) {
      el.btnOpenEnhanceModal.style.display = playSrc ? 'inline-flex' : 'none';
    }
    const btnEdRun = document.getElementById('btnOpenMediaEditor');
    if (btnEdRun) btnEdRun.style.display = playSrc ? 'inline-flex' : 'none';

    if (run.video_url && el.downloadVideoBtn) {
      el.downloadVideoBtn.style.display = 'inline-flex';
      el.downloadVideoBtn.href = run.video_url;
    }

    if (run.pafta_url) {
      el.paftaBox.style.display = 'flex';
      el.paftaThumbImg.src = run.pafta_url;
      el.modalPaftaImg.src = run.pafta_url;
    }
    appendLog(`[Galeri] "${run.id}" oynatıcıya yüklendi.`);
  }

  function loadRunToEditor(run) {
    if (run.prompt) {
      el.promptInput.value = run.prompt;
      updatePromptCounters();
    }
    if (run.frames) {
      const idx = FRAME_SEQUENCE.indexOf(run.frames);
      if (idx !== -1) setFrameIndex(idx);
    }
    if (run.seed !== undefined && run.seed !== null) {
      applySeedLockState(true, run.seed);
    }
    savePersistedInputs();
    appendLog(`[Galeri] "${run.id}" parametreleri kontrol paneline yüklendi.`);
  }

