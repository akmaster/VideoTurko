// VideoTurko Studio: 15. Kare tablosu penceresi ve kayıtlı karakterler
  // =========================================================================
  // 15. KARE TABLOSU PENCERESİ (tek görseli büyük gösterir)
  // =========================================================================
  function initModal() {
    if (el.btnZoomPafta) el.btnZoomPafta.addEventListener('click', () => { if (el.paftaThumbImg.src) openPaftaModal(el.paftaThumbImg.src); });
    pencereyiBagla(el.paftaModal, el.btnCloseModal);
  }

  function openPaftaModal(src) {
    el.modalPaftaImg.src = src;
    el.paftaModal.style.display = 'flex';
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // =========================================================================
  // 15.5. KARAKTERLER: aynı kişi her üretimde aynı tarif ve aynı yüzle
  // =========================================================================
  async function fetchCharacters() {
    try {
      const res = await fetch('/api/characters');
      const data = res.ok ? await res.json() : {};
      if (data.success && Array.isArray(data.characters)) state.characters = data.characters;
    } catch (e) {
      console.warn('Karakterler yüklenemedi:', e);
    }
    renderCharacterChips();
  }

  function renderCharacterChips() {
    if (!el.characterChipsRow) return;
    const liste = state.characters || [];
    const secili = liste.find(c => c.id === state.activeCharacterId);
    el.characterChipsRow.innerHTML = liste.length
      ? liste.map(c => kitaplikSatiri('karakter', c.id, c.name, c.role || (c.face_img ? 'Yüzü var' : ''), c.description || c.prompt_snippet || c.name, c === secili)).join('')
      : '<p class="kitaplik-bos">Henüz karakter yok</p>';
    const ozet = document.getElementById('karakterSecimi');
    if (ozet) {
      ozet.textContent = secili ? secili.name : 'Karakterler';
      ozet.classList.toggle('secili', !!secili);
    }
  }

  // Seçilen karakterin görünüş tarifi isteme eklenir, yüzü ilk kareye ya da boş referansa bağlanır.
  // Yeniden seçilirse yalnız işaret kalkar; istem ve kare kullanıcının elinde kalır.
  function selectCharacter(char) {
    if (!char) return;
    if (state.activeCharacterId === char.id) {
      state.activeCharacterId = null;
      renderCharacterChips();
      return;
    }
    state.activeCharacterId = char.id;
    renderCharacterChips();

    if (char.prompt_snippet) {
      const istem = el.promptInput.value.trim();
      if (!istem.includes(char.prompt_snippet)) {
        istemiDegistir(`${istem ? `${istem}\n\n` : ''}[Actor: ${char.name}] ${char.prompt_snippet}`);
      }
    }
    if (!char.face_img) return;
    const url = `/media/${char.face_img}`;
    if (state.mode === 'photo' && getPhotoCaps(state.photoEngine).refs > 0) {
      const bos = state.qwenRefImages.findIndex(x => !x);
      const yer = bos === -1 ? 0 : bos;
      setQwenRefSlot(yer, char.face_img, url);
      vtBildir(`${char.name}, ${yer + 1}. referansa bağlandı.`, 'bilgi');
    } else {
      applyInitImage(char.face_img, url);
      vtBildir(`${char.name}, ilk kareye bağlandı.`, 'bilgi');
    }
  }

  async function deleteCharacter(kimlik) {
    const c = (state.characters || []).find(x => String(x.id) === String(kimlik));
    if (!c) return;
    menuyuKapat('karakterMenusu');
    const onay = await vtOnay({
      baslik: 'Karakter silinsin mi?',
      metin: `${c.name} karakteri silinir, geri alınamaz. Üretilmiş videolar durur.`,
      onayMetni: 'Karakteri sil', yikici: true,
    });
    if (!onay) return;
    try {
      const res = await fetch('/api/characters/delete', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: c.id })
      });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || `HTTP ${res.status}`);
      state.characters = data.characters;
      if (kutup.taslak.karakter && kutup.taslak.karakter.id === c.id) delete kutup.taslak.karakter;
      if (state.activeCharacterId === c.id) state.activeCharacterId = null;
      renderCharacterChips();
    } catch (e) {
      appendLog(`Hata: karakter silinemedi: ${e.message || e}`);
      vtBildir('Karakter silinemedi. Yeniden deneyin.', 'dikkat');
    }
  }

  // Karakterler Karakter alanında hazırlanır (31_kutuphane.js); bu menü seçer ve siler
  function initCharacterMenu() {
    if (!el.characterChipsRow) return;
    el.characterChipsRow.addEventListener('click', (e) => {
      const sil = e.target.closest('[data-karakter-sil]');
      const sec = e.target.closest('[data-karakter]');
      if (sil) deleteCharacter(sil.dataset.karakterSil);
      else if (sec) {
        selectCharacter(state.characters.find(c => String(c.id) === sec.dataset.karakter));
        menuyuKapat('karakterMenusu');        // liste yeniden çizildi, ortak menü kodu tıklanan satırı bulamaz
      }
    });
    const duzenle = document.getElementById('btnKarakterAlani');
    if (duzenle) duzenle.addEventListener('click', () => { kutup.kol = 'karakter'; alanAc('karakter'); });
  }
