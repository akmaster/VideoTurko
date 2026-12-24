// VideoTurko Studio: 14. Günlük ve sistem durumu
// Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 14.1 GÜNLÜK
  // =========================================================================
  function initTerminalTools() {
    el.btnClearLog.addEventListener('click', () => gunluguBosalt(state.logOffset));

    el.btnCopyLog.addEventListener('click', () => {
      navigator.clipboard.writeText(el.logOutput.textContent)
        .then(() => vtBildir('Günlük kopyalandı.', 'hazir'))
        .catch(() => vtBildir('Günlük kopyalanamadı. Metni seçip Ctrl+C ile kopyalayın.', 'dikkat'));
    });

    if (el.btnToggleTerminalHeight && el.logOutput) {
      el.btnToggleTerminalHeight.addEventListener('click', () => {
        const buyuk = el.logOutput.classList.toggle('expanded');
        el.btnToggleTerminalHeight.setAttribute('aria-pressed', String(buyuk));
        if (el.chkAutoScroll && el.chkAutoScroll.checked) el.logOutput.scrollTop = el.logOutput.scrollHeight;
      });
    }

    const kip = (ozet) => {
      if (state.friendlyLogMode === ozet) return;
      state.friendlyLogMode = ozet;
      el.btnModeFriendly.classList.toggle('active', ozet);
      el.btnModeRaw.classList.toggle('active', !ozet);
      renderLogOutput();
    };
    if (el.btnModeFriendly && el.btnModeRaw) {
      el.btnModeFriendly.addEventListener('click', () => kip(true));
      el.btnModeRaw.addEventListener('click', () => kip(false));
    }
  }

  // Yeni işin günlüğü boş başlar: hata cümlesi (goruntuHataMetni) önceki işin satırlarından seçilmesin
  function gunluguBosalt(kalinan = 0) {
    Object.assign(state, { logOffset: kalinan, rawLogLines: [], friendlyLogLines: [], sonOzet: '' });
    el.logOutput.textContent = '';
    gunlukSonSatirYaz('');
  }

  function renderLogOutput() {
    const lines = state.friendlyLogMode ? state.friendlyLogLines : state.rawLogLines;
    el.logOutput.textContent = lines.join('\n') + (lines.length > 0 ? '\n' : '');
    if (el.chkAutoScroll.checked) el.logOutput.scrollTop = el.logOutput.scrollHeight;
  }

  // Motorun satırı -> "Özet" görünümündeki cümle. Tanınmayan motor satırı null döner ve yalnız "Tümü"nde kalır.
  // Sıra önemlidir: ilk uyan kural geçerlidir.
  const GUNLUK_KURALLARI = [
    [/KURU:\s*kare=(\d+)/i, m => `Plan: ${m[1]} kare, ${state.width}x${state.height}`],
    [/uret:\s*(\d+)\s*kare,\s*([^,]+),/i, m => `Plan: ${m[1]} kare, ${m[2].trim()}`],
    [/\[VT-E-([A-Z]+)\]\s*(.*)/, m => `Hata: ${vtMotorHatasi(`VT-E-${m[1]}`)}`],
    [/\[VT-W-[A-Z-]+\]\s*(.*)/, m => `Uyarı: ${m[1]}`],
    [/loading (diffusion model|llm|vae|audio vae)|z_image_turbo|Qwen3-4B/i, () => 'Modeller yükleniyor'],
    [/get_learned_condition completed,\s*taking\s*([\d.]+)s/i, m => `İstem işlendi, ${vtSayac(parseFloat(m[1]))}`],
    [/(\d+)\/(\d+)\s*-\s*[\d.]+(?:s\/it|it\/s)(?:\s*-\s*ETA\s*([\d:]+))?/i, m => `Adım ${m[1]}/${m[2]}${gunlukKalan(m[3])}`],
    [/decoding (first stage|1 latents)|save result latent|asama 2 komut/i, () => (vtCekim && vtCekim.foto ? 'Fotoğraf yazılıyor' : 'Video ve ses yazılıyor')],
    [/save result video to/i, () => 'Video kaydedildi'],
    [/save result image|1\/1 images saved/i, () => 'Fotoğraf kaydedildi'],
    [/KAPI (GECTI|RED):\s*kare=(\d+)\s*gurultu=([\d.]+)\s*orta_akis=([\d.]+)/i, m => gunlukDenetim(m)],
    [/TAMAM\s+(\d+):/i, m => `Hazır, ${vtSayac(parseInt(m[1], 10))} sürdü`],
  ];

  function gunlukKalan(eta) {
    if (!eta) return '';
    const sn = eta.split(':').reduce((t, p) => t * 60 + parseInt(p, 10), 0);
    return sn > 0 ? `, ${vtSayac(sn)} kaldı` : '';
  }

  function gunlukDenetim([, sonuc, , gurultu, hareket]) {
    if (sonuc.toUpperCase() === 'GECTI') return 'Görüntü denetiminden geçti';
    const neden = parseFloat(gurultu) > 1.5 ? `gürültü ${vtSayi(gurultu, 2)} (sınır 1,5)` : `hareket ${vtSayi(hareket, 2)} (en az 0,05)`;
    return `Görüntü denetiminden geçmedi: ${neden}`;
  }

  function humanizeLog(line, motordan = true) {
    const str = String(line || '').replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\r/g, '').trim();
    if (!str) return null;
    for (const [kalip, yaz] of GUNLUK_KURALLARI) {
      const m = str.match(kalip);
      if (m) return yaz(m);
    }
    if (motordan) return null;
    // Arayüzün kendi satırı: eski "[Etiket]" öneki ve simgeler görünmez
    return vtEmojisiz(str.replace(/^\[[^\]]{1,40}\]\s*/, '')) || null;
  }

  function gunlukSonSatirYaz(metin) {
    const yer = document.getElementById('gunlukSonSatir');
    if (yer) yer.textContent = metin;
  }

  // type: 'raw' motorun satırı; diğerleri arayüzün kendi cümlesi
  function appendLog(msg, type = 'info') {
    const items = (Array.isArray(msg) ? msg : [msg]).filter(Boolean);
    if (!items.length) return;

    const now = new Date().toTimeString().split(' ')[0];
    const ozetler = [];
    const hamlar = [];
    for (const item of items) {
      const str = String(item).replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\r/g, '').trim();
      if (!str) continue;
      hamlar.push(type === 'raw' ? str : `${now}  ${str}`);
      const ozet = humanizeLog(str, type === 'raw');
      if (ozet && ozet !== state.sonOzet) {
        state.sonOzet = ozet;
        ozetler.push(`${now}  ${ozet}`);
      }
    }
    state.rawLogLines.push(...hamlar);
    state.friendlyLogLines.push(...ozetler);
    if (state.rawLogLines.length > MAX_LOG_HISTORY + 500) state.rawLogLines = state.rawLogLines.slice(-MAX_LOG_HISTORY);
    if (state.friendlyLogLines.length > MAX_LOG_HISTORY + 500) state.friendlyLogLines = state.friendlyLogLines.slice(-MAX_LOG_HISTORY);

    const eklenen = state.friendlyLogMode ? ozetler : hamlar;
    if (eklenen.length) {
      el.logOutput.textContent += eklenen.join('\n') + '\n';
      if (el.chkAutoScroll && el.chkAutoScroll.checked) el.logOutput.scrollTop = el.logOutput.scrollHeight;
    }
    if (ozetler.length) gunlukSonSatirYaz(state.sonOzet);
  }

  // =========================================================================
  // 14.2 SINIRLAR VE ÖN UYARILAR
  // =========================================================================
  // Frame caps from /api/status max_frames (same thresholds the server enforces).
  function applyStatusCaps(data) {
    const mf = data && data.max_frames;
    if (!mf) return;
    const caps = {
      t2v: parseInt(mf.default, 10) || 209,
      init: parseInt(mf.init_img, 10) || 192,
      end: parseInt(mf.end_img, 10) || 175
    };
    const changed = JSON.stringify(caps) !== JSON.stringify(state.frameCaps);
    state.frameCaps = caps;
    state.hardwareMaxFrames = caps.t2v;
    if (changed && state.mode !== 'photo') {
      if (state.frames > getMaxAllowedFrames()) {
        setFrameIndex(FRAME_SEQUENCE.indexOf(state.frames));
      }
      updateFlfCap();
    }
  }

  // Exit 6 warning: the quality gate cannot run (Python / OpenCV / NumPy missing).
  function updateGateWarning() {
    if (!el.gateWarningBox) return;
    const d = state.statusData;
    const usesGate = state.mode !== 'photo' || state.photoEngine === 'minimax_h3';
    const notReady = !!(d && d.gate_ready === false);
    el.gateWarningBox.style.display = (usesGate && notReady) ? 'flex' : 'none';
    if (notReady && el.gateWarningText) {
      el.gateWarningText.textContent = 'Görüntü denetimi çalışmıyor: Python, OpenCV ya da NumPy eksik. Kurulmadan video üretilmez.';
    }
  }

  // =========================================================================
  // 14.3 BİLGİSAYARIN DURUMU (Ayarlar menüsü ve üst şerit)
  // =========================================================================
  function kunyeSatiri(id, metin) {
    const dd = document.getElementById(id);
    if (!dd) return;
    dd.textContent = metin || '';
    const satir = dd.closest && dd.closest('dd');
    if (!satir) return;
    satir.hidden = !metin;
    if (satir.previousElementSibling) satir.previousElementSibling.hidden = !metin;
  }

  // Kart, bellek ve işlemci. Üretim sürerken /api/job yanıtındaki ölçümle de çağrılır.
  function applyTelemetry(t) {
    if (!t) return;
    if (t.gpu_vram_used_mb !== undefined) {
      state.lastVramMb = t.gpu_vram_used_mb;
      const toplam = t.gpu_vram_total_mb || 0;
      kunyeSatiri('gpuVram', toplam ? `${vtSayi(t.gpu_vram_used_mb / 1024)} / ${vtSayi(toplam / 1024)} GB` : '');
      if (el.vramMiniBar && toplam) el.vramMiniBar.style.width = `${Math.min(100, Math.round(100 * t.gpu_vram_used_mb / toplam))}%`;
    }
    if (t.gpu_util_pct !== undefined) state.lastGpuPct = t.gpu_util_pct;
    if (t.gpu_name !== undefined) {
      const ad = String(t.gpu_name || '').replace(/^NVIDIA (GeForce )?/, '');
      kunyeSatiri('gpuName', ad ? `${ad}${t.gpu_util_pct !== undefined && t.gpu_util_pct !== null ? `, %${Math.round(t.gpu_util_pct)}` : ''}` : '');
    }
    if (t.ram_total_gb !== undefined) kunyeSatiri('ustRam', t.ram_total_gb > 0 ? `${vtSayi(t.ram_used_gb)} / ${vtSayi(t.ram_total_gb, 0)} GB` : '');
    if (t.cpu_pct !== undefined) kunyeSatiri('ustIslemci', t.ram_total_gb > 0 || t.cpu_pct > 0 ? `%${Math.round(t.cpu_pct)}` : '');
  }

  // Üst çubuğun altındaki tek uyarı şeridi; sorun kalmayınca kendiliğinden kapanır
  function ustSeritYaz(metin) {
    const serit = document.getElementById('ustSerit');
    if (!serit) return;
    if (serit.textContent !== metin) serit.textContent = metin;
    serit.hidden = !metin;
  }

  // Sunucuda sürmekte olan üretimi izlemeye başlar (sayfa yenilenince ve kuyruk ilerleyince).
  // Türü ve ölçüleri işin kendisinden gelir; soldaki ayarlar okunmaz, değiştirilmez.
  function uretimiIzle(is) {
    state.activeJobId = is.job_id;
    state.isGenerating = true;
    gunluguBosalt();
    uretimDugmeleri(true);
    goruntuBasladi(isBilgisi(is));
    startPolling(is.job_id);
  }

  let vtUlasilamadi = 0;

  async function fetchStatus() {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.statusData = data;
      vtUlasilamadi = 0;
      ustSeritYaz(data.engine_ready === false || data.models_ready === false ? vtMotorHatasi('VT-E-MOTOR') : '');

      applyStatusCaps(data);
      applyPhotoEngineStatus(data);
      applyProfilesStatus(data);
      updateGateWarning();
      applyTelemetry(data.telemetry);
      uretAyarDegisti();

      // external_run: kartı film, dizi ya da Studio dışında başlatılmış bir üretim kullanıyor; izlenecek iş yoktur
      const is = data.active_job && data.active_job.job_id;
      if (is && is !== 'external_run' && !state.isGenerating) {
        await fetchQueue();                    // kuyruktan başladıysa ölçüleri oradadır ve izlemeyi o başlatır
        if (!state.isGenerating) uretimiIzle(data.active_job);
      }
      // Karakter alanındaki iş (giydirme, fotoğraf, doldurma) başka sekmeden ya da dışarıdan başlatılmış olabilir; alan hiç açılmasa da görünür
      if (data.mesgul && data.mesgul.tur === 'kutuphane' && typeof kutupIsiSor === 'function' && !kutup.zaman) kutupIsiSor();
      vtDurum('dis', is === 'external_run'
        ? { metin: data.active_film_id ? 'Film üretiliyor' : 'Başka bir üretim sürüyor', alan: data.active_film_id ? 'film' : '', yedek: true }
        : null);
    } catch (err) {
      vtUlasilamadi += 1;
      if (vtUlasilamadi === 1) setTimeout(fetchStatus, 1500);
      else ustSeritYaz('Sunucuya ulaşılamıyor. Siyah pencere kapandıysa studio.cmd ile yeniden açın.');
    }
  }

  // =========================================================================
  // 14.4 NABIZ
  // =========================================================================
  // Sunucuya durum ve kuyruk sorulur; dışarıdan (yapay zekâ asistanı, başka sekme) başlatılan iş böyle görülür.
  // Kuyruk ilerlerken 4 sn'de bir, boşken seyrek, sekme arkadayken dakikada bir. Sekmeye dönünce hemen sorulur.
  const NABIZ_MS = 4000;
  let nabizNo = 0;

  function nabiz() {
    const no = nabizNo++;
    const arkada = !!document.hidden;
    const cekmece = !arkada && el.queueDrawer && el.queueDrawer.style.display !== 'none';
    // Üretim sürerken kart ölçümü /api/job yanıtında da gelir
    if (no % (arkada ? 15 : (state.isGenerating ? 4 : 2)) === 0) fetchStatus();
    if (cekmece || (kuyrukSuruyor() && !state.isGenerating) || no % (arkada ? 15 : 4) === 0) fetchQueue();
  }

  function initNabiz() {
    nabiz();
    setInterval(nabiz, NABIZ_MS);
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) return;
      nabizNo = 0;
      nabiz();
    });
  }
