// VideoTurko Studio: 6. İstem, zaman dilimleri, biçim tamamlama
  // =========================================================================
  // 6.1 İSTEM ALANI
  // =========================================================================
  function initPromptEvents() {
    el.promptInput.addEventListener('input', () => {
      updatePromptCounters();
      savePersistedInputs();
    });
    el.btnToggleSlices.addEventListener('click', () => dilimleriAc(el.slicesContainer.hidden));
    const kapat = document.getElementById('btnDilimKapat');
    if (kapat) kapat.addEventListener('click', () => { dilimleriAc(false); el.promptInput.focus(); });
    el.btnFormatPrompt.addEventListener('click', formatPromptStandard);
    el.btnAiEnhancePrompt.addEventListener('click', () => openAiPromptModal({ type: 'main' }));
    initAiPromptModalListeners();
    el.btnOptimizeAndDistributePrompt.addEventListener('click', optimizeAndDistributePrompt);
    el.btnClearPrompt.addEventListener('click', () => {
      if (el.promptInput.value.trim()) istemiDegistir('', 'İstem temizlendi.');
      el.promptInput.focus();
    });
    el.btnApplySlices.addEventListener('click', composeSlicesIntoPrompt);
    el.slicesContainer.addEventListener('input', savePersistedInputs);
  }

  // İstemi betikle değiştirir. Yazılmış bir istem kaybolacaksa bildirimde "Geri al" çıkar.
  function istemiDegistir(yeni, bildirim = '') {
    const eski = el.promptInput.value;
    const yaz = (metin) => {
      el.promptInput.value = metin;
      updatePromptCounters();
      savePersistedInputs();
    };
    yaz(yeni);
    if (bildirim && eski.trim() && eski.trim() !== yeni.trim()) {
      vtBildir(bildirim, 'bilgi', { sure: 8000, eylem: { metin: 'Geri al', calistir: () => yaz(eski) } });
    }
  }

  // Alanın altındaki satır: normalde ipucu, istem sınıra yaklaşınca sayaç
  function updatePromptCounters() {
    if (!el.istemIpucu) return;
    const boy = el.promptInput.value.length;
    el.istemIpucu.textContent = boy > ISTEM_SINIRI * 0.9
      ? `${vtSayi(boy, 0)} / ${vtSayi(ISTEM_SINIRI, 0)} karakter`
      : 'Model İngilizceyi daha iyi anlar. Türkçe yazıp çevirebilirsiniz.';
  }

  // =========================================================================
  // 6.2 ZAMAN DİLİMLERİ
  // =========================================================================
  function dilimleriAc(acik) {
    el.slicesContainer.hidden = !acik;
    if (el.btnToggleSlices.setAttribute) el.btnToggleSlices.setAttribute('aria-expanded', acik ? 'true' : 'false');
    if (acik) {
      updateTimeSliceLabels();
      el.slicesContainer.scrollIntoView({ block: 'nearest' });
      el.sliceInput1.focus();
    }
  }

  // Dört eşit dilimin sınırları, saniye: ['0', '2.2', '4.4', '6.5', '8.7']
  function dilimSinirlari(kare = state.frames) {
    const sn = getFrameDuration(kare);
    return ['0', ...[1, 2, 3, 4].map(i => (sn * i / 4).toFixed(1))];
  }

  function updateTimeSliceLabels() {
    const s = dilimSinirlari();
    [el.sliceLabel1, el.sliceLabel2, el.sliceLabel3, el.sliceLabel4].forEach((etiket, i) => {
      if (etiket) etiket.textContent = `${vtSayi(s[i])}-${vtSayi(s[i + 1])} sn`;
    });
  }

  // Modelin beklediği kalıp: [0 to 2.2 s] ... ; sonra karakter, ortam ve ses katmanları
  function composeSlicesIntoPrompt() {
    const s = dilimSinirlari();
    const bos = [
      'subject begins initial movement smoothly facing forward',
      'subject advances closer in steady pace with growing expression',
      'subject reaches front foreground engaging directly with the camera',
      'subject holds final confident posture with subtle natural motions',
    ];
    const dilimler = [el.sliceInput1, el.sliceInput2, el.sliceInput3, el.sliceInput4]
      .map((girdi, i) => `[${s[i]} to ${s[i + 1]} s] ${girdi.value.trim() || bos[i]}.`).join(' ');
    const ortam = el.sliceDesc.value.trim() || 'a character in cozy ambient lighting; photorealistic cinematic style, 35mm grain, realistic physics';
    const kalip = `One continuous shot with no cuts, no edits and no transitions, static camera at eye level: ${dilimler} ${ortam};`;
    istemiDegistir(`${kalip} ${sesKatmani()}`, 'Dilimler isteme yazıldı.');
  }

  // =========================================================================
  // 6.3 BİÇİMİ TAMAMLA
  // =========================================================================
  function formatPromptStandard() {
    const eski = el.promptInput.value.trim();
    if (!eski) {
      vtAlanHatasi(el.promptInput, 'İstem boş. Çekilecek görüntüyü yazın.');
      return;
    }
    let p = eski;
    if (!p.toLowerCase().includes('one continuous shot')) {
      p = `One continuous shot with no cuts, no edits and no transitions, static camera at eye level: ${p}`;
    }
    if (!p.toLowerCase().includes('audio:')) {
      p += state.audioEnabled
        ? '; audio: foreground clear voice, mid subtle footsteps, background quiet room tone; no music'
        : '; audio: no speech, no music';
    }
    if (!p.toLowerCase().includes('no music')) p += '; no music';
    p = p.replace(/\s+/g, ' ');
    if (p === eski) {
      vtBildir('İstemde eksik kalıp yok.', 'bilgi');
      return;
    }
    istemiDegistir(p, 'Eksik kalıplar isteme eklendi.');
  }
