/* VideoTurko Studio: panodan (Ctrl+V, Yapıştır düğmesi) ve sürükleyerek görsel yükleme.
   Üret, kolaj, karakter ve mini dizi aynı modülü kullanır: vtImageClipboard.registerZone({ id, container, onFile, ... }) */
(() => {
  'use strict';

  const ACCEPTED_DIRECT_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp']);
  const zones = [];
  const pState = { hoveredId: null, lastFocusedId: null, wired: false };

  // Eklenen görsel zaten alanda görünür; yalnız sorun olursa bildirilir
  function uyar(metin) {
    if (typeof vtBildir === 'function') vtBildir(metin, 'dikkat');
  }

  function isElementVisible(node) {
    let cur = node;
    while (cur && cur.nodeType !== 9) {
      if (cur.style && cur.style.display === 'none') return false;
      if (typeof window.getComputedStyle === 'function' && cur.ownerDocument === document) {
        try {
          const st = window.getComputedStyle(cur);
          if (st && (st.display === 'none' || st.visibility === 'hidden')) return false;
        } catch (_) {}
      }
      cur = cur.parentElement || cur.parentNode;
      if (!cur || cur === document.documentElement) break;
    }
    return Boolean(node);
  }

  function buildPastedFilename(origName, mimeType) {
    const clean = String(origName || '').trim();
    if (clean && clean.toLowerCase() !== 'image.png' && clean.toLowerCase() !== 'blob') return clean;
    const ext = mimeType === 'image/jpeg' ? 'jpg' : (mimeType === 'image/webp' ? 'webp' : 'png');
    const now = new Date();
    const pad = (n) => String(n).padStart(2, '0');
    const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
    return `pano_${stamp}.${ext}`;
  }

  function extractImageFromDataTransfer(dt) {
    if (!dt) return null;
    if (dt.items && dt.items.length) {
      for (let i = 0; i < dt.items.length; i++) {
        const item = dt.items[i];
        if (item.kind === 'file' && item.type && item.type.startsWith('image/')) {
          const f = item.getAsFile();
          if (f) return f;
        }
      }
    }
    if (dt.files && dt.files.length) {
      for (let i = 0; i < dt.files.length; i++) {
        const f = dt.files[i];
        if (f && (!f.type || f.type.startsWith('image/'))) return f;
      }
    }
    return null;
  }

  function normalizeImageFile(file) {
    if (!file) return Promise.resolve(null);
    const mime = String(file.type || '').toLowerCase();
    const named = (f) => {
      const targetName = buildPastedFilename(f.name, f.type || 'image/png');
      if (f.name === targetName) return f;
      try { return new File([f], targetName, { type: f.type || 'image/png' }); } catch (_) { return f; }
    };
    if (ACCEPTED_DIRECT_TYPES.has(mime)) return Promise.resolve(named(file));
    if (typeof Image !== 'function' || typeof URL === 'undefined' || !URL.createObjectURL) {
      return Promise.resolve(named(file));
    }
    return new Promise((resolve) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        try {
          const canvas = document.createElement('canvas');
          canvas.width = img.naturalWidth || img.width || 640;
          canvas.height = img.naturalHeight || img.height || 384;
          const ctx = canvas.getContext('2d');
          ctx.drawImage(img, 0, 0);
          canvas.toBlob((blob) => {
            URL.revokeObjectURL(url);
            if (!blob) return resolve(named(file));
            const fn = buildPastedFilename('', 'image/png');
            try { resolve(new File([blob], fn, { type: 'image/png' })); } catch (_) { resolve(blob); }
          }, 'image/png');
        } catch (_) {
          URL.revokeObjectURL(url);
          resolve(named(file));
        }
      };
      img.onerror = () => { URL.revokeObjectURL(url); resolve(named(file)); };
      img.src = url;
    });
  }

  function flashZone(container) {
    if (!container || !container.classList) return;
    container.classList.remove('vt-paste-flash');
    void container.offsetWidth;
    container.classList.add('vt-paste-flash');
    setTimeout(() => container.classList.remove('vt-paste-flash'), 750);
  }

  async function dispatchImageToZone(zone, rawFile, source = 'paste') {
    if (!zone || !rawFile || typeof zone.onFile !== 'function') return false;
    const file = await normalizeImageFile(rawFile);
    flashZone(zone.container);
    await zone.onFile(file, source);
    return true;
  }

  async function readClipboardImage() {
    if (!navigator.clipboard || typeof navigator.clipboard.read !== 'function') return null;
    const clipItems = await navigator.clipboard.read();
    for (const item of clipItems) {
      const imgType = (item.types || []).find((t) => t.startsWith('image/'));
      if (imgType) {
        const blob = await item.getType(imgType);
        const fn = buildPastedFilename('', imgType);
        try { return new File([blob], fn, { type: imgType }); } catch (_) { return blob; }
      }
    }
    return null;
  }

  async function pasteFromClipboardApi(zone) {
    if (!zone) return false;
    try {
      const file = await readClipboardImage();
      if (!file) {
        uyar('Panoda görsel yok. Önce bir görsel kopyalayın.');
        zone.container?.focus?.();
        return false;
      }
      return await dispatchImageToZone(zone, file, 'clipboard_btn');
    } catch (_) {
      zone.container?.focus?.();
      uyar('Tarayıcı panoyu okumadı. Alana tıklayıp Ctrl+V tuşlarına basın.');
      return false;
    }
  }

  function isZoneEligible(z) {
    if (!z || !z.container) return false;
    if (typeof z.isActive === 'function' && !z.isActive()) return false;
    return isElementVisible(z.container);
  }

  function pickTargetZone() {
    const activeModalZones = zones.filter((z) => z.modal && isElementVisible(z.modal) && isZoneEligible(z));
    const pool = activeModalZones.length > 0
      ? activeModalZones
      : zones.filter((z) => !z.modal && isZoneEligible(z));
    if (pool.length === 0) return null;

    const hovered = pool.find((z) => z.id === pState.hoveredId);
    if (hovered) return hovered;

    const activeEl = document.activeElement;
    if (activeEl) {
      const exactFocus = pool.find((z) => z.container === activeEl || (z.container.contains && z.container.contains(activeEl)));
      if (exactFocus) return exactFocus;
      const scoped = pool.find((z) => z.scopeContainer && (z.scopeContainer === activeEl || (z.scopeContainer.contains && z.scopeContainer.contains(activeEl))));
      if (scoped) return scoped;
    }

    const lastFocused = pool.find((z) => z.id === pState.lastFocusedId);
    if (lastFocused) return lastFocused;

    const firstEmpty = pool.find((z) => (typeof z.isEmpty === 'function' ? z.isEmpty() : false));
    if (firstEmpty) return firstEmpty;

    return pool.slice().sort((a, b) => (a.priority || 100) - (b.priority || 100))[0];
  }

  function ensureGlobalPasteListener() {
    if (pState.wired) return;
    pState.wired = true;
    document.addEventListener('paste', (e) => {
      const imgFile = extractImageFromDataTransfer(e.clipboardData);
      if (!imgFile) return;
      const target = pickTargetZone();
      if (!target) return;
      e.preventDefault();
      dispatchImageToZone(target, imgFile, 'paste').catch(() => uyar('Görsel eklenemedi. PNG, JPG ya da WEBP kullanın.'));
    });
  }

  function registerZone(cfg) {
    if (!cfg || !cfg.id || !cfg.container) return;
    ensureGlobalPasteListener();
    const existingIdx = zones.findIndex((z) => z.id === cfg.id);
    const entry = { priority: 100, ...cfg };
    if (existingIdx >= 0) zones[existingIdx] = entry; else zones.push(entry);

    const el = entry.container;
    el.classList?.add('vt-paste-zone');
    if (typeof el.setAttribute === 'function' && !el.getAttribute('tabindex')) el.setAttribute('tabindex', '0');

    if (!el._vtPasteBound) {
      el._vtPasteBound = true;
      el.addEventListener('mouseenter', () => { pState.hoveredId = entry.id; });
      el.addEventListener('mouseleave', () => { if (pState.hoveredId === entry.id) pState.hoveredId = null; });
      el.addEventListener('focusin', () => { pState.lastFocusedId = entry.id; });
      el.addEventListener('pointerdown', () => { pState.lastFocusedId = entry.id; });

      if (entry.enableDragDrop) {
        el.addEventListener('dragover', (e) => { e.preventDefault(); el.classList?.add('dragover'); });
        el.addEventListener('dragleave', () => { el.classList?.remove('dragover'); });
        el.addEventListener('drop', (e) => {
          e.preventDefault();
          el.classList?.remove('dragover');
          const imgFile = extractImageFromDataTransfer(e.dataTransfer);
          if (imgFile) dispatchImageToZone(entry, imgFile, 'drop').catch(() => uyar('Görsel eklenemedi. PNG, JPG ya da WEBP kullanın.'));
        });
      }
    }

    if (entry.pasteButton && !entry.pasteButton._vtBtnBound) {
      entry.pasteButton._vtBtnBound = true;
      entry.pasteButton.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        pasteFromClipboardApi(entry);
      });
    }
  }

  window.vtImageClipboard = {
    registerZone,
    extractImageFromDataTransfer,
    normalizeImageFile,
    pasteToZone: (zoneId) => pasteFromClipboardApi(zones.find((z) => z.id === zoneId) || pickTargetZone()),
    getRegisteredZones: () => zones.map((z) => z.id),
  };
})();
