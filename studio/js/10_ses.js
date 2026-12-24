// VideoTurko Studio: 9. Ses (istemdeki ses katmanı ve video bitince seslendirme)
  // =========================================================================
  // 9.1 SES BÖLÜMÜ
  // =========================================================================
  function initAudioControls() {
    const bolum = el.cardAudioHub;
    if (bolum) {
      try { bolum.open = localStorage.getItem('vt_audio_hub_open') === '1'; } catch (e) {}
      bolum.addEventListener('toggle', () => {
        try { localStorage.setItem('vt_audio_hub_open', bolum.open ? '1' : '0'); } catch (e) {}
      });
    }

    el.audioToggle.addEventListener('change', () => {
      sesiAc(el.audioToggle.checked);
      // Ses kapanınca istemde kalan konuşma da üretilmesin
      const p = el.promptInput.value;
      if (!state.audioEnabled && /;\s*audio:/i.test(p)) {
        istemiDegistir(
          p.replace(/;\s*audio:[^;\n]+;?/gi, '; audio: no narration, no speech, no music;').replace(/;\s*;/g, ';'),
          'Ses kapandı, istemdeki konuşma çıkarıldı.');
      }
    });

    [el.audioVoice, el.audioAction, el.audioAmbience].forEach(g => g && g.addEventListener('input', () => { uretOzetYaz(); savePersistedInputs(); }));
    [el.chkAutoVoiceAfterGen, el.quickVoiceTone, el.quickVoiceEmotion, el.quickVoiceMixMode].forEach(g => g && g.addEventListener('change', savePersistedInputs));

    el.btnAddMaleTag.addEventListener('click', () => konusmaSatiriEkle('[Erkek]: '));
    el.btnAddFemaleTag.addEventListener('click', () => konusmaSatiriEkle('[Kadın]: '));
    el.btnSampleDialogue.addEventListener('click', () => {
      konusmaSatiriEkle('[Erkek]: Kapıyı kilitledin mi? Dışarıda sesler var.\n[Kadın]: Evet, her yer kilitli.');
    });

    // Var olan ses katmanı yenisiyle değişir
    el.btnApplyAudio.addEventListener('click', () => {
      const p = el.promptInput.value.trim();
      if (!p) return vtAlanHatasi(el.promptInput, 'İstem boş. Çekilecek görüntüyü yazın.');
      const govde = p.replace(/;\s*audio:[^;]*;?\s*(no music)?/gi, '').trim();
      istemiDegistir(`${govde}; ${sesKatmani()}`, 'Ses katmanı isteme eklendi.');
    });

    el.btnQuickVoiceVideo.addEventListener('click', () => runQuickVoiceOnVideo());
    ['loadedmetadata', 'emptied'].forEach(ad => el.activeVideoPlayer && el.activeVideoPlayer.addEventListener(ad, seslendirmeDugmesi));
    seslendirmeDugmesi();
  }

  // Ses kapalıyken bölümde yalnız anahtar kalır
  function sesiAc(acik) {
    state.audioEnabled = !!acik;
    el.audioToggle.checked = state.audioEnabled;
    el.audioFieldsContainer.dataset.ses = state.audioEnabled ? 'acik' : 'kapali';
    uretOzetYaz();
    savePersistedInputs();
  }

  function konusmaSatiriEkle(satir) {
    const a = el.audioVoice;
    a.value += `${a.value && !a.value.endsWith('\n') ? '\n' : ''}${satir}`;
    a.focus();
    a.selectionStart = a.selectionEnd = a.value.length;
    uretOzetYaz();
    savePersistedInputs();
  }

  // Konuşmacı etiketleri kullanıcı içindir; model İngilizce karşılığını bekler
  function sesKatmani() {
    if (!state.audioEnabled) return 'audio: no speech, no music';
    const katmanlar = [];
    const konusma = el.audioVoice.value.trim()
      .replace(/\[Erkek\]\s*:/gi, 'male voice:').replace(/\[Kad[ıi]n\]\s*:/gi, 'female voice:').replace(/\n+/g, ' ');
    const hareket = el.audioAction.value.trim();
    if (konusma) katmanlar.push(`foreground ${konusma}`);
    if (hareket) katmanlar.push(`mid ${hareket}`);
    katmanlar.push(`background ${el.audioAmbience.value.trim() || 'quiet cozy room tone'}`);
    return `audio: ${katmanlar.join(', ')}; no music`;
  }

  // =========================================================================
  // 9.2 SESLENDİRME (Chatterbox ve ses efektleri, video bittikten sonra)
  // =========================================================================
  // Oynatıcıda açık olan dosya. Yol adresten çıkar: adres her video değişiminde yenilenir, eskisi kalmaz.
  function acikVideoYolu() {
    const v = el.activeVideoPlayer;
    return medyaYolu((v && v.getAttribute && v.getAttribute('src')) || '');
  }

  function seslendirmeDugmesi() {
    if (!el.btnQuickVoiceVideo) return;
    const suruyor = !!state.seslendirmeSuruyor;
    el.btnQuickVoiceVideo.disabled = suruyor || !acikVideoYolu();
    el.btnQuickVoiceVideo.title = acikVideoYolu() ? 'Konuşma metni seslendirilir ve videoya eklenir.' : 'Önce bir video açın.';
  }

  function seslendirmeDurumu(metin, yuzde = 0) {
    if (!el.quickAudioStatusArea) return;
    el.quickAudioStatusArea.hidden = !metin;
    if (metin) el.quickAudioStatusText.textContent = metin;
    if (el.quickAudioProgressBar.style.setProperty) el.quickAudioProgressBar.style.setProperty('--dolu', `${yuzde}%`);
  }

  // yol verilirse (video yeni bitti) metin yoksa sessizce geçer, elle basılınca eksik söylenir
  async function runQuickVoiceOnVideo(yol = null) {
    if (!state.audioEnabled || state.seslendirmeSuruyor) return;
    const konusma = el.audioVoice.value.trim();
    const efekt = [el.audioAction.value.trim(), el.audioAmbience.value.trim()].filter(Boolean).join(', ');
    if (!konusma && !efekt) {
      if (!yol) vtAlanHatasi(el.audioVoice, 'Konuşma ya da ses efekti yazın.');
      return;
    }
    const video = yol ? medyaYolu(yol) : acikVideoYolu();
    if (!video) return;

    state.seslendirmeSuruyor = true;
    seslendirmeDugmesi();
    seslendirmeDurumu(konusma ? 'Konuşma seslendiriliyor' : 'Ses efektleri üretiliyor', 5);
    try {
      const sonuc = await seslendirmeyiBekle({
        video_path: video,
        tts_text: konusma,
        sfx_prompt: efekt,
        tts_lang: 'tr',
        tts_engine: 'chatterbox',
        exaggeration: parseFloat(el.quickVoiceEmotion.value) || 0.65,
        voice_pitch: el.quickVoiceTone.value || 'natural',
        mix_mode: el.quickVoiceMixMode.value || 'mix',
        async: true
      }, konusma);
      if (!sonuc || !sonuc.url) throw new Error('sonuç dosyası yok');
      // Bu arada başka video açıldıysa o yerinde kalır, sesli video bildirimden açılır
      const yerinde = acikVideoYolu() === video;
      if (yerinde) sesliVideoyuAc(sonuc);
      vtBildir('Ses videoya eklendi.', 'hazir', yerinde ? {} : {
        sure: 10000, eylem: { metin: 'Videoyu aç', calistir: () => sesliVideoyuAc(sonuc) }
      });
    } catch (e) {
      appendLog(`Hata: seslendirme yapılamadı: ${e.message || e}`);
      vtBildir('Seslendirme yapılamadı, video değişmedi.', 'dikkat', {
        eylem: { metin: 'Günlüğü aç', calistir: () => gunluguAc() }
      });
    } finally {
      state.seslendirmeSuruyor = false;
      seslendirmeDugmesi();
      seslendirmeDurumu('');
    }
  }

  // Son kare, akıcılaştırma, iyileştirme ve indirme bundan sonra sesli dosyayla yapılır
  function sesliVideoyuAc(sonuc) {
    const v = el.activeVideoPlayer;
    if (state.mode === 'photo') setProductionMode('video');
    Object.assign(state, { lastLoadedMp4Url: sonuc.url, lastLoadedVideoPath: sonuc.output_path || sonuc.url, lastLoadedJobId: null });
    v.src = sonuc.url;
    v.load();
    v.play().catch(() => {});
    if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
    if (!el.downloadMp4Btn) return;
    el.downloadMp4Btn.href = sonuc.url;
    el.downloadMp4Btn.style.display = 'inline-flex';
    if (sonuc.filename) el.downloadMp4Btn.download = sonuc.filename;
  }

  async function seslendirmeyiBekle(istek, konusma) {
    const res = await fetch('/api/audio/generate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(istek)
    });
    const ilk = await res.json();
    if (!res.ok || !ilk.success) throw new Error(ilk.error || `HTTP ${res.status}`);
    if (!ilk.async || !ilk.task_id) return ilk;
    for (;;) {
      await new Promise(r => setTimeout(r, 1000));
      const sr = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(ilk.task_id)}`);
      const st = await sr.json();
      if (!sr.ok || !st.success) throw new Error(st.error || 'durum alınamadı');
      if (st.status === 'done') return st.result;
      if (st.status === 'error') throw new Error(st.error || 'işlem yarıda kaldı');
      seslendirmeDurumu(konusma ? 'Konuşma seslendiriliyor' : 'Ses efektleri üretiliyor', Math.max(5, st.percent || 0));
    }
  }
