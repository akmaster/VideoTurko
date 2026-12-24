// VideoTurko Studio: 15.5. Üretim kuyruğu
// Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  const KUYRUK_DURUMU = { pending: 'sirada', running: 'cekiliyor', completed: 'hazir', failed: 'hata' };
  const KUYRUK_ADI = { pending: 'Sırada', running: 'Üretiliyor', completed: 'Hazır', failed: 'Üretilemedi' };

  async function fetchQueue() {
    try {
      const res = await fetch('/api/queue');
      if (!res.ok) return;
      const data = await res.json();
      if (!data.success || !Array.isArray(data.queue)) return;
      state.queue = data.queue;
      renderQueue();

      // Sunucu sıradaki işi başlattıysa görüntü alanı onu izler; soldaki ayarlar değişmez
      const suren = !state.isGenerating && state.queue.find(q => q.status === 'running' && q.job_id);
      if (suren) uretimiIzle({ job_id: suren.job_id });
    } catch (e) {
      // Quiet poll error
    }
  }

  function kuyrukSuruyor() {
    return state.queue.some(q => q.status === 'pending' || q.status === 'running');
  }

  function kuyruktaBekleyen() {
    return state.queue.filter(q => q.status === 'pending').length;
  }

  function renderQueue() {
    const sayi = state.queue.filter(q => q.status === 'pending' || q.status === 'running').length;
    if (el.queueCountBadge) {
      el.queueCountBadge.textContent = sayi;
      el.queueCountBadge.hidden = !sayi;
    }
    if (el.btnToggleQueueDrawer) el.btnToggleQueueDrawer.title = sayi ? `${sayi} iş sırada.` : '';
    if (el.drawerQueueBadge) el.drawerQueueBadge.textContent = sayi ? `${sayi} iş` : '';
    if (el.btnClearQueue) el.btnClearQueue.hidden = !state.queue.some(q => q.status !== 'running');

    if (!el.queueItemsList) return;
    if (!state.queue.length) {
      el.queueItemsList.innerHTML = '<p class="bos">Kuyruk boş. Üret alanında Kuyruğa ekle ile iş sıralayabilirsiniz.</p>';
      return;
    }
    el.queueItemsList.innerHTML = state.queue.map((q, i) => {
      const foto = q.mode === 'photo';
      const olcu = [foto ? 'Fotoğraf' : (q.frames ? vtSureKare(q.frames) : ''), q.width ? `${q.width}x${q.height}` : '', KUYRUK_ADI[q.status] || ''].filter(Boolean).join(', ');
      return `
        <div class="satir kuyruk-satiri">
          ${vtPlaka(i + 1, KUYRUK_DURUMU[q.status] || 'sirada')}
          <span class="satir-govde">
            <span class="satir-ad" title="${escapeHtml(q.prompt)}">${escapeHtml(q.prompt)}</span>
            <span class="satir-bilgi">${escapeHtml(olcu)}</span>
          </span>
          ${q.status === 'pending' ? `<button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-kuyruktan="${escapeHtml(q.queue_id)}" aria-label="Kuyruktan çıkar" title="Kuyruktan çıkar">${ikon('kapat')}</button>` : ''}
        </div>`;
    }).join('');
  }

  function kuyrukCekmecesi(acik) {
    if (!el.queueDrawer) return;
    el.queueDrawer.style.display = acik ? 'flex' : 'none';
    if (el.btnToggleQueueDrawer && el.btnToggleQueueDrawer.setAttribute) el.btnToggleQueueDrawer.setAttribute('aria-expanded', String(!!acik));
    if (acik) fetchQueue();
  }

  function kuyrukIstegi(yol, govde = {}) {
    return fetch(yol, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) })
      .then(r => r.json().catch(() => ({})).then(data => {
        if (!r.ok || data.success === false) throw new Error(data.error || `HTTP ${r.status}`);
        return data;
      }));
  }

  async function hepsiniDurdur() {
    const bekleyen = kuyruktaBekleyen();
    const onay = await vtOnay({
      baslik: 'Hepsi durdurulsun mu?',
      metin: `Süren üretim yarım kalır${bekleyen ? `, sıradaki ${bekleyen} iş kuyruktan çıkar` : ''}. Hazır videolar durur.`,
      onayMetni: 'Hepsini durdur',
      vazgecMetni: 'Devam etsin',
      yikici: true,
    });
    if (!onay) return;
    try {
      await kuyrukIstegi('/api/cancel_all');
      vtBildir('Bütün işler durduruldu.');
      fetchQueue();
    } catch (err) {
      appendLog(`Durdurma isteği gönderilemedi: ${err.message}`, 'error');
      vtBildir('İşler durdurulamadı. Birkaç saniye sonra yeniden deneyin.', 'dikkat');
    }
  }

  // Hepsini durdur yalnız süren ya da sıradaki iş varken görünür
  function hepsiniDurdurGoster() {
    if (!el.btnCancelAllJobs) return;
    el.btnCancelAllJobs.hidden = !(state.isGenerating || state.isFilmGenerating || vtEtkinDurum() || kuyrukSuruyor());
  }

  async function kuyrugaEkle() {
    const fields = uretimiDenetle();
    if (!fields) return;
    try {
      await kuyrukIstegi('/api/queue/add', istekGovdesi(fields));
      kuyrukCekmecesi(true);
      if (!state.isGenerating) setTimeout(fetchQueue, 1200);       // boştaysa sunucu işi hemen başlatır
    } catch (err) {
      vtBildir(`Kuyruğa eklenemedi. ${/^HTTP|fetch/.test(err.message) ? 'Yeniden deneyin.' : vtEmojisiz(err.message)}`, 'dikkat');
    }
  }

  function initQueue() {
    if (el.btnToggleQueueDrawer) {
      el.btnToggleQueueDrawer.addEventListener('click', () => kuyrukCekmecesi(el.queueDrawer.style.display === 'none'));
    }
    if (el.btnCloseQueueDrawer) {
      el.btnCloseQueueDrawer.addEventListener('click', () => { kuyrukCekmecesi(false); el.btnToggleQueueDrawer.focus(); });
    }
    if (el.queueDrawer) {
      el.queueDrawer.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') { kuyrukCekmecesi(false); el.btnToggleQueueDrawer.focus(); }
      });
    }
    if (el.queueItemsList) {
      el.queueItemsList.addEventListener('click', async (e) => {
        const dugme = e.target.closest('[data-kuyruktan]');
        if (!dugme) return;
        dugme.disabled = true;
        try {
          await kuyrukIstegi('/api/queue/remove', { queue_id: dugme.dataset.kuyruktan });
        } catch (err) {
          vtBildir('İş kuyruktan çıkarılamadı. Yeniden deneyin.', 'dikkat');
        }
        fetchQueue();
      });
    }
    if (el.btnCancelAllJobs) el.btnCancelAllJobs.addEventListener('click', hepsiniDurdur);
    const ayarlar = document.getElementById('btnAyarlar');
    if (ayarlar) ayarlar.addEventListener('click', hepsiniDurdurGoster);
    if (el.btnClearQueue) {
      el.btnClearQueue.addEventListener('click', async () => {
        const n = kuyruktaBekleyen();
        if (n && !await vtOnay({
          baslik: 'Kuyruk temizlensin mi?',
          metin: `Sıradaki ${n} iş kuyruktan çıkar. Süren iş devam eder.`,
          onayMetni: 'Kuyruğu temizle',
          yikici: true,
        })) return;
        try {
          await kuyrukIstegi('/api/queue/clear');
        } catch (err) {
          vtBildir('Kuyruk temizlenemedi. Yeniden deneyin.', 'dikkat');
        }
        fetchQueue();
      });
    }
    if (el.btnAddToQueue) el.btnAddToQueue.addEventListener('click', kuyrugaEkle);
  }
