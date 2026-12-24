// VideoTurko Studio: Mini dizi, görsel ekleme
// Kadro kaydının referans görseli (seç, sürükle, yapıştır) ve Qwen-Image-Edit'in bakarak çizdiği 4 görsel.

(() => {
  'use strict';

  const YUVA_SAYISI = 4;
  const yollar = window.vtSeriesQwenRefs = new Array(YUVA_SAYISI).fill('');
  const adresler = new Array(YUVA_SAYISI).fill('');

  // Yuvalar yalnız ilk kareleri Qwen-Image-Edit çizerken işe yarar
  function syncRefsUI() {
    diziGoster('seriesQwenRefsBox', diziGorselModeli().startsWith('qwen_edit'));
  }

  function yuvaYaz(i) {
    const kap = diziEl(`diziReferans${i}`);
    if (!kap) return;
    const yuva = kap.querySelector('.yukleme');
    const img = kap.querySelector('img');
    const dolu = !!yollar[i];
    yuva.classList.toggle('dolu', dolu);
    yuva.setAttribute('aria-label', dolu ? `Görsel ${i + 1}, değiştir` : `Görsel ${i + 1} seç`);
    if (dolu) img.src = adresler[i]; else img.removeAttribute('src');
    filmGoster(img, dolu);
    filmGoster(kap.querySelector('.yukleme > span'), !dolu);
    filmGoster(kap.querySelector('[data-cikar]'), dolu);
  }

  async function yuvayaYukle(i, file) {
    try {
      const { yol, url } = await gorselYukle(file, 'ref');
      yollar[i] = yol;
      adresler[i] = url;
      yuvaYaz(i);
      diziEkraniYaz();
    } catch (e) {
      gorselHatasi(e);
    }
  }

  function yuvalariKur() {
    const kap = diziEl('diziReferanslar');
    if (!kap || typeof kap.querySelector !== 'function' || !kap.insertAdjacentHTML) return;
    kap.innerHTML = yollar.map((_, i) => `<div class="dizi-referans" id="diziReferans${i}">
        <div class="yukleme" role="button" tabindex="0" aria-label="Görsel ${i + 1} seç"><input type="file" accept="image/png,image/jpeg,image/webp" hidden><span>${i + 1}</span><img alt="" hidden></div>
        <button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-cikar aria-label="Görsel ${i + 1}, çıkar" title="Görseli çıkar" hidden>${ikon('kapat')}</button>
      </div>`).join('');
    yollar.forEach((_, i) => {
      const d = diziEl(`diziReferans${i}`);
      yuklemeAlaniBagla(d.querySelector('.yukleme'), d.querySelector('input'), (f) => yuvayaYukle(i, f));
      d.querySelector('[data-cikar]').addEventListener('click', () => { yollar[i] = ''; adresler[i] = ''; yuvaYaz(i); d.querySelector('.yukleme').focus(); });
    });
  }

  // Seçilen görsel açık kadro kaydına geçer; kayıt "Kaydet" ile yazılır
  async function kadroGorseliYukle(file) {
    const kayit = diziMasa.kayit || (diziMasa.kayit = diziKayitFormunuOku());
    try {
      const { yol, url } = await gorselYukle(file, 'ref');
      Object.assign(kayit, { ref_image: yol, ref_url: url, kirli: true });
      if (diziMasa.kayit === kayit) diziKayitGorseliniYaz();
      diziEkraniYaz();
    } catch (e) {
      gorselHatasi(e);
    }
  }

  window.vtSeriesRefs = { syncRefsUI };

  document.addEventListener('DOMContentLoaded', () => {
    yuvalariKur();
    yuklemeAlaniBagla(diziEl('seriesCastDropzone'), diziEl('seriesCastUploadInput'), kadroGorseliYukle);
    if (window.vtImageClipboard) {
      window.vtImageClipboard.registerZone({
        id: 'series_cast', label: 'Referans görseli', container: diziEl('seriesCastDropzone'),
        scopeContainer: diziEl('miniSeriesContainer'), pasteButton: diziEl('btnSeriesCastPaste'),
        priority: 50, isEmpty: () => !(diziMasa.kayit && diziMasa.kayit.ref_image), onFile: kadroGorseliYukle,
      });
    }
  });
})();
