// VideoTurko Studio — İyileştir modalı (kalite + FPS)
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  // --- 4. Enhance Video Modal System ---
  const ENHANCE_PRESETS = {
    cinema: {
      scale: '1080p', fps: 60, miMode: 'rife', crf: 17,
      aiUpscale: true, cas: true, sharpen: false, denoise: false,
      deband: true, deshake: false, color: true, grain: true, audioNorm: true
    },
    social: {
      scale: '1080p', fps: 60, miMode: 'framerate', crf: 17,
      aiUpscale: false, cas: true, sharpen: false, denoise: false,
      deband: false, deshake: false, color: true, grain: false, audioNorm: true
    },
    restore: {
      scale: '1080p', fps: 24, miMode: 'mci', crf: 15,
      aiUpscale: true, cas: true, sharpen: false, denoise: true,
      deband: true, deshake: true, color: false, grain: false, audioNorm: false
    },
    archive4k: {
      scale: '4k', fps: 60, miMode: 'rife', crf: 15,
      aiUpscale: true, cas: true, sharpen: false, denoise: false,
      deband: true, deshake: false, color: false, grain: false, audioNorm: true
    }
  };

  function applyEnhancePreset(presetKey) {
    const p = ENHANCE_PRESETS[presetKey];
    if (!p) return;
    state.selectedEnhanceScale = p.scale;
    state.selectedEnhanceFps = p.fps;
    state.selectedEnhanceMiMode = p.miMode;
    state.selectedEnhanceCrf = p.crf;

    document.querySelectorAll('#enhancePresetGrid .btn-enhance-preset').forEach(b => {
      b.classList.toggle('active', b.dataset.enhancePreset === presetKey);
    });
    document.querySelectorAll('#enhanceModal .btn-enhance-pill[data-scale]').forEach(b => {
      b.classList.toggle('active', b.dataset.scale === p.scale);
    });
    document.querySelectorAll('#enhanceModal .btn-fps-pill').forEach(b => {
      b.classList.toggle('active', parseInt(b.dataset.fps, 10) === p.fps);
    });
    document.querySelectorAll('#enhanceModal .btn-mimode-pill').forEach(b => {
      b.classList.toggle('active', (b.dataset.mimode || 'mci') === p.miMode);
    });
    document.querySelectorAll('#enhanceModal .btn-crf-pill').forEach(b => {
      b.classList.toggle('active', parseInt(b.dataset.crf, 10) === p.crf);
    });

    const setChk = (id, val) => {
      const box = document.getElementById(id);
      if (box) box.checked = Boolean(val);
    };
    setChk('chkEnhanceAiUpscale', p.aiUpscale);
    setChk('chkEnhanceCas', p.cas);
    setChk('chkSharpen', p.sharpen);
    setChk('chkEnhanceDenoise', p.denoise);
    setChk('chkEnhanceDeband', p.deband);
    setChk('chkEnhanceDeshake', p.deshake);
    setChk('chkEnhanceColor', p.color);
    setChk('chkEnhanceGrain', p.grain);
    setChk('chkEnhanceAudioNorm', p.audioNorm);
  }

  function initEnhanceModal() {
    let enhanceTarget = { path: null, targetPlayer: 'main' };

    // One modal, two sections: quality (/api/enhance_video) and FPS only (/api/fps_boost)
    const setEnhanceSection = (section) => {
      const isFps = section === 'fps';
      if (el.enhancePaneQuality) el.enhancePaneQuality.style.display = isFps ? 'none' : '';
      if (el.enhancePaneFps) el.enhancePaneFps.style.display = isFps ? '' : 'none';
      if (el.btnRunEnhance) el.btnRunEnhance.style.display = isFps ? 'none' : '';
      if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.style.display = isFps ? '' : 'none';
      [[el.enhanceTabQuality, !isFps], [el.enhanceTabFps, isFps]].forEach(([tab, on]) => {
        if (!tab) return;
        tab.classList.toggle('active', on);
        if (typeof tab.setAttribute === 'function') tab.setAttribute('aria-selected', on ? 'true' : 'false');
      });
    };
    if (el.enhanceTabQuality) el.enhanceTabQuality.addEventListener('click', () => setEnhanceSection('quality'));
    if (el.enhanceTabFps) el.enhanceTabFps.addEventListener('click', () => setEnhanceSection('fps'));

    // srcPath: explicit video path (stitched film / media editor), targetPlayer: 'main' | 'stitched'
    // section: 'quality' | 'fps'. boostSourceSet: the caller already chose the FPS source.
    window.vtOpenEnhanceForSource = (srcPath, targetPlayer = 'main', section = 'quality', boostSourceSet = false) => {
      enhanceTarget = { path: srcPath || null, targetPlayer };
      if (!boostSourceSet) {
        if (targetPlayer === 'stitched') {
          currentBoostSource = srcPath ? { type: 'path', id: null, path: srcPath, targetPlayer: 'stitched' } : (getStitchedBoostSource() || currentBoostSource);
        } else if (srcPath) {
          currentBoostSource = { type: 'path', id: null, path: srcPath, targetPlayer: 'main' };
        } else {
          currentBoostSource = getMainBoostSource() || currentBoostSource;
        }
      }
      if (el.enhanceStatusArea) el.enhanceStatusArea.style.display = 'none';
      if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'none';
      setEnhanceSection(section);
      if (el.enhanceModal) el.enhanceModal.style.display = 'flex';
    };
    window.vtSyncEditedMainVideo = (url, outputPath) => {
      state.lastLoadedMp4Url = url;
      state.lastLoadedVideoPath = outputPath || url;
      state.lastLoadedJobId = null;
    };

    document.querySelectorAll('#enhancePresetGrid .btn-enhance-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        applyEnhancePreset(btn.dataset.enhancePreset);
      });
    });

    // Clear active preset highlight when user manually customizes any option
    const clearPresetActive = () => {
      document.querySelectorAll('#enhancePresetGrid .btn-enhance-preset').forEach(b => b.classList.remove('active'));
    };
    document.querySelectorAll('#enhanceModal .btn-enhance-pill, #enhanceModal .enhance-check input').forEach(ctrl => {
      ctrl.addEventListener('click', clearPresetActive);
    });
    if (el.btnOpenEnhanceModal) {
      el.btnOpenEnhanceModal.addEventListener('click', () => {
        window.vtOpenEnhanceForSource(null, 'main', 'quality');
      });
    }
    if (el.enhanceModal) {
      el.enhanceModal.addEventListener('click', (e) => {
        if (e.target === el.enhanceModal) el.enhanceModal.style.display = 'none';
      });
    }

    if (el.btnCloseEnhanceModal) {
      el.btnCloseEnhanceModal.addEventListener('click', () => {
        el.enhanceModal.style.display = 'none';
      });
    }

    if (el.btnCancelEnhanceModal) {
      el.btnCancelEnhanceModal.addEventListener('click', () => {
        el.enhanceModal.style.display = 'none';
      });
    }

    document.querySelectorAll('#enhanceModal .btn-enhance-pill[data-scale]').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-enhance-pill[data-scale]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceScale = btn.dataset.scale;
      });
    });

    document.querySelectorAll('#enhanceModal .btn-fps-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-fps-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceFps = parseInt(btn.dataset.fps, 10);
      });
    });

    document.querySelectorAll('#enhanceModal .btn-mimode-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-mimode-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceMiMode = btn.dataset.mimode || 'mci';
      });
    });

    document.querySelectorAll('#enhanceModal .btn-crf-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-crf-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceCrf = parseInt(btn.dataset.crf, 10) || 17;
      });
    });

    if (el.btnRunEnhance) {
      el.btnRunEnhance.addEventListener('click', async () => {
        const videoSrc = el.activeVideoPlayer.getAttribute('src') || el.activeVideoPlayer.src;
        const videoPath = enhanceTarget.path || state.lastLoadedMp4Url || (state.lastLoadedVideoPath && !state.lastLoadedVideoPath.endsWith('.avi') ? state.lastLoadedVideoPath : null) || (videoSrc && videoSrc.includes('.mp4') ? videoSrc : null) || state.lastLoadedVideoPath || videoSrc;
        if (!videoPath) {
          alert('Lütfen önce yükseltmek istediğiniz videoyu oynatıcıda açın.');
          return;
        }

        const stepEls = [
          document.getElementById('enhStep1'),
          document.getElementById('enhStep2'),
          document.getElementById('enhStep3'),
          document.getElementById('enhStep4')
        ];

        const setStepState = (stepIdx, status) => {
          stepEls.forEach((elStep, idx) => {
            if (!elStep) return;
            const icon = elStep.querySelector('.enh-step-icon');
            if (idx < stepIdx) {
              elStep.className = 'enhance-step-item done';
              if (icon) icon.textContent = '✅';
            } else if (idx === stepIdx) {
              elStep.className = `enhance-step-item ${status === 'done' ? 'done' : 'active'}`;
              if (icon) icon.textContent = status === 'done' ? '✅' : '🔄';
            } else {
              elStep.className = 'enhance-step-item';
              if (icon) icon.textContent = '⏳';
            }
          });
        };

        el.btnRunEnhance.disabled = true;
        if (el.enhanceStatusArea) el.enhanceStatusArea.style.display = 'flex';
        if (el.enhanceProgressBar) el.enhanceProgressBar.style.width = '2%';
        if (el.enhancePercentBadge) el.enhancePercentBadge.textContent = '2%';
        if (el.enhanceStatusText) el.enhanceStatusText.textContent = `FFmpeg başlatılıyor (${state.selectedEnhanceScale.toUpperCase()} / ${state.selectedEnhanceFps} FPS)...`;
        setStepState(0, 'active');

        appendLog(`[Kalite Yükseltme] Başlatıldı: ${state.selectedEnhanceScale} | ${state.selectedEnhanceFps} FPS | Netleştirme: ${el.chkSharpen?.checked}`);

        try {
          const payload = {
            video_path: videoPath,
            scale_mode: state.selectedEnhanceScale,
            target_fps: state.selectedEnhanceFps,
            sharpen: el.chkSharpen ? el.chkSharpen.checked : false,
            mi_mode: state.selectedEnhanceMiMode || 'mci',
            denoise: el.chkEnhanceDenoise ? el.chkEnhanceDenoise.checked : false,
            color_grade: el.chkEnhanceColor ? el.chkEnhanceColor.checked : false,
            normalize_audio: el.chkEnhanceAudioNorm ? el.chkEnhanceAudioNorm.checked : false,
            crf: state.selectedEnhanceCrf || 17,
            ai_upscale: Boolean(document.getElementById('chkEnhanceAiUpscale')?.checked),
            cas_sharpen: document.getElementById('chkEnhanceCas') ? document.getElementById('chkEnhanceCas').checked : true,
            deband: Boolean(document.getElementById('chkEnhanceDeband')?.checked),
            deshake: Boolean(document.getElementById('chkEnhanceDeshake')?.checked),
            film_grain: Boolean(document.getElementById('chkEnhanceGrain')?.checked),
            async: true
          };
          const res = await fetch('/api/enhance_video', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const initData = await res.json();
          if (!res.ok || !initData.success) {
            throw new Error(initData.error || 'Yükseltme başarısız');
          }

          const data = initData.async && initData.task_id
            ? await pollPostprocessTask(initData.task_id, {
                logPrefix: 'Kalite Yükseltme',
                onProgress: (st) => {
                  const roundedPct = Math.max(2, Math.round(st.percent || 0));
                  if (el.enhanceProgressBar) el.enhanceProgressBar.style.width = `${roundedPct}%`;
                  if (el.enhancePercentBadge) el.enhancePercentBadge.textContent = `${roundedPct}%`;
                  if (el.enhElapsedTime) {
                    el.enhElapsedTime.textContent = `⏱️ Geçen: ${formatEtaSeconds(st.elapsed_sec)} • Kalan: ${formatEtaSeconds(st.eta_sec)}`;
                  }
                  if (el.enhanceStatusText) {
                    el.enhanceStatusText.textContent = `Kare: ${st.frame || 0}/${st.total_frames || '?'} • Hız: ${st.fps || 0} fps (${st.speed || '-'})`;
                  }
                  if (roundedPct < 25) setStepState(0, 'active');
                  else if (roundedPct < 55) setStepState(1, 'active');
                  else if (roundedPct < 80) setStepState(2, 'active');
                  else setStepState(3, 'active');
                }
              })
            : initData;

          setStepState(3, 'done');
          if (el.enhanceProgressBar) el.enhanceProgressBar.style.width = '100%';
          if (el.enhancePercentBadge) el.enhancePercentBadge.textContent = '100%';
          if (el.enhanceStatusText) el.enhanceStatusText.textContent = `🎉 Tamamlandı! Video ${data.scale_mode.toUpperCase()} (${data.fps} FPS) olarak hazır.`;

          appendLog(`[Yükseltme Başarılı] Video ${data.scale_mode.toUpperCase()} ve ${data.fps} FPS akıcılığa yükseltildi (${Math.round(data.file_size_bytes / 1024)} KB).`, 'success');

          setTimeout(() => {
            if (el.enhanceModal) el.enhanceModal.style.display = 'none';
            if (enhanceTarget.targetPlayer === 'stitched' && el.stitchedVideoPlayer) {
              el.stitchedVideoPlayer.src = data.url;
              el.stitchedVideoPlayer.dataset.videoPath = data.output_path || data.url;
              el.stitchedVideoPlayer.load();
              el.stitchedVideoPlayer.play().catch(() => {});
              if (el.downloadStitchedBtn) {
                el.downloadStitchedBtn.href = data.url;
                el.downloadStitchedBtn.download = data.filename || 'enhanced.mp4';
              }
            } else {
              if (el.activeVideoPlayer) {
                el.activeVideoPlayer.src = data.url;
                el.activeVideoPlayer.load();
                el.activeVideoPlayer.play().catch(() => {});
              }
              if (el.downloadMp4Btn) {
                el.downloadMp4Btn.href = data.url;
                el.downloadMp4Btn.style.display = 'inline-flex';
              }
              state.lastLoadedMp4Url = data.url;
              state.lastLoadedVideoPath = data.output_path;
              state.lastLoadedJobId = null;
            }
            fetchRuns();
          }, 800);
        } catch (err) {
          appendLog(`[Hata] Kalite yükseltme başarısız: ${err.message}`, 'error');
          alert(`Kalite yükseltme hatası: ${err.message}`);
        } finally {
          el.btnRunEnhance.disabled = false;
        }
      });
    }
  }

