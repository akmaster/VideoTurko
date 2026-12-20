/* VideoTurko Mini Dizi Stüdyosu — Sahne Karesi Araçları
   - Sahne kartına "🗑️ Kareyi Sil" (dosya dizinin _silinen/ klasörüne taşınır, geri alınabilir)
   - Kart kilidi: bir sahnede istek sürerken o kartın tüm butonları kilitli
   - Toplu storyboard izi: sayfa yenilenirse yarıda kalan çizimi açılışta bildirir */
(() => {
  'use strict';

  const getBridge = () => window.vtSeriesBridge || null;
  const SB_BATCH_KEY = 'vt_series_sb_batch';

  // Bir sahne kartında istek sürerken o kartın tüm butonlarını kilitle (çift istek olmasın).
  async function withCardLock(btn, fn) {
    const others = Array.from(btn?.parentElement?.querySelectorAll('button') || []).filter((b) => b !== btn && !b.disabled);
    others.forEach((b) => { b.disabled = true; });
    try { return await fn(); } finally { others.forEach((b) => { b.disabled = false; }); }
  }

  async function deleteSceneImage(ser, ep, sceneNo, target, btn) {
    const b = getBridge();
    if (!b) return;
    const what = target === 'end' ? 'son karesini' : 'storyboard karesini';
    if (!window.confirm(`Sahne ${sceneNo} ${what} silmek istiyor musun? (Dosya dizinin _silinen/ klasörüne taşınır, sonra yeniden çizebilirsin.)`)) return;
    await withCardLock(btn, () => b.withBusy(btn, '⏳ Siliniyor...', 'Silme Hatası', async () => {
      await b.saveDraftQuiet(ser, ep);
      const res = await b.postJson('/api/series/episode/storyboard/delete', {
        series_id: ser.series_id, episode_no: ep.episode_no, scene_no: sceneNo, target,
      });
      b.upsertSeriesLocal(res.series); b.renderActiveSeries();
      b.toast('Kare Silindi', `Sahne ${sceneNo} ${what} kaldırıldı. "Kareyi Çiz" ile yeniden üretebilirsin.`, 'success');
    }));
  }

  // ---- Toplu storyboard izi (tarayıcıda çalışan döngü sayfa yenilenince durur) ----
  function beforeUnload(e) { e.preventDefault(); e.returnValue = ''; return ''; }
  const sbBatch = {
    start(ser, ep) {
      try { localStorage.setItem(SB_BATCH_KEY, JSON.stringify({ series_id: ser.series_id, episode_no: ep.episode_no, at: Date.now() })); } catch (_) { /* yok say */ }
      window.addEventListener('beforeunload', beforeUnload);
    },
    done() { try { localStorage.removeItem(SB_BATCH_KEY); } catch (_) { /* yok say */ } },
    stop() { window.removeEventListener('beforeunload', beforeUnload); },
  };

  function resumeCheck() {
    const b = getBridge();
    if (!b) return;
    let mark = null;
    try { mark = JSON.parse(localStorage.getItem(SB_BATCH_KEY) || 'null'); } catch (_) { mark = null; }
    if (!mark || !mark.series_id) return;
    const st = b.getState();
    const ser = (st.seriesList || []).find((x) => x.series_id === mark.series_id);
    const ep = ser && (ser.episodes || []).find((e) => Number(e.episode_no) === Number(mark.episode_no));
    const scenes = ep?.scenes || [];
    const done = scenes.filter((x) => x.hero_image).length;
    if (!ep || done >= scenes.length) { sbBatch.done(); return; }
    st.activeSeriesId = ser.series_id;
    b.setActiveEpisodeNo(ep.episode_no);
    b.renderSeriesSelector();
    b.renderActiveSeries();
    b.toast('Storyboard Yarıda Kaldı',
      `"${ser.title}" B${ep.episode_no}: ${done}/${scenes.length} kare çizildi, sayfa yenilenince çizim durdu. ` +
      `Kalan ${scenes.length - done} kare için "Tüm Eksik Kareleri Çiz" butonuna bas; çizilmiş kareler yeniden çizilmez.`, 'warning', 15000);
  }

  function registerHook() {
    const b = getBridge();
    if (!b) return;
    const prevHook = window.vtSeriesAutoHook;
    window.vtSeriesAutoHook = {
      ...(prevHook || {}),
      onRenderSceneCard(ctx) {
        if (prevHook && typeof prevHook.onRenderSceneCard === 'function') prevHook.onRenderSceneCard(ctx);
        const { footer, ser, ep, idx, sc } = ctx;
        if (!sc.hero_url) return;
        const btnDel = b.mk('button', 'btn-tool', '🗑️ Kareyi Sil', footer);
        btnDel.type = 'button';
        btnDel.title = 'Storyboard karesini kaldırır (dosya dizinin _silinen/ klasörüne taşınır, geri alınabilir)';
        btnDel.addEventListener('click', () => deleteSceneImage(ser, ep, idx + 1, 'hero', btnDel));
      },
    };
  }

  window.vtSeriesSceneTools = { withCardLock, deleteSceneImage, sbBatch, resumeCheck };
  window.vtSeriesDeleteImage = deleteSceneImage;
  document.addEventListener('DOMContentLoaded', registerHook);
})();
