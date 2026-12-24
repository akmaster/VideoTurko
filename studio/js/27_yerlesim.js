// VideoTurko Studio: 15.7. Yerleşim yardımcıları (Gelişmiş, ses, profil, galeri)
// Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 15.7. LAYOUT HELPERS: ADVANCED PANEL, SOUND HUB, SPEED PROFILES, GALLERY
  // =========================================================================
  function initAdvancedPanel() {
    const det = el.advancedSettings;
    if (!det) return;
    let open = false;
    try { open = localStorage.getItem('vt_advanced_open') === '1'; } catch (e) { open = false; }
    det.open = open;
    det.addEventListener('toggle', () => {
      try { localStorage.setItem('vt_advanced_open', det.open ? '1' : '0'); } catch (e) {}
    });
  }

  // Opens "Gelişmiş" (used when another control needs to show something inside it).
  function openAdvanced() {
    if (el.advancedSettings && !el.advancedSettings.open) el.advancedSettings.open = true;
  }

  // ---- Video speed profiles (GET /api/status "profiles") ---------------------
  function getActiveProfile() {
    if (!state.activeProfileId || !state.profilesAvailable) return null;
    return (state.profiles || []).find(p => p && p.id === state.activeProfileId) || null;
  }

  function initVideoProfiles() {
    try { state.activeProfileId = localStorage.getItem('vt_video_profile') || ''; } catch (e) { state.activeProfileId = ''; }
    if (el.videoProfileSelect) {
      el.videoProfileSelect.addEventListener('change', () => setVideoProfile(el.videoProfileSelect.value));
    }
  }

  function applyProfilesStatus(data) {
    const info = data && data.profiles;
    const available = !!(info && info.available && Array.isArray(info.list) && info.list.length);
    const list = available ? info.list.filter(p => p && p.id) : [];
    const sig = JSON.stringify([available, list, info && info.reason]);
    if (sig === state.profilesSig) return;
    state.profilesSig = sig;
    state.profilesAvailable = available;
    state.profiles = list;

    if (el.videoProfileSelect) {
      const opts = ['<option value="">Yok</option>'].concat(list.map(p => {
        const frames = Array.isArray(p.frames) && p.frames.length ? `, ${p.frames.join(' ya da ')} kare` : '';
        return `<option value="${escapeHtml(p.id)}">${escapeHtml(p.label || p.id)} (${p.width}x${p.height}${frames})</option>`;
      }));
      el.videoProfileSelect.innerHTML = opts.join('');
    }
    const wanted = state.activeProfileId;
    if (wanted && !list.some(p => p.id === wanted)) {
      // remembered profile is not offered by this server/card: fall back to standard settings
      state.activeProfileId = '';
    }
    setVideoProfile(state.activeProfileId, { silent: true });
  }

  function setVideoProfile(id, opts = {}) {
    const prev = getActiveProfile();
    state.activeProfileId = (id && state.profilesAvailable && (state.profiles || []).some(p => p.id === id)) ? id : '';
    try { localStorage.setItem('vt_video_profile', state.activeProfileId); } catch (e) {}
    const profile = getActiveProfile();
    if (el.videoProfileSelect && el.videoProfileSelect.value !== state.activeProfileId) el.videoProfileSelect.value = state.activeProfileId;

    if (profile) {
      if (!prev) state.preProfileRes = { w: state.width, h: state.height };
      if (state.mode !== 'photo') {
        setResolution(profile.width, profile.height);
        syncResolutionUI(profile.width, profile.height);
        const def = parseInt(profile.default_frames, 10);
        const target = (Array.isArray(profile.frames) && profile.frames.includes(state.frames)) ? state.frames
          : (def || (profile.frames || [])[0] || state.frames);
        const idx = FRAME_SEQUENCE.indexOf(target);
        setFrameIndex(idx !== -1 ? idx : FRAME_SEQUENCE.indexOf(state.frames));
      }
      if (el.videoProfileHint) {
        el.videoProfileHint.textContent = `Boyut ${profile.width}x${profile.height}, süre ${(profile.frames || []).join(' ya da ')} kare olur. İlk ve son kareyle kullanılmaz.`;
        el.videoProfileHint.style.display = 'block';
      }
    } else {
      if (prev && state.preProfileRes && state.mode !== 'photo') {
        setResolution(state.preProfileRes.w, state.preProfileRes.h);
        syncResolutionUI(state.preProfileRes.w, state.preProfileRes.h);
      }
      state.preProfileRes = null;
      if (el.videoProfileHint) el.videoProfileHint.style.display = 'none';
      if (prev && state.mode !== 'photo') setFrameIndex(FRAME_SEQUENCE.indexOf(state.frames));
    }
    updateTurboCardUI();
    updateFlfCap();
    updatePhotoControlsVisibility();
  }

  // ---- Gallery search & refresh ----------------------------------------------
  function initGalleryTools() {
    if (el.gallerySearchInput) {
      el.gallerySearchInput.addEventListener('input', () => {
        state.gallerySearch = (el.gallerySearchInput.value || '').trim().toLocaleLowerCase('tr');
        renderGallery(state.allRuns || []);
      });
    }
    if (el.btnRefreshGallery) {
      el.btnRefreshGallery.addEventListener('click', async () => {
        el.btnRefreshGallery.disabled = true;
        try { await fetchRuns(); } finally { el.btnRefreshGallery.disabled = false; }
      });
    }
  }

  // =========================================================================
  // 15.8. ORTAK KONTROLLER: bölütlü seçim ve kaydırıcı
  // =========================================================================
  // .bolutlu içindeki düğmelerde betiklerin yazdığı .active sınıfı ekran okuyucuya aria-pressed olarak gider.
  function initBolutluler() {
    if (typeof MutationObserver === 'undefined') return;
    const yaz = (d) => d.setAttribute('aria-pressed', d.classList.contains('active') ? 'true' : 'false');
    const izle = new MutationObserver(ks => ks.forEach(k => { if (k.target.matches('.bolutlu > button')) yaz(k.target); }));
    document.querySelectorAll('.bolutlu').forEach(b => {
      b.querySelectorAll('button').forEach(yaz);
      izle.observe(b, { subtree: true, attributes: true, attributeFilter: ['class'] });
    });
  }

  // Kaydırıcının dolu kısmı (--dolu). Değeri betikle değişen sürgüler için her tıklamadan sonra da yazılır.
  function kaydiricilariYaz() {
    document.querySelectorAll('input[type="range"]:not(.oynatici-iz)').forEach(k => {
      const en = parseFloat(k.max || 100) - parseFloat(k.min || 0);
      k.style.setProperty('--dolu', `${en ? (100 * (k.value - (k.min || 0)) / en).toFixed(1) : 0}%`);
    });
  }

  function initKaydiricilar() {
    ['input', 'change', 'click'].forEach(ad => document.addEventListener(ad, () => setTimeout(kaydiricilariYaz, 0)));
    kaydiricilariYaz();
  }
