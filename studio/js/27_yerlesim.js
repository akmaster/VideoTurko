// VideoTurko Studio — 15.7. Yerleşim yardımcıları (Gelişmiş, ses, profil, galeri)
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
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

  function initAudioHubCollapse() {
    const btn = el.btnToggleAudioHub;
    const body = el.audioHubBody;
    if (!btn || !body) return;
    const apply = (open) => {
      body.hidden = !open;
      if (typeof btn.setAttribute === 'function') btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (btn.classList) btn.classList.toggle('open', open);
    };
    let open = false;
    try { open = localStorage.getItem('vt_audio_hub_open') === '1'; } catch (e) { open = false; }
    apply(open);
    btn.addEventListener('click', () => {
      open = !!body.hidden;
      apply(open);
      try { localStorage.setItem('vt_audio_hub_open', open ? '1' : '0'); } catch (e) {}
    });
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
      const opts = ['<option value="">Yok — standart ayarlar</option>'].concat(list.map(p => {
        const frames = Array.isArray(p.frames) && p.frames.length ? ` • ${p.frames.join('/')} kare` : '';
        return `<option value="${escapeHtml(p.id)}">${escapeHtml(p.label || p.id)} (${p.width}×${p.height}${frames})</option>`;
      }));
      el.videoProfileSelect.innerHTML = opts.join('');
    }
    if (el.videoProfileUnavailable) {
      // Field absent (older server): nothing. Present but unavailable: the reason is kept only as a
      // tooltip on the size card title; the technical text is not shown in the normal view.
      const reason = (info && !available)
        ? `Hız profilleri kullanılamıyor${info.reason ? `: ${info.reason}` : '.'}`
        : '';
      el.videoProfileUnavailable.textContent = reason;
      const sizeTitle = document.getElementById('sizeCardTitle');
      if (sizeTitle) sizeTitle.title = reason;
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
        el.videoProfileHint.textContent = `Boyut ${profile.width}×${profile.height}, kare ${(profile.frames || []).join(' / ')} olarak sabitlenir. İlk/son kare ve tek süreç bu profille kullanılmaz.`;
        el.videoProfileHint.style.display = 'block';
      }
      if (!opts.silent) appendLog(`[Hız profili] ${profile.label || profile.id} seçildi (${profile.width}x${profile.height}).`);
    } else {
      if (prev && state.preProfileRes && state.mode !== 'photo') {
        setResolution(state.preProfileRes.w, state.preProfileRes.h);
        syncResolutionUI(state.preProfileRes.w, state.preProfileRes.h);
      }
      state.preProfileRes = null;
      if (el.videoProfileHint) el.videoProfileHint.style.display = 'none';
      if (prev && !opts.silent) appendLog('[Hız profili] Kaldırıldı; standart ayarlar geçerli.');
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

