(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('mediaEditorModal');
    if (!modal) return;

    const preview = document.getElementById('mediaEditorPreview');
    const trimStartIn = document.getElementById('meTrimStart');
    const trimEndIn = document.getElementById('meTrimEnd');
    const btnSetStart = document.getElementById('btnMeSetStart');
    const btnSetEnd = document.getElementById('btnMeSetEnd');
    const cropSelect = document.getElementById('meCropAspect');
    const speedSelect = document.getElementById('meSpeed');
    const chkReverse = document.getElementById('chkMeReverse');
    const audioModeSelect = document.getElementById('meAudioMode');
    const audioUploadRow = document.getElementById('meAudioUploadRow');
    const aiAudioPanel = document.getElementById('meAiAudioPanel');
    const btnRunAiAudio = document.getElementById('btnRunAiAudioGen');
    const audioFileInput = document.getElementById('meAudioFileInput');
    const audioFileStatus = document.getElementById('meAudioFileStatus');
    const statusBox = document.getElementById('meProgressBox');
    const statusText = document.getElementById('meStatusText');
    const pctText = document.getElementById('mePctText');
    const barFill = document.getElementById('meBarFill');
    const btnRun = document.getElementById('btnRunMediaEdit');
    const btnSwitchEnhance = document.getElementById('btnMeSwitchToEnhance');
    const btnClose = document.getElementById('btnCloseMediaEditor');
    const btnCancel = document.getElementById('btnCancelMediaEditor');

    let currentSource = { path: '', targetPlayer: 'main' };
    let uploadedAudioPath = '';
    let uploadedRefAudioPath = '';
    const refAudioInput = document.getElementById('meRefAudioInput');
    const refAudioStatus = document.getElementById('meRefAudioStatus');

    if (refAudioInput) {
      refAudioInput.addEventListener('change', async () => {
        const file = refAudioInput.files && refAudioInput.files[0];
        if (!file) return;
        if (refAudioStatus) refAudioStatus.textContent = 'Yükleniyor...';
        const reader = new FileReader();
        reader.onload = async () => {
          try {
            const res = await fetch('/api/upload_audio', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ filename: file.name, data: reader.result })
            });
            const data = await res.json();
            if (!res.ok || !data.success) throw new Error(data.error || 'Yüklenemedi');
            uploadedRefAudioPath = data.path;
            if (refAudioStatus) refAudioStatus.textContent = `✅ Klonlanacak ses: ${file.name}`;
          } catch (e) {
            if (refAudioStatus) refAudioStatus.textContent = `❌ ${e.message}`;
          }
        };
        reader.readAsDataURL(file);
      });
    }

    function closeModal() {
      modal.style.display = 'none';
      if (preview) preview.pause();
    }

    function openMediaEditor(videoUrl, targetPlayer = 'main') {
      if (!videoUrl) {
        alert('Lütfen önce bir video açın veya üretin.');
        return;
      }
      currentSource = { path: videoUrl, targetPlayer };
      if (preview) {
        preview.src = videoUrl;
        preview.load();
      }
      if (trimStartIn) trimStartIn.value = '0';
      if (trimEndIn) trimEndIn.value = '';
      if (cropSelect) cropSelect.value = 'original';
      if (speedSelect) speedSelect.value = '1';
      if (chkReverse) chkReverse.checked = false;
      if (audioModeSelect) audioModeSelect.value = 'keep';
      if (audioUploadRow) audioUploadRow.style.display = 'none';
      if (aiAudioPanel) aiAudioPanel.style.display = 'none';
      if (statusBox) statusBox.style.display = 'none';
      if (btnRun) btnRun.disabled = false;
      modal.style.display = 'flex';
    }

    window.vtOpenMediaEditor = openMediaEditor;

    if (preview) {
      preview.addEventListener('loadedmetadata', () => {
        if (trimEndIn && !trimEndIn.value && Number.isFinite(preview.duration)) {
          trimEndIn.value = preview.duration.toFixed(1);
        }
      });
    }

    if (btnSetStart && preview && trimStartIn) {
      btnSetStart.addEventListener('click', () => {
        trimStartIn.value = (preview.currentTime || 0).toFixed(1);
      });
    }
    if (btnSetEnd && preview && trimEndIn) {
      btnSetEnd.addEventListener('click', () => {
        trimEndIn.value = (preview.currentTime || 0).toFixed(1);
      });
    }

    if (audioModeSelect) {
      audioModeSelect.addEventListener('change', () => {
        if (audioUploadRow) audioUploadRow.style.display = audioModeSelect.value === 'replace' ? 'flex' : 'none';
        if (aiAudioPanel) aiAudioPanel.style.display = audioModeSelect.value === 'ai_audio' ? 'flex' : 'none';
      });
    }

    if (btnRunAiAudio) {
      btnRunAiAudio.addEventListener('click', async () => {
        const ttsText = (document.getElementById('meTtsText')?.value || '').trim();
        const sfxPrompt = (document.getElementById('meSfxPrompt')?.value || '').trim();
        if (!ttsText && !sfxPrompt) {
          alert('Lütfen seslendirme metni (TTS) veya ses efekti tarifi (SFX) girin.');
          return;
        }
        btnRunAiAudio.disabled = true;
        if (btnRun) btnRun.disabled = true;
        if (statusBox) statusBox.style.display = 'flex';
        if (barFill) barFill.style.width = '5%';
        if (pctText) pctText.textContent = '5%';
        if (statusText) statusText.textContent = 'AI Seslendirme (TTS / Foley) başlatılıyor...';

        try {
          const res = await fetch('/api/audio/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              video_path: currentSource.path,
              tts_text: ttsText,
              tts_lang: document.getElementById('meTtsLang')?.value || 'tr',
              tts_engine: document.getElementById('meTtsEngine')?.value || 'chatterbox',
              exaggeration: parseFloat(document.getElementById('meExaggeration')?.value || '0.5'),
              voice_pitch: document.getElementById('meVoicePitch')?.value || 'natural',
              ref_audio_path: uploadedRefAudioPath,
              sfx_prompt: sfxPrompt,
              mix_mode: document.getElementById('meAiMixMode')?.value || 'replace',
              async: true
            })
          });
          const initData = await res.json();
          if (!res.ok || !initData.success) throw new Error(initData.error || 'AI ses üretimi başlatılamadı');

          let resultData = initData;
          if (initData.async && initData.task_id) {
            while (true) {
              await new Promise(r => setTimeout(r, 1000));
              const sr = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(initData.task_id)}`);
              const st = await sr.json();
              if (!sr.ok || !st.success) throw new Error(st.error || 'Durum alınamadı');
              const pct = Math.max(5, st.percent || 0);
              if (barFill) barFill.style.width = `${pct}%`;
              if (pctText) pctText.textContent = `${pct}%`;
              if (statusText) statusText.textContent = st.message || 'Ses işleniyor...';
              if (st.status === 'done') {
                resultData = st.result;
                break;
              }
              if (st.status === 'error') throw new Error(st.error || 'AI ses üretimi başarısız');
            }
          }

          if (barFill) barFill.style.width = '100%';
          if (pctText) pctText.textContent = '100%';
          if (statusText) statusText.textContent = '✅ AI Seslendirme videoya eklendi!';

          if (currentSource.targetPlayer === 'stitched') {
            const p = document.getElementById('stitchedVideoPlayer');
            const dl = document.getElementById('downloadStitchedBtn');
            if (p) { p.src = resultData.url; p.dataset.videoPath = resultData.output_path || resultData.url; p.load(); p.play().catch(() => {}); }
            if (dl) { dl.href = resultData.url; dl.download = resultData.filename || 'voiced.mp4'; }
          } else {
            const p = document.getElementById('activeVideoPlayer');
            const dl = document.getElementById('downloadMp4Btn');
            if (p) { p.src = resultData.url; p.load(); p.play().catch(() => {}); }
            if (dl) { dl.href = resultData.url; dl.style.display = 'inline-flex'; }
            if (typeof window.vtSyncEditedMainVideo === 'function') {
              window.vtSyncEditedMainVideo(resultData.url, resultData.output_path);
            }
          }
          setTimeout(closeModal, 600);
        } catch (err) {
          alert(`AI Ses hatası: ${err.message}`);
        } finally {
          btnRunAiAudio.disabled = false;
          if (btnRun) btnRun.disabled = false;
        }
      });
    }

    if (audioFileInput) {
      audioFileInput.addEventListener('change', async () => {
        const file = audioFileInput.files && audioFileInput.files[0];
        if (!file) return;
        if (audioFileStatus) audioFileStatus.textContent = 'Yükleniyor...';
        const reader = new FileReader();
        reader.onload = async () => {
          try {
            const res = await fetch('/api/upload_audio', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ filename: file.name, data: reader.result })
            });
            const data = await res.json();
            if (!res.ok || !data.success) throw new Error(data.error || 'Ses yüklenemedi');
            uploadedAudioPath = data.path;
            if (audioFileStatus) audioFileStatus.textContent = `✅ Hazır: ${file.name}`;
          } catch (e) {
            if (audioFileStatus) audioFileStatus.textContent = `❌ ${e.message}`;
          }
        };
        reader.readAsDataURL(file);
      });
    }

    if (btnClose) btnClose.addEventListener('click', closeModal);
    if (btnCancel) btnCancel.addEventListener('click', closeModal);

    if (btnSwitchEnhance) {
      btnSwitchEnhance.addEventListener('click', () => {
        closeModal();
        if (typeof window.vtOpenEnhanceForSource === 'function') {
          window.vtOpenEnhanceForSource(currentSource.path, currentSource.targetPlayer);
        }
      });
    }

    const btnOpenMain = document.getElementById('btnOpenMediaEditor');
    if (btnOpenMain) {
      btnOpenMain.addEventListener('click', () => {
        const p = document.getElementById('activeVideoPlayer');
        openMediaEditor(p?.getAttribute('src') || p?.src || '', 'main');
      });
    }

    const btnOpenStitched = document.getElementById('btnOpenStitchedMediaEditor');
    if (btnOpenStitched) {
      btnOpenStitched.addEventListener('click', () => {
        const p = document.getElementById('stitchedVideoPlayer');
        openMediaEditor(p?.dataset.videoPath || p?.getAttribute('src') || p?.src || '', 'stitched');
      });
    }

    const btnEnhanceStitched = document.getElementById('btnEnhanceStitched');
    if (btnEnhanceStitched) {
      btnEnhanceStitched.addEventListener('click', () => {
        const p = document.getElementById('stitchedVideoPlayer');
        const src = p?.dataset.videoPath || p?.getAttribute('src') || p?.src || '';
        if (!src) {
          alert('Lütfen önce bir montaj filmi oluşturun.');
          return;
        }
        if (typeof window.vtOpenEnhanceForSource === 'function') {
          window.vtOpenEnhanceForSource(src, 'stitched');
        }
      });
    }

    if (btnRun) {
      btnRun.addEventListener('click', async () => {
        const tStart = parseFloat(trimStartIn?.value || '0') || 0;
        const tEndRaw = trimEndIn?.value ? parseFloat(trimEndIn.value) : null;
        const aMode = audioModeSelect?.value || 'keep';
        if (aMode === 'replace' && !uploadedAudioPath) {
          alert('Lütfen önce eklenecek ses/müzik dosyasını seçin.');
          return;
        }

        btnRun.disabled = true;
        if (statusBox) statusBox.style.display = 'flex';
        if (barFill) barFill.style.width = '5%';
        if (pctText) pctText.textContent = '5%';
        if (statusText) statusText.textContent = 'FFmpeg düzenleme başlatılıyor...';

        try {
          const res = await fetch('/api/media/edit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              video_path: currentSource.path,
              trim_start: tStart,
              trim_end: tEndRaw,
              crop_aspect: cropSelect?.value || 'original',
              speed: parseFloat(speedSelect?.value || '1') || 1.0,
              reverse: Boolean(chkReverse?.checked),
              audio_mode: aMode,
              audio_path: uploadedAudioPath,
              async: true
            })
          });
          const initData = await res.json();
          if (!res.ok || !initData.success) throw new Error(initData.error || 'Düzenleme başlatılamadı');

          let resultData = initData;
          if (initData.async && initData.task_id) {
            while (true) {
              await new Promise(r => setTimeout(r, 800));
              const sr = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(initData.task_id)}`);
              const st = await sr.json();
              if (!sr.ok || !st.success) throw new Error(st.error || 'Durum alınamadı');
              const pct = Math.max(5, st.percent || 0);
              if (barFill) barFill.style.width = `${pct}%`;
              if (pctText) pctText.textContent = `${pct}%`;
              if (statusText) {
                const eta = st.eta_sec != null ? `${st.eta_sec} sn` : 'hesaplanıyor...';
                statusText.textContent = `Kare: ${st.frame || 0} • Hız: ${st.fps || 0} fps • Kalan: ${eta}`;
              }
              if (st.status === 'done') {
                resultData = st.result;
                break;
              }
              if (st.status === 'error') throw new Error(st.error || 'Düzenleme başarısız');
            }
          }

          if (barFill) barFill.style.width = '100%';
          if (pctText) pctText.textContent = '100%';
          if (statusText) statusText.textContent = '✅ Düzenleme tamamlandı!';

          if (currentSource.targetPlayer === 'stitched') {
            const p = document.getElementById('stitchedVideoPlayer');
            const dl = document.getElementById('downloadStitchedBtn');
            if (p) {
              p.src = resultData.url;
              p.dataset.videoPath = resultData.output_path || resultData.url;
              p.load();
              p.play().catch(() => {});
            }
            if (dl) {
              dl.href = resultData.url;
              dl.download = resultData.filename || 'edited.mp4';
            }
          } else {
            const p = document.getElementById('activeVideoPlayer');
            const dl = document.getElementById('downloadMp4Btn');
            if (p) {
              p.src = resultData.url;
              p.load();
              p.play().catch(() => {});
            }
            if (dl) {
              dl.href = resultData.url;
              dl.style.display = 'inline-flex';
            }
            if (typeof window.vtSyncEditedMainVideo === 'function') {
              window.vtSyncEditedMainVideo(resultData.url, resultData.output_path);
            }
          }
          setTimeout(closeModal, 600);
        } catch (err) {
          alert(`Düzenleme hatası: ${err.message}`);
        } finally {
          btnRun.disabled = false;
        }
      });
    }
  });
})();
