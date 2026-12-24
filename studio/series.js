// VideoTurko Studio: Mini dizi, kurulum
// Masanın parçaları js/30_dizi_*.js dosyalarındadır. Bu dosya listeyi alır, son açık diziyi seçer ve parçaları bağlar.
// Pencereler: series_auto.js (yeni dizi), series_import.js, series_agent_prompt.js; görseller series_refs.js; toplu silme series_scene_tools.js

  // =========================================================================
  // LİSTE
  // =========================================================================
  // Yazılıp henüz kaydedilmemiş değişiklikler önce kaydedilir, kaydedilemezse ekranda kalır
  async function diziListesiniAl() {
    await diziKaydet().catch(() => {});
    const data = await filmIste('/api/series');
    const eskiler = new Map(diziMasa.liste.map(s => [s.series_id, s]));
    diziMasa.liste = (data.series || []).map(s => (eskiler.has(s.series_id) ? diziUstuneYaz(s, eskiler.get(s.series_id)) : s));
    diziMasa.yuklendi = true;
  }

  // Sayfa açılınca: en son açık dizi, bölüm ve sahne
  async function diziYukle() {
    try {
      await diziListesiniAl();
    } catch (e) {
      setTimeout(diziYukle, 4000);          // sunucu kapalı; üstteki şerit zaten söylüyor
      return;
    }
    const son = diziSonuOku();
    const s = diziMasa.liste.find(x => x.series_id === son.id);
    if (s) diziAc(s.series_id, son.bolum, son.sahne || 0);
    else if (diziMasa.liste.length) diziAc(diziMasa.liste[0].series_id);
    else diziEkraniYaz();
    diziYarimKareleriBildir();
  }

  // Film alanında biten bir bölüm ya da toplu silme sonrası çağrılır
  window.vtRefreshSeriesList = async () => {
    try { await diziListesiniAl(); } catch (e) { return; }
    if (!diziSeri()) {
      if (diziMasa.liste.length) { diziAc(diziMasa.liste[0].series_id); return; }
      Object.assign(diziMasa, { id: null, bolumNo: 1, sahne: 0, kayit: null });
      Object.assign(diziFilm, { id: null, film: null, etkin: false, plan: null });
      diziSesiSifirla();
    } else if (!diziFilm.etkin) diziFilmiAl();
    diziEkraniYaz();
  };

  // =========================================================================
  // BÜYÜK GÖRSEL
  // =========================================================================
  function diziBuyut(url, ad) {
    const p = diziEl('seriesLightboxModal');
    const img = diziEl('seriesLightboxImg');
    if (!p || !img || !url) return;
    img.src = url;
    img.alt = ad || '';
    diziMetin('seriesLightboxTitle', ad || 'Görsel');
    diziPencere('seriesLightboxModal', true);
  }

  // =========================================================================
  // KURULUM
  // =========================================================================
  function initMiniDizi() {
    diziSecenekleriDoldur();
    [initDiziListesi, initDiziIzleme, initDiziSahnesi, initDiziKareleri, initDiziBolumu, initDiziKadrosu, initDiziReplikleri, initDiziSesleri, initDiziAkisi].forEach(kur => kur());
    diziDinle('btnCloseSeriesLightbox', 'click', () => { diziEl('seriesLightboxModal').style.display = 'none'; });
    if (typeof window.addEventListener === 'function') window.addEventListener('pagehide', diziSonHaliYolla);
    diziEkraniYaz();
    return diziYukle();
  }

  document.addEventListener('DOMContentLoaded', initMiniDizi);
