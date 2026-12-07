/* VideoTurko Mini Dizi Oto-Showrunner, Bölüm Silme ve TR -> EN Çeviri Modülü */
(() => {
  'use strict';

  const getBridge = () => window.vtSeriesBridge || null;

  function wireAutoSetupModal() {
    const b = getBridge();
    if (!b) return;
    const { getEl, postJson, withBusy, upsertSeriesLocal, renderSeriesSelector, toast, setActiveEpisodeNo } = b;
    const modal = getEl('seriesAutoSetupModal');
    const toggle = (show) => { if (modal) modal.style.display = show ? 'flex' : 'none'; };

    getEl('btnSeriesAutoSetup')?.addEventListener('click', () => toggle(true));
    getEl('btnSeriesAutoSetupEmpty')?.addEventListener('click', () => toggle(true));
    getEl('btnCloseAutoSetupModal')?.addEventListener('click', () => toggle(false));
    getEl('btnCancelAutoSetupModal')?.addEventListener('click', () => toggle(false));

    getEl('btnConfirmAutoSetup')?.addEventListener('click', () => {
      const story = getEl('autoSetupStoryInput')?.value.trim() || '';
      if (!story) return toast('Hikâye Gerekli', 'Diziyi kurmak için Türkçe hikâyenizi veya fikrinizi yazın.', 'error');
      const epRaw = parseInt(getEl('autoSetupEpCount')?.value || '0', 10);
      const epCount = Number.isFinite(epRaw) && epRaw > 0 ? epRaw : 0;

      withBusy(getEl('btnConfirmAutoSetup'), '⏳ Qwen 2.5 Diziyi Tasarlıyor...', 'Oto-Showrunner Hatası', async () => {
        const res = await postJson('/api/series/blueprint', {
          story_tr: story,
          episode_count: epCount,
          visual_style: getEl('autoSetupStyleSelect')?.value || 'auto',
          aspect: getEl('autoSetupAspectSelect')?.value || 'landscape',
          model_variant: getEl('autoSetupVariantSelect')?.value || 'censored',
          storyboard_engine: getEl('autoSetupEngineSelect')?.value || 'z_image_turbo',
          include_title_card: true,
        });
        upsertSeriesLocal(res.series);
        setActiveEpisodeNo(1);
        renderSeriesSelector();
        if (getEl('autoSetupStoryInput')) getEl('autoSetupStoryInput').value = '';
        toggle(false);
        const castN = (res.series?.cast || []).length;
        const epN = (res.series?.episodes || []).length;
        toast('🎉 Dizi Taslağı Hazır', `${castN} karakter/mekân ve ${epN} Türkçe bölüm oluşturuldu. İstediğinizi düzenleyip silebilirsiniz.`, 'success', 6000);
      });
    });
  }

  function wireEpisodeDelete() {
    const b = getBridge();
    if (!b) return;
    const { getEl, activeSeries, activeEpisode, postJson, withBusy, upsertSeriesLocal, renderSeriesSelector, toast, setActiveEpisodeNo } = b;

    getEl('btnSeriesDeleteEpisode')?.addEventListener('click', () => {
      const ser = activeSeries(), ep = activeEpisode();
      if (!ser || !ep) return;
      if ((ser.episodes || []).length <= 1) {
        return toast('Silinemez', 'Dizide en az 1 bölüm kalmalıdır; son bölümü silemezsiniz.', 'warning');
      }
      if (typeof confirm === 'function' && !confirm(`Bölüm ${ep.episode_no} (${ep.title || 'Taslak'}) silinsin mi? Kalan bölümler sırayla yeniden numaralanır.`)) {
        return;
      }
      withBusy(getEl('btnSeriesDeleteEpisode'), '⏳ Siliniyor...', 'Bölüm Silme Hatası', async () => {
        const deletedNo = Number(ep.episode_no);
        const res = await postJson('/api/series/episode/delete', {
          series_id: ser.series_id,
          episode_no: deletedNo,
        });
        const nextEps = res.series?.episodes || [];
        const fallbackNo = Math.min(deletedNo, nextEps.length || 1);
        setActiveEpisodeNo(fallbackNo);
        upsertSeriesLocal(res.series);
        renderSeriesSelector();
        toast('Bölüm Silindi', `Bölüm ${deletedNo} kaldırıldı ve kalan bölümler yeniden sıralandı.`, 'info');
      });
    });
  }

  function registerSceneCardHook() {
    const b = getBridge();
    if (!b) return;
    const { mk, postJson, withBusy, saveDraftQuiet, toast, activeSeries } = b;

    window.vtSeriesAutoHook = {
      onRenderSceneCard({ footer, ser, ep, sc, heroTa, vidTa }) {
        const btnTr = mk('button', 'btn-tool btn-tr-translate', '🌐 TR ➔ EN', footer);
        btnTr.type = 'button';
        btnTr.title = 'Bu sahnedeki Türkçe görsel/video istemlerini yapay zekâ için İngilizceye çevirir';
        btnTr.addEventListener('click', () => {
          const heroTxt = heroTa?.value?.trim() || '';
          const vidTxt = vidTa?.value?.trim() || '';
          if (!heroTxt && !vidTxt) return toast('İstem Boş', 'Çevrilecek bir görsel veya video istemi yazın.', 'error');

          withBusy(btnTr, '⏳ Çevriliyor...', 'Çeviri Hatası', async () => {
            const curSer = activeSeries() || ser;
            let didTranslate = false;
            if (heroTxt) {
              const r1 = await postJson('/api/series/translate_prompt', {
                series_id: curSer.series_id,
                text: heroTxt,
                kind: 'hero_image',
                visual_style: curSer.visual_style,
                model_variant: curSer.model_variant,
              });
              if (r1.english_text) {
                heroTa.value = r1.english_text;
                sc.hero_prompt = r1.english_text;
                if (r1.translated) didTranslate = true;
              }
            }
            if (vidTxt) {
              const r2 = await postJson('/api/series/translate_prompt', {
                series_id: curSer.series_id,
                text: vidTxt,
                kind: 'video',
                visual_style: curSer.visual_style,
                model_variant: curSer.model_variant,
              });
              if (r2.english_text) {
                vidTa.value = r2.english_text;
                sc.prompt = r2.english_text;
                if (r2.translated) didTranslate = true;
              }
            }
            await saveDraftQuiet(curSer, ep);
            toast(
              didTranslate ? '✅ İngilizceye Çevrildi' : 'ℹ️ Zaten İngilizce',
              didTranslate ? 'İstemler AI motorları için İngilizceye çevrilip kaydedildi.' : 'İstemlerde Türkçe metin algılanmadı, mevcut metin korundu.',
              didTranslate ? 'success' : 'info'
            );
          });
        });
      },
    };
  }

  document.addEventListener('DOMContentLoaded', () => {
    wireAutoSetupModal();
    wireEpisodeDelete();
    registerSceneCardHook();
  });
})();
