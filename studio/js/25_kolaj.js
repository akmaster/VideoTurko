// VideoTurko Studio — 15.5. Kolaj stüdyosu
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 15.5. COLLAGE & SPLIT-SCREEN STUDIO (Resimleri Birleştirme)
  // =========================================================================
  function initCollageStudio() {
    if (el.btnOpenCollageModal) {
      el.btnOpenCollageModal.addEventListener('click', () => {
        if (el.collageModal) el.collageModal.style.display = 'flex';
        renderCollageCanvas();
      });
    }

    if (el.btnCloseCollageModal) {
      el.btnCloseCollageModal.addEventListener('click', () => {
        if (el.collageModal) el.collageModal.style.display = 'none';
      });
    }

    if (el.btnCancelCollageModal) {
      el.btnCancelCollageModal.addEventListener('click', () => {
        if (el.collageModal) el.collageModal.style.display = 'none';
      });
    }

    // Clear all slots
    if (el.btnClearCollageSlots) {
      el.btnClearCollageSlots.addEventListener('click', () => {
        for (let i = 0; i < 4; i++) {
          clearCollageSlot(i);
        }
        renderCollageCanvas();
      });
    }

    // Setup 4 Slots
    for (let i = 0; i < 4; i++) {
      setupCollageSlot(i);
    }

    const btnPasteCollage = document.getElementById('btnPasteCollageClipboard');
    if (btnPasteCollage && window.vtImageClipboard) {
      btnPasteCollage.addEventListener('click', (e) => {
        e.preventDefault();
        const emptyIdx = state.collageImages.findIndex((img) => !img);
        window.vtImageClipboard.pasteToZone(`collage_${emptyIdx >= 0 ? emptyIdx : 0}`);
      });
    }

    // Layout buttons
    document.querySelectorAll('.btn-collage-layout').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.btn-collage-layout').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.collageLayout = btn.dataset.layout || 'horizontal';
        renderCollageCanvas();
      });
    });

    // Resolution buttons
    document.querySelectorAll('.btn-collage-res').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.btn-collage-res').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.collageWidth = parseInt(btn.dataset.w, 10);
        state.collageHeight = parseInt(btn.dataset.h, 10);
        if (el.collageDimBadge) {
          el.collageDimBadge.textContent = `${state.collageWidth}×${state.collageHeight} px`;
        }
        renderCollageCanvas();
      });
    });

    // Gap and Fit selects
    if (el.collageGapSelect) {
      el.collageGapSelect.addEventListener('change', () => {
        state.collageGap = parseInt(el.collageGapSelect.value, 10);
        renderCollageCanvas();
      });
    }

    if (el.collageFitSelect) {
      el.collageFitSelect.addEventListener('change', () => {
        state.collageFit = el.collageFitSelect.value || 'cover';
        renderCollageCanvas();
      });
    }

    // Download PNG
    if (el.btnDownloadCollage) {
      el.btnDownloadCollage.addEventListener('click', () => {
        if (!el.collageCanvas) return;
        const a = document.createElement('a');
        a.href = el.collageCanvas.toDataURL('image/png');
        a.download = `kolaj_${state.collageWidth}x${state.collageHeight}.png`;
        a.click();
      });
    }

    // Apply as Init Image
    if (el.btnApplyCollageAsInit) {
      el.btnApplyCollageAsInit.addEventListener('click', () => saveAndApplyCollage('init'));
    }

    // Apply as End Image
    if (el.btnApplyCollageAsEnd) {
      el.btnApplyCollageAsEnd.addEventListener('click', () => saveAndApplyCollage('end'));
    }
  }

  function setupCollageSlot(index) {
    const dropzone = document.getElementById(`collageDropzone${index}`);
    const fileInput = document.getElementById(`collageFileInput${index}`);
    const removeBtn = document.querySelector(`[data-remove-slot="${index}"]`);

    if (!dropzone || !fileInput) return;

    dropzone.addEventListener('click', (e) => {
      if (e.target !== removeBtn) {
        fileInput.click();
      }
    });

    dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
      dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        loadCollageSlotFile(index, e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        loadCollageSlotFile(index, fileInput.files[0]);
      }
    });

    if (removeBtn) {
      removeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        clearCollageSlot(index);
        renderCollageCanvas();
      });
    }

    if (window.vtImageClipboard) {
      window.vtImageClipboard.registerZone({
        id: `collage_${index}`,
        label: `Kolaj ${index + 1}. Yuva`,
        container: dropzone,
        modal: el.collageModal,
        priority: 30 + index,
        isEmpty: () => !state.collageImages[index],
        onFile: (file) => loadCollageSlotFile(index, file)
      });
    }
  }

  function loadCollageSlotFile(index, file) {
    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => {
        state.collageImages[index] = img;
        const emptyState = document.getElementById(`slotEmpty${index}`);
        const previewState = document.getElementById(`slotPreview${index}`);
        const imgEl = document.getElementById(`slotImg${index}`);
        const slotDot = document.getElementById(`slotDot${index}`);
        const slotResTag = document.getElementById(`slotResTag${index}`);
        const dropzone = document.getElementById(`collageDropzone${index}`);

        if (emptyState) emptyState.style.display = 'none';
        if (previewState) previewState.style.display = 'block';
        if (imgEl) imgEl.src = img.src;
        if (slotDot) slotDot.classList.add('active');
        if (slotResTag) slotResTag.textContent = `${img.naturalWidth || img.width}×${img.naturalHeight || img.height}`;
        if (dropzone) dropzone.style.borderColor = 'var(--accent-cyan)';

        renderCollageCanvas();
      };
      img.src = e.target.result;
    };
    reader.readAsDataURL(file);
  }

  function clearCollageSlot(index) {
    state.collageImages[index] = null;
    const fileInput = document.getElementById(`collageFileInput${index}`);
    const emptyState = document.getElementById(`slotEmpty${index}`);
    const previewState = document.getElementById(`slotPreview${index}`);
    const imgEl = document.getElementById(`slotImg${index}`);
    const slotDot = document.getElementById(`slotDot${index}`);
    const slotResTag = document.getElementById(`slotResTag${index}`);
    const dropzone = document.getElementById(`collageDropzone${index}`);

    if (fileInput) fileInput.value = '';
    if (emptyState) emptyState.style.display = 'flex';
    if (previewState) previewState.style.display = 'none';
    if (imgEl) imgEl.src = '';
    if (slotDot) slotDot.classList.remove('active');
    if (slotResTag) slotResTag.textContent = 'Hazır';
    if (dropzone) dropzone.style.removeProperty('border-color');
  }

  function renderCollageCanvas() {
    if (!el.collageCanvas) return;
    const canvas = el.collageCanvas;
    const ctx = canvas.getContext('2d');
    const cw = state.collageWidth || 640;
    const ch = state.collageHeight || 384;
    canvas.width = cw;
    canvas.height = ch;

    // Fill background
    ctx.fillStyle = '#090a0f';
    ctx.fillRect(0, 0, cw, ch);

    // Filter active images
    const active = state.collageImages.filter(Boolean);
    const hasImages = active.length > 0;

    // Update Counter Badge and Aspect Badge
    const countBadge = document.getElementById('collageCountBadge');
    if (countBadge) {
      countBadge.textContent = `${active.length} / 4 Görsel`;
      countBadge.className = active.length >= 2 ? 'badge badge-success' : 'badge badge-neutral';
    }

    const aspectBadge = document.getElementById('collageAspectBadge');
    if (aspectBadge) {
      const aspectMap = {
        '640x384': '16:9 Yatay',
        '384x640': '9:16 Dikey',
        '1344x768': '16:9 Z-Image',
        '768x1344': '9:16 Z-Image'
      };
      aspectBadge.textContent = aspectMap[`${cw}x${ch}`] || 'Özel Oran';
    }

    if (el.collageCanvasEmpty) {
      el.collageCanvasEmpty.style.display = hasImages ? 'none' : 'flex';
    }
    if (el.btnDownloadCollage) el.btnDownloadCollage.disabled = !hasImages;
    if (el.btnApplyCollageAsInit) el.btnApplyCollageAsInit.disabled = !hasImages;
    if (el.btnApplyCollageAsEnd) el.btnApplyCollageAsEnd.disabled = !hasImages;

    if (!hasImages) return;

    const gap = state.collageGap !== undefined ? state.collageGap : 4;
    const fit = state.collageFit || 'cover';
    const layout = state.collageLayout || 'horizontal';
    const n = active.length;

    if (layout === 'horizontal') {
      const slotW = (cw - (n - 1) * gap) / n;
      active.forEach((img, i) => {
        const x = i * (slotW + gap);
        drawSlotImage(ctx, img, x, 0, slotW, ch, fit);
      });
    } else if (layout === 'vertical') {
      const slotH = (ch - (n - 1) * gap) / n;
      active.forEach((img, i) => {
        const y = i * (slotH + gap);
        drawSlotImage(ctx, img, 0, y, cw, slotH, fit);
      });
    } else {
      // 2x2 Grid mode
      if (n === 1) {
        drawSlotImage(ctx, active[0], 0, 0, cw, ch, fit);
      } else if (n === 2) {
        const slotW = (cw - gap) / 2;
        drawSlotImage(ctx, active[0], 0, 0, slotW, ch, fit);
        drawSlotImage(ctx, active[1], slotW + gap, 0, slotW, ch, fit);
      } else if (n === 3) {
        const topW = (cw - gap) / 2;
        const halfH = (ch - gap) / 2;
        drawSlotImage(ctx, active[0], 0, 0, topW, halfH, fit);
        drawSlotImage(ctx, active[1], topW + gap, 0, topW, halfH, fit);
        drawSlotImage(ctx, active[2], 0, halfH + gap, cw, halfH, fit);
      } else {
        const halfW = (cw - gap) / 2;
        const halfH = (ch - gap) / 2;
        drawSlotImage(ctx, active[0], 0, 0, halfW, halfH, fit);
        drawSlotImage(ctx, active[1], halfW + gap, 0, halfW, halfH, fit);
        drawSlotImage(ctx, active[2], 0, halfH + gap, halfW, halfH, fit);
        drawSlotImage(ctx, active[3], halfW + gap, halfH + gap, halfW, halfH, fit);
      }
    }
  }

  function drawSlotImage(ctx, img, dx, dy, dw, dh, fit) {
    if (!img || !img.naturalWidth || !img.naturalHeight) return;
    const iw = img.naturalWidth;
    const ih = img.naturalHeight;

    ctx.save();
    ctx.beginPath();
    ctx.rect(dx, dy, dw, dh);
    ctx.clip();

    if (fit === 'cover') {
      const scale = Math.max(dw / iw, dh / ih);
      const sw = dw / scale;
      const sh = dh / scale;
      const sx = (iw - sw) / 2;
      const sy = (ih - sh) / 2;
      ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
    } else {
      // contain
      const scale = Math.min(dw / iw, dh / ih);
      const tw = iw * scale;
      const th = ih * scale;
      const tx = dx + (dw - tw) / 2;
      const ty = dy + (dh - th) / 2;
      ctx.drawImage(img, 0, 0, iw, ih, tx, ty, tw, th);
    }
    ctx.restore();
  }

  async function saveAndApplyCollage(type) {
    if (!el.collageCanvas) return;
    const btn = type === 'init' ? el.btnApplyCollageAsInit : el.btnApplyCollageAsEnd;
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = 'Kaydediliyor...';

    try {
      const dataUrl = el.collageCanvas.toDataURL('image/png');
      const filename = `kolaj_${state.collageWidth}x${state.collageHeight}_${Date.now()}.png`;

      const res = await fetch('/api/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: dataUrl, filename: filename })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      }

      const data = await res.json();
      const returnedPath = data.filepath || data.path;
      if (!returnedPath) throw new Error('Sunucudan dosya yolu alınamadı');

      if (type === 'init') {
        applyInitImage(returnedPath, dataUrl);
        appendLog(`[Kolaj ➔ İlk Kare] Birleştirilmiş görsel İlk Kare (-InitImg) olarak atandı: ${returnedPath}`, 'success');
      } else {
        applyEndImage(returnedPath, dataUrl);
        appendLog(`[Kolaj ➔ Son Kare] Birleştirilmiş görsel Son Kare (-EndImg) olarak atandı: ${returnedPath}`, 'success');
      }

      if (el.collageModal) el.collageModal.style.display = 'none';
    } catch (err) {
      appendLog(`[Hata] Kolaj kaydedilemedi: ${err.message}`, 'error');
      alert(`Kolaj kaydedilemedi: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = origText;
    }
  }

