// VideoTurko Studio: 8. İlk ve son kare
// Görseller bu bilgisayardaki girdi/ klasörüne yüklenir; üretim isteğinde yalnız yolları gider.
  // =========================================================================
  // 8.1 KAREYİ YAZ, ÇIKAR
  // =========================================================================
  const KARE_ADI = { init: 'İlk kare', end: 'Son kare' };
  const kareYuklemeSirasi = { init: 0, end: 0 };    // art arda iki görsel seçilirse sonuncusu kalır

  function kareYeri(tur) {
    return tur === 'init'
      ? { kutu: el.initDropzone, dosya: el.initFileInput, bos: el.initPlaceholder, onizleme: el.initPreviewBox, img: el.initPreviewImg, cikar: el.btnInitRemove, yapistir: 'btnPasteInitFrame' }
      : { kutu: el.endDropzone, dosya: el.endFileInput, bos: el.endPlaceholder, onizleme: el.endPreviewBox, img: el.endPreviewImg, cikar: el.btnEndRemove, yapistir: 'btnPasteEndFrame' };
  }

  // Sunucu görseli klasör yoluyla ister: /media/runs/a.png -> runs/a.png. Dosya yolu olduğu gibi kalır.
  function medyaYolu(adres) {
    const m = String(adres || '').match(/^(?:https?:\/\/[^/]+)?\/media\/([^?#]+)/);
    return m ? decodeURIComponent(m[1]) : adres;
  }

  function applyInitImage(filePath, previewUrl) {
    kareyiYaz('init', filePath, previewUrl);
    kareyiGoster(el.initDropzone);
  }

  function applyEndImage(filePath, previewUrl) {
    kareyiYaz('end', filePath, previewUrl);
    kareyiGoster(el.endDropzone);
  }

  // uyarla: boyutu görselin yönüne çevir (sayfa yenilenince geri yüklenen karede yapılmaz)
  function kareyiYaz(tur, dosya, onizleme, uyarla = true) {
    const y = kareYeri(tur);
    const yol = medyaYolu(dosya);
    // Kolaj önizlemeyi data: olarak verir; saklanan girdilere sığmaz, dosyanın adresi kullanılır
    const url = onizleme && !/^(data|blob):/.test(onizleme) ? onizleme : `/media/${yol}`;
    state[tur === 'init' ? 'initImgPath' : 'endImgPath'] = yol;
    state[tur === 'init' ? 'initImgUrl' : 'endImgUrl'] = url;
    if (y.img) y.img.src = url;
    kareGorunumu(tur, true);
    if (uyarla) checkAndApplyAspectMatch(url);
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
  }

  function kareyiCikar(tur) {
    const y = kareYeri(tur);
    kareYuklemeSirasi[tur] += 1;
    state[tur === 'init' ? 'initImgPath' : 'endImgPath'] = null;
    state[tur === 'init' ? 'initImgUrl' : 'endImgUrl'] = null;
    if (y.dosya) y.dosya.value = '';
    if (y.img && y.img.removeAttribute) y.img.removeAttribute('src');
    kareGorunumu(tur, false);
    kareBoyutNotu('');
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
    if (y.kutu) y.kutu.focus();
  }

  function kareGorunumu(tur, dolu) {
    const y = kareYeri(tur);
    if (y.bos) y.bos.style.display = dolu ? 'none' : '';
    if (y.onizleme) y.onizleme.style.display = dolu ? 'block' : 'none';
    if (y.kutu) {
      y.kutu.classList.toggle('dolu', dolu);
      if (y.kutu.setAttribute) y.kutu.setAttribute('aria-label', `${KARE_ADI[tur]}, ${dolu ? 'değiştir' : 'görsel seç'}`);
    }
  }

  // Kare başka bir yerden (galeri, film, oynatıcı) geldiyse nereye konduğu görülsün
  function kareyiGoster(kutu) {
    if (!kutu) return;
    if (kutu.scrollIntoView) kutu.scrollIntoView({ block: 'nearest' });
    kutu.classList.add('vt-paste-flash');
    setTimeout(() => kutu.classList.remove('vt-paste-flash'), 900);
  }

  // =========================================================================
  // 8.2 YÜKLEME
  // =========================================================================
  // Yükler ve { yol, url } döner. Reddedilen dosya hata fırlatır.
  async function gorselYukle(file, tur) {
    if (!file || (file.type && !/^image\//.test(file.type))) throw new Error('görsel değil');
    const form = new FormData();
    form.append('file', file);
    form.append('type', tur);
    const res = await fetch('/api/upload', { method: 'POST', body: form });
    const data = await res.json().catch(() => ({}));
    const yol = data.filepath || data.path;
    if (!res.ok || !data.success || !yol) throw new Error(data.error || `HTTP ${res.status}`);
    return { yol, url: data.preview_url || data.media_url || data.url || `/media/${yol}` };
  }

  function gorselHatasi(e) {
    appendLog(`Hata: görsel yüklenemedi: ${(e && e.message) || e}`);
    vtBildir('Görsel açılamadı. PNG, JPG ya da WEBP kullanın.', 'dikkat');
  }

  async function kareYukle(file, tur) {
    const sira = ++kareYuklemeSirasi[tur];
    const { kutu } = kareYeri(tur);
    if (kutu && kutu.setAttribute) kutu.setAttribute('aria-busy', 'true');
    try {
      const { yol, url } = await gorselYukle(file, tur);
      if (sira === kareYuklemeSirasi[tur]) kareyiYaz(tur, yol, url);
    } catch (e) {
      gorselHatasi(e);
    } finally {
      if (kutu && kutu.removeAttribute) kutu.removeAttribute('aria-busy');
    }
  }

  // Tıklama, Enter, boşluk ve sürükleme. İlk ve son kare, referanslar ve karakter yüzü aynı kodu kullanır.
  function yuklemeAlaniBagla(kutu, dosya, yukle) {
    if (!kutu || !dosya) return;
    kutu.addEventListener('click', (e) => { if (e.target !== dosya) dosya.click(); });
    kutu.addEventListener('keydown', (e) => {
      if (e.target === kutu && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); dosya.click(); }
    });
    kutu.addEventListener('dragover', (e) => { e.preventDefault(); kutu.classList.add('dragover'); });
    kutu.addEventListener('dragleave', () => kutu.classList.remove('dragover'));
    kutu.addEventListener('drop', (e) => {
      e.preventDefault();
      kutu.classList.remove('dragover');
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) yukle(f);
    });
    dosya.addEventListener('change', () => {
      const f = dosya.files && dosya.files[0];
      if (f) yukle(f);
      dosya.value = '';           // aynı dosya yeniden seçilebilsin
    });
  }

  function initFlfDropzones() {
    ['init', 'end'].forEach((tur, i) => {
      const y = kareYeri(tur);
      if (!y.kutu) return;
      yuklemeAlaniBagla(y.kutu, y.dosya, (f) => kareYukle(f, tur));
      if (y.cikar) y.cikar.addEventListener('click', () => kareyiCikar(tur));
      if (window.vtImageClipboard) {
        window.vtImageClipboard.registerZone({
          id: tur,
          label: KARE_ADI[tur],
          container: y.kutu,
          scopeContainer: el.cardReferenceImages,
          pasteButton: document.getElementById(y.yapistir),
          priority: 10 * (i + 1),
          isEmpty: () => !(tur === 'init' ? state.initImgPath : state.endImgPath),
          onFile: (file) => kareYukle(file, tur)
        });
      }
    });
  }
