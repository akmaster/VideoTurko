// VideoTurko Studio: 30h. Mini dizi: kadro kaydı (karakter, mekân, nesne: ad, görünüş, not, referans görseli)
// Karakterin sesi 30_dizi_ses.js'dedir.

  // Açık kayıt formda düzenlenir; "Kaydet" ile yazılır. kirli: formda kaydedilmemiş değişiklik var.
  function diziKaydiAc(id) {
    const k = diziKadro().find(x => x.id === id);
    if (diziMasa.kayit && diziMasa.kayit.id === id && !diziMasa.kayit.yeniden) { diziEkraniYaz(); return; }
    if (diziMasa.kayit && diziMasa.kayit.kirli) { diziKirliKaydiSor(id); return; }
    diziMasa.sol = 'kadro';
    diziMasa.kayit = { id: k ? k.id : '', kind: k ? k.kind : 'character', name: k ? k.name : '', identity_en: k ? k.identity_en : '', description_tr: k ? k.description_tr : '', ref_image: k ? k.ref_image || '' : '', ref_url: k && k.ref_url ? diziGorselAdresi(k.ref_url) : '', kirli: false, taze: true };
    diziEkraniYaz();
    if (!k) { const ad = diziEl('seriesCastName'); if (ad) ad.focus(); }
  }

  async function diziKirliKaydiSor(id) {
    const evet = await vtOnay({ baslik: 'Kayıttaki değişiklikler kaydedilsin mi?', metin: `${diziMasa.kayit.name || 'Yeni kayıt'} için yazdıklarınız henüz kaydedilmedi.`, onayMetni: 'Kaydet', vazgecMetni: 'Kaydetme' });
    if (evet && !(await diziKaydiKaydet())) return;
    diziMasa.kayit = null;
    diziKaydiAc(id);
  }

  function diziKaydiKapat() {
    const k = diziMasa.kayit;
    if (k && k.kirli && k.name.trim() && (k.identity_en.trim() || k.description_tr.trim())) diziKaydiKaydet();
    diziMasa.kayit = null;
  }

  function diziKaydiYaz() {
    const k = diziMasa.kayit;
    if (!k) return;
    const mesgul = !!diziMasa.istek;
    const kayitli = diziKadro().find(x => x.id === k.id);
    if (k.taze) {
      k.taze = false;
      [['seriesCastEditId', k.id], ['seriesCastKind', k.kind], ['seriesCastName', k.name], ['seriesCastIdentity', k.identity_en], ['seriesCastDescTr', k.description_tr]].forEach(([d, v]) => { const x = diziEl(d); if (x) { x.value = v || ''; if (x.getAttribute('aria-invalid')) vtAlanHatasi(x, ''); } });
    }
    filmBolutSec(diziEl('diziKayitTuru'), 'tur', k.kind);
    diziKayitGorseliniYaz();
    diziGoster('diziKayitSesi', k.kind === 'character');
    diziMetin('diziKayitSesOzeti', kayitli && kayitli.kind === 'character' ? diziSesOzeti(kayitli.ses) : 'Ses yok');
    diziMetin('btnDiziSesVerYazi', kayitli && kayitli.ses ? 'Sesi değiştir' : 'Ses ver');
    diziGoster('btnDiziSesDinle', !!(kayitli && kayitli.ses));
    diziKapali('btnDiziSesDinle', mesgul || diziSes.dinleniyor);
    diziMetin('btnSeriesCastGenPortrait', diziMasa.istek === 'portre' ? 'Referans görseli üretiliyor' : (k.ref_url ? 'Yeni referans görseli üret' : 'Referans görseli üret'));
    diziKapali('btnSeriesCastGenPortrait', mesgul || diziFilm.etkin);
    diziKapali('btnSeriesCastSave', mesgul);
    diziMetin('btnSeriesCastSave', k.id ? 'Kaydet' : 'Kadroya ekle');
    diziGoster('btnDiziKayitCikar', !!k.id);
    diziKapali('btnDiziKayitCikar', mesgul);
  }

  function diziKayitGorseliniYaz() {
    const k = diziMasa.kayit;
    const img = diziEl('seriesCastPreviewImg');
    if (!k || !img) return;
    if (k.ref_url && img.getAttribute('src') !== k.ref_url) img.src = k.ref_url;
    img.style.display = k.ref_url ? 'inline-block' : 'none';
    diziGoster('diziKayitGorselBos', !k.ref_url);
    diziGoster('btnDiziKayitBuyut', !!k.ref_url);
    const yuva = diziEl('seriesCastDropzone');
    if (yuva && yuva.classList) yuva.classList.toggle('dolu', !!k.ref_url);
    if (yuva && yuva.setAttribute) yuva.setAttribute('aria-label', k.ref_url ? 'Referans görseli, değiştir' : 'Referans görseli seç');
  }

  // Formdaki değerler kayda geçer; düğmeler formu olduğu gibi okur
  function diziKayitFormunuOku() {
    const deger = (k) => ((diziEl(k) || {}).value || '').trim();
    const k = diziMasa.kayit || (diziMasa.kayit = { id: deger('seriesCastEditId'), kind: deger('seriesCastKind') || 'character', ref_image: '', ref_url: '' });
    Object.assign(k, { name: deger('seriesCastName'), identity_en: deger('seriesCastIdentity'), description_tr: deger('seriesCastDescTr') });
    return k;
  }

  // Türkçe görünüş kaydetmeden önce çevrilir: sunucu yalnız boş görünüşü nottan çevirir
  async function diziGorunusuCevir(metin) {
    if (!metin || !/[çğıöşüÇĞİÖŞÜ]/.test(metin)) return metin;
    try {
      const data = await filmIste('/api/series/translate_prompt', { series_id: diziMasa.id, text: metin, kind: 'cast_identity' });
      return data.english_text || metin;
    } catch (e) {
      return metin;
    }
  }

  // portre: ad ve görünüşten görsel de üretilir. Kaydedildiyse kimliği döndürür.
  async function diziKaydiKaydet(portre = false) {
    const seri = diziSeri();
    const k = seri && diziKayitFormunuOku();
    if (!k) return null;
    if (!k.name) { vtAlanHatasi(diziEl('seriesCastName'), 'Ad boş, bir ad yazın.'); return null; }
    if (!k.identity_en && !k.description_tr) { vtAlanHatasi(diziEl('seriesCastIdentity'), 'Görünüş boş. Her sahnede aynı kalacak özellikleri yazın.'); return null; }
    if (portre && diziGorselModeli().startsWith('qwen_edit') && !k.ref_image) { vtBildir('Qwen-Image-Edit için en az 1 referans görseli ekleyin.', 'dikkat'); return null; }
    const onceki = new Set(diziKadro().map(x => x.id));
    return diziIstek(portre ? 'portre' : 'kayit', async () => {
      if (portre) vtDurum('dizi', { metin: `${k.name}, referans görseli üretiliyor`, oran: 0, durum: 'cekiliyor', alan: 'dizi' });
      try {
        const gorunus = await diziGorunusuCevir(k.identity_en);
        const data = await filmIste('/api/series/cast', {
          series_id: seri.series_id,
          asset_id: k.id || '',
          kind: k.kind || 'character',
          name: k.name,
          description_tr: k.description_tr,
          identity_en: gorunus,
          ref_image: k.ref_image || '',
          generate_portrait: portre,
          engine: diziGorselModeli(),
        });
        const kadro = data.series.cast || [];
        const yeni = kadro.find(x => x.id === k.id) || kadro.find(x => !onceki.has(x.id)) || kadro.find(x => x.name === k.name) || kadro[kadro.length - 1];
        if (yeni && yeni.ref_url) diziGorselYenilendi(yeni.ref_url);
        diziYerineKoy(data.series);
        const acik = diziMasa.kayit === k;
        k.kirli = false;
        if (acik) { diziMasa.kayit = null; diziKaydiAc(yeni.id); }
        vtBildir(portre ? 'Referans görseli hazır.' : `${k.name} kaydedildi.`, 'hazir');
        return yeni.id;
      } finally {
        if (portre && !diziCalisan.id) vtDurum('dizi', null);
      }
    }, { hata: (e) => vtBildir(diziHataMetni(e), 'dikkat', portre ? { baslik: 'Referans görseli üretilemedi' } : {}) });
  }

  async function diziKaydiCikar() {
    const k = diziKadro().find(x => x.id === (diziMasa.kayit || {}).id);
    if (!k) return;
    const evet = await vtOnay({ baslik: `${k.name} kadrodan çıkarılsın mı?`, metin: `Görünüş tarifi${k.kind === 'character' ? ' ve sesi' : ''} silinir, geri alınamaz. Üretilmiş sahneler durur.`, onayMetni: 'Kadrodan çıkar', yikici: true });
    if (!evet) return;
    await diziIstek('kayit', async () => {
      const data = await filmIste('/api/series/cast', { series_id: diziMasa.id, action: 'delete', asset_id: k.id });
      diziYerineKoy(data.series);
      diziMasa.kayit = null;
      if (diziKadro().length) diziKaydiAc(diziKadro()[0].id);
    });
  }

  function diziKayitDegisti() {
    if (!diziMasa.kayit) return;
    diziKayitFormunuOku();
    diziMasa.kayit.kirli = true;
  }

  function initDiziKadrosu() {
    ['seriesCastName', 'seriesCastIdentity', 'seriesCastDescTr'].forEach(k => diziDinle(k, 'input', diziKayitDegisti));
    diziDinle('diziKayitTuru', 'click', (e) => {
      const b = e.target.closest('[data-tur]');
      if (!b || !diziMasa.kayit) return;
      diziMasa.kayit.kind = b.dataset.tur;
      diziEl('seriesCastKind').value = b.dataset.tur;
      diziMasa.kayit.kirli = true;
      diziEkraniYaz();
    });
    diziDinle('btnSeriesCastSave', 'click', () => diziKaydiKaydet());
    diziDinle('btnSeriesCastGenPortrait', 'click', () => diziKaydiKaydet(true));
    diziDinle('btnDiziKayitCikar', 'click', diziKaydiCikar);
    diziDinle('btnDiziKayitBuyut', 'click', () => { const k = diziMasa.kayit; if (k && k.ref_url) diziBuyut(k.ref_url, k.name); });
    diziDinle('btnDiziSesVer', 'click', async () => {
      // Kaydedilmemiş karakterin sesi olmaz: önce kayıt
      const k = diziMasa.kayit;
      const id = k && k.id && !k.kirli ? k.id : await diziKaydiKaydet();
      if (id) diziSesPenceresiniAc(id);
    });
    diziDinle('btnDiziSesDinle', 'click', () => { if (diziMasa.kayit) diziDinlet(diziMasa.kayit.id); });
  }
