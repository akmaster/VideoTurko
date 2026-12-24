// VideoTurko Studio: 25. Kolaj: 2-4 görseli tek karede birleştirir; sonuç ilk kare, son kare ya da PNG olur
// Ekrandaki tuval kaydedilecek görüntünün kendisidir. Görseller baştan dizilir: biri çıkınca arkadakiler öne kayar.

  const KOLAJ_YERI = 4;
  const kolaj = { kaydediyor: false, hata: '' };
  const kolajDugumu = (id) => document.getElementById(id);
  const kolajSayisi = () => state.collageImages.filter(Boolean).length;
  const kolajOlcuMetni = () => `${state.collageWidth}x${state.collageHeight}`;

  // =========================================================================
  // 25.1 YERLEŞİM VE ÇİZİM
  // =========================================================================
  // Her görselin hücresi: [x, y, en, boy]. Kenarlar tam piksele oturur; aralık yokken görsellerin arasında çizgi kalmaz.
  function kolajHucreleri(duzen, n, w, h, aralik) {
    const satirlar = duzen === 'vertical' ? Array(n).fill(1) : (duzen === 'grid' && n > 2 ? [2, n - 2] : [n]);
    const bol = (uzunluk, parca, i) => {
      const p = (uzunluk - (parca - 1) * aralik) / parca;
      const bas = Math.round(i * (p + aralik));
      return [bas, Math.round(i * (p + aralik) + p) - bas];
    };
    return satirlar.flatMap((k, r) => {
      const [y, boy] = bol(h, satirlar.length, r);
      return Array.from({ length: k }, (_, i) => {
        const [x, en] = bol(w, k, i);
        return [x, y, en, boy];
      });
    });
  }

  const kolajTuvalHucreleri = () => kolajHucreleri(state.collageLayout, kolajSayisi(), state.collageWidth, state.collageHeight, state.collageGap);

  // payX ve payY kırpmada dışarıda kalan piksel; kadraj 0 ile 1 arasında bu payın neresinden bakıldığıdır
  function kolajYerlesimi(img, [x, y, en, boy]) {
    const kirp = state.collageFit !== 'contain';
    const oran = Math[kirp ? 'max' : 'min'](en / img.naturalWidth, boy / img.naturalHeight);
    const [w, h] = [img.naturalWidth * oran, img.naturalHeight * oran];
    const k = kirp ? img.vtKadraj : { x: 0.5, y: 0.5 };
    return { x: x - (w - en) * k.x, y: y - (h - boy) * k.y, w, h, payX: kirp ? w - en : 0, payY: kirp ? h - boy : 0 };
  }

  function kolajCiz() {
    const tuval = el.collageCanvas;
    tuval.width = state.collageWidth;
    tuval.height = state.collageHeight;
    const ctx = tuval.getContext('2d');
    ctx.imageSmoothingQuality = 'high';
    ctx.fillStyle = 'black';
    ctx.fillRect(0, 0, tuval.width, tuval.height);
    kolajTuvalHucreleri().forEach((hucre, i) => {
      const img = state.collageImages[i];
      const y = kolajYerlesimi(img, hucre);
      ctx.save();
      ctx.beginPath();
      ctx.rect(...hucre);
      ctx.clip();
      ctx.drawImage(img, y.x, y.y, y.w, y.h);
      ctx.restore();
    });
  }

  // =========================================================================
  // 25.2 EKRAN
  // =========================================================================
  function kolajAyariOku() {
    const sec = (ad) => (kolajDugumu('collageForm').querySelector(`input[name="${ad}"]:checked`) || {}).value;
    const [w, h] = (/^\d+x\d+$/.test(sec('boyut')) ? sec('boyut') : `${state.width || 640}x${state.height || 384}`).split('x').map(Number);
    Object.assign(state, {
      collageLayout: sec('duzen') || 'horizontal',
      collageGap: Number(sec('aralik') || 0),
      collageFit: sec('sigdirma') || 'cover',
      collageWidth: w,
      collageHeight: h,
    });
  }

  function kolajYeriniYaz(i) {
    const img = state.collageImages[i];
    const yer = kolajDugumu(`collageDropzone${i}`);
    const resim = kolajDugumu(`slotImg${i}`);
    const olcu = img ? `${img.naturalWidth}x${img.naturalHeight}` : '';
    yer.classList.toggle('dolu', !!img);
    yer.draggable = !!img;
    yer.title = img ? 'Ok tuşları kadrajı kaydırır, Shift ve ok sırasını değiştirir, Delete çıkarır.' : '';
    yer.setAttribute('aria-label', img ? `Görsel ${i + 1}, ${olcu}. Değiştir` : `Görsel ${i + 1} seç`);
    kolajDugumu(`slotEmpty${i}`).style.display = img ? 'none' : '';
    kolajDugumu(`slotPreview${i}`).style.display = img ? 'block' : 'none';
    kolajDugumu(`slotResTag${i}`).textContent = olcu;
    if (!img) resim.removeAttribute('src');
    else if (resim.getAttribute('src') !== img.src) resim.setAttribute('src', img.src);
  }

  function kolajYaz() {
    kolajAyariOku();
    const n = kolajSayisi();
    const foto = state.mode === 'photo';
    const sahne = kolajDugumu('kolajSahne').style;
    if (sahne.setProperty) {
      sahne.setProperty('--en', state.collageWidth);
      sahne.setProperty('--boy', state.collageHeight);
    }
    for (let i = 0; i < KOLAJ_YERI; i += 1) kolajYeriniYaz(i);
    el.collageCanvas.hidden = !n;
    el.collageCanvas.setAttribute('aria-label', `Kolajın ön izlemesi, ${n} görsel, ${kolajOlcuMetni()}`);
    el.collageCanvasEmpty.hidden = !!n;
    if (n) kolajCiz();

    // Düzen simgeleri eklenen görsel sayısını ve seçilen boyutun yönünü gösterir
    kolajDugumu('collageForm').querySelectorAll('.kolaj-simge').forEach((s) => {
      const [w, h] = [state.collageWidth, state.collageHeight];
      const duzen = s.dataset.duzen;
      s.setAttribute('viewBox', `0 0 ${w} ${h}`);
      s.innerHTML = kolajHucreleri(duzen, duzen === 'grid' && n < 3 ? 4 : Math.max(2, n), w, h, Math.max(w, h) / 14)
        .map(([x, y, en, boy]) => `<rect x="${x}" y="${y}" width="${en}" height="${boy}"/>`).join('');
    });
    kolajDugumu('kolajUretOlcu').textContent = `${state.width || 640}x${state.height || 384}`;
    kolajDugumu('kolajKadrajNot').hidden = state.collageFit === 'contain';

    el.btnClearCollageSlots.hidden = !n;
    [el.btnDownloadCollage, el.btnApplyCollageAsInit, el.btnApplyCollageAsEnd].forEach((b) => { b.disabled = !n || kolaj.kaydediyor; });
    el.btnApplyCollageAsEnd.hidden = foto;
    el.btnApplyCollageAsInit.textContent = foto ? 'Başlangıç görseli yap' : 'İlk kare yap';
    kolajDugumu('collageNot').textContent = kolaj.kaydediyor ? 'Kaydediliyor'
      : (n ? `${n} görsel, ${kolajOlcuMetni()}${n === 1 ? '. Kolaj için bir tane daha ekleyin.' : ''}` : '');
    const hata = kolajDugumu('collageHata');
    hata.hidden = !kolaj.hata;
    hata.innerHTML = kolaj.hata ? `${ikon('uyari')}<div><strong>Kolaj kaydedilemedi.</strong> ${vtKacis(kolaj.hata)}</div>` : '';
  }

  // =========================================================================
  // 25.3 GÖRSELLER
  // =========================================================================
  function kolajGorseliOku(dosya) {
    return new Promise((tamam, bozuk) => {
      const okuyucu = new FileReader();
      okuyucu.onerror = bozuk;
      okuyucu.onload = (e) => {
        const img = new Image();
        img.onerror = bozuk;
        img.onload = () => { img.vtKadraj = { x: 0.5, y: 0.5 }; tamam(img); };
        img.src = e.target.result;
      };
      okuyucu.readAsDataURL(dosya);
    });
  }

  // Dolu yere gelen görsel oradakinin yerine geçer, ötekiler sıradaki boş yerlere dizilir
  async function kolajaEkle(i, dosyalar) {
    let hedef = i;
    let sorun = '';
    for (const dosya of dosyalar) {
      try {
        const img = await kolajGorseliOku(dosya);
        const yer = state.collageImages[hedef] ? hedef : state.collageImages.findIndex(x => !x);
        hedef = -1;
        if (yer < 0) { sorun = 'Kolaj en çok 4 görsel alır.'; break; }
        state.collageImages[yer] = img;
      } catch (_) {
        sorun = 'Görsel eklenemedi. PNG, JPG ya da WEBP kullanın.';
      }
    }
    kolajYaz();
    if (sorun) vtBildir(sorun, 'dikkat');
  }

  function kolajdanCikar(i) {
    state.collageImages.splice(i, 1);
    state.collageImages.push(null);
    kolajYaz();
    kolajDugumu(`collageDropzone${i}`).focus();
  }

  function kolajdaTasi(i, j) {
    if (i === j || !state.collageImages[i] || j < 0 || j >= KOLAJ_YERI) return;
    const hedef = Math.min(j, kolajSayisi() - 1);
    state.collageImages.splice(hedef, 0, ...state.collageImages.splice(i, 1));
    kolajYaz();
    kolajDugumu(`collageDropzone${hedef}`).focus();
  }

  // dx, dy: tuval pikseli. Görsel tutulup çekiliyormuş gibi kayar.
  function kolajKadrajiKaydir(i, dx, dy) {
    const img = state.collageImages[i];
    const hucre = kolajTuvalHucreleri()[i];
    if (!img || !hucre) return;
    const { payX, payY } = kolajYerlesimi(img, hucre);
    const kay = (k, d, pay) => (pay > 1 ? Math.min(1, Math.max(0, k - d / pay)) : k);
    img.vtKadraj = { x: kay(img.vtKadraj.x, dx, payX), y: kay(img.vtKadraj.y, dy, payY) };
    kolajCiz();
  }

  // =========================================================================
  // 25.4 SÜRÜKLEME VE KLAVYE
  // =========================================================================
  const KOLAJ_TUR = 'application/x-vt-kolaj';

  // birak(e): dosya ya da başka yerden çekilen görsel bırakılınca
  function kolajBirakilir(dugum, birak) {
    dugum.addEventListener('dragover', (e) => { e.preventDefault(); dugum.classList.add('dragover'); });
    dugum.addEventListener('dragleave', (e) => { if (!dugum.contains(e.relatedTarget)) dugum.classList.remove('dragover'); });
    dugum.addEventListener('drop', (e) => {
      e.preventDefault();
      e.stopPropagation();
      dugum.classList.remove('dragover');
      birak(e.dataTransfer);
    });
  }

  function kolajYeriKur(i) {
    const yer = kolajDugumu(`collageDropzone${i}`);
    const dosya = kolajDugumu(`collageFileInput${i}`);
    const cikar = document.querySelector(`[data-remove-slot="${i}"]`);
    if (!yer || !dosya) return;

    yer.addEventListener('click', (e) => { if (e.target !== dosya) dosya.click(); });
    dosya.addEventListener('change', () => {
      const secilen = [...dosya.files];
      dosya.value = '';
      kolajaEkle(i, secilen);
    });
    if (cikar) cikar.addEventListener('click', () => kolajdanCikar(i));

    yer.addEventListener('dragstart', (e) => {
      e.dataTransfer.setData(KOLAJ_TUR, String(i));
      e.dataTransfer.effectAllowed = 'move';
    });
    kolajBirakilir(yer, (d) => {
      if ([...d.types].includes(KOLAJ_TUR)) kolajdaTasi(Number(d.getData(KOLAJ_TUR)), i);
      else if (d.files.length) kolajaEkle(i, [...d.files]);
    });

    yer.addEventListener('keydown', (e) => {
      const yon = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (e.key === 'Enter' || e.key === ' ') dosya.click();
      else if (!state.collageImages[i]) return;
      else if (e.key === 'Delete' || e.key === 'Backspace') kolajdanCikar(i);
      else if (yon && e.shiftKey) kolajdaTasi(i, i + yon[0] + yon[1]);
      else if (yon) kolajKadrajiKaydir(i, yon[0] * state.collageWidth * 0.02, yon[1] * state.collageHeight * 0.02);
      else return;
      e.preventDefault();
    });

    if (window.vtImageClipboard) {
      // Art arda yapıştırılan görseller sıradaki boş yere gider; dört yer de doluysa üstünde durulanın yerine geçer
      window.vtImageClipboard.registerZone({
        id: `collage_${i}`,
        label: `Kolaj, görsel ${i + 1}`,
        container: yer,
        modal: el.collageModal,
        priority: 30 + i,
        isEmpty: () => !state.collageImages[i],
        onFile: (d) => kolajaEkle(kolajSayisi() < KOLAJ_YERI ? -1 : i, [d]),
      });
    }
  }

  function kolajTuvaliKur() {
    const tuval = el.collageCanvas;
    const bul = (e) => {
      const r = tuval.getBoundingClientRect();
      const oran = tuval.width / r.width;
      const [x, y] = [(e.clientX - r.left) * oran, (e.clientY - r.top) * oran];
      const hucreler = kolajTuvalHucreleri();
      const i = hucreler.findIndex(([hx, hy, en, boy]) => x >= hx && x < hx + en && y >= hy && y < hy + boy);
      const pay = i < 0 ? null : kolajYerlesimi(state.collageImages[i], hucreler[i]);
      return { i, x, y, kayar: !!pay && (pay.payX > 1 || pay.payY > 1) };
    };
    let tutulan = null;
    tuval.addEventListener('pointerdown', (e) => {
      const b = bul(e);
      if (e.button || !b.kayar) return;
      e.preventDefault();
      tutulan = b;
      tuval.dataset.el = 'tutuyor';
      tuval.setPointerCapture(e.pointerId);
    });
    tuval.addEventListener('pointermove', (e) => {
      const b = bul(e);
      if (!tutulan) { tuval.dataset.el = b.kayar ? 'acik' : ''; return; }
      kolajKadrajiKaydir(tutulan.i, b.x - tutulan.x, b.y - tutulan.y);
      Object.assign(tutulan, { x: b.x, y: b.y });
    });
    ['pointerup', 'pointercancel'].forEach(olay => tuval.addEventListener(olay, () => { tutulan = null; tuval.dataset.el = ''; }));
  }

  // =========================================================================
  // 25.5 KULLAN
  // =========================================================================
  async function kolajiKullan(tur) {
    if (kolaj.kaydediyor || !kolajSayisi()) return;
    Object.assign(kolaj, { kaydediyor: true, hata: '' });
    kolajYaz();
    try {
      const data = el.collageCanvas.toDataURL('image/png');
      const res = await fetch('/api/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data, filename: `kolaj_${kolajOlcuMetni()}_${Date.now()}.png` }),
      });
      const veri = await res.json().catch(() => ({}));
      const yol = veri.filepath || veri.path;
      if (!res.ok || !yol) throw new Error(veri.error || `HTTP ${res.status}`);
      (tur === 'init' ? applyInitImage : applyEndImage)(yol, data);
      const metin = `Kolaj ${tur !== 'init' ? 'son kare' : (state.mode === 'photo' ? 'başlangıç görseli' : 'ilk kare')} yapıldı.`;
      appendLog(`${metin} ${yol}`, 'success');
      vtBildir(metin, 'hazir');
      el.collageModal.style.display = 'none';
    } catch (hata) {
      appendLog(`Hata: Kolaj kaydedilemedi: ${hata.message}`, 'error');
      kolaj.hata = /failed to fetch|networkerror/i.test(hata.message) ? 'Sunucuya ulaşılamıyor. VideoTurko açık mı bakın.' : 'Yeniden deneyin; yinelenirse günlüğe bakın.';
    } finally {
      kolaj.kaydediyor = false;
      kolajYaz();
    }
  }

  function kolajiIndir() {
    const a = document.createElement('a');
    a.href = el.collageCanvas.toDataURL('image/png');
    a.download = `kolaj_${kolajOlcuMetni()}.png`;
    a.click();
  }

  function initCollageStudio() {
    if (!el.collageModal || !el.collageCanvas) return;
    const bagla = (dugum, is) => { if (dugum) dugum.addEventListener('click', is); };
    const kapat = () => { el.collageModal.style.display = 'none'; };
    bagla(el.btnOpenCollageModal, () => {
      kolaj.hata = '';
      el.collageModal.style.display = 'flex';
      kolajYaz();
    });
    [el.btnCloseCollageModal, el.btnCancelCollageModal].forEach(b => bagla(b, kapat));
    el.collageModal.addEventListener('pointerdown', (e) => { if (e.target === el.collageModal) kapat(); });

    for (let i = 0; i < KOLAJ_YERI; i += 1) kolajYeriKur(i);
    kolajTuvaliKur();
    kolajBirakilir(kolajDugumu('kolajSahne'), (d) => { if (d.files.length) kolajaEkle(-1, [...d.files]); });
    bagla(kolajDugumu('btnKolajSec'), () => kolajDugumu('collageFileInput0').click());
    bagla(kolajDugumu('btnPasteCollageClipboard'), () => {
      const bos = state.collageImages.findIndex(x => !x);
      if (bos < 0) vtBildir('Kolaj en çok 4 görsel alır. Önce birini çıkarın.', 'dikkat');
      else if (window.vtImageClipboard) window.vtImageClipboard.pasteToZone(`collage_${bos}`);
    });
    bagla(el.btnClearCollageSlots, () => {
      state.collageImages = Array(KOLAJ_YERI).fill(null);
      kolajYaz();
      kolajDugumu('collageDropzone0').focus();
    });

    const form = kolajDugumu('collageForm');
    form.addEventListener('change', kolajYaz);
    form.addEventListener('submit', (e) => e.preventDefault());
    bagla(el.btnDownloadCollage, kolajiIndir);
    bagla(el.btnApplyCollageAsInit, () => kolajiKullan('init'));
    bagla(el.btnApplyCollageAsEnd, () => kolajiKullan('end'));
  }
