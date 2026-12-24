// VideoTurko Studio: 12.5b. Değişim miktarı, oynatıcıdaki kareyi kullanma, MP4 hazırlama
  // =========================================================================
  // 12.5b.1 DEĞİŞİM MİKTARI (başlangıç görselinden ne kadar uzaklaşılacağı)
  // =========================================================================
  function initStrengthControls() {
    if (!el.strengthSlider) return;
    if (state.strength === undefined) state.strength = 0.60;
    el.strengthSlider.addEventListener('input', () => setStrengthValue(el.strengthSlider.value));
    const hazir = document.getElementById('strengthPills');
    if (hazir) {
      hazir.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-val]');
        if (btn) setStrengthValue(btn.dataset.val);
      });
    }
    const adim = document.getElementById('photoAdvSteps');
    if (adim) adim.addEventListener('input', () => setStrengthValue(state.strength));
    setStrengthValue(state.strength);
  }

  function setStrengthValue(val) {
    const n = parseFloat(val);
    const v = Math.max(0.25, Math.min(0.95, Number.isFinite(n) ? n : 0.60));
    state.strength = v;
    if (el.strengthSlider) {
      el.strengthSlider.value = v;
      if (el.strengthSlider.style.setProperty) el.strengthSlider.style.setProperty('--dolu', `${(v - 0.25) / 0.7 * 100}%`);
    }
    if (el.valStrengthBadge) {
      // Modelin gerçekten çalıştırdığı adım = adım sayısı x değişim miktarı
      const yazili = parseInt((document.getElementById('photoAdvSteps') || {}).value, 10);
      const toplam = yazili > 0 ? yazili : (PHOTO_ENGINE_STEPS[state.photoEngine] || 8);
      el.valStrengthBadge.textContent = vtSayi(v, 2);
      el.valStrengthBadge.title = `${toplam} adımın ${Math.floor(toplam * v)} tanesi görseli yeniden çizer.`;
    }
    if (el.strengthHint) {
      el.strengthHint.textContent = v < 0.5 ? 'Yüz ve kadraj aynı kalır.' : (v < 0.7 ? 'Kişi ve duruş kalır, kıyafet değişir.' : 'Yalnız ana hatlar kalır.');
    }
    const hazir = document.getElementById('strengthPills');
    if (hazir) {
      hazir.querySelectorAll('[data-val]').forEach(btn => {
        btn.classList.toggle('active', Math.abs(parseFloat(btn.dataset.val) - v) < 0.04);
      });
    }
    savePersistedInputs();
  }

  // =========================================================================
  // 12.5b.2 OYNATICIDAN VE FOTOĞRAFTAN KARE ALMA
  // =========================================================================
  function initChainingAndSnapshot() {
    const tikla = (dugme, is) => { if (dugme) dugme.addEventListener('click', is); };
    tikla(el.btnChainLastFrame, chainLastFrame);
    tikla(el.btnCaptureSnapshot, capturePlayerSnapshot);
    tikla(el.btnUsePhotoAsVideoStart, () => fotografiKareYap('init'));
    tikla(el.btnUsePhotoAsVideoEnd, () => fotografiKareYap('end'));
    tikla(el.btnZoomPhoto, () => { if (el.photoShowcaseImg && el.photoShowcaseImg.src) openPaftaModal(el.photoShowcaseImg.src); });
    tikla(el.btnConvertToMp4, mp4Hazirla);
  }

  // Üretilen fotoğraf videonun ilk ya da son karesi olur; mod videoya geçer
  function fotografiKareYap(tur) {
    if (!state.lastPhotoPath) return;
    const yol = state.lastPhotoPath;
    const url = el.photoShowcaseImg ? el.photoShowcaseImg.src : '';
    setProductionMode('video');
    if (tur === 'init') applyInitImage(yol, url);
    else applyEndImage(yol, url);
  }

  async function chainLastFrame() {
    const videoSrc = acikVideoYolu();
    const jobId = state.lastLoadedJobId;
    const videoPath = state.lastLoadedVideoPath;
    if (!videoSrc && !jobId && !videoPath) return;
    if (el.btnChainLastFrame) el.btnChainLastFrame.disabled = true;
    try {
      const res = await fetch('/api/extract_frame', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: jobId, video_path: medyaYolu(videoPath) || videoSrc, frame_type: 'last' })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success || !data.filepath) throw new Error(data.error || `HTTP ${res.status}`);
      setProductionMode('video');
      applyInitImage(data.filepath, data.preview_url);
    } catch (e) {
      appendLog(`Hata: son kare alınamadı: ${e.message || e}`);
      vtBildir('Son kare alınamadı. Video dosyası taşınmış ya da silinmiş olabilir.', 'dikkat');
    } finally {
      if (el.btnChainLastFrame) el.btnChainLastFrame.disabled = false;
    }
  }

  // Oynatıcıda duran kareyi PNG olarak indirir
  function capturePlayerSnapshot() {
    const video = el.activeVideoPlayer;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `kare_${state.lastLoadedJobId || 'video'}_${video.currentTime.toFixed(2)}sn.png`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    }, 'image/png');
  }

  async function mp4Hazirla() {
    const jobId = state.lastLoadedJobId;
    const videoPath = state.lastLoadedVideoPath;
    if (!jobId && !videoPath) return;
    const dugme = el.btnConvertToMp4;
    dugme.disabled = true;
    try {
      const res = await fetch('/api/convert_to_mp4', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: jobId, video_path: medyaYolu(videoPath) })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success || !data.mp4_url) throw new Error(data.error || `HTTP ${res.status}`);
      state.lastLoadedMp4Url = data.mp4_url;
      if (el.downloadMp4Btn) {
        el.downloadMp4Btn.href = data.mp4_url;
        el.downloadMp4Btn.style.display = 'inline-flex';
      }
      dugme.style.display = 'none';
      el.activeVideoPlayer.src = data.mp4_url;
      el.activeVideoPlayer.load();
      fetchRuns();
    } catch (e) {
      appendLog(`Hata: MP4 hazırlanamadı: ${e.message || e}`);
      vtBildir('MP4 hazırlanamadı. Ham AVI dosyası duruyor.', 'dikkat', { eylem: { metin: 'Günlüğü aç', calistir: () => gunluguAc() } });
    } finally {
      dugme.disabled = false;
    }
  }
