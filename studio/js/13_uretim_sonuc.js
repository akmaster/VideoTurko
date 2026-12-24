// VideoTurko Studio: 12.4. Üretim sonucu, görüntü denetimi, durdurma
  // =========================================================================
  // 12.4 SONUÇ
  // =========================================================================
  function finishGeneration(status, jobData = {}) {
    state.isGenerating = false;
    clearInterval(state.pollTimer);
    uretimDugmeleri(false);
    setGenerateButtonLabel();

    // Üretim sürerken mod değişmiş olabilir: işin kendi türü geçerlidir
    const foto = jobData.job_id ? isFotoMu(jobData) : state.mode === 'photo';
    if (status !== 'dry_run_done') {
      state.lastLoadedJobId = jobData.job_id || state.activeJobId;
      if (jobData.video_url) state.lastLoadedVideoPath = jobData.video_url;
    }

    if (status === 'done' || status === 'rejected') {
      sonucuYukle(status, jobData, foto);
      fetchRuns();
      fetchQueue();
    } else if (status === 'cancelled') {
      appendLog('Üretim durduruldu', 'warn');
    } else if (status === 'failed') {
      appendLog(foto ? 'Fotoğraf üretilemedi' : 'Video üretilemedi', 'error');
    }
    goruntuBitti(status, jobData);
    setTimeout(fetchQueue, 2000);
  }

  // Denetimden geçmese de dosya gösterilir: karar kullanıcınındır
  function sonucuYukle(status, job, foto) {
    const goster = (n, acik, tur = 'inline-flex') => { if (n) n.style.display = acik ? tur : 'none'; };
    showQualityGateResult(status === 'done', job);

    const oynat = foto ? '' : (job.mp4_url || job.video_url);     // MiniMax H3 fotoğrafında yalnız alınan kare gösterilir
    if (oynat) {
      el.activeVideoPlayer.src = oynat;
      el.activeVideoPlayer.load();
      if (status === 'done' && el.chkAutoVoiceAfterGen && el.chkAutoVoiceAfterGen.checked) {
        setTimeout(() => runQuickVoiceOnVideo(oynat), 600);
      }
    }
    state.lastLoadedMp4Url = job.mp4_url || null;
    const indir = (dugme, adres, uzanti) => { if (dugme && adres) { dugme.href = adres; dugme.download = `video_${state.lastLoadedJobId}.${uzanti}`; } };
    indir(el.downloadMp4Btn, job.mp4_url, 'mp4');
    indir(el.downloadVideoBtn, job.video_url, 'avi');
    goster(el.downloadMp4Btn, !!job.mp4_url);
    goster(el.btnConvertToMp4, !job.mp4_url && !!job.video_url);
    goster(el.downloadVideoBtn, !!job.video_url);
    if (job.pafta_url) {
      goster(el.paftaBox, true, 'flex');
      el.paftaThumbImg.src = job.pafta_url;
      el.modalPaftaImg.src = job.pafta_url;
    }
    if (oynat) {
      goster(el.btnOpenEnhanceModal, true);
      goster(document.getElementById('btnOpenMediaEditor'), true);
    }

    state.currentSeed = job.seed !== undefined ? job.seed : (state.seed || 42);
    if (el.playerSeedVal) el.playerSeedVal.textContent = state.currentSeed;
    goster(el.btnUseCurrentSeed, true);

    if (foto) {
      if (job.photo_url) displayDirectPhoto(job.photo_url, job.photo_path, job.photo_urls || []);
      else if (job.video_url) extractAndShowPhoto(state.lastLoadedJobId, job.video_url);
    }
    if (status === 'done') appendLog(foto ? 'Fotoğraf hazır' : 'Video hazır', 'success');
    else appendLog(`${foto ? 'Fotoğraf' : 'Video'} üretildi ama denetimden geçmedi; izleyip karar verin`, 'warn');
  }

  // Yalnız ölçülen değerler yazılır; ölçülmeyen için sayı uydurulmaz
  function showQualityGateResult(passed, job) {
    if (!el.gateResultCard) return;
    const olculdu = job.noise !== undefined && job.noise !== null && job.noise !== '';
    el.gateResultCard.style.display = olculdu || !passed ? '' : 'none';
    el.gateResultCard.open = false;
    document.getElementById('gateLamba').dataset.durum = passed ? 'hazir' : 'hata';
    el.gateBadge.textContent = passed ? 'Denetimden geçti' : 'Denetimden geçmedi';
    el.gateSubinfo.textContent = passed
      ? 'Denetim hareketin doğruluğunu ölçmez; videoyu baştan sona izleyin.'
      : goruntuDenetimNedeni(job);
    const yaz = (v) => (v === undefined || v === null || v === '' ? 'ölçülmedi' : vtSayi(v, 3));
    el.valGateNoise.textContent = yaz(job.noise);
    el.valGateFlow.textContent = yaz(job.flow);
    el.valGateTexture.textContent = yaz(job.texture);
  }

  // =========================================================================
  // 12.5 DURDUR
  // =========================================================================
  async function cancelGeneration() {
    const onay = await vtOnay({
      baslik: 'Üretim durdurulsun mu?',
      metin: `Bu ${vtCekim && vtCekim.foto ? 'fotoğraf' : 'video'} yarım kalır ve kaydedilmez. İstem ve ayarlar durur.`,
      onayMetni: 'Durdur',
      vazgecMetni: 'Devam etsin',
      yikici: true,
    });
    if (!onay || !state.isGenerating) return;
    el.btnCancel.disabled = false;
    try {
      const res = await fetch('/api/cancel', { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      appendLog('Durduruluyor');
    } catch (e) {
      appendLog(`Hata: durdurma isteği gönderilemedi: ${e.message}`);
      vtBildir('Üretim durdurulamadı. Birkaç saniye sonra yeniden deneyin.', 'dikkat');
    }
  }
