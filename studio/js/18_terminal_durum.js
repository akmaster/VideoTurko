// VideoTurko Studio — 14. Günlük ve sistem durumu
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 14. TERMINAL & STATUS
  // =========================================================================
  function initTerminalTools() {
    el.btnClearLog.addEventListener('click', () => {
      el.logOutput.textContent = '';
      state.rawLogLines = [];
      state.friendlyLogLines = [];
    });

    el.btnCopyLog.addEventListener('click', () => {
      navigator.clipboard.writeText(el.logOutput.textContent).then(() => {
        alert('Log panoya kopyalandı.');
      });
    });

    if (el.btnToggleTerminalHeight && el.logOutput) {
      el.btnToggleTerminalHeight.addEventListener('click', () => {
        const isExpanded = el.logOutput.classList.toggle('expanded');
        el.btnToggleTerminalHeight.classList.toggle('expanded', isExpanded);
        if (el.chkAutoScroll && el.chkAutoScroll.checked) {
          el.logOutput.scrollTop = el.logOutput.scrollHeight;
        }
      });
    }

    if (el.btnModeFriendly && el.btnModeRaw) {
      el.btnModeFriendly.addEventListener('click', () => {
        if (state.friendlyLogMode) return;
        state.friendlyLogMode = true;
        el.btnModeFriendly.classList.add('active');
        el.btnModeRaw.classList.remove('active');
        renderLogOutput();
      });

      el.btnModeRaw.addEventListener('click', () => {
        if (!state.friendlyLogMode) return;
        state.friendlyLogMode = false;
        el.btnModeRaw.classList.add('active');
        el.btnModeFriendly.classList.remove('active');
        renderLogOutput();
      });
    }
  }

  function renderLogOutput() {
    const lines = state.friendlyLogMode ? state.friendlyLogLines : state.rawLogLines;
    el.logOutput.textContent = lines.join('\n') + (lines.length > 0 ? '\n' : '');
    if (el.chkAutoScroll.checked) {
      el.logOutput.scrollTop = el.logOutput.scrollHeight;
    }
  }

  function humanizeLog(line) {
    if (!line) return null;
    const str = String(line).replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\r/g, '').trim();
    if (!str) return null;

    // 1. KURU Plan Line
    const mKuru = str.match(/KURU:\s*kare=(\d+)\s*iki_asama=(\w+)\s*tavan=([^\s]+)\s*cikti=(.+)/i);
    if (mKuru) {
      const frames = parseInt(mKuru[1], 10);
      const sec = (frames / 24).toFixed(1);
      const mode = mKuru[2].toLowerCase() === 'true' ? '2-Aşamalı Bellek Yalıtımlı' : '1-Aşamalı Hızlı';
      return `📋 [Plan Doğrulandı] ${frames} kare (~${sec}s) • ${mode} Mod • Zaman Tavanı: ${mKuru[3]}`;
    }

    // 2. KURU Info Line
    const mKuruInfo = str.match(/KURU bilgi:\s*cozunurluk=([^\s]+).*gpu_cc=([^\s]+).*gpu_vram=(\d+)\s*MiB.*f32=(\w+)/i);
    if (mKuruInfo) {
      const vramGb = Math.round(parseInt(mKuruInfo[3], 10) / 1024);
      const f32On = /^(true|evet|1|yes)$/i.test(mKuruInfo[4]);
      return `🎮 [Donanım Hazır] NVIDIA GPU (${vramGb} GB VRAM, CC ${mKuruInfo[2]}) • Çözünürlük: ${mKuruInfo[1]}${f32On ? ' • f32 cuBLAS açık' : ''}`;
    }

    // 3. Environment & Engine Launchers
    if (str.startsWith('ASAMA 1 ortam:')) {
      return `🛡️ [Aşama 1 Güvenlik] 14B DiT Modeli için VRAM Koruma Kalkanı devrede (64 MB QKV Dilimleme + Bellek Boşaltma)`;
    }
    if (str.startsWith('ASAMA 1 komut:')) {
      const displaySeed = (state.currentSeed !== null && state.currentSeed !== undefined && state.currentSeed !== -1)
        ? state.currentSeed
        : ((state.seed !== null && state.seed !== undefined && state.seed !== -1) ? state.seed : 'Rastgele');
      return `🚀 [Aşama 1 Motor] MiniMax H3 14B Flash difüzyon çıkarım motoru hazırlandı (6 Adım, 24 FPS, Seed: ${displaySeed})`;
    }
    if (str.startsWith('ASAMA 2 ortam:')) {
      return `🛡️ [Aşama 2 Güvenlik] VAE Çözümleme süreci için 256 MB VRAM güvenlik marjı ayrıldı`;
    }
    if (str.startsWith('ASAMA 2 komut:')) {
      return `🎬 [Aşama 2 Motor] Latent ➔ Video AVI dönüştürücü ve ses sentezleyici hazırlandı`;
    }

    // 4. Real Generation Start Line
    const mUret = str.match(/uret:\s*(\d+)\s*kare,\s*([^,]+),\s*(\d+)\s*asama/i);
    if (mUret) {
      const sec = (parseInt(mUret[1], 10) / 24).toFixed(1);
      return `🎬 [Üretim Başladı] ${mUret[1]} kare (~${sec}s) • Çözünürlük: ${mUret[2]} • ${mUret[3]} Aşamalı Süreç`;
    }

    // 5. Hardware & Format Infos
    if (str.includes('compute capability') && str.includes('f32')) {
      return `⚡ [GPU Ayarı] f32 cuBLAS hesaplama modu açık (compute capability 7.0+ kartlarda siyah video önlemi)`;
    }
    const mStandartDisi = str.match(/(\d+x\d+)\s*standart disi boyut/i);
    if (mStandartDisi) {
      return `📐 [Boyut] ${mStandartDisi[1]} standart dışı boyut uygulandı (32'nin katı kuralı geçerli)`;
    }

    // 6. Loading Model & Memory Lines
    const mMmap = str.match(/using mmap for '([^']+)'/i);
    if (mMmap) {
      const baseName = mMmap[1].split(/[\\/]/).pop();
      return `📦 [Model Bağlandı] ${baseName} belleğe bağlandı (mmap)`;
    }
    const mParamsMem = str.match(/total params memory size\s*=\s*([\d.]+)MB/i);
    if (mParamsMem) {
      const gb = (parseFloat(mParamsMem[1]) / 1024).toFixed(1);
      return `🧠 [Bellek Havuzu] Toplam model ağırlıkları: ~${gb} GB GPU/RAM havuzuna hazırlandı`;
    }
    if (str.includes('loading diffusion model') || str.includes('minimax_h3_fl2va')) {
      return `📦 [Model Hazırlığı] 14B HyperFlow Flash Difüzyon Modeli GPU belleğine yükleniyor...`;
    }
    if (str.includes('loading llm') || str.includes('qwen3vl_32b')) {
      return `📦 [Model Hazırlığı] Qwen3-VL 32B Dil & Görsel İşlemcisi hazırlandı`;
    }
    if (str.includes('loading vae') || str.includes('minimax_h3_sol_vae')) {
      return `📦 [Model Hazırlığı] SOL VAE Video Çözümleyici yüklendi`;
    }
    if (str.includes('loading audio VAE') || str.includes('audio_vae')) {
      return `🎵 [Ses Modeli] Audio VAE Ses Sentezleyici hazırlandı`;
    }

    // 7. Prompt & Conditioning
    const mToken = str.match(/split prompt.*to\s+(\d+)\s+tokens/i);
    if (mToken) return `📝 [İstem Hazırlandı] İstem metni ${mToken[1]} jetona (token) ayrıştırıldı`;
    const mCond = str.match(/get_learned_condition completed,\s*taking\s*([\d.]+)s/i);
    if (mCond) return `✨ [Koşullandırma] Metin koşullandırma tensörleri üretildi (${mCond[1]} saniye)`;
    const mGenVid = str.match(/generate_video\s+(\d+x\d+x\d+)/i);
    if (mGenVid) return `🎬 [Difüzyon Başladı] ${mGenVid[1]} tensör matrisi için 6 adımlı Euler çıkarımı devrede`;

    // 8. Diffusion Step Progress Bar (Step 1..4 or 1..6)
    const mStep = str.match(/(\d+)\/([46])\s*-\s*([\d.]+)s\/it(?:\s*-\s*ETA\s*([\d:]+))?/i);
    if (mStep) {
      const stepNum = mStep[1];
      const totSteps = parseInt(mStep[2], 10);
      const secPerIt = mStep[3];
      const eta = mStep[4] || 'hesaplanıyor';
      const pct = Math.round((parseInt(stepNum, 10) / totSteps) * 100);

      state.currentStepRate = `${secPerIt}s/adım`;
      if (el.hudEta && mStep[4]) el.hudEta.textContent = mStep[4];

      return `⏳ [Difüzyon İlerlemesi] Adım ${stepNum} / ${totSteps} tamamlandı (%${pct}) • Hız: ${secPerIt}s/adım • Kalan Süre: ~${eta}`;
    }

    // 9. Layer & Segment Execution Milestones (Live 2nd Bar - Zero Terminal Spam)
    const mSeg = str.match(/executing segment\s+(\d+)\/(\d+)(?::\s*([^\s-]+))?/i);
    if (mSeg) {
      const cur = parseInt(mSeg[1], 10);
      const tot = parseInt(mSeg[2], 10);
      const rawBlock = mSeg[3] ? mSeg[3].replace('minimax_h3.', '') : '';
      state.currentSegment = cur;
      state.totalSegments = tot;
      state.currentBlockName = rawBlock;

      const stepPct = tot > 0 ? Math.min(100, Math.round((cur / tot) * 100)) : 0;
      if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = `${stepPct}%`;
      if (el.hudStepProgressLabel) el.hudStepProgressLabel.textContent = `${stepPct}% (blok ${cur}/${tot}${rawBlock ? ` • ${rawBlock}` : ''})`;

      // Modern Sade Görünüm: Log satırı basılmaz, 2. bar üzerinde akıcı şekilde gösterilir
      return null;
    }

    // 10. Latent Save & Stage 2 Milestones
    if (str.includes('save result latent') || str.includes('video_latent.bin')) {
      return `💾 [Aşama 1 Tamamlandı] Latent tensör diske yazıldı (video_latent.bin) • Aşama 2 VAE çözümlemesine geçiliyor...`;
    }
    if (str.includes('asama 2') || str.includes('minimax_h3_sol_vae') || str.includes('decoding first stage')) {
      return `🎨 [Aşama 2 Başladı] VAE Video Çözümleyici devrede (Latent tensörler RGB karelere ve sese dönüştürülüyor)`;
    }
    if (str.includes('computing vae decode graph completed') || str.includes('decode_first_stage completed')) {
      return `✨ [Aşama 2 Tamamlandı] VAE video çözümlemesi başarıyla bitti!`;
    }
    if (str.includes('save result video to')) {
      return `💾 [Kayıt Tamamlandı] Video diske başarıyla yazıldı: video.avi`;
    }
    if (str.includes('ses akisi var') || str.includes('pcm_s16le')) {
      return `🎵 [Ses Doğrulandı] 24 kHz PCM ses akışı videoya başarıyla gömüldü`;
    }

    // 11. Quality Gate and Completion
    const mGate = str.match(/KAPI (GECTI|RED):\s*kare=(\d+)\s*gurultu=([\d.]+)\s*orta_akis=([\d.]+)/i);
    if (mGate) {
      const status = mGate[1];
      const frames = mGate[2];
      const noise = mGate[3];
      const flow = mGate[4];
      if (status === 'GECTI') {
        return `✅ [Kalite Kapısı GEÇTİ] ${frames} kare doğrulandı • Gürültü: ${noise} (<= 1.5) • Akış: ${flow} (> 0.05)`;
      } else {
        return `⚠️ [Kalite Kapısı RED] ${frames} kare • Gürültü: ${noise} • Akış: ${flow}`;
      }
    }
    if (str.includes('KAPI GECTI')) {
      return `✅ [Kalite Kapısı] Video kalite testlerinden başarıyla geçti (KAPI GECTI)!`;
    }
    if (str.includes('KAPI RED')) {
      return `⚠️ [Kalite Uyarısı] Video kalite kapısı eşiğini karşılayamadı (KAPI RED)`;
    }
    const mTamam = str.match(/TAMAM\s+(\d+):/i);
    if (mTamam) {
      return `🎉 [Başarılı] Video üretimi ${mTamam[1]} saniyede tamamlandı!`;
    }
    if (str.startsWith('TAMAM')) {
      return `🎉 [Başarılı] Video üretimi ve kalite doğrulaması tamamlandı!`;
    }
    if (str.includes('[VT-E-')) {
      return `❌ [Hata] ${str}`;
    }
    if (str.includes('[VT-W-')) {
      return `⚠️ [Uyarı] ${str}`;
    }

    // 12. Z-Image-Turbo Photo Mode Milestones
    if (str.includes('z_image_turbo') || str.includes('Z-Image')) {
      return `💎 [Z-Image-Turbo] Q8_0 GGUF difüzyon motoru hazırlandı`;
    }
    if (str.includes('Qwen3-4B')) {
      return `📝 [Z-Image Dil Modeli] Qwen3-4B-Instruct metin kodlayıcısı belleğe bağlandı`;
    }
    if (str.includes('decoding 1 latents') || str.includes('latent 1 decoded') || str.includes('ae.safetensors')) {
      return `🎨 [Görsel Çözümleme] VAE çözücü tensörleri tam çözünürlüklü fotoğrafa dönüştürüyor...`;
    }
    if (str.includes('save result image') || str.includes('1/1 images saved') || str.includes('generate_image completed')) {
      const mSec = str.match(/completed in ([\d.]+)s/);
      const timeStr = mSec ? ` (${mSec[1]} saniyede)` : '';
      return `🎉 [Fotoğraf Hazır] Fotogerçekçi görsel üretimi başarıyla tamamlandı${timeStr}!`;
    }

    // 9. Skip internal C++ memory/parameter debug dumps in friendly mode
    if (
      str.startsWith('[V]') ||
      str.startsWith('[D]') ||
      str.includes('SDCliParams') ||
      str.includes('SDContextParams') ||
      str.includes('model manager') ||
      str.includes('graph cut cache') ||
      str.includes('ggml:') ||
      (str.includes('loading') && str.includes('tensors')) ||
      str.includes('n_threads:') ||
      str.includes('sample_params:')
    ) {
      return null;
    }

    return str;
  }

  function appendLog(msg, type = 'info') {
    if (!msg) return;

    const items = Array.isArray(msg) ? msg : [msg];
    if (items.length === 0) return;

    const now = new Date().toTimeString().split(' ')[0];
    let addedFriendlyText = '';
    let addedRawText = '';

    for (const item of items) {
      if (!item) continue;
      const str = String(item).replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\r/g, '').trim();
      if (!str) continue;

      const rawLine = type === 'raw' ? str : `[${now}] ${str}`;
      state.rawLogLines.push(rawLine);
      addedRawText += rawLine + '\n';

      const friendly = humanizeLog(str);
      if (friendly) {
        const friendlyLine = (friendly.startsWith('[') || friendly.includes('[')) && !friendly.startsWith(`[${now}]`)
          ? `[${now}] ${friendly}`
          : friendly;
        state.friendlyLogLines.push(friendlyLine);
        addedFriendlyText += friendlyLine + '\n';
      }
    }

    // Rolling Buffer: RAM'in sınırsız şişmesini önle (Maksimum 2000 satır)
    if (state.rawLogLines.length > MAX_LOG_HISTORY + 500) {
      state.rawLogLines = state.rawLogLines.slice(-MAX_LOG_HISTORY);
    }
    if (state.friendlyLogLines.length > MAX_LOG_HISTORY + 500) {
      state.friendlyLogLines = state.friendlyLogLines.slice(-MAX_LOG_HISTORY);
    }

    // Toplu (Batch) DOM Güncellemesi - Reflow ve CPU/RAM baskısını önler
    if (state.friendlyLogMode && addedFriendlyText) {
      el.logOutput.textContent += addedFriendlyText;
      if (el.chkAutoScroll && el.chkAutoScroll.checked) {
        el.logOutput.scrollTop = el.logOutput.scrollHeight;
      }
    } else if (!state.friendlyLogMode && addedRawText) {
      el.logOutput.textContent += addedRawText;
      if (el.chkAutoScroll && el.chkAutoScroll.checked) {
        el.logOutput.scrollTop = el.logOutput.scrollHeight;
      }
    }
  }

  // Frame caps from /api/status max_frames (same thresholds the server enforces).
  function applyStatusCaps(data) {
    const mf = data && data.max_frames;
    if (!mf) return;
    const vram = (data.gpu && (data.gpu.vram_total_mb || data.gpu.vram_total)) || 0;
    const caps = {
      t2v: parseInt(mf.default, 10) || 209,
      init: parseInt(mf.init_img, 10) || 192,
      // server: end_img cap is 175 below 8192 MiB, 192 from 8192 MiB (studio/server.py end_img check)
      end: parseInt(mf.end_img, 10) || (vram >= 8192 ? (parseInt(mf.end_img_large_gpu, 10) || 192) : (parseInt(mf.end_img_small_gpu, 10) || 175))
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
    el.gateWarningBox.style.display = (usesGate && notReady) ? 'block' : 'none';
    if (notReady && el.gateWarningText) {
      const msg = String(d.gate_message || 'Python 3, opencv-python ve numpy bulunamadı').trim().replace(/[.!]?$/, '.');
      el.gateWarningText.textContent = `${msg} Bu durumda üretim GPU işinden önce çıkış 6 ile durur ve video yapılmaz. Kurulum: py -3 -m pip install opencv-python numpy`;
    }
  }

  async function fetchStatus() {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.statusData = data;

      el.serverConnBadge.textContent = 'Çevrimiçi';
      el.serverConnBadge.title = 'Sunucu: 127.0.0.1';
      el.serverConnBadge.dataset.state = 'online';

      if (data.gpu) {
        const used = data.gpu.vram_used_mb || 0;
        const total = data.gpu.vram_total_mb || 4096;
        const util = data.gpu.util_gpu_pct;
        el.gpuName.textContent = `${data.gpu.name || 'NVIDIA GPU'}${util !== undefined && util !== null ? ` • %${util}` : ''}`;
        el.gpuVram.textContent = `${used} / ${total} MB`;
        const pct = Math.round((used / total) * 100);
        el.vramMiniBar.style.width = `${pct}%`;
      }

      applyStatusCaps(data);
      applyPhotoEngineStatus(data);
      applyProfilesStatus(data);
      updateGateWarning();

      // Live Telemetry (CPU, GPU, RAM, VRAM)
      if (data.telemetry) {
        applyTelemetry(data.telemetry);
      }

      if (data.engine_ready && data.models_ready) {
        el.systemStateBadge.textContent = 'Motor Hazır';
        el.systemStateBadge.className = 'badge badge-success';
      } else {
        el.systemStateBadge.textContent = 'Hazırlanıyor';
        el.systemStateBadge.className = 'badge badge-info';
      }

      // Reconnect if a job is actively running on backend
      if (data.active_job && !state.isGenerating) {
        state.activeJobId = data.active_job.job_id;
        state.isGenerating = true;
        el.btnGenerate.disabled = true;
        el.btnCancel.disabled = false;
        el.genSpinner.style.display = 'inline-block';
        el.genIcon.style.display = 'none';
        el.btnGenerateText.textContent = 'Üretiliyor...';
        el.hudBanner.classList.add('running');
        el.hudStatePill.className = 'hud-state-pill running';
        el.hudStatePill.textContent = 'Üretim Sürüyor';
        state.logOffset = 0;
        startPolling(state.activeJobId);
      }
    } catch (err) {
      el.serverConnBadge.textContent = 'Bağlantı bekleniyor';
      el.serverConnBadge.dataset.state = 'waiting';
    }
  }

