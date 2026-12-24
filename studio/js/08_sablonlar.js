// VideoTurko Studio: 7. Şablonlar (istem, süre, boyut ve ses metinleri; sunucuda saklanır)
  // =========================================================================
  // 7. ŞABLONLAR
  // =========================================================================
  function initPresetButtons() {
    loadPresets();
    if (el.presetButtons) {
      el.presetButtons.addEventListener('click', (e) => {
        const sil = e.target.closest('[data-sablon-sil]');
        const sec = e.target.closest('[data-sablon]');
        if (sil) deletePreset(sil.dataset.sablonSil);
        else if (sec) applyPreset(state.presets.find(p => String(p.id) === sec.dataset.sablon));
      });
    }
    initSavePresetModal();
  }

  async function loadPresets() {
    try {
      const res = await fetch('/api/presets');
      const data = await res.json();
      if (res.ok && data.success && Array.isArray(data.presets)) state.presets = data.presets;
    } catch (e) {
      console.warn('Şablonlar yüklenemedi:', e);
    }
    renderPresetButtons();
  }

  // Menüyü kapatıp odağı düğmesine verir: menüden açılan pencere ya da soru kapanınca odak oraya döner
  function menuyuKapat(kimlik) {
    const menu = document.getElementById(kimlik);
    if (menu && menu.matches && menu.matches(':popover-open')) menu.hidePopover();
    const dugme = document.querySelector(`[popovertarget="${kimlik}"]`);
    if (dugme && dugme.focus) dugme.focus({ preventScroll: true });
  }

  // Seçme ve silme ayrı düğmelerdir; ok tuşlarıyla yalnız .menu-oge'ler gezilir
  function kitaplikSatiri(tur, kimlik, ad, bilgi, ipucu, secili = false) {
    const k = vtKacis(kimlik);
    return `<div class="kitaplik-oge">
      <button type="button" class="menu-oge" data-${tur}="${k}"${secili ? ' aria-pressed="true"' : ''} title="${vtKacis(ipucu)}">
        <span class="kitaplik-ad">${vtKacis(ad)}</span>${bilgi ? `<span class="menu-sag">${vtKacis(bilgi)}</span>` : ''}
      </button>
      <button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-${tur}-sil="${k}" aria-label="${vtKacis(ad)}, sil" title="Sil">${ikon('sil')}</button>
    </div>`;
  }

  function renderPresetButtons() {
    if (!el.presetButtons) return;
    el.presetButtons.innerHTML = (state.presets || []).length
      ? state.presets.map(p => kitaplikSatiri('sablon', p.id, p.name, p.frames ? `${vtSayi(p.frames / 24)} sn` : '', String(p.prompt || '').slice(0, 300))).join('')
      : '<p class="kitaplik-bos">Henüz şablon yok</p>';
  }

  // Şablonlar video içindir. Fotoğraf modunda yalnız istemi alınır, süre ve boyut fotoğrafı bozmaz.
  function applyPreset(preset) {
    if (!preset) return;
    if (state.mode !== 'photo') {
      const w = preset.width || 640;
      const h = preset.height || 384;
      const profile = getActiveProfile();
      if (profile && (profile.width !== w || profile.height !== h)) setVideoProfile('');
      const i = FRAME_SEQUENCE.indexOf(preset.frames);
      if (i !== -1) setFrameIndex(i);
      setResolution(w, h);
      syncResolutionUI(w, h);
      if (preset.voice !== undefined) el.audioVoice.value = preset.voice;
      if (preset.action !== undefined) el.audioAction.value = preset.action;
      if (preset.ambience !== undefined) el.audioAmbience.value = preset.ambience;
      uretOzetYaz();
    }
    istemiDegistir(preset.prompt || '', `${preset.name} şablonu yüklendi.`);
  }

  async function deletePreset(kimlik) {
    const p = state.presets.find(x => String(x.id) === String(kimlik));
    if (!p) return;
    menuyuKapat('sablonMenusu');
    const onay = await vtOnay({
      baslik: 'Şablon silinsin mi?',
      metin: `${p.name} şablonu silinir, geri alınamaz. Bu şablonla üretilen videolar durur.`,
      onayMetni: 'Şablonu sil', yikici: true,
    });
    if (!onay) return;
    try {
      const res = await fetch('/api/presets/delete', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: p.id })
      });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || `HTTP ${res.status}`);
      state.presets = data.presets;
      renderPresetButtons();
    } catch (e) {
      appendLog(`Hata: şablon silinemedi: ${e.message || e}`);
      vtBildir('Şablon silinemedi. Yeniden deneyin.', 'dikkat');
    }
  }

  // ---- Kaydetme penceresi ----
  function initSavePresetModal() {
    if (!el.btnOpenSavePresetModal || !el.savePresetModal) return;
    pencereyiBagla(el.savePresetModal, el.btnCloseSavePresetModal, el.btnCancelSavePresetModal);
    el.btnOpenSavePresetModal.addEventListener('click', () => {
      const istem = el.promptInput.value.trim();
      if (!istem) {
        vtAlanHatasi(el.promptInput, 'İstem boş. Çekilecek görüntüyü yazın.');
        return;
      }
      menuyuKapat('sablonMenusu');
      const v = sablonAyarlari();
      el.presetPromptPreview.value = istem;
      el.presetTitleInput.value = '';
      vtAlanHatasi(el.presetTitleInput, '');
      const not = document.getElementById('presetAyarNotu');
      if (not) not.textContent = `Birlikte kaydedilir: ${vtSureKare(v.frames)}, ${v.width}x${v.height}, ses metinleri.`;
      el.savePresetModal.style.display = 'flex';
      setTimeout(() => el.presetTitleInput.focus(), 60);
    });
    el.presetTitleInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); sablonKaydet(); } });
    el.btnConfirmSavePreset.addEventListener('click', sablonKaydet);
  }

  // Fotoğraf modundayken de videonun süresi ve boyutu saklanır
  function sablonAyarlari() {
    const foto = state.mode === 'photo';
    return {
      frames: (foto ? state.savedVideoFrames : state.frames) || 209,
      width: (foto ? state.savedVideoWidth : state.width) || 640,
      height: (foto ? state.savedVideoHeight : state.height) || 384,
    };
  }

  async function sablonKaydet() {
    const ad = el.presetTitleInput.value.trim();
    const istem = el.presetPromptPreview.value.trim();
    if (!ad) return vtAlanHatasi(el.presetTitleInput, 'Ad boş, bir ad yazın.');
    if (!istem) return vtAlanHatasi(el.presetPromptPreview, 'İstem boş. Çekilecek görüntüyü yazın.');
    el.btnConfirmSavePreset.disabled = true;
    try {
      const res = await fetch('/api/presets', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: ad, prompt: istem, ...sablonAyarlari(),
          voice: el.audioVoice.value, action: el.audioAction.value, ambience: el.audioAmbience.value,
        })
      });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || `HTTP ${res.status}`);
      state.presets = data.presets;
      renderPresetButtons();
      el.savePresetModal.style.display = 'none';
      vtBildir('Şablon kaydedildi.', 'hazir');
    } catch (e) {
      appendLog(`Hata: şablon kaydedilemedi: ${e.message || e}`);
      vtAlanHatasi(el.presetTitleInput, 'Şablon kaydedilemedi. Yeniden deneyin.');
    } finally {
      el.btnConfirmSavePreset.disabled = false;
    }
  }
