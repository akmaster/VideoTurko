// VideoTurko Studio: Ayarlar menüsünde "Bütün üretimleri sil"
// Diziler, filmler, videolar, fotoğraflar, montajlar ve kuyruk silinir. Modeller, şablonlar, karakterler ve yüklenen görseller durur.

(() => {
  'use strict';

  async function hepsiniSil() {
    const yazi = await vtMetinSor({
      baslik: 'Bütün üretimler silinsin mi?',
      etiket: 'Bütün diziler, filmler, videolar, fotoğraflar, montajlar ve kuyruk silinir. Geri alınamaz. Modeller, şablonlar, karakterler ve yüklediğiniz görseller durur. Onaylamak için SİL yazın.',
      onayMetni: 'Hepsini sil',
      enCok: 10,
    });
    if (yazi === null) return;
    if (!['SİL', 'SIL'].includes(yazi.trim().toLocaleUpperCase('tr'))) { vtBildir('Hiçbir şey silinmedi. Silmek için SİL yazmanız gerekir.', 'bilgi'); return; }
    try {
      const data = await filmIste('/api/series/hard_reset', { confirm: 'HARD_RESET' });
      diziKayit.kirli.clear();
      if (window.vtFilmDailies && window.vtFilmDailies.reset) window.vtFilmDailies.reset();
      await window.vtRefreshSeriesList();
      [typeof fetchRuns === 'function' && fetchRuns, typeof fetchQueue === 'function' && fetchQueue].forEach(yenile => { if (yenile) yenile(); });
      if (data.kalan) { vtBildir(`${data.kalan} üretim silinemedi, dosyası açık. Oynayan videoyu kapatıp yeniden deneyin.`, 'dikkat', { baslik: 'Bazı üretimler kaldı' }); return; }
      if (!data.deleted_items) { vtBildir('Silinecek üretim yok. Karakter alanındaki kayıtlar ve fotoğrafları bu düğmeyle silinmez.', 'bilgi'); return; }
      const mb = Number(data.freed_mb) || 0;
      vtBildir(mb >= 1 ? `Bütün üretimler silindi, ${mb >= 1024 ? `${vtSayi(mb / 1024)} GB` : `${Math.round(mb)} MB`} boşaldı.` : 'Bütün üretimler silindi.', 'hazir');
    } catch (e) {
      vtBildir(diziHataMetni(e), 'dikkat', { baslik: 'Üretimler silinemedi' });
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    const menu = diziEl('ayarlarMenu');
    if (!menu || !menu.insertAdjacentHTML || diziEl('btnSeriesHardReset')) return;
    menu.insertAdjacentHTML('beforeend', `<div class="menu-ayrac" role="separator"></div><button type="button" class="menu-oge" id="btnSeriesHardReset">${ikon('sil')}<span>Bütün üretimleri sil</span></button>`);
    diziDinle('btnSeriesHardReset', 'click', hepsiniSil);
  });
})();
