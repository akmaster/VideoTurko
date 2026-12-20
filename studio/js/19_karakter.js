// VideoTurko Studio — 15. Pafta modalı ve sabit karakterler
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 15. MODAL LIGHTBOX
  // =========================================================================
  function initModal() {
    el.btnZoomPafta.addEventListener('click', () => {
      if (el.paftaThumbImg.src) {
        openPaftaModal(el.paftaThumbImg.src);
      }
    });

    el.btnCloseModal.addEventListener('click', closePaftaModal);
    el.paftaModal.addEventListener('click', (e) => {
      if (e.target === el.paftaModal) closePaftaModal();
    });
  }

  function openPaftaModal(src) {
    el.modalPaftaImg.src = src;
    el.paftaModal.style.display = 'flex';
  }

  function closePaftaModal() {
    el.paftaModal.style.display = 'none';
  }

  // =========================================================================
  // 15.5. NEW FEATURES: CHARACTERS, QUEUE, STORYBOARD, ENHANCE
  // =========================================================================
  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // --- 1. Characters System (Actor Lock) ---
  async function fetchCharacters() {
    try {
      const res = await fetch('/api/characters');
      if (!res.ok) return;
      const data = await res.json();
      if (data.success && Array.isArray(data.characters)) {
        state.characters = data.characters;
        renderCharacterChips();
      }
    } catch (e) {
      console.warn('Karakterler yüklenemedi:', e);
    }
  }

  function renderCharacterChips() {
    if (!el.characterChipsRow) return;
    el.characterChipsRow.innerHTML = '';
    if (!state.characters || state.characters.length === 0) {
      el.characterChipsRow.innerHTML = '<span class="empty-hint">Henüz yok — ＋ ile ekleyin</span>';
      return;
    }
    state.characters.forEach(char => {
      const chip = document.createElement('div');
      chip.className = `char-chip ${state.activeCharacterId === char.id ? 'active' : ''}`;
      chip.title = `${char.name} — ${char.role}\n${char.description}`;
      chip.innerHTML = `
        <div class="char-chip-avatar">${char.face_img ? '👤' : '🎭'}</div>
        <div class="char-chip-info">
          <span class="char-chip-name">${escapeHtml(char.name)}</span>
          <span class="char-chip-role">${escapeHtml(char.role || 'Karakter')}</span>
        </div>
        <span class="char-chip-del" title="Karakteri Sil">✕</span>
      `;
      chip.addEventListener('click', (e) => {
        if (e.target.classList.contains('char-chip-del')) {
          e.stopPropagation();
          deleteCharacter(char.id);
          return;
        }
        selectCharacter(char);
      });
      el.characterChipsRow.appendChild(chip);
    });
  }

  function selectCharacter(char) {
    if (state.activeCharacterId === char.id) {
      state.activeCharacterId = null;
      renderCharacterChips();
      return;
    }
    state.activeCharacterId = char.id;
    renderCharacterChips();

    if (char.prompt_snippet) {
      const currentPrompt = el.promptInput.value.trim();
      if (!currentPrompt.includes(char.prompt_snippet)) {
        el.promptInput.value = currentPrompt
          ? `${currentPrompt}\n\n[Actor: ${char.name}] ${char.prompt_snippet}`
          : `[Actor: ${char.name}] ${char.prompt_snippet}`;
        updatePromptCounters();
      }
    }

    if (char.face_img) {
      const faceUrl = `/media/${char.face_img.replace(/^girdi\//, 'girdi/')}`;
      if (state.mode === 'photo' && getPhotoCaps(state.photoEngine).refs > 0) {
        // Qwen-Image-Edit: put the face into the first free reference slot
        let slot = state.qwenRefImages.findIndex(x => !x);
        if (slot === -1) slot = 0;
        setQwenRefSlot(slot, char.face_img, faceUrl);
        appendLog(`[Karakter Aktif] ${char.name} Referans ${slot + 1} yuvasına bağlandı.`, 'info');
      } else {
        state.initImgPath = char.face_img;
        el.initPlaceholder.style.display = 'none';
        el.initPreviewBox.style.display = 'block';
        el.initPreviewImg.src = faceUrl;
        updateFlfCap();
        updatePhotoControlsVisibility();
        appendLog(`[Karakter Aktif] ${char.name} sahneye çağrıldı ve aktör referansı bağlandı.`, 'info');
      }
    } else {
      appendLog(`[Karakter Aktif] ${char.name} seçildi ve aktör özellikleri isteme eklendi.`, 'info');
    }
  }

  async function deleteCharacter(charId) {
    if (!confirm('Bu karakteri silmek istediğinizden emin misiniz?')) return;
    try {
      const res = await fetch('/api/characters/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: charId })
      });
      const data = await res.json();
      if (data.success) {
        state.characters = data.characters;
        if (state.activeCharacterId === charId) state.activeCharacterId = null;
        renderCharacterChips();
        appendLog(`[Karakter] Karakter silindi.`, 'info');
      }
    } catch (err) {
      alert(`Karakter silinemedi: ${err.message}`);
    }
  }

  function initCharacterModal() {
    if (!el.btnOpenNewCharModal) return;
    let uploadedFacePath = '';
    const charDropzone = document.getElementById('charFaceDropzone');
    const charPreview = document.getElementById('charFacePreviewImg');

    el.btnOpenNewCharModal.addEventListener('click', () => {
      el.charIdInput.value = '';
      el.charNameInput.value = '';
      el.charRoleInput.value = '';
      el.charDescInput.value = '';
      el.charPromptSnippetInput.value = '';
      uploadedFacePath = '';
      el.charFaceName.textContent = 'Görsel seçin, sürükleyin veya Ctrl+V';
      if (charPreview) { charPreview.src = ''; charPreview.style.display = 'none'; }
      el.characterModal.style.display = 'flex';
    });

    el.btnCloseCharModal.addEventListener('click', () => { el.characterModal.style.display = 'none'; });
    el.btnCancelCharModal.addEventListener('click', () => { el.characterModal.style.display = 'none'; });
    el.btnSelectCharFace.addEventListener('click', () => el.charFaceFileInput.click());

    async function uploadCharFaceFile(file) {
      if (!file) return;
      el.charFaceName.textContent = file.name || 'pano.png';
      const fd = new FormData();
      fd.append('file', file);
      try {
        const res = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (data.success) {
          uploadedFacePath = data.filepath || data.path;
          if (charPreview) {
            charPreview.src = data.preview_url || data.media_url || URL.createObjectURL(file);
            charPreview.style.display = 'inline-block';
          }
        } else {
          alert(data.error || 'Görsel yüklenemedi');
        }
      } catch (err) {
        alert(`Görsel yüklenemedi: ${err.message}`);
      }
    }

    el.charFaceFileInput.addEventListener('change', async (e) => {
      const file = e.target.files[0];
      if (file) await uploadCharFaceFile(file);
    });

    if (window.vtImageClipboard && charDropzone) {
      window.vtImageClipboard.registerZone({
        id: 'char_face',
        label: 'Sabit Karakter Görseli',
        container: charDropzone,
        modal: el.characterModal,
        pasteButton: document.getElementById('btnPasteCharFace'),
        priority: 40,
        enableDragDrop: true,
        isEmpty: () => !uploadedFacePath,
        onFile: (file) => uploadCharFaceFile(file)
      });
    }

    el.btnSaveCharacter.addEventListener('click', async () => {
      const name = el.charNameInput.value.trim();
      if (!name) {
        alert('Lütfen karakter adı girin.');
        return;
      }
      const payload = {
        name: name,
        role: el.charRoleInput.value.trim(),
        description: el.charDescInput.value.trim(),
        prompt_snippet: el.charPromptSnippetInput.value.trim(),
        face_img: uploadedFacePath,
      };
      try {
        const res = await fetch('/api/characters', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (data.success) {
          state.characters = data.characters;
          renderCharacterChips();
          el.characterModal.style.display = 'none';
          appendLog(`[Karakter] "${name}" karakter kütüphanesine kaydedildi.`, 'success');
        } else {
          alert(data.error || 'Kaydedilemedi');
        }
      } catch (err) {
        alert(`Hata: ${err.message}`);
      }
    });
  }
