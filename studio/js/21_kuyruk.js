// VideoTurko Studio — 15.5. Üretim kuyruğu
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  // --- 2. Queue Manager System ---
  async function fetchQueue() {
    try {
      const res = await fetch('/api/queue');
      if (!res.ok) return;
      const data = await res.json();
      if (data.success && Array.isArray(data.queue)) {
        state.queue = data.queue;
        renderQueue();

        // Automatic Queue Follow / Transition:
        // If frontend is not actively generating, but backend has started a queued item
        if (!state.isGenerating) {
          const runningItem = state.queue.find(q => q.status === 'running' && q.job_id);
          if (runningItem) {
            state.isGenerating = true;
            state.activeJobId = runningItem.job_id;
            state.frames = runningItem.frames || state.frames;
            state.mode = runningItem.mode || 'video';
            el.btnGenerate.disabled = true;
            el.btnCancel.disabled = false;
            el.genSpinner.style.display = 'inline-block';
            el.genIcon.style.display = 'none';
            el.btnGenerateText.textContent = 'Üretiliyor...';
            el.hudBanner.classList.add('running');
            appendLog(`[Kuyruk Otomatik İlerleme] Sıradaki görev başlatıldı (ID: ${runningItem.job_id}, ${runningItem.frames} kare). Takip ediliyor...`, 'info');
            showFloatingToast('Kuyruktaki Görev Başladı', `Sıradaki iş devralındı (${runningItem.frames} kare).`, 'info', 4000);
            startPolling(runningItem.job_id);
          }
        }
      }
    } catch (e) {
      // Quiet poll error
    }
  }

  function renderQueue() {
    const count = state.queue.filter(q => q.status === 'pending' || q.status === 'running').length;
    if (el.queueCountBadge) el.queueCountBadge.textContent = count;
    if (el.drawerQueueBadge) el.drawerQueueBadge.textContent = `${count} Görev`;

    if (!el.queueItemsList) return;
    if (state.queue.length === 0) {
      el.queueItemsList.innerHTML = '<div class="queue-empty-state">Kuyrukta bekleyen görev yok.</div>';
      return;
    }

    el.queueItemsList.innerHTML = '';
    state.queue.forEach(item => {
      const card = document.createElement('div');
      card.className = 'queue-item-card';
      const statusClass = `q-tag-${item.status || 'pending'}`;
      const statusLabel = {
        pending: 'Bekliyor',
        running: 'Üretiliyor',
        completed: 'Tamamlandı',
        failed: 'Hata'
      }[item.status] || item.status;

      card.innerHTML = `
        <div class="q-card-top">
          <span class="${statusClass}">${statusLabel}</span>
          <span class="q-card-meta">${item.frames}k • ${item.width}x${item.height} • Tohum: ${item.seed}</span>
        </div>
        <div class="q-card-prompt">${escapeHtml(item.prompt)}</div>
        <div class="q-card-actions">
          <span class="q-card-meta">${item.created_at ? item.created_at.slice(11, 19) : ''}</span>
          ${item.status === 'pending' ? `<button type="button" class="btn-tool btn-tool-danger btn-q-remove" data-qid="${item.queue_id}">Kaldır</button>` : ''}
        </div>
      `;
      el.queueItemsList.appendChild(card);
    });

    el.queueItemsList.querySelectorAll('.btn-q-remove').forEach(btn => {
      btn.addEventListener('click', async () => {
        const qid = btn.dataset.qid;
        try {
          await fetch('/api/queue/remove', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ queue_id: qid })
          });
          fetchQueue();
        } catch (e) {}
      });
    });
  }

  function initQueue() {
    if (el.btnToggleQueueDrawer) {
      el.btnToggleQueueDrawer.addEventListener('click', () => {
        const isHidden = el.queueDrawer.style.display === 'none';
        el.queueDrawer.style.display = isHidden ? 'flex' : 'none';
        if (isHidden) fetchQueue();
      });
    }

    const btnCancelAll = document.getElementById('btnCancelAllJobs');
    if (btnCancelAll) {
      btnCancelAll.addEventListener('click', async () => {
        if (btnCancelAll.disabled) return;
        const origHtml = btnCancelAll.innerHTML;
        btnCancelAll.disabled = true;
        btnCancelAll.textContent = '⏳ İptal ediliyor...';
        try {
          const resp = await fetch('/api/cancel_all', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
          const data = await resp.json().catch(() => ({}));
          if (!resp.ok || !data.success) throw new Error(data.error || 'İptal isteği başarısız');
          showFloatingToast('🛑 İşlemler Durduruldu', data.message || 'Tüm işlemler iptal edildi.', 'info', 4500);
          if (typeof fetchQueue === 'function') fetchQueue();
        } catch (err) {
          showFloatingToast('İptal Hatası', err.message || 'İşlemler durdurulamadı.', 'error', 4500);
        } finally {
          btnCancelAll.disabled = false;
          btnCancelAll.innerHTML = origHtml;
        }
      });
    }

    if (el.btnCloseQueueDrawer) {
      el.btnCloseQueueDrawer.addEventListener('click', () => {
        el.queueDrawer.style.display = 'none';
      });
    }

    if (el.btnClearQueue) {
      el.btnClearQueue.addEventListener('click', async () => {
        if (!confirm('Çalışmayan tüm kuyruk görevlerini temizlemek istiyor musunuz?')) return;
        try {
          await fetch('/api/queue/clear', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
          });
          fetchQueue();
          appendLog('[Kuyruk] Kuyruk temizlendi.', 'info');
        } catch (e) {}
      });
    }

    if (el.btnAddToQueue) {
      el.btnAddToQueue.addEventListener('click', async () => {
        const prompt = el.promptInput.value.trim();
        if (!prompt) {
          alert('Lütfen bir istem (prompt) yazın.');
          return;
        }
        if (!validateResolution()) {
          alert('Seçilen çözünürlük 32\'nin katı olmalı ve en az 640x384 piksel alanı sağlamalıdır.');
          return;
        }
        const built = buildJobFields();
        if (built.error) {
          alert(built.error);
          return;
        }
        // Same fields as /api/generate (without dry_run). init_img/end_img are only sent when they are used.
        const payload = Object.assign({
          prompt: prompt,
          seed: getSeedForRequest(),
          init_img: '',
          end_img: ''
        }, built.fields);
        if (payload.mode === 'photo' && payload.strength === undefined) payload.strength = state.strength !== undefined ? state.strength : 0.60;
        try {
          const res = await fetch('/api/queue/add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (data.success) {
            appendLog(`[Kuyruğa Eklendi] Görev sıraya alındı (${payload.frames} kare). Arka planda sırası gelince otomatik üretilecektir.`, 'success');
            fetchQueue();
            el.queueDrawer.style.display = 'flex';
          } else {
            alert(data.error || 'Kuyruğa eklenemedi');
          }
        } catch (err) {
          alert(`Hata: ${err.message}`);
        }
      });
    }
  }
