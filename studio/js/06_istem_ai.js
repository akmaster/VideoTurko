// VideoTurko Studio: 6a. İstemi yerel senaryo modeliyle İngilizceye çevirme
// Pencereyi Üret, film sahnesi, onay ekranı ve toplu sahne çevirisi kullanır:
//   openAiPromptModal({ type: 'main' })
//   openAiPromptModal({ type: 'scene', index, textarea, frameRef, frames, label })   sonuç textarea.value'ya ve sahneye yazılır
//   openAiPromptModal({ type: 'approval', frameRef, frames, label })                 sonuç #approvalPromptInput'a yazılır
//   openAiPromptModal({ type: 'batch_scenes' })                                      dolu bütün sahneler sırayla çevrilir

  // Pencereyi kapatan düğmeler ve pencerenin dışı. İçeride başlayan bir seçim dışarıda biterse kapanmaz.
  function pencereyiBagla(pencere, ...dugmeler) {
    if (!pencere) return;
    const kapat = () => { pencere.style.display = 'none'; };
    dugmeler.forEach(d => { if (d) d.addEventListener('click', kapat); });
    let disaridaBasti = false;
    pencere.addEventListener('pointerdown', (e) => { disaridaBasti = e.target === pencere; });
    pencere.addEventListener('click', (e) => { if (disaridaBasti && e.target === pencere) kapat(); });
  }

  // =========================================================================
  // 6a.1 SON SEÇİMLER
  // =========================================================================
  function loadAiPromptPrefs() {
    try {
      const p = JSON.parse(localStorage.getItem('vt_ai_prompt_prefs') || 'null');
      if (!p) return;
      if (p.modelVariant === 'censored' || p.modelVariant === 'uncensored') state.aiModelVariant = p.modelVariant;
      // Eski kayıtta "Video" varsayılandı ve metni baştan yazıyordu: çeviri düğmesi artık birebir başlar
      if (p.surum === 2 && p.mode && AI_MODE_LABELS[p.mode]) state.aiPromptMode = p.mode;
      if (p.frameRef) state.aiPromptFrameRef = p.frameRef;
      if (p.style) state.aiPromptStyle = p.style;
      if (typeof p.includeAudio === 'boolean') state.aiPromptIncludeAudio = p.includeAudio;
    } catch (e) { /* bozuk kayıt: varsayılanlar */ }
  }

  function saveAiPromptPrefs() {
    try {
      localStorage.setItem('vt_ai_prompt_prefs', JSON.stringify({
        surum: 2,
        modelVariant: state.aiModelVariant,
        mode: state.aiPromptMode,
        frameRef: state.aiPromptFrameRef,
        style: state.aiPromptStyle,
        includeAudio: state.aiPromptIncludeAudio,
      }));
    } catch (e) { /* depolama kapalı */ }
  }

  // =========================================================================
  // 6a.2 PENCERE
  // =========================================================================
  function initAiPromptModalListeners() {
    loadAiPromptPrefs();
    const sec = (secici, is) => document.querySelectorAll(secici).forEach(btn => btn.addEventListener('click', () => { is(btn.dataset); syncAiPromptModalControls(); }));
    sec('#aiModelVariantGrid [data-ai-variant]', d => { state.aiModelVariant = d.aiVariant === 'uncensored' ? 'uncensored' : 'censored'; });
    sec('#aiModeGrid [data-ai-mode]', d => {
      state.aiPromptMode = d.aiMode || 'cinematic';
      if (state.aiPromptMode === 'translate_only') state.aiPromptIncludeAudio = false;
      else if (state.aiPromptMode !== 'photo') state.aiPromptIncludeAudio = true;
      if (state.aiPromptMode === 'realistic_raw' && state.aiPromptStyle === 'auto') state.aiPromptStyle = 'zero_fx';
    });
    sec('#aiFrameRefGrid [data-ai-ref]', d => { state.aiPromptFrameRef = d.aiRef || 'none'; });
    const stil = document.getElementById('aiVisualStyleGrid');
    if (stil) stil.addEventListener('change', () => { state.aiPromptStyle = stil.value || 'auto'; });
    if (el.chkAiIncludeAudio) el.chkAiIncludeAudio.addEventListener('change', () => { state.aiPromptIncludeAudio = el.chkAiIncludeAudio.checked; });
    pencereyiBagla(el.aiPromptModal, el.btnCloseAiPromptModal, el.btnCancelAiPromptModal);
    if (el.btnConfirmAiEnhance) el.btnConfirmAiEnhance.addEventListener('click', enhancePromptWithQwen);
  }

  function syncAiPromptModalControls() {
    const isaretle = (secici, alan, deger) => document.querySelectorAll(secici).forEach(b => b.classList.toggle('active', b.dataset[alan] === deger));
    isaretle('#aiModelVariantGrid [data-ai-variant]', 'aiVariant', state.aiModelVariant);
    isaretle('#aiModeGrid [data-ai-mode]', 'aiMode', state.aiPromptMode);
    isaretle('#aiFrameRefGrid [data-ai-ref]', 'aiRef', state.aiPromptFrameRef);
    const stil = document.getElementById('aiVisualStyleGrid');
    if (stil) stil.value = state.aiPromptStyle;

    // Fotoğraf isteminde referans kare ve ses yoktur; toplu çeviride referansı her sahnenin bağlantısı belirler
    const foto = state.aiPromptMode === 'photo';
    const toplu = !!state.aiPromptTarget && state.aiPromptTarget.type === 'batch_scenes';
    const birebir = state.aiPromptMode === 'translate_only';      // hiçbir şey eklenmez: ekleme ayarları gizlenir
    if (el.aiFrameRefGroup) el.aiFrameRefGroup.hidden = foto || toplu || birebir;
    if (el.aiAudioToggleRow) el.aiAudioToggleRow.hidden = foto || birebir;
    if (stil && typeof stil.closest === 'function' && stil.closest('.ayar')) stil.closest('.ayar').hidden = birebir;
    if (el.chkAiIncludeAudio) el.chkAiIncludeAudio.checked = !foto && Boolean(state.aiPromptIncludeAudio);
  }

  function openAiPromptModal(hedef = null) {
    loadAiPromptPrefs();
    const target = hedef && hedef.type ? hedef : { type: 'main' };
    state.aiPromptTarget = target;
    const toplu = target.type === 'batch_scenes';
    const kaynakAlani = el.aiModalSourceInput && typeof el.aiModalSourceInput.closest === 'function' ? el.aiModalSourceInput.closest('.alan') : null;
    if (kaynakAlani) kaynakAlani.style.display = toplu ? 'none' : '';
    const baslik = document.getElementById('aiPromptBaslik');
    if (baslik) baslik.textContent = toplu ? 'Sahneleri İngilizceye çevir' : (target.label ? `İngilizceye çevir: ${target.label}` : 'İngilizceye çevir');
    if (el.btnConfirmAiEnhanceText) el.btnConfirmAiEnhanceText.textContent = toplu ? 'Hepsini çevir' : 'Çevir';
    ceviriHatasi('');

    if (!toplu && el.aiModalSourceInput) {
      el.aiModalSourceInput.value = target.type === 'scene'
        ? (target.textarea ? target.textarea.value : ((state.autoFilmScenes[target.index] || {}).prompt || ''))
        : (target.type === 'approval' ? (el.approvalPromptInput ? el.approvalPromptInput.value : '') : el.promptInput.value);
      if (el.aiModalSourceInput.removeAttribute) vtAlanHatasi(el.aiModalSourceInput, '');
      referansiSec(target);
    }
    syncAiPromptModalControls();
    senaryoModeliDurumu();
    if (!el.aiPromptModal) return;
    el.aiPromptModal.style.display = 'flex';
    // Odak bir an sonra taşınır: pencere kapanınca dönülecek düğme önce kaydedilir (js/00_arayuz vtPencereDegisti)
    setTimeout(() => {
      if (!toplu && el.aiModalSourceInput && !el.aiModalSourceInput.value.trim()) el.aiModalSourceInput.focus();
      else if (el.btnConfirmAiEnhance) el.btnConfirmAiEnhance.focus();
    }, 0);
  }

  // Yüklü kareye göre referans seçilir, neden seçildiği altında yazar
  function referansiSec(target) {
    let ipucu = '';
    if (target.type === 'scene' || target.type === 'approval') {
      state.aiPromptFrameRef = target.frameRef || 'none';
      if (state.aiPromptFrameRef === 'init_only') ipucu = 'Bu sahne bir kareden başlıyor.';
    } else if (state.mode !== 'photo' && (state.initImgPath || state.endImgPath)) {
      state.aiPromptFrameRef = state.initImgPath && state.endImgPath ? 'flf_both' : (state.initImgPath ? 'init_only' : 'end_only');
      ipucu = 'Yüklediğiniz kareye göre seçildi.';
    } else {
      state.aiPromptFrameRef = 'none';
    }
    if (state.mode === 'photo' && target.type === 'main' && state.aiPromptMode !== 'translate_only') state.aiPromptMode = 'photo';
    if (el.aiFrameRefHint) {
      el.aiFrameRefHint.textContent = ipucu;
      el.aiFrameRefHint.hidden = !ipucu;
    }
  }

  function closeAiPromptModal() {
    if (el.aiPromptModal) el.aiPromptModal.style.display = 'none';
  }

  // Kurulu olmayan senaryo modeli seçilemez
  async function senaryoModeliDurumu() {
    let v = null;
    try {
      const res = await fetch('/api/prompt/status');
      v = res.ok ? (await res.json()).variants : null;
    } catch (e) { v = null; }
    if (!v) return;
    const yok = (ad) => !!v[ad] && v[ad].ready === false;
    document.querySelectorAll('#aiModelVariantGrid [data-ai-variant]').forEach(b => {
      b.disabled = yok(b.dataset.aiVariant);
      b.title = b.disabled ? 'Kurulu değil' : '';
    });
    const hic = yok('censored') && yok('uncensored');
    if (yok(state.aiModelVariant) && !hic) {
      state.aiModelVariant = state.aiModelVariant === 'censored' ? 'uncensored' : 'censored';
      syncAiPromptModalControls();
    }
    ceviriDurumu.modelYok = hic;
    if (el.aiModelVariantHint) {
      el.aiModelVariantHint.hidden = !hic;
      // Çevir düğmesi kapanınca odak ortada kalmasın: sıradaki iş komutu kopyalamak
      if (hic && document.activeElement === el.btnConfirmAiEnhance) el.aiModelVariantHint.querySelector('button').focus();
    }
    ceviriDugmesi();
  }

  // =========================================================================
  // 6a.3 ÇEVİR
  // =========================================================================
  function ceviriHatasi(metin) {
    const kutu = document.getElementById('aiCeviriHatasi');
    const yer = document.getElementById('aiCeviriHataMetni');
    if (kutu) kutu.hidden = !metin;
    if (yer) yer.textContent = metin;
  }

  // Çevir düğmesi iki durumda kapalıdır: çeviri sürerken ve senaryo modeli kurulu değilken
  const ceviriDurumu = { suruyor: false, modelYok: false };

  function ceviriDugmesi() {
    if (el.btnConfirmAiEnhance) el.btnConfirmAiEnhance.disabled = ceviriDurumu.suruyor || ceviriDurumu.modelYok;
  }

  function ceviriSuruyor(metin) {
    const doner = document.getElementById('aiCeviriDoner');
    if (doner) doner.hidden = !metin;
    ceviriDurumu.suruyor = !!metin;
    ceviriDugmesi();
    if (el.btnConfirmAiEnhanceText) {
      const toplu = state.aiPromptTarget && state.aiPromptTarget.type === 'batch_scenes';
      el.btnConfirmAiEnhanceText.textContent = metin || (toplu ? 'Hepsini çevir' : 'Çevir');
    }
    if (el.btnAiEnhancePrompt) el.btnAiEnhancePrompt.disabled = !!metin;
    if (el.btnAiEnhanceText) el.btnAiEnhanceText.textContent = metin ? 'Çevriliyor' : 'İngilizceye çevir';
  }

  // Tek istem çevirir; hata kullanıcıya söylenecek cümleyle gelir
  async function istemiCevir(istem, ek) {
    let res;
    let data = {};
    try {
      res = await fetch('/api/prompt/enhance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.assign({
          prompt: istem,
          model_variant: state.aiModelVariant || 'censored',
          visual_style: state.aiPromptStyle,
        }, ek)),
      });
      data = await res.json();
    } catch (e) {
      throw new Error('Sunucuya ulaşılamıyor. Birkaç saniye sonra yeniden deneyin.');
    }
    if (res.ok && data.success && data.enhanced_prompt) return data.enhanced_prompt;
    appendLog(`Hata: çeviri yapılamadı: ${data.error || `HTTP ${res.status}`}`);
    if (res.status === 409) throw new Error('Üretim sürerken çeviri yapılamaz, bitince deneyin.');
    if (/bulunamad|hazirla/i.test(data.error || '')) throw new Error('Senaryo modeli kurulu değil.');
    throw new Error('Çeviri yapılamadı. İstemi kısaltıp yeniden deneyin.');
  }

  async function enhancePromptWithQwen() {
    const target = state.aiPromptTarget || { type: 'main' };
    saveAiPromptPrefs();
    ceviriHatasi('');
    if (target.type === 'batch_scenes') return sahneleriCevir();

    const istem = el.aiModalSourceInput.value.trim();
    if (!istem) return vtAlanHatasi(el.aiModalSourceInput, 'İstem boş. Çevrilecek metni yazın.');
    const foto = state.aiPromptMode === 'photo';
    ceviriSuruyor('Çevriliyor');
    try {
      const sonuc = await istemiCevir(istem, {
        mode: state.aiPromptMode,
        frame_ref: foto ? 'none' : state.aiPromptFrameRef,
        include_audio: !foto && state.aiPromptIncludeAudio,
        frames: target.frames || state.frames || 209,
        character_context: target.type === 'main' ? '' : karakterNotu(),
      });
      if (target.type === 'scene' && state.autoFilmScenes[target.index]) {
        state.autoFilmScenes[target.index].prompt = sonuc;
        if (target.textarea) target.textarea.value = sonuc;
        filmSahneleriniSakla();
      } else if (target.type === 'approval' && el.approvalPromptInput) {
        el.approvalPromptInput.value = sonuc;
      } else {
        istemiDegistir(sonuc, 'İstem çevrildi.');
      }
      closeAiPromptModal();
    } catch (e) {
      ceviriPencereAcikMi() ? ceviriHatasi(e.message) : vtBildir(e.message, 'dikkat');
    } finally {
      ceviriSuruyor('');
    }
  }

  // Sahneler sırayla: senaryo modeli kart belleğini tek başına kullanır
  async function sahneleriCevir() {
    const sahneler = state.autoFilmScenes || [];
    const dolu = sahneler.map((s, i) => ((s.prompt || '').trim() ? i : -1)).filter(i => i !== -1);
    if (!dolu.length) return ceviriHatasi('Sahnelerin istemi boş. Önce istemleri yazın.');
    if (el.btnAutoFilmBatchEnhance) el.btnAutoFilmBatchEnhance.disabled = true;
    let sira = 0;
    try {
      for (const i of dolu) {
        sira += 1;
        const s = sahneler[i];
        const zincir = i > 0 && s.baglanti === 'zincir';
        ceviriSuruyor(`Sahne ${i + 1} çevriliyor (${sira}/${dolu.length})`);
        s.prompt = await istemiCevir(s.prompt.trim(), {
          mode: state.aiPromptMode === 'photo' ? 'slices' : state.aiPromptMode,
          frame_ref: zincir ? 'init_only' : 'none',
          include_audio: state.aiPromptIncludeAudio,
          frames: s.frames || (zincir ? 192 : 209),
          character_context: karakterNotu(),
        });
        filmSahneleriniSakla();
        const alan = el.autoFilmScenesList && el.autoFilmScenesList.querySelectorAll('.film-scene-textarea')[i];
        if (alan) alan.value = s.prompt;
      }
      closeAiPromptModal();
      vtBildir(`${dolu.length} sahnenin istemi çevrildi.`, 'hazir');
    } catch (e) {
      const metin = `Sahne ${dolu[sira - 1] + 1} çevrilemedi. ${e.message}`;
      ceviriPencereAcikMi() ? ceviriHatasi(metin) : vtBildir(metin, 'dikkat');
    } finally {
      ceviriSuruyor('');
      if (el.btnAutoFilmBatchEnhance) el.btnAutoFilmBatchEnhance.disabled = false;
    }
  }

  function ceviriPencereAcikMi() {
    return !!el.aiPromptModal && el.aiPromptModal.style.display !== 'none';
  }

  function karakterNotu() {
    return el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value.trim() : '';
  }

  function filmSahneleriniSakla() {
    try { localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes)); } catch (e) { /* depolama dolu */ }
  }
