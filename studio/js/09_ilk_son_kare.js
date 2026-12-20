// VideoTurko Studio — 8. İlk ve son kare (FLF)
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 8. FIRST & LAST FRAME (FLF) DRAG & DROP & HELPERS
  // =========================================================================
  function applyInitImage(filePath, previewUrl) {
    state.initImgPath = filePath;
    if (el.initPlaceholder) el.initPlaceholder.style.display = 'none';
    if (el.initPreviewBox) el.initPreviewBox.style.display = 'block';
    if (el.initPreviewImg) {
      el.initPreviewImg.src = previewUrl;
      checkAndApplyAspectMatch(previewUrl);
    }
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
    if (el.initDropzone) {
      el.initDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      el.initDropzone.classList.add('pulse-highlight');
      setTimeout(() => el.initDropzone.classList.remove('pulse-highlight'), 1800);
    }
  }

  function applyEndImage(filePath, previewUrl) {
    state.endImgPath = filePath;
    if (el.endPlaceholder) el.endPlaceholder.style.display = 'none';
    if (el.endPreviewBox) el.endPreviewBox.style.display = 'block';
    if (el.endPreviewImg) {
      el.endPreviewImg.src = previewUrl;
      checkAndApplyAspectMatch(previewUrl);
    }
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
    if (el.endDropzone) {
      el.endDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      el.endDropzone.classList.add('pulse-highlight');
      setTimeout(() => el.endDropzone.classList.remove('pulse-highlight'), 1800);
    }
  }

  function initFlfDropzones() {
    setupDropzone(
      el.initDropzone,
      el.initFileInput,
      el.initPlaceholder,
      el.initPreviewBox,
      el.initPreviewImg,
      el.btnInitRemove,
      'init'
    );

    setupDropzone(
      el.endDropzone,
      el.endFileInput,
      el.endPlaceholder,
      el.endPreviewBox,
      el.endPreviewImg,
      el.btnEndRemove,
      'end'
    );

    const flfScope = el.initDropzone && typeof el.initDropzone.closest === 'function' ? el.initDropzone.closest('.card') : null;
    if (window.vtImageClipboard) {
      window.vtImageClipboard.registerZone({
        id: 'init',
        label: 'İlk Kare (-InitImg)',
        container: el.initDropzone,
        scopeContainer: flfScope,
        pasteButton: document.getElementById('btnPasteInitFrame'),
        priority: 10,
        isEmpty: () => !state.initImgPath,
        onFile: (file) => handleImageUpload(file, 'init', el.initPlaceholder, el.initPreviewBox, el.initPreviewImg)
      });
      window.vtImageClipboard.registerZone({
        id: 'end',
        label: 'Son Kare (-EndImg)',
        container: el.endDropzone,
        scopeContainer: flfScope,
        pasteButton: document.getElementById('btnPasteEndFrame'),
        priority: 20,
        isEmpty: () => !state.endImgPath,
        onFile: (file) => handleImageUpload(file, 'end', el.endPlaceholder, el.endPreviewBox, el.endPreviewImg)
      });
    }
  }

  function setupDropzone(dropzone, fileInput, placeholder, previewBox, previewImg, removeBtn, type) {
    dropzone.addEventListener('click', (e) => {
      if (e.target !== removeBtn && (!e.target.closest || !e.target.closest('.btn-paste-mini'))) {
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
        handleImageUpload(e.dataTransfer.files[0], type, placeholder, previewBox, previewImg);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        handleImageUpload(fileInput.files[0], type, placeholder, previewBox, previewImg);
      }
    });

    removeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      clearFlfImage(type, placeholder, previewBox, previewImg, fileInput);
    });
  }

  async function handleImageUpload(file, type, placeholder, previewBox, previewImg) {
    appendLog(`[Yükleme] ${file.name} yükleniyor...`);
    const formData = new FormData();
    formData.append('file', file);
    formData.append('type', type);

    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      const returnedPath = data.filepath || data.path;
      if (data.success && returnedPath) {
        const resolvedPreviewUrl = data.preview_url || data.media_url || URL.createObjectURL(file);
        placeholder.style.display = 'none';
        previewBox.style.display = 'block';
        previewImg.src = resolvedPreviewUrl;

        if (type === 'init') {
          state.initImgPath = returnedPath;
        } else {
          state.endImgPath = returnedPath;
        }
        checkAndApplyAspectMatch(resolvedPreviewUrl);

        updateFlfCap();
        updatePhotoControlsVisibility();
        appendLog(`[Yükleme Başarılı] ${type === 'init' ? 'İlk Kare (-InitImg)' : 'Son Kare (-EndImg)'}: ${returnedPath}`);
      } else {
        throw new Error(data.error || 'Yükleme başarısız');
      }
    } catch (err) {
      appendLog(`[Hata] Görsel yüklenirken sorun oluştu: ${err.message}`, 'error');
      // Offline fallback: allow local preview
      const localUrl = URL.createObjectURL(file);
      placeholder.style.display = 'none';
      previewBox.style.display = 'block';
      previewImg.src = localUrl;
      if (type === 'init') {
        state.initImgPath = `girdi/${file.name}`;
      } else {
        state.endImgPath = `girdi/${file.name}`;
      }
      checkAndApplyAspectMatch(localUrl);
      updateFlfCap();
      updatePhotoControlsVisibility();
    }
  }

  function clearFlfImage(type, placeholder, previewBox, previewImg, fileInput) {
    if (type === 'init') {
      state.initImgPath = null;
      if (el.photoAspectBanner) el.photoAspectBanner.style.display = 'none';
    } else {
      state.endImgPath = null;
    }

    fileInput.value = '';
    placeholder.style.display = 'flex';
    previewBox.style.display = 'none';
    previewImg.src = '';

    updateFlfCap();
    updatePhotoControlsVisibility();
    appendLog(`[Kaldırıldı] ${type === 'init' ? 'İlk Kare (-InitImg)' : 'Son Kare (-EndImg)'} temizlendi.`);
  }

