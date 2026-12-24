// VideoTurko Studio: 10-11. Boyut, tohum, kapalı bölümlerin özet satırları
  // =========================================================================
  // 10. BOYUT
  // =========================================================================
  // Seçenekler: video ve her fotoğraf modeli için [en, boy]. Yön adı boyuttan çıkar.
  const Z_QWEN_BOYUTLARI = [[768, 1344], [1344, 768], [1024, 1024], [512, 512]];
  const BOYUTLAR = {
    video: [[640, 384], [384, 640], [832, 480], [896, 512]],
    z_image_turbo: Z_QWEN_BOYUTLARI,
    qwen_edit: Z_QWEN_BOYUTLARI,
    qwen_edit_2511: Z_QWEN_BOYUTLARI,
    realvis_xl: [[1024, 1024], [1152, 896], [896, 1152], [1344, 768], [768, 1344]],
    minimax_h3: [[640, 384], [384, 640]],
  };
  const yonAdi = (w, h) => (w === h ? '1:1' : (h > w ? 'Dikey' : 'Yatay'));

  function boyutListesi(tur = state.mode, model = state.photoEngine) {
    return BOYUTLAR[tur === 'photo' ? model : 'video'] || BOYUTLAR.video;
  }

  function ozelBoyutOlur() {
    return state.mode !== 'photo' || !!getPhotoCaps(state.photoEngine).resolution;
  }

  function initResolutionControls() {
    if (!el.boyutSecimi) return;
    el.boyutSecimi.addEventListener('change', () => {
      kareBoyutNotu('');
      if (el.boyutSecimi.value === 'ozel') {
        boyutuGoster(state.width, state.height, true);
        if (el.inputCustomW.select) { el.inputCustomW.focus(); el.inputCustomW.select(); }
        return;
      }
      const [w, h] = el.boyutSecimi.value.split('x').map(Number);
      setResolution(w, h);
      syncResolutionUI(w, h);
    });
    [el.inputCustomW, el.inputCustomH].forEach(g => {
      g.addEventListener('input', () => setResolution(parseInt(el.inputCustomW.value, 10) || 0, parseInt(el.inputCustomH.value, 10) || 0));
      // Yazma bitince en yakın geçerli sayıya çekilir: 500 yazılırsa 512 olur
      g.addEventListener('change', () => {
        g.value = Math.max(256, Math.min(2048, Math.round((parseInt(g.value, 10) || 0) / 32) * 32));
        setResolution(parseInt(el.inputCustomW.value, 10), parseInt(el.inputCustomH.value, 10));
      });
    });
  }

  function setResolution(w, h) {
    state.width = w;
    state.height = h;
    validateResolution();
    savePersistedInputs();
  }

  // Seçimi state'e göre çizer. Listede olmayan boyut "Özel boyut" sayılır.
  function syncResolutionUI(w, h) {
    boyutuGoster(w, h, false);
  }

  function boyutuGoster(w, h, ozel) {
    if (!el.boyutSecimi) return;
    const liste = boyutListesi();
    const eslesen = !ozel && liste.some(([bw, bh]) => bw === w && bh === h);
    state.customResActive = !eslesen;
    const html = liste.map(([bw, bh]) => `<option value="${bw}x${bh}">${yonAdi(bw, bh)} ${bw}x${bh}</option>`).join('')
      + (ozelBoyutOlur() || !eslesen ? '<option value="ozel">Özel boyut</option>' : '');
    if (el.boyutSecimi.dataset.liste !== html) {
      el.boyutSecimi.innerHTML = html;
      el.boyutSecimi.dataset.liste = html;
    }
    el.boyutSecimi.value = eslesen ? `${w}x${h}` : 'ozel';
    if (el.customResInputs) el.customResInputs.hidden = eslesen;
    if (!eslesen) {
      el.inputCustomW.value = w;
      el.inputCustomH.value = h;
    }
    validateResolution();
  }

  // Boyutun altındaki satır: hata, yoksa seçimin bilinmesi gereken sonucu
  function validateResolution() {
    const w = state.width;
    const h = state.height;
    const foto = state.mode === 'photo';
    const kat = w % 32 === 0 && h % 32 === 0;
    const sinir = foto ? (w >= 256 && h >= 256 && w <= 2048 && h <= 2048) : (w * h >= 640 * 384);
    const profil = foto ? null : getActiveProfile();
    let not = '';
    if (!kat || !sinir) {
      not = foto
        ? '32\'nin katı, 256 ile 2048 piksel arası olmalı.'
        : 'Genişlik ve yükseklik 32\'nin katı olmalı; görüntü 640x384 boyutundan küçük olamaz.';
    } else if (profil) {
      not = 'Boyutu Gelişmiş altındaki hazır ayar belirliyor.';
    } else if (!foto && w * h > 640 * 384 * 1.2) {
      not = 'Daha ayrıntılı, daha uzun sürer.';
    } else if (foto && state.photoEngine === 'realvis_xl' && state.customResActive && w * h < 1024 * 1024 * 0.8) {
      not = 'Bu model küçük boyutu kendi en yakın boyutuna büyütür.';
    }
    if (el.resEngineHint) {
      el.resEngineHint.textContent = not;
      el.resEngineHint.hidden = !not;
      el.resEngineHint.classList.toggle('alan-hata', !kat || !sinir);
    }
    if (el.boyutSecimi) el.boyutSecimi.disabled = !!profil;
    return kat && sinir;
  }

  // ---- Yüklenen karenin yönüne uy: ağız, saç ve yüz kadrajın dışında kalmasın ----
  function kareBoyutNotu(metin) {
    const not = document.getElementById('kareBoyutNotu');
    if (!not) return;
    not.textContent = metin;
    not.hidden = !metin;
  }

  function checkAndApplyAspectMatch(src) {
    if (!src) return;
    const img = new Image();
    img.onload = () => {
      const nw = img.naturalWidth;
      const nh = img.naturalHeight;
      const foto = state.mode === 'photo';
      if (!nw || !nh || (!foto && getActiveProfile())) return;
      const yon = yonAdi(nw, nh);
      // Videoda yön tutuyorsa seçilen boyut kalır; fotoğrafta orana en yakın boyut aranır
      if (!foto && yon === yonAdi(state.width, state.height)) return;
      const fark = ([w, h]) => Math.abs(w / h - nw / nh);
      const enYakin = (liste) => liste.slice().sort((a, b) => fark(a) - fark(b) || b[0] * b[1] - a[0] * a[1])[0];
      const ayniYon = boyutListesi().filter(([w, h]) => yonAdi(w, h) === yon);
      // Videoda hazır kare boyut yok, 512x512 en küçük alanı sağlar
      const [w, h] = ayniYon.length ? enYakin(ayniYon) : (foto ? enYakin(boyutListesi()) : [512, 512]);
      if (w === state.width && h === state.height) return;
      setResolution(w, h);
      syncResolutionUI(w, h);
      kareBoyutNotu(`Boyut görsele göre ${yonAdi(w, h).toLocaleLowerCase('tr-TR')} yapıldı: ${w}x${h}`);
    };
    img.src = src;
  }

  // =========================================================================
  // 11. TOHUM
  // =========================================================================
  function applySeedLockState(locked, specificSeed = null) {
    state.isSeedLocked = !!locked;
    if (state.isSeedLocked) {
      const verilen = parseInt(specificSeed, 10);
      const yazili = parseInt(el.seedInput ? el.seedInput.value.trim() : '', 10);
      state.seed = verilen >= 0 ? verilen : (yazili >= 0 ? yazili : (state.currentSeed || 42));
    } else {
      state.seed = null;
    }
    if (el.seedInput) el.seedInput.value = state.isSeedLocked ? state.seed : '';
    if (el.btnLockSeed) {
      const ad = state.isSeedLocked ? 'Tohumu serbest bırak' : 'Tohumu sabitle';
      el.btnLockSeed.title = ad;
      if (el.btnLockSeed.setAttribute) {
        el.btnLockSeed.setAttribute('aria-label', ad);
        el.btnLockSeed.setAttribute('aria-pressed', state.isSeedLocked ? 'true' : 'false');
      }
    }
    uretOzetYaz();
  }

  function initSeedControls() {
    applySeedLockState(false);
    const sakla = (locked, seed) => { applySeedLockState(locked, seed); savePersistedInputs(); };
    if (el.btnLockSeed) el.btnLockSeed.addEventListener('click', () => sakla(!state.isSeedLocked));
    if (el.btnDiceSeed) el.btnDiceSeed.addEventListener('click', () => sakla(true, Math.floor(Math.random() * 2147483647) + 1));
    if (el.seedInput) {
      el.seedInput.addEventListener('input', () => {
        const rakam = el.seedInput.value.replace(/\D/g, '').slice(0, 10);
        sakla(!!rakam, rakam ? Math.min(parseInt(rakam, 10), 2147483647) : null);     // sunucunun kabul ettiği en büyük tohum
      });
    }
    if (el.btnUseCurrentSeed) {
      el.btnUseCurrentSeed.addEventListener('click', () => {
        const s = state.currentSeed || parseInt(el.playerSeedVal && el.playerSeedVal.textContent, 10);
        if (!s) return;
        sakla(true, s);
        openAdvanced();
        el.seedInput.scrollIntoView({ block: 'nearest' });
      });
    }
  }

  // =========================================================================
  // 11.5 ÖZET SATIRLARI: kapalı bölüm ne ayarlı olduğunu söyler
  // =========================================================================
  function uretOzetYaz() {
    const yaz = (id, parcalar) => {
      const n = document.getElementById(id);
      if (n) n.textContent = parcalar.filter(Boolean).join(', ');
    };
    const tohum = state.isSeedLocked ? `tohum ${state.seed}` : 'tohum her üretimde yeni';
    if (state.mode === 'photo') {
      const p = (window.vtPhotoAdvanced && window.vtPhotoAdvanced.payload && window.vtPhotoAdvanced.payload()) || {};
      const degisen = [p.steps && `${p.steps} adım`, p.cfg_scale !== undefined && `CFG ${vtSayi(p.cfg_scale)}`, p.sampling_method, p.scheduler, p.flow_shift && `flow shift ${vtSayi(p.flow_shift)}`].filter(Boolean);
      yaz('gelismisOzet', [degisen.length ? degisen.join(', ') : 'Model varsayılanı', tohum]);
    } else {
      const profil = getActiveProfile();
      const tek = document.getElementById('tekAsamaSatiri');
      yaz('gelismisOzet', [profil && (profil.label || profil.id), `${state.fps || 24} fps`,
        tek && tek.hidden === false && !state.singleProcess && 'iki aşama', tohum]);
    }
    const dolu = (g) => !!(g && String(g.value || '').trim());
    const katmanlar = [dolu(el.audioVoice) && 'konuşma', dolu(el.audioAction) && 'hareket sesi', dolu(el.audioAmbience) && 'ortam sesi'].filter(Boolean);
    const ses = katmanlar.join(', ');
    yaz('sesOzet', [!state.audioEnabled ? 'Kapalı' : (ses ? ses[0].toLocaleUpperCase('tr-TR') + ses.slice(1) : 'Açık')]);
  }
