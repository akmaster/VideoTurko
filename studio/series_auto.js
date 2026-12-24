// VideoTurko Studio: Mini dizi, yeni dizi pencereleri ("Hikâyeden dizi kur" ve "Boş dizi ekle")

  const diziAlan = (kimlik) => String((diziEl(kimlik) || {}).value || '').trim();

  // =========================================================================
  // HİKÂYEDEN DİZİ KUR
  // =========================================================================
  let diziTaslakBasi = 0;
  let diziTaslakSayaci = null;

  // Model birkaç dakika yazabilir: pencere kapatılabilir, iş sürer
  function diziTaslakHali() {
    const suruyor = !!diziTaslakBasi;
    diziMetin('btnConfirmAutoSetup', suruyor ? `Taslak kuruluyor, ${vtSayac(Math.floor((Date.now() - diziTaslakBasi) / 1000))}` : 'Taslağı kur');
    diziKapali('btnConfirmAutoSetup', suruyor);
    diziMetin('btnCancelAutoSetupModal', suruyor ? 'Kapat' : 'Vazgeç');
    clearTimeout(diziTaslakSayaci);
    if (suruyor) { diziTaslakSayaci = setTimeout(diziTaslakHali, 1000); if (diziTaslakSayaci && diziTaslakSayaci.unref) diziTaslakSayaci.unref(); }
  }

  async function diziTaslagiKur() {
    const hikaye = diziAlan('autoSetupStoryInput');
    if (!hikaye) { vtAlanHatasi(diziEl('autoSetupStoryInput'), 'Hikâye boş. Bir iki cümle yazın.'); return; }
    if (diziTaslakBasi || diziMasa.istek) return;
    diziTaslakBasi = Date.now();
    diziTaslakHali();
    diziGoster('autoSetupHata', false);
    let hata = '';
    const data = await diziIstek('taslak', () => filmIste('/api/series/blueprint', {
      story: hikaye,
      episode_count: Number(diziAlan('autoSetupEpCount')) || 0,
      visual_style: diziAlan('autoSetupStyleSelect') || 'auto',
      aspect: diziAlan('autoSetupAspectSelect') || 'landscape',
      model_variant: diziAlan('autoSetupVariantSelect') || 'censored',
      storyboard_engine: diziAlan('autoSetupEngineSelect') || 'z_image_turbo',
      include_title_card: true,
    }), { hata: (e) => { hata = diziHataMetni(e); } });
    diziTaslakBasi = 0;
    diziTaslakHali();
    if (!data) {
      diziMetin('autoSetupHata', hata || 'Taslak kurulamadı. Yeniden deneyin.');
      diziGoster('autoSetupHata', true);
      const p = diziEl('seriesAutoSetupModal');
      if (p && p.style.display === 'none') vtBildir(hata, 'dikkat', { baslik: 'Dizi taslağı kurulamadı', eylem: { metin: 'Yeniden dene', calistir: () => diziPencere('seriesAutoSetupModal', true) } });
      return;
    }
    const s = data.series;
    const alan = diziEl('autoSetupStoryInput');
    if (alan) alan.value = '';
    diziPencere('seriesAutoSetupModal', false);
    diziYerineKoy(s);
    diziAc(s.series_id);
    const ozet = `Taslak hazır: ${(s.episodes || []).length} bölüm, ${(s.cast || []).length} karakter ve mekân.`;
    vtBildir(ozet, 'hazir');
    sendDesktopNotification('Dizi taslağı hazır', ozet, 'success', 'dizi');
  }

  // =========================================================================
  // BOŞ DİZİ EKLE
  // =========================================================================
  async function diziBosEkle() {
    const ad = diziAlan('newSeriesTitleInput');
    if (!ad) { vtAlanHatasi(diziEl('newSeriesTitleInput'), 'Ad boş, bir ad yazın.'); return; }
    const data = await diziIstek('yeni', () => filmIste('/api/series/create', {
      title: ad,
      logline: diziAlan('newSeriesLoglineInput'),
      visual_style: diziAlan('newSeriesStyleSelect') || 'cinema_35mm',
      aspect: diziAlan('newSeriesAspectSelect') || 'landscape',
      storyboard_engine: diziAlan('newSeriesEngineSelect') || 'z_image_turbo',
      include_title_card: true,
    }));
    if (!data) return;
    ['newSeriesTitleInput', 'newSeriesLoglineInput'].forEach(k => { const d = diziEl(k); if (d) d.value = ''; });
    diziPencere('seriesNewModal', false);
    diziYerineKoy(data.series);
    diziAc(data.series.series_id);
  }

  document.addEventListener('DOMContentLoaded', () => {
    const ac = (pencere, girdi) => () => diziPencere(pencere, true, girdi);
    ['btnSeriesAutoSetup', 'btnSeriesAutoSetupEmpty'].forEach(k => diziDinle(k, 'click', ac('seriesAutoSetupModal', 'autoSetupStoryInput')));
    ['btnSeriesNew', 'btnSeriesNewEmpty'].forEach(k => diziDinle(k, 'click', ac('seriesNewModal', 'newSeriesTitleInput')));
    ['btnCloseAutoSetupModal', 'btnCancelAutoSetupModal'].forEach(k => diziDinle(k, 'click', () => diziPencere('seriesAutoSetupModal', false)));
    ['btnCloseSeriesNewModal', 'btnCancelSeriesNewModal'].forEach(k => diziDinle(k, 'click', () => diziPencere('seriesNewModal', false)));
    diziDinle('btnConfirmAutoSetup', 'click', diziTaslagiKur);
    diziDinle('btnConfirmSeriesCreate', 'click', diziBosEkle);
    diziDinle('newSeriesTitleInput', 'keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); diziBosEkle(); } });
  });
