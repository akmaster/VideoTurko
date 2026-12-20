// VideoTurko Studio — 12.5. Güç ayarı, zincirleme ve kare yakalama
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  function initStrengthControls() {
    if (!el.strengthSlider) return;
    if (state.strength === undefined) state.strength = 0.60;

    el.strengthSlider.addEventListener('input', (e) => {
      const val = parseFloat(e.target.value);
      setStrengthValue(val);
    });

    if (el.strengthPills) {
      el.strengthPills.forEach(btn => {
        btn.addEventListener('click', () => {
          const val = parseFloat(btn.dataset.val);
          setStrengthValue(val);
        });
      });
    }

    const advSteps = document.getElementById('photoAdvSteps');
    if (advSteps) advSteps.addEventListener('input', () => setStrengthValue(state.strength));

    setStrengthValue(state.strength);
    updatePhotoControlsVisibility();
  }

  function setStrengthValue(val) {
    const num = parseFloat(val);
    const clamped = Math.max(0.25, Math.min(0.95, Number.isFinite(num) ? num : 0.60));
    state.strength = clamped;
    // Steps actually run = engine steps (or the advanced override) x strength
    const engine = state.photoEngine || 'z_image_turbo';
    const override = parseInt((document.getElementById('photoAdvSteps') || {}).value, 10);
    const totalSteps = (override > 0 ? override : (PHOTO_ENGINE_STEPS[engine] || 8));
    const stepsCount = Math.floor(totalSteps * clamped);
    if (el.strengthSlider) el.strengthSlider.value = clamped;
    if (el.valStrengthBadge) el.valStrengthBadge.textContent = `${clamped.toFixed(2)} • ${stepsCount}/${totalSteps} adım`;
    if (el.strengthHint) {
      el.strengthHint.textContent = engine === 'realvis_xl'
        ? `RealVisXL ${totalSteps} adımda çalışır; değer, referansın üzerinden kaç adım yeniden çizileceğini belirler. Yüzü korumak için 0.40–0.60 deneyin.`
        : `${totalSteps} adımlı modelde 0.25 altı 0–1 adım demektir, alt sınır 0.25'tir. Kıyafet/renk/sahne değişimi için 0.60–0.75 önerilir.`;
    }

    if (el.strengthPills) {
      el.strengthPills.forEach(btn => {
        const btnVal = parseFloat(btn.dataset.val);
        btn.classList.toggle('active', Math.abs(btnVal - clamped) < 0.04);
      });
    }
    savePersistedInputs();
  }

  function initChainingAndSnapshot() {
    if (el.btnChainLastFrame) {
      el.btnChainLastFrame.addEventListener('click', chainLastFrame);
    }
    if (el.btnCaptureSnapshot) {
      el.btnCaptureSnapshot.addEventListener('click', capturePlayerSnapshot);
    }
    const applyPhotoAsVideoStart = () => {
      if (!state.lastPhotoPath) {
        appendLog('[Uyarı] Henüz vitrinde üretilmiş bir fotoğraf bulunmuyor.', 'warning');
        return;
      }
      state.initImgPath = state.lastPhotoPath;
      if (el.initPlaceholder) el.initPlaceholder.style.display = 'none';
      if (el.initPreviewBox) el.initPreviewBox.style.display = 'block';
      if (el.initPreviewImg && el.photoShowcaseImg) el.initPreviewImg.src = el.photoShowcaseImg.src;
      setProductionMode('video');
      updateFlfCap();
      appendLog(`[Fotoğraf ➔ İlk Kare] Vitrindeki fotoğraf video için Başlangıç Karesi (-InitImg) olarak atandı ve Video Moduna geçildi.`, 'success');
      if (el.initDropzone) {
        el.initDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        el.initDropzone.classList.add('pulse-highlight');
        setTimeout(() => el.initDropzone.classList.remove('pulse-highlight'), 1800);
      }
    };

    const applyPhotoAsVideoEnd = () => {
      if (!state.lastPhotoPath) {
        appendLog('[Uyarı] Henüz vitrinde üretilmiş bir fotoğraf bulunmuyor.', 'warning');
        return;
      }
      state.endImgPath = state.lastPhotoPath;
      if (el.endPlaceholder) el.endPlaceholder.style.display = 'none';
      if (el.endPreviewBox) el.endPreviewBox.style.display = 'block';
      if (el.endPreviewImg && el.photoShowcaseImg) el.endPreviewImg.src = el.photoShowcaseImg.src;
      setProductionMode('video');
      updateFlfCap();
      appendLog(`[Fotoğraf ➔ Bitiş Karesi] Vitrindeki fotoğraf video için Bitiş Karesi (-EndImg) olarak atandı ve Video Moduna geçildi.`, 'success');
      if (el.endDropzone) {
        el.endDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        el.endDropzone.classList.add('pulse-highlight');
        setTimeout(() => el.endDropzone.classList.remove('pulse-highlight'), 1800);
      }
    };

    if (el.btnUsePhotoAsVideoStart) {
      el.btnUsePhotoAsVideoStart.addEventListener('click', applyPhotoAsVideoStart);
    }
    if (el.btnUsePhotoAsInit) {
      el.btnUsePhotoAsInit.addEventListener('click', applyPhotoAsVideoStart);
    }
    if (el.btnUsePhotoAsVideoEnd) {
      el.btnUsePhotoAsVideoEnd.addEventListener('click', applyPhotoAsVideoEnd);
    }
    if (el.btnZoomPhoto) {
      el.btnZoomPhoto.addEventListener('click', () => {
        if (el.photoShowcaseImg && el.photoShowcaseImg.src) {
          openPaftaModal(el.photoShowcaseImg.src);
        }
      });
    }

    if (el.btnConvertToMp4) {
      el.btnConvertToMp4.addEventListener('click', async () => {
        const jobId = state.lastLoadedJobId;
        const videoPath = state.lastLoadedVideoPath;
        if (!jobId && !videoPath) {
          alert('Lütfen önce oynatıcıda bir video açın veya galeriden bir video seçin.');
          return;
        }

        el.btnConvertToMp4.disabled = true;
        appendLog('[Dönüştürme] Video kayıpsız H.264/AAC MP4 formatına çevriliyor...');

        try {
          const res = await fetch('/api/convert_to_mp4', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ job_id: jobId, video_path: videoPath })
          });

          if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.error || `HTTP ${res.status}`);
          }

          const data = await res.json();
          if (!data.success || !data.mp4_url) {
            throw new Error('Dönüştürme başarısız');
          }

          state.lastLoadedMp4Url = data.mp4_url;
          if (el.downloadMp4Btn) {
            el.downloadMp4Btn.href = data.mp4_url;
            el.downloadMp4Btn.style.display = 'inline-flex';
          }
          el.btnConvertToMp4.style.display = 'none';
          el.activeVideoPlayer.src = data.mp4_url;
          el.activeVideoPlayer.load();

          appendLog(`[Dönüştürme Başarılı] Video evrensel MP4 (H.264/AAC) formatına dönüştürüldü (${Math.round(data.file_size_bytes / 1024)} KB).`, 'success');
          fetchRuns(); // update gallery
        } catch (err) {
          appendLog(`[Hata] MP4 dönüştürme hatası: ${err.message}`, 'error');
          alert(`MP4 dönüştürme hatası: ${err.message}`);
        } finally {
          el.btnConvertToMp4.disabled = false;
        }
      });
    }
  }

  async function chainLastFrame() {
    const videoSrc = el.activeVideoPlayer.src;
    const jobId = state.lastLoadedJobId;
    const videoPath = state.lastLoadedVideoPath;

    if (!videoSrc && !jobId && !videoPath) {
      alert('Lütfen önce bir video oynatın veya geçmişten bir video seçin.');
      return;
    }

    appendLog('[Zincirleme] Son kare (-InitImg için) çıkarılıyor...');
    if (el.btnChainLastFrame) el.btnChainLastFrame.disabled = true;

    try {
      const res = await fetch('/api/extract_frame', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          video_path: videoPath || videoSrc,
          frame_type: 'last'
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      }

      const data = await res.json();
      if (!data.success || !data.filepath) {
        throw new Error(data.error || 'Kare çıkarma başarısız');
      }

      state.initImgPath = data.filepath;
      el.initPlaceholder.style.display = 'none';
      el.initPreviewBox.style.display = 'block';
      el.initPreviewImg.src = data.preview_url;

      // Automatically enforce hardware safety cap (max 192 frames)
      updateFlfCap();

      appendLog(`[Zincirleme Başarılı] Son kare (${data.frame_index + 1}/${data.total_frames}) İlk Kare (-InitImg) olarak yüklendi: ${data.filepath}`, 'success');
      appendLog(`[Güvenlik] Donanım emniyeti gereği maksimum kare sayısı 192 ile sınırlandırıldı.`);

      // Visual feedback: scroll to dropzone
      el.initDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      el.initDropzone.style.outline = '2px solid var(--accent-cyan)';
      setTimeout(() => {
        el.initDropzone.style.outline = '';
      }, 2000);
    } catch (err) {
      appendLog(`[Hata] Son kare çıkarılamadı: ${err.message}`, 'error');
      alert(`Son kare çıkarılamadı: ${err.message}`);
    } finally {
      if (el.btnChainLastFrame) el.btnChainLastFrame.disabled = false;
    }
  }

  function capturePlayerSnapshot() {
    const video = el.activeVideoPlayer;
    if (!video || !video.src || video.videoWidth === 0) {
      alert('Lütfen önce oynatıcıda bir video açın ve indirmek istediğiniz karede durdurun.');
      return;
    }
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    const curTime = video.currentTime.toFixed(2);
    const filename = `snapshot_${state.lastLoadedJobId || 'video'}_${curTime}s.png`;

    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      appendLog(`[Snapshot] ${canvas.width}x${canvas.height} çözünürlüğünde anlık kare indirildi (${filename}).`);
    }, 'image/png');
  }

