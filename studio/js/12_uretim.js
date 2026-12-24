// VideoTurko Studio: 12. Üretim isteği ve izleme
// Bekleme ekranı, kalan süre ve sonuç 13_goruntu_alani.js'dedir: goruntuBasladi, goruntuIlerleme, goruntuBitti.
  // =========================================================================
  // 12.1 İSTEK
  // =========================================================================
  // Sunucunun iş başlamadan geri çevirdiği istekler; cümleleri js/13'teki hata tablosuna eklenir
  const ISTEK_REDLERI = [
    [/İlk kare görseli/, 'İlk kare dosyası bulunamadı. Görseli yeniden ekleyin.'],
    [/Son kare görseli/, 'Son kare dosyası bulunamadı. Görseli yeniden ekleyin.'],
    [/Referans görsel/, 'Referans görselinin dosyası bulunamadı. Görseli yeniden ekleyin.'],
    [/en fazla \d+ kare|tavan \d+ kare/, 'Bu süre, ilk ya da son kareyle üretilemiyor. Süreyi kısaltın.'],
    [/modeli (henüz hazır değil|bulunamadı)/, 'Bu fotoğraf modeli kurulu değil. Başka bir model seçin.'],
  ];

  function initActionButtons() {
    VT_MOTOR_HATALARI.push(...ISTEK_REDLERI, [/DUR dosyası/, vtMotorHatasi('DUR dosyasi')]);
    el.btnGenerate.addEventListener('click', () => startGeneration(false));
    el.btnDryRun.addEventListener('click', () => startGeneration(true));
    el.btnCancel.addEventListener('click', cancelGeneration);
  }

  // /api/generate ve /api/queue/add gövdesi. Yalnız seçili modelin ya da hazır ayarın kullandığı alanlar girer;
  // gizli kalmış bir girdi (videodan kalan son kare gibi) işe karışmaz. Gönderilemiyorsa { error } döner.
  function buildJobFields() {
    const foto = state.mode === 'photo';
    const engine = state.photoEngine || 'z_image_turbo';
    const caps = foto ? getPhotoCaps(engine) : null;
    const profile = foto ? null : getActiveProfile();
    const frames = foto ? 56 : state.frames;
    const fields = {
      frames,
      width: state.width,
      height: state.height,
      mode: state.mode || 'video',
      photo_model: engine,
      single_process: !foto && !profile && !!state.singleProcess,
      fps: foto ? 24 : (state.fps || 24)
    };

    if (profile) {
      if (Array.isArray(profile.frames) && profile.frames.length && !profile.frames.includes(frames)) {
        return { error: `${profile.label || profile.id} hazır ayarı yalnız ${profile.frames.join(' ya da ')} kare üretir. Süreyi değiştirin.` };
      }
      fields.profile = profile.id;
      if (profile.width && profile.height) {
        fields.width = profile.width;
        fields.height = profile.height;
      }
      return { fields };
    }

    const sinir = state.frameCaps || { init: 192, end: 175 };
    if (state.initImgPath && (!foto || caps.init_img)) {
      if (!foto && frames > sinir.init) {
        return { error: `İlk kare kullanılınca bu kartta en çok ${sinir.init} kare üretilir. Süreyi kısaltın ya da ilk kareyi çıkarın.` };
      }
      fields.init_img = state.initImgPath;
      if (foto && caps.strength) fields.strength = state.strength !== undefined ? state.strength : 0.60;
    }
    if (!foto && state.endImgPath) {
      const enCok = Math.min(sinir.end, state.initImgPath ? sinir.init : sinir.end);
      if (frames > enCok) {
        return { error: `Son kare kullanılınca bu kartta en çok ${enCok} kare üretilir. Süreyi kısaltın ya da son kareyi çıkarın.` };
      }
      fields.end_img = state.endImgPath;
    }

    if (foto) {
      fields.batch_count = caps.batch ? (state.zImageBatchCount || 1) : 1;
      fields.vae_tiling = caps.vae_tiling ? !!state.zImageVaeTiling : false;
      if (caps.vram_mode) fields.vram_mode = state.zImageVramMode || 'offload';
      if (caps.refs > 0) {
        fields.ref_images = (state.qwenRefImages || []).filter(Boolean).slice(0, caps.refs);
        if (!fields.ref_images.length) return { error: 'Referans görseli yok. En az bir görsel ekleyin.', alan: 'qwenRefSlots' };
      }
      if (caps.advanced || caps.negative || caps.flow_shift) {
        Object.assign(fields, (window.vtPhotoAdvanced && window.vtPhotoAdvanced.payload(engine)) || {});
      }
    }
    return { fields };
  }

  function getSeedForRequest() {
    if (!state.isSeedLocked || !el.seedInput) return -1;
    const n = parseInt(el.seedInput.value.trim(), 10);
    return n >= 0 ? n : -1;
  }

  // Ses alanları doluysa ve istemde ses katmanı yoksa eklenir; ses kapalıysa istemdeki konuşma çıkarılır.
  // Yazılı istem değişmez, yalnız gönderilen metin tamamlanır.
  function gonderilecekIstem(istem) {
    if (state.mode === 'photo') return istem;
    const katmanVar = /audio:/i.test(istem);
    if (state.audioEnabled) {
      const dolu = [el.audioVoice, el.audioAction, el.audioAmbience].some(g => g && g.value.trim());
      return dolu && !katmanVar ? `${istem.replace(/[;.\s]+$/, '')}; ${sesKatmani()}` : istem;
    }
    if (!katmanVar || /no speech|no narration/i.test(istem)) return istem;
    return istem.replace(/;\s*audio:[^;\n]+;?/gi, '; audio: no narration, no speech, no music;').replace(/;\s*;/g, ';');
  }

  // Üret ve Kuyruğa ekle aynı gövdeyi gönderir. fields: uretimiDenetle() yanıtı
  function istekGovdesi(fields) {
    return { prompt: gonderilecekIstem(el.promptInput.value.trim()), seed: getSeedForRequest(), ...fields };
  }

  // Göndermeden önce yanlış giden alanın yanında söylenir. Sorun yoksa istek alanlarını döndürür.
  function uretimiDenetle() {
    if (!el.promptInput.value.trim()) {
      vtAlanHatasi(el.promptInput, 'İstem boş. Çekilecek görüntüyü yazın.');
      return null;
    }
    if (el.promptInput.value.length > ISTEM_SINIRI) {
      vtAlanHatasi(el.promptInput, `İstem en çok ${vtSayi(ISTEM_SINIRI, 0)} karakter olabilir. Kısaltın.`);
      return null;
    }
    if (!validateResolution()) {
      if (el.customResInputs && !el.customResInputs.hidden) el.inputCustomW.focus();
      vtBildir(state.mode === 'photo'
        ? 'Genişlik ve yükseklik 32\'nin katı ve 256 ile 2048 piksel arasında olmalı.'
        : 'Genişlik ve yükseklik 32\'nin katı olmalı; görüntü 640x384 boyutundan küçük olamaz.', 'dikkat');
      return null;
    }
    if (state.mode === 'photo' && state.photoEngineReady && state.photoEngineReady[state.photoEngine] === false) {
      vtBildir(`${PHOTO_ENGINE_LABELS[state.photoEngine] || 'Bu model'} kurulu değil. Başka bir fotoğraf modeli seçin.`, 'dikkat');
      return null;
    }
    const built = buildJobFields();
    if (built.error) {
      const alan = built.alan && document.getElementById(built.alan);
      if (alan) {
        vtAlanHatasi(alan, built.error);
        const ilk = alan.querySelector && alan.querySelector('[tabindex]');
        if (ilk) ilk.focus();
      } else {
        vtBildir(built.error, 'dikkat');
      }
      return null;
    }
    return built.fields;
  }

  // =========================================================================
  // 12.2 BAŞLAT
  // =========================================================================
  async function startGeneration(isDryRun = false) {
    if (state.isGenerating) {
      vtBildir('Üretim sürüyor. Bitince yeniden deneyin ya da kuyruğa ekleyin.', 'bilgi');
      return;
    }
    const fields = uretimiDenetle();
    if (!fields) return;
    const foto = state.mode === 'photo';
    alanAc('uret');

    state.isGenerating = true;
    uretimDugmeleri(true, isDryRun);
    goruntuBasladi({ foto, denetle: isDryRun, kare: fields.frames, en: fields.width, boy: fields.height, tahmin: vtTahmin });
    if (!isDryRun) oncekiSonucuKaldir(foto);
    gunluguBosalt();

    try {
      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...istekGovdesi(fields), dry_run: isDryRun })
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`);
      const data = await res.json();
      if (isDryRun || data.dry_run) {
        String(data.output || '').split('\n').map(s => s.trim()).filter(Boolean).forEach(s => appendLog(s, 'raw'));
        finishGeneration('dry_run_done', data);
        return;
      }
      state.activeJobId = data.job_id || 'active_job';
      state.fotoIsi = foto ? state.activeJobId : null;
      savePersistedInputs();
      startPolling(state.activeJobId);
    } catch (e) {
      appendLog(`Hata: ${isDryRun ? 'denetim yapılamadı' : 'üretim başlatılamadı'}: ${e.message}`);
      finishGeneration('failed', { hata: e.message });
    }
  }

  // Üretim sürerken "Üret"in yerine "Durdur" gelir (css/04 .eylemler). Denetim kısa sürer, orada Durdur gösterilmez.
  function uretimDugmeleri(suruyor, denetim = false) {
    el.btnGenerate.disabled = suruyor;
    el.btnCancel.disabled = !(suruyor && !denetim);
    el.btnDryRun.disabled = suruyor;
    el.btnDryRun.textContent = suruyor && denetim ? 'Denetleniyor' : 'Ayarları denetle';
  }

  // Yeni çekim başlarken önceki video görüntü alanından kalkar (dosyası durur)
  function oncekiSonucuKaldir(foto) {
    if (el.gateResultCard) el.gateResultCard.style.display = 'none';
    if (el.activeVideoPlayer) {
      if (el.activeVideoPlayer.removeAttribute) el.activeVideoPlayer.removeAttribute('src');
      if (el.activeVideoPlayer.load) el.activeVideoPlayer.load();
    }
    [el.paftaBox, el.downloadMp4Btn, el.downloadVideoBtn, el.btnConvertToMp4].forEach(n => { if (n) n.style.display = 'none'; });
    goruntuModu(foto);
  }

  // =========================================================================
  // 12.3 İZLE
  // =========================================================================
  // MiniMax H3 fotoğrafı sunucuda 56 karelik bir video işidir, is_photo taşımaz: türünü başlatan sayfa ya da kuyruk bilir
  function isFotoMu(job) {
    if (job.is_photo) return true;
    const kuyrukta = (state.queue || []).find(q => q.job_id && q.job_id === job.job_id);
    return kuyrukta ? kuyrukta.mode === 'photo' : !!job.job_id && state.fotoIsi === job.job_id;
  }

  // Bekleme ekranındaki "8,7 sn (209 kare), 640x384": kuyruktaki kaydından, yoksa sunucunun söylediği kadarından
  function isBilgisi(job) {
    const kayit = (state.queue || []).find(q => q.job_id && q.job_id === job.job_id) || job;
    return { foto: isFotoMu(job), kare: kayit.frames, en: kayit.width, boy: kayit.height };
  }

  function startPolling(jobId) {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = vtYokla('uret', () => pollJobStatus(jobId), 1500);
  }

  async function pollJobStatus(jobId) {
    let job;
    try {
      const res = await fetch(`/api/job/${jobId}?offset=${state.logOffset || 0}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      job = await res.json();
    } catch (e) {
      console.warn('Üretim durumu okunamadı:', e);     // sunucu günlük yazıyor olabilir, sonraki turda yeniden
      return;
    }
    if (!state.isGenerating) return;                   // önceki turda bitti, geç gelen yanıt
    if (job.telemetry) applyTelemetry(job.telemetry);
    // Sayfa yenilenince işin fotoğraf olduğu ancak bu yanıtta belli olur
    if (vtCekim && vtCekim.foto !== isFotoMu(job)) goruntuBasladi(isBilgisi(job));
    goruntuIlerleme(job);
    if (Array.isArray(job.log_tail) && job.log_tail.length) appendLog(job.log_tail, 'raw');
    if (job.log_offset !== undefined) state.logOffset = job.log_offset;

    const son = {
      done: job.job_id === 'dry_run' ? 'dry_run_done' : 'done',
      rejected: 'rejected', failed: 'failed', cancelled: 'cancelled', gate_not_run: 'failed',
    }[job.status];
    if (son) finishGeneration(son, job);
  }
