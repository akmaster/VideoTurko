// VideoTurko Studio — Otomatik Film "Tekrar Üret ve Devam Et" kurtarma butonu
(() => {
  'use strict';

  function getBtn() { return document.getElementById('btnAutoFilmRetry'); }

  function bindFilmRetry() {
    const btn = getBtn();
    const card = document.getElementById('autoFilmErrorCard');
    if (!btn || !card) return;

    const syncVisibility = () => {
      if (card.style.display !== 'none') btn.style.display = 'inline-flex';
    };
    syncVisibility();
    if (typeof MutationObserver === 'function') {
      new MutationObserver(syncVisibility).observe(card, { attributes: true, attributeFilter: ['style'] });
    }

    btn.addEventListener('click', async () => {
      btn.disabled = true;
      try {
        let fid = (typeof state !== 'undefined' && state.activeFilmId) ? state.activeFilmId : '';
        if (!fid) {
          const stRes = await fetch('/api/film/status');
          const st = await stRes.json();
          if (st && st.film && st.film.film_id) fid = st.film.film_id;
        }
        if (!fid) {
          alert('Devam ettirilecek film bulunamadı.');
          return;
        }
        const res = await fetch('/api/film/resume', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ film_id: fid })
        });
        const data = await res.json();
        if (data && data.success) {
          card.style.display = 'none';
          const startBtn = document.getElementById('btnAutoFilmStart');
          const spinner = document.getElementById('autoFilmSpinner');
          const cancelBtn = document.getElementById('btnAutoFilmCancel');
          if (startBtn) startBtn.disabled = true;
          if (spinner) spinner.style.display = 'inline-block';
          if (cancelBtn) cancelBtn.style.display = 'inline-flex';
          if (typeof state !== 'undefined') state.activeFilmId = fid;
          if (typeof appendLog === 'function') appendLog(`[Film] ${data.message || 'Kaldığı yerden devam ediyor...'}`, 'info');
          if (typeof startFilmPolling === 'function') startFilmPolling(fid);
        } else {
          alert((data && data.error) || 'Devam ettirilemedi.');
        }
      } catch (err) {
        alert('Devam ettirme isteği başarısız: ' + err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }

  document.addEventListener('DOMContentLoaded', bindFilmRetry);
})();
