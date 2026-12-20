// VideoTurko Studio — 15.5. Manuel montaj (storyboard)
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  // --- 3. Storyboard Timeline System ---
  function getVideoThumbUrl(videoSrc, fallbackPafta) {
    if (videoSrc) {
      return `/api/video_thumb?path=${encodeURIComponent(videoSrc)}`;
    }
    return fallbackPafta || '';
  }

  function attachHoverVideoPreview(thumbWrap, videoSrc) {
    if (!thumbWrap || !videoSrc) return;
    let hoverTimer = null;

    const cleanupVideo = () => {
      if (hoverTimer) {
        clearTimeout(hoverTimer);
        hoverTimer = null;
      }
      const existing = thumbWrap.querySelector('video.vt-hover-video');
      if (existing) {
        try {
          existing.pause();
          existing.removeAttribute('src');
          existing.load();
        } catch (_) {}
        existing.remove();
      }
    };

    thumbWrap.addEventListener('mouseenter', () => {
      if (hoverTimer) clearTimeout(hoverTimer);
      hoverTimer = setTimeout(() => {
        if (thumbWrap.querySelector('video.vt-hover-video')) return;
        const vid = document.createElement('video');
        vid.className = 'vt-hover-video';
        vid.src = videoSrc;
        vid.muted = true;
        vid.playsInline = true;
        vid.loop = true;
        vid.autoplay = true;
        vid.preload = 'auto';
        thumbWrap.appendChild(vid);
        vid.play().catch(() => {});
      }, 120);
    });

    thumbWrap.addEventListener('mouseleave', cleanupVideo);
  }

  function buildClipFromRun(run) {
    const videoSrc = run.mp4_url || run.video_url || '';
    const durNum = Number(run.duration_s ?? run.duration_sec ?? ((run.frames || 209) / 24));
    const durStr = Number.isFinite(durNum) && durNum > 0 ? `${durNum.toFixed(1)}s` : '8.7s';
    return {
      id: run.id,
      name: run.name || run.id,
      url: videoSrc,
      thumbUrl: getVideoThumbUrl(videoSrc, run.pafta_url || ''),
      paftaUrl: run.pafta_url || '',
      path: videoSrc ? videoSrc.replace('/media/', '') : '',
      duration: durStr,
      frames: `${run.frames || 209}k`
    };
  }

  function updateSbBatchUI() {
    const selCount = state.sbPickerSelectedIds.size;
    if (el.sbSelectedCount) el.sbSelectedCount.textContent = selCount;
    if (el.btnAddSelectedToSb) el.btnAddSelectedToSb.disabled = selCount === 0;
    if (el.btnClearPickerSelection) {
      el.btnClearPickerSelection.style.display = selCount > 0 ? 'inline-flex' : 'none';
    }
    if (el.sbBatchHint) {
      el.sbBatchHint.textContent = selCount > 0
        ? `${selCount} video seçildi — topluca kurguya ekleyebilirsiniz.`
        : 'Toplu eklemek için kartlara veya kutucuklara tıklayın';
    }
  }

  function getFilteredPickerRuns() {
    const sourceRuns = Array.isArray(state.allRuns) ? state.allRuns : [];
    const query = (el.sbPickerSearch ? el.sbPickerSearch.value : '').trim().toLowerCase();
    const filterMode = el.sbPickerFilter ? el.sbPickerFilter.value : 'all';
    const sortMode = el.sbPickerSort ? el.sbPickerSort.value : 'newest';
    const timelineIds = new Set(state.storyboardClips.map(c => c.id));

    let list = sourceRuns.filter(run => {
      if (run.is_photo) return false;
      const videoSrc = run.mp4_url || run.video_url;
      if (!videoSrc) return false;
      if (filterMode === 'pass' && run.gate_status && run.gate_status !== 'KAPI GECTI') return false;
      if (filterMode === 'in_timeline' && !timelineIds.has(run.id)) return false;
      if (query) {
        const hay = `${run.id || ''} ${run.name || ''} ${run.prompt || ''}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    if (sortMode === 'oldest') {
      list = [...list].sort((a, b) => String(a.timestamp || '').localeCompare(String(b.timestamp || '')));
    } else if (sortMode === 'longest') {
      list = [...list].sort((a, b) => {
        const da = Number(a.duration_s ?? a.duration_sec ?? ((a.frames || 0) / 24));
        const db = Number(b.duration_s ?? b.duration_sec ?? ((b.frames || 0) / 24));
        return db - da;
      });
    } else {
      list = [...list].sort((a, b) => String(b.timestamp || '').localeCompare(String(a.timestamp || '')));
    }
    return list;
  }

  function initStoryboard() {
    if (el.btnReverseStoryboard) {
      el.btnReverseStoryboard.addEventListener('click', () => {
        if (state.storyboardClips.length < 2) return;
        state.storyboardClips.reverse();
        renderStoryboard();
        appendLog('[Kurgu] Zaman çizelgesi sırası ters çevrildi.', 'info');
      });
    }

    if (el.btnClearStoryboard) {
      el.btnClearStoryboard.addEventListener('click', () => {
        if (state.storyboardClips.length === 0) return;
        if (!confirm('Kurgu zaman çizelgesindeki tüm klipleri kaldırmak istiyor musunuz?')) return;
        state.storyboardClips = [];
        renderStoryboard();
      });
    }

    if (el.sbPickerSearch) {
      el.sbPickerSearch.addEventListener('input', () => renderStoryboardPicker());
    }
    if (el.sbPickerFilter) {
      el.sbPickerFilter.addEventListener('change', () => renderStoryboardPicker());
    }
    if (el.sbPickerSort) {
      el.sbPickerSort.addEventListener('change', () => renderStoryboardPicker());
    }
    if (el.btnRefreshPicker) {
      el.btnRefreshPicker.addEventListener('click', () => fetchRuns());
    }
    if (el.btnSelectAllVisiblePicker) {
      el.btnSelectAllVisiblePicker.addEventListener('click', () => {
        const visible = getFilteredPickerRuns();
        visible.forEach(r => state.sbPickerSelectedIds.add(r.id));
        renderStoryboardPicker();
      });
    }
    if (el.btnClearPickerSelection) {
      el.btnClearPickerSelection.addEventListener('click', () => {
        state.sbPickerSelectedIds.clear();
        renderStoryboardPicker();
      });
    }
    if (el.btnAddSelectedToSb) {
      el.btnAddSelectedToSb.addEventListener('click', () => {
        if (state.sbPickerSelectedIds.size === 0) return;
        const visible = getFilteredPickerRuns();
        const runMap = new Map(state.allRuns.map(r => [r.id, r]));
        let added = 0;
        // Önce görünen sıraya göre, sonra seçili olan diğerleri
        visible.forEach(r => {
          if (state.sbPickerSelectedIds.has(r.id)) {
            state.storyboardClips.push(buildClipFromRun(r));
            added++;
          }
        });
        state.sbPickerSelectedIds.forEach(id => {
          if (!visible.some(v => v.id === id) && runMap.has(id)) {
            state.storyboardClips.push(buildClipFromRun(runMap.get(id)));
            added++;
          }
        });
        state.sbPickerSelectedIds.clear();
        renderStoryboard();
        if (added > 0) {
          appendLog(`[Kurgu] ${added} klip topluca zaman çizelgesine eklendi.`, 'success');
        }
      });
    }

    if (el.btnStitchFilm) {
      el.btnStitchFilm.addEventListener('click', async () => {
        if (state.storyboardClips.length < 2) {
          alert('Tek parça film oluşturmak için en az 2 klip eklemelisiniz.');
          return;
        }

        el.btnStitchFilm.disabled = true;
        el.stitchSpinner.style.display = 'inline-block';
        appendLog(`[Kurgu & Montaj] ${state.storyboardClips.length} klip tek parça kesintisiz film olarak birleştiriliyor...`);

        try {
          const payload = {
            clips: state.storyboardClips.map(c => c.path || c.url)
          };
          const res = await fetch('/api/stitch_clips', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (!data.success) {
            throw new Error(data.error || 'Montaj işlemi başarısız');
          }

          appendLog(`[Montaj Başarılı] Film oluşturuldu: ${data.filename} (${Math.round(data.file_size_bytes / 1024)} KB)`, 'success');
          el.stitchedResultBox.style.display = 'block';
          el.stitchedVideoPlayer.src = data.url;
          el.stitchedVideoPlayer.dataset.videoPath = data.output_path || data.url;
          el.stitchedVideoPlayer.dataset.sourceType = 'stitch';
          el.stitchedVideoPlayer.load();
          el.stitchedVideoPlayer.play().catch(() => {});
          el.downloadStitchedBtn.href = data.url;
          el.downloadStitchedBtn.download = data.filename || 'film.mp4';

          state.lastLoadedVideoPath = data.output_path;
          state.lastLoadedMp4Url = data.url;
          state.lastLoadedJobId = null;

          el.stitchedResultBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } catch (err) {
          appendLog(`[Hata] Montaj başarısız: ${err.message}`, 'error');
          alert(`Montaj hatası: ${err.message}`);
        } finally {
          el.btnStitchFilm.disabled = state.storyboardClips.length < 2;
          el.stitchSpinner.style.display = 'none';
        }
      });
    }

    if (el.btnPlayStitchedInMain) {
      el.btnPlayStitchedInMain.addEventListener('click', () => {
        if (el.stitchedVideoPlayer.src) {
          const stitchedSrc = el.stitchedVideoPlayer.getAttribute('src') || el.stitchedVideoPlayer.src;
          const stitchedPath = el.stitchedVideoPlayer.dataset.videoPath || stitchedSrc;
          el.activeVideoPlayer.src = stitchedSrc;
          el.activeVideoPlayer.load();
          el.activeVideoPlayer.play().catch(() => {});
          el.videoEmptyState.style.display = 'none';
          el.downloadMp4Btn.href = stitchedSrc;
          el.downloadMp4Btn.style.display = 'inline-flex';
          if (el.btnOpenEnhanceModal) el.btnOpenEnhanceModal.style.display = 'inline-flex';
          if (el.btnBoostFps) el.btnBoostFps.style.display = 'inline-flex';
          state.lastLoadedMp4Url = stitchedSrc;
          state.lastLoadedVideoPath = stitchedPath;
          state.lastLoadedJobId = null;
          switchTab('liveMonitor');
          appendLog('[Kurgu] Birleştirilen film ana video oynatıcıya aktarıldı.', 'info');
        }
      });
    }
  }

  function addClipToStoryboard(clip) {
    state.storyboardClips.push(clip);
    renderStoryboard();
    appendLog(`[Kurgu] Klip eklendi: ${clip.name} (${clip.duration || '8.7s'})`, 'info');
  }

  function renderStoryboard() {
    const count = state.storyboardClips.length;
    if (el.storyboardCountBadge) el.storyboardCountBadge.textContent = count;
    if (el.btnStitchFilm) el.btnStitchFilm.disabled = count < 2;
    if (el.btnReverseStoryboard) el.btnReverseStoryboard.disabled = count < 2;

    let totalSec = 0;
    state.storyboardClips.forEach(c => {
      const sec = parseFloat(c.duration) || 8.7;
      totalSec += sec;
    });
    if (el.sbTotalDuration) {
      el.sbTotalDuration.textContent = `${count} Klip • ${totalSec.toFixed(1)} sn`;
    }

    if (!el.storyboardTrack) return;
    if (count === 0) {
      el.storyboardTrack.innerHTML = `
        <div class="sb-empty-state" id="sbEmptyState">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <rect x="2" y="2" width="20" height="20" rx="2.18" ry="2.18"></rect>
            <line x1="7" y1="2" x2="7" y2="22"></line>
            <line x1="17" y1="2" x2="17" y2="22"></line>
          </svg>
          <p>Zaman çizelgesine henüz klip eklenmedi.</p>
          <small>Aşağıdaki video havuzundan klipleri <strong>+ Ekle</strong> ile ekleyin veya çoklu seçip aktarın.</small>
        </div>
      `;
      if (state.allRuns.length > 0) renderStoryboardPicker();
      return;
    }

    el.storyboardTrack.innerHTML = '';
    state.storyboardClips.forEach((clip, idx) => {
      const card = document.createElement('div');
      card.className = 'sb-clip-card';
      card.draggable = true;
      card.dataset.idx = String(idx);
      const firstFrameUrl = clip.thumbUrl || getVideoThumbUrl(clip.url, clip.paftaUrl);
      const thumbHtml = firstFrameUrl
        ? `<img src="${firstFrameUrl}" alt="${escapeHtml(clip.name)}" loading="lazy">`
        : '';

      card.innerHTML = `
        <span class="sb-clip-order">#${idx + 1}</span>
        <div class="sb-clip-thumb">
          ${thumbHtml}
        </div>
        <div class="sb-clip-info">
          <span class="sb-clip-name" title="${escapeHtml(clip.name)}">${escapeHtml(clip.name)}</span>
          <span class="sb-clip-meta">${clip.duration || '8.7s'} • ${clip.frames || '209k'}</span>
          <div class="sb-clip-tools">
            <button type="button" class="sb-btn-tool" data-action="left" title="Sola Taşı" ${idx === 0 ? 'disabled' : ''}>◀</button>
            <button type="button" class="sb-btn-tool" data-action="right" title="Sağa Taşı" ${idx === count - 1 ? 'disabled' : ''}>▶</button>
            <button type="button" class="sb-btn-tool" data-action="dup" title="Çoğalt">⧉</button>
            <button type="button" class="sb-btn-tool del" data-action="del" title="Kaldır">✕</button>
          </div>
        </div>
      `;

      // YouTube tarzı fare üzerine gelince oynatma
      attachHoverVideoPreview(card.querySelector('.sb-clip-thumb'), clip.url);

      // Drag & drop sıralama
      card.addEventListener('dragstart', (e) => {
        state.sbDragIdx = idx;
        card.classList.add('dragging');
        if (e.dataTransfer) {
          e.dataTransfer.effectAllowed = 'move';
          e.dataTransfer.setData('text/plain', String(idx));
        }
      });
      card.addEventListener('dragend', () => {
        state.sbDragIdx = null;
        card.classList.remove('dragging');
        el.storyboardTrack.querySelectorAll('.sb-clip-card').forEach(c => c.classList.remove('drag-over'));
      });
      card.addEventListener('dragover', (e) => {
        e.preventDefault();
        if (state.sbDragIdx !== null && state.sbDragIdx !== idx) {
          card.classList.add('drag-over');
        }
      });
      card.addEventListener('dragleave', () => {
        card.classList.remove('drag-over');
      });
      card.addEventListener('drop', (e) => {
        e.preventDefault();
        card.classList.remove('drag-over');
        const fromIdx = state.sbDragIdx;
        if (fromIdx === null || fromIdx === idx) return;
        const [moved] = state.storyboardClips.splice(fromIdx, 1);
        state.storyboardClips.splice(idx, 0, moved);
        state.sbDragIdx = null;
        renderStoryboard();
      });

      // Karttaki drag & drop olayları yukarıda; ek inline oynatma kaldırıldı (hover yeterli)

      card.querySelectorAll('.sb-btn-tool').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const action = btn.dataset.action;
          if (action === 'del') {
            state.storyboardClips.splice(idx, 1);
            renderStoryboard();
          } else if (action === 'dup') {
            state.storyboardClips.splice(idx + 1, 0, { ...clip });
            renderStoryboard();
          } else if (action === 'left' && idx > 0) {
            const temp = state.storyboardClips[idx - 1];
            state.storyboardClips[idx - 1] = state.storyboardClips[idx];
            state.storyboardClips[idx] = temp;
            renderStoryboard();
          } else if (action === 'right' && idx < count - 1) {
            const temp = state.storyboardClips[idx + 1];
            state.storyboardClips[idx + 1] = state.storyboardClips[idx];
            state.storyboardClips[idx] = temp;
            renderStoryboard();
          }
        });
      });

      el.storyboardTrack.appendChild(card);
    });

    if (state.allRuns.length > 0) renderStoryboardPicker();
  }

  function renderStoryboardPicker(runs) {
    if (Array.isArray(runs)) {
      state.allRuns = runs;
    }
    if (!el.sbPickerGrid) return;

    const filteredRuns = getFilteredPickerRuns();
    if (el.sbPickerCountLabel) {
      const totalVideoCount = (state.allRuns || []).filter(r => !r.is_photo && (r.mp4_url || r.video_url)).length;
      el.sbPickerCountLabel.textContent = filteredRuns.length === totalVideoCount
        ? `${totalVideoCount} Video`
        : `${filteredRuns.length} / ${totalVideoCount} Video`;
    }

    updateSbBatchUI();
    el.sbPickerGrid.innerHTML = '';

    if (filteredRuns.length === 0) {
      el.sbPickerGrid.innerHTML = '<div style="color:var(--text-dim);padding:16px;grid-column:1/-1;text-align:center;">Filtreye uygun video bulunamadı.</div>';
      return;
    }

    // Kurgudaki sıra numaralarını haritala
    const timelineOrders = new Map();
    state.storyboardClips.forEach((c, idx) => {
      if (!timelineOrders.has(c.id)) timelineOrders.set(c.id, []);
      timelineOrders.get(c.id).push(`#${idx + 1}`);
    });

    filteredRuns.forEach(run => {
      const item = document.createElement('div');
      const isSelected = state.sbPickerSelectedIds.has(run.id);
      const orders = timelineOrders.get(run.id) || [];
      item.className = `sb-picker-item${isSelected ? ' is-selected' : ''}${orders.length > 0 ? ' in-timeline' : ''}`;

      const videoSrc = run.mp4_url || run.video_url;
      const durNum = Number(run.duration_s ?? run.duration_sec ?? ((run.frames || 209) / 24));
      const durStr = Number.isFinite(durNum) && durNum > 0 ? `${durNum.toFixed(1)}s` : '8.7s';
      const isPass = !run.gate_status || run.gate_status === 'KAPI GECTI';
      const gateLabel = isPass ? 'GEÇTİ' : 'RED';
      const firstFrameUrl = getVideoThumbUrl(videoSrc, run.pafta_url || '');
      const thumbHtml = `<img src="${firstFrameUrl}" alt="${escapeHtml(run.name || run.id)}" loading="lazy">`;

      item.innerHTML = `
        <div class="sb-picker-thumb">
          <input type="checkbox" class="sb-picker-check" ${isSelected ? 'checked' : ''} aria-label="Toplu seçim">
          <span class="sb-picker-gate-badge ${isPass ? 'pass' : 'red'}">${gateLabel}</span>
          ${orders.length > 0 ? `<span class="sb-picker-in-badge">✓ ${orders.join(', ')}</span>` : ''}
          <span class="sb-picker-dur-badge">${run.frames || 209}k • ${durStr}</span>
          ${thumbHtml}
        </div>
        <div class="sb-picker-info">
          <span class="sb-picker-title" title="${escapeHtml(run.name || run.id)}">${escapeHtml(run.name || run.id)}</span>
          <span class="sb-picker-prompt" title="${escapeHtml(run.prompt || '')}">${escapeHtml(run.prompt || 'İstem bilgisi yok.')}</span>
        </div>
        <div class="sb-picker-actions">
          <button type="button" class="sb-picker-btn">+ Kurguya Ekle</button>
        </div>
      `;

      const thumbWrap = item.querySelector('.sb-picker-thumb');
      attachHoverVideoPreview(thumbWrap, videoSrc);

      const checkbox = item.querySelector('.sb-picker-check');
      const toggleSelect = () => {
        if (state.sbPickerSelectedIds.has(run.id)) {
          state.sbPickerSelectedIds.delete(run.id);
        } else {
          state.sbPickerSelectedIds.add(run.id);
        }
        renderStoryboardPicker();
      };

      checkbox.addEventListener('click', (e) => {
        e.stopPropagation();
        toggleSelect();
      });

      item.addEventListener('click', (e) => {
        if (e.target.closest('button')) return;
        toggleSelect();
      });

      item.querySelector('.sb-picker-btn').addEventListener('click', (e) => {
        e.stopPropagation();
        addClipToStoryboard(buildClipFromRun(run));
      });

      el.sbPickerGrid.appendChild(item);
    });
  }

