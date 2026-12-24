// VideoTurko Studio: 31c. Karakter alanı: kıyafet giydirme, karakterin sesi, Üret'e, filme ve diziye aktarma

  // =========================================================================
  // 31c.1 KIYAFET VE SES
  // =========================================================================
  function kutupKullanimiYaz() {
    const t = kutupTaslak();
    const { kol } = kutup;
    const kiyafetler = kutup.kayitlar.kiyafet || [];
    const karakterler = kutup.kayitlar.karakter || state.characters || [];
    const insan = kutupInsanMi(t);         // insanda seçim ortadaki Giyim bölümünde, burada yalnız fotoğrafı çekilir
    filmMetin(kutupEl('kutupGiyimBaslik'), kol === 'kiyafet' ? 'Karaktere giydir' : (insan ? 'Kıyafetle fotoğraf' : 'Kıyafet'));
    const secim = kutupEl('kutupGiyimSec');
    filmGoster(secim, !insan);
    const onceki = kol === 'karakter' ? t.giyili : secim.value;
    filmYaz(secim, kol === 'kiyafet'
      ? `<option value="">Karakter seçin</option>${karakterler.map(k => `<option value="${vtKacis(k.id)}">${vtKacis(k.ad || k.name)}</option>`).join('')}`
      : `<option value="">Kıyafet yok</option>${kiyafetler.map(k => `<option value="${vtKacis(k.id)}">${vtKacis(k.ad)}</option>`).join('')}`);
    secim.value = [...secim.options].some(o => o.value === onceki) ? onceki : '';
    filmGoster(kutupEl('kutupGiyim'), kol === 'kiyafet' || (kol === 'karakter' && (!insan || !!secim.value)));
    const giyilmis = kol === 'karakter' && (t.giydirmeler || []).some(d => d.kiyafet_id === t.giyili);
    filmGoster(kutupEl('btnKutupGiydir'), kutup.cekim.koru && (kol === 'kiyafet' || !!secim.value));
    filmMetin(kutupEl('btnKutupGiydir'), giyilmis ? 'Yeniden giydir' : 'Giydir');
    const sure = kutupYaklasik(KUTUP_SURE.giydir);
    filmMetin(kutupEl('kutupGiyimNotu'), !kutup.cekim.koru ? 'Kıyafetli fotoğraf için Qwen-Image-Edit 2511 modeli gerekir. Tarif yine kullanılır.'
      : (kol === 'kiyafet' ? `Karakterin yüzü aynı kalır, bu kıyafetle bir fotoğrafı çekilir. ${kutupBuyukBas(sure)}. Fotoğraf bitince burada ve karakterin sayfasında görünür.`
        : (!kiyafetler.length ? 'Kıyafet sekmesinde hazırladığınız kıyafetler burada çıkar.' : (secim.value && !giyilmis ? `${insan ? secim.selectedOptions[0].text : 'Seçtiğiniz kıyafet'} tarife yazıldı. Giydir düğmesi bu kıyafetle fotoğrafını da çeker, ${sure}.` : ''))));

    kutupGiyenleriYaz();
    filmGoster(kutupEl('kutupSes'), kol === 'karakter' && t.agac.tur !== 'Hayvan');
    filmMetin(kutupEl('kutupSesOzeti'), t.ses ? diziSesOzeti(t.ses) : 'Ses yok');
    filmMetin(kutupEl('btnKutupSes'), t.ses ? 'Sesi değiştir' : 'Ses ver');
    filmGoster(kutupEl('btnKutupDizi'), kol !== 'stil');
    filmGoster(kutupEl('btnKutupFilm'), kol === 'stil');
  }

  // Kıyafet sayfasında: bu kıyafeti giyen karakterlerin fotoğrafları
  function kutupGiyenleriYaz() {
    const t = kutupTaslak();
    const giyenler = kutup.kol !== 'kiyafet' || !t.id ? [] : (kutup.kayitlar.karakter || []).flatMap(k => (k.giydirmeler || []).filter(d => d.kiyafet_id === t.id && d.url).map(d => ({ id: k.id, ad: k.ad || k.name, url: d.url })));
    const kap = kutupEl('kutupGiyenler');
    kap.style.setProperty('--aci', Math.max(3, Math.min(5, giyenler.length)));
    filmGoster(kap, giyenler.length > 0);
    filmYaz(kap, giyenler.map(g => `<button type="button" class="aci" data-giyen="${vtKacis(g.id)}" title="${vtKacis(`${g.ad} kaydını aç`)}"><img src="${vtKacis(g.url)}" alt="" loading="lazy"><span>${vtKacis(g.ad)}</span></button>`).join(''));
  }

  // Karakteri açar ve kıyafetli fotoğrafını gösterir
  async function kutupGiyimeGit(id, kiyafetId = '') {
    alanAc('karakter');
    await kutupSekmeAc('karakter');
    await kutupKaydiAc(id);
    const t = kutupTaslak();
    if (t.id !== id) return;
    if (kiyafetId && t.giyili !== kiyafetId) { t.giyili = kiyafetId; kutupDegisti(); }
    kutup.giyimGoster = true;
    kutupCiz();
  }

  async function kutupGiydir() {
    const secilen = kutupEl('kutupGiyimSec').value;
    const kiyafette = kutup.kol === 'kiyafet';
    if (!secilen) { vtBildir(kiyafette ? 'Önce bir karakter seçin.' : 'Önce bir kıyafet seçin.', 'dikkat'); return; }
    const id = await kutupKaydet({ sessiz: true });
    if (id) kutupIsBaslat('/api/library/dress', kiyafette ? { karakter_id: secilen, kiyafet_id: id } : { karakter_id: id, kiyafet_id: secilen });
  }

  async function kutupSesVer() {
    const id = await kutupKaydet({ sessiz: true });
    if (!id) return;
    const t = kutupTaslak();
    diziSesPenceresiniAc(id, { id, name: t.ad, ses: t.ses, kaydedildi: (kayit) => { kutupKayitGeldi(kayit, true); kutupSagiYaz(); } });
  }

  // =========================================================================
  // 31c.2 AKTARMA
  // =========================================================================
  // Kaydeder, Türkçe kalmış yazı alanı varsa önce çevirtir, sonra sonraki() kayıtla çalışır
  async function kutupHazirla(sonraki) {
    const kol = kutup.kol;
    const id = await kutupKaydet({ sessiz: true });
    if (!id) return;
    const calis = () => { const k = (kutup.kayitlar[kol] || []).find(x => x.id === id); if (k) sonraki(k); };
    if (kutupTaslak().cevrilmemis > 0 && !kutupTaslak().tarif_el && !(kutup.is && kutup.is.durum === 'suruyor')) {
      kutup.ceviriSonrasi = calis;
      await kutupIsBaslat('/api/library/translate', { koleksiyon: kol, id });
      if (!kutup.is || kutup.is.durum !== 'suruyor') { kutup.ceviriSonrasi = null; calis(); }       // çeviri başlayamadı: tarif olduğu gibi kullanılır
      return;
    }
    calis();
  }

  const KUTUP_ETIKET = { karakter: 'Actor', kiyafet: 'Outfit', mekan: 'Location', nesne: 'Object', stil: 'Style' };

  // Aynı kaydın eski satırı yenisiyle değişir; bir istemde tek mekân ve tek çekim stili olur
  function kutupIstemeEkle(istem, k) {
    const etiket = KUTUP_ETIKET[k.koleksiyon];
    const tek = k.koleksiyon === 'stil' || k.koleksiyon === 'mekan';
    const satirlar = String(istem || '').split('\n').filter(s => !(tek ? s.startsWith(`[${etiket}: `) : s.startsWith(`[${etiket}: ${k.ad}] `)));
    const govde = satirlar.join('\n').replace(/\n{3,}/g, '\n\n').trim();
    return `${govde ? `${govde}\n\n` : ''}[${etiket}: ${k.ad}] ${k.tarif}`;
  }

  // Kıyafetli fotoğraf, seçili açı, yoksa ilk fotoğraf
  function kutupKullanilacakFoto(k) {
    const giyim = k.koleksiyon === 'karakter' && k.giyili ? (k.giydirmeler || []).find(d => d.kiyafet_id === k.giyili) : null;
    const ilk = kutupAcilari(k.koleksiyon).find(a => k.fotolar[a.id]);
    return giyim || k.fotolar[kutup.aci[k.koleksiyon]] || (ilk ? k.fotolar[ilk.id] : null);
  }

  function kutupUretteKullan(k) {
    istemiDegistir(kutupIstemeEkle(el.promptInput.value, k));
    const foto = k.koleksiyon === 'stil' ? null : kutupKullanilacakFoto(k);
    let ne = 'Tarifi isteme eklendi.';
    if (foto && state.mode === 'photo' && getPhotoCaps(state.photoEngine).refs > 0) {
      const ayni = state.qwenRefImages.indexOf(foto.yol);
      const bos = state.qwenRefImages.findIndex(x => !x);
      const yer = ayni !== -1 ? ayni : bos;
      if (yer === -1) ne = 'Tarifi isteme eklendi. Dört referans da dolu, fotoğrafı bağlanmadı.';
      else { setQwenRefSlot(yer, foto.yol, foto.url); ne = `Tarifi isteme eklendi, fotoğrafı ${yer + 1}. referansa bağlandı.`; }
    } else if (foto && (k.koleksiyon === 'karakter' || k.koleksiyon === 'mekan')) {
      applyInitImage(foto.yol, foto.url);
      ne = 'Tarifi isteme eklendi, fotoğrafı ilk kareye bağlandı.';
    }
    if (k.koleksiyon === 'karakter') { state.activeCharacterId = k.id; renderCharacterChips(); }
    alanAc('uret');
    vtBildir(ne, 'hazir', { baslik: k.ad });
  }

  function kutupFilmeUygula(k) {
    const sahneler = (state.autoFilmScenes || []).filter(s => String(s.prompt || '').trim());
    if (!sahneler.length) { vtBildir('Filmde sahne yok. Önce Film alanında sahneleri yazın.', 'dikkat'); return; }
    const eski = sahneler.map(s => s.prompt);
    sahneler.forEach(s => { s.prompt = kutupIstemeEkle(s.prompt, k); });
    filmDegisti();
    vtBildir(`${k.ad}, ${sahneler.length} sahnenin istemine eklendi.`, 'hazir', { sure: 12000, eylem: { metin: 'Geri al', calistir: () => { sahneler.forEach((s, i) => { s.prompt = eski[i]; }); filmDegisti(); } } });
  }

  async function kutupDiziyeEkle(k) {
    let diziler;
    try { diziler = (await filmIste('/api/series')).series; } catch (e) { vtBildir(e.message, 'dikkat'); return; }
    if (!diziler.length) { vtBildir('Henüz dizi yok. Önce Mini dizi alanında bir dizi ekleyin.', 'dikkat'); return; }
    let hedef = diziler[0].series_id;
    if (diziler.length > 1) {
      const p = vtPencere({
        baslik: `${k.ad} hangi diziye eklensin?`,
        govde: `<div class="alan"><label class="alan-etiket" for="kutupDiziSec">Dizi</label><select class="secim" id="kutupDiziSec">${diziler.map(s => `<option value="${vtKacis(s.series_id)}"${s.series_id === diziMasa.id ? ' selected' : ''}>${vtKacis(s.title)}</option>`).join('')}</select></div>`,
        dugmeler: '<button class="dugme" value="">Vazgeç</button><button class="dugme dugme-acik" value="evet">Ekle</button>',
      });
      const secim = p.d.querySelector('select');
      hedef = secim.value;
      secim.addEventListener('change', () => { hedef = secim.value; });
      if ((await p.sonuc).deger !== 'evet') return;
    }
    try {
      const d = await filmIste('/api/library/to_series', { koleksiyon: k.koleksiyon, id: k.id, series_id: hedef });
      diziYerineKoy(d.series);
      diziEkraniYaz();
      vtBildir(`${k.ad}, ${d.series.title} kadrosunda. Görünüşü bütün bölümlerde aynı kalır.`, 'hazir', { eylem: { metin: 'Diziyi aç', calistir: () => { alanAc('dizi'); diziAc(hedef); diziKaydiAc(d.asset_id); } } });
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Diziye eklenemedi' });
    }
  }

  function initKutupKullan() {
    const dinle = (id, olay, islev) => kutupEl(id).addEventListener(olay, islev);
    dinle('btnKutupGiydir', 'click', kutupGiydir);
    dinle('kutupGiyimSec', 'change', (e) => {
      if (kutup.kol !== 'karakter') return;
      const t = kutupTaslak();
      t.giyili = e.target.value;
      kutup.giyimGoster = (t.giydirmeler || []).some(d => d.kiyafet_id === t.giyili);
      kutupDegisti();
      kutupSagiYaz();
    });
    dinle('kutupGiyenler', 'click', (e) => { const b = e.target.closest('[data-giyen]'); if (b) kutupGiyimeGit(b.dataset.giyen, kutupTaslak().id); });
    dinle('btnKutupSes', 'click', kutupSesVer);
    dinle('btnKutupCevir', 'click', () => kutupHazirla(() => vtBildir('Yazı alanları çevrildi.', 'hazir')));
    dinle('btnKutupUret', 'click', () => kutupHazirla(kutupUretteKullan));
    dinle('btnKutupFilm', 'click', () => kutupHazirla(kutupFilmeUygula));
    dinle('btnKutupDizi', 'click', () => kutupHazirla(kutupDiziyeEkle));
  }
