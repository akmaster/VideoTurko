// VideoTurko Studio: 31. Karakter alanı: durum, kayıt listesi, sekmeler, kaydetme (partials/karakter.html)
// Alan listeleri studio/kutuphane/*.txt dosyalarından gelir (/api/library/fields); tür ağacı ve alanlar 31_kutuphane_alan.js,
// fotoğraflar ve süren iş 31_kutuphane_foto.js, kıyafet seçimi 31_kutuphane_giyim.js, giydirme, Üret, dizi ve ses 31_kutuphane_kullan.js.

  const KUTUP_YAZI = {
    karakter: { baslik: 'Karakterler', yeni: 'Yeni karakter', bos: 'Henüz karakter yok. Kısa bir açıklama yazın, alanlar dolsun.', ornek: '30 yaşında İsviçreli genç güzel kadın', sil: 'Karakter silinsin mi?' },
    kiyafet: { baslik: 'Kıyafetler', yeni: 'Yeni kıyafet', bos: 'Henüz kıyafet yok. Bir kez hazırladığınız kıyafeti istediğiniz karaktere giydirebilirsiniz.', ornek: 'eski bir balıkçı kıyafeti, sarı yağmurluk', sil: 'Kıyafet silinsin mi?' },
    mekan: { baslik: 'Mekânlar', yeni: 'Yeni mekân', bos: 'Henüz mekân yok. Aynı mekânı bütün sahnelerde kullanabilirsiniz.', ornek: 'Rize\'de sisli, eski bir balıkçı iskelesi', sil: 'Mekân silinsin mi?' },
    nesne: { baslik: 'Nesneler', yeni: 'Yeni nesne', bos: 'Henüz nesne yok. Sahneden sahneye aynı kalacak eşyayı buraya ekleyin.', ornek: 'dedemden kalma paslı gemici feneri', sil: 'Nesne silinsin mi?' },
    stil: { baslik: 'Çekim stilleri', yeni: 'Yeni çekim stili', bos: 'Henüz çekim stili yok. Işık, renk ve kamera ayarını bir kez hazırlayıp her sahnede kullanın.', ornek: 'sisli, soluk renkli, ağır akan bir film havası', sil: 'Çekim stili silinsin mi?' },
  };

  // taslak: sekme başına açık kayıt, kaydedilmemiş değişiklikleriyle. is: süren ya da son iş (/api/library/job)
  const kutup = { tanim: null, cekim: { hizli: false, koru: false }, kol: 'karakter', kayitlar: {}, taslak: {}, aci: {}, is: null, sonIs: '', kaydediliyor: false, tarifZamani: null, tarifSirasi: 0 };

  const kutupEl = (id) => document.getElementById(id);
  const kutupTanim = () => (kutup.tanim || {})[kutup.kol];
  const kutupTaslak = () => kutup.taslak[kutup.kol] || (kutup.taslak[kutup.kol] = kutupBos(kutup.kol));
  const kutupAcilari = (kol = kutup.kol) => ((kutup.tanim || {})[kol] || { acilar: [] }).acilar;

  function kutupBos(kol) {
    return { koleksiyon: kol, id: '', ad: '', anlat: '', agac: {}, alanlar: {}, el: [], ceviri: {}, tarif: '', tarif_el: '', cevrilmemis: 0, fotolar: {}, kendi: [], cekim: null, giyili: '', giyim: 'sade', yazili_giysi: false, not_giysisi: null, giydirmeler: [], ses: null, kirli: false, agacAcik: true };
  }

  // Sunucudan gelen kayıt düzenlenebilir taslağa döner. Eski sürümden kalan karakterin tarifi elle yazılmış sayılır.
  function kutupTaslakYap(k) {
    const agacTamam = kutupAgacTamamMi(k.koleksiyon, k.agac);
    return { ...kutupBos(k.koleksiyon), ...JSON.parse(JSON.stringify(k)), tarif_el: k.elle_tarif ? k.tarif : '', kirli: false, agacAcik: !agacTamam };
  }

  // =========================================================================
  // 31.1 YÜKLEME VE LİSTE
  // =========================================================================
  async function kutupYukle(kol = kutup.kol) {
    if (!kutup.tanim) {
      const d = await filmIste('/api/library/fields');
      kutup.tanim = d.koleksiyonlar;
      kutup.cekim = d.cekim;
      filmYaz(kutupEl('kutupSekmeler'), Object.entries(kutup.tanim).map(([k, t]) => `<button type="button" class="sekme" role="tab" id="kutupSekme_${k}" data-kol="${k}" aria-controls="kutupGovde">${vtKacis(t.ad)}</button>`).join(''));
    }
    kutup.kayitlar[kol] = (await filmIste(`/api/library/records?koleksiyon=${kol}`)).kayitlar;
  }

  async function kutupAc() {
    try {
      const kol = kutup.kol;
      await Promise.all([kutupYukle(kol), ...['kiyafet', 'karakter'].map(x => (x === kol || kutup.kayitlar[x] ? null : kutupYukleSessiz(x)))]);
      if (!kutup.taslak[kol]) kutup.taslak[kol] = kutup.kayitlar[kol].length ? kutupTaslakYap(kutup.kayitlar[kol][0]) : kutupBos(kol);
      kutupCiz();
      kutupIsiSor();
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Karakter alanı açılamadı' });
    }
  }

  const kutupYukleSessiz = async (kol) => { try { kutup.kayitlar[kol] = (await filmIste(`/api/library/records?koleksiyon=${kol}`)).kayitlar; } catch (e) { kutup.kayitlar[kol] = kutup.kayitlar[kol] || []; } };

  const kutupKapak = (k) => { const a = kutupAcilari(k.koleksiyon).find(x => (k.fotolar || {})[x.id]); return a ? k.fotolar[a.id].url : ''; };

  function kutupListeyiYaz() {
    const t = kutupTaslak();
    const satir = (k, acik) => {
      const url = kutupKapak(k);
      return `<button type="button" class="satir" data-kayit="${vtKacis(k.id)}"${acik ? ' aria-current="true"' : ''}>${url ? `<img class="satir-gorsel" src="${vtKacis(url)}" alt="" loading="lazy">` : '<span class="satir-gorsel"></span>'}<span class="satir-govde"><span class="satir-ad">${vtKacis(k.ad || KUTUP_YAZI[kutup.kol].yeni)}</span><span class="satir-bilgi">${vtKacis(k.id ? (acik && t.kirli ? 'Kaydedilmedi' : k.ozet) : 'Taslak')}</span></span></button>`;
    };
    const liste = kutup.kayitlar[kutup.kol] || [];
    const acikAd = t.alanlar.ad || t.ad;
    const html = (t.id ? '' : satir({ ...t, ad: acikAd }, true)) + liste.map(k => (k.id === t.id ? satir({ ...k, ad: acikAd, fotolar: t.fotolar }, true) : satir(k, false))).join('');
    filmYaz(kutupEl('kutupListe'), html);
    filmMetin(kutupEl('kutupBaslik'), KUTUP_YAZI[kutup.kol].baslik);
    const bos = kutupEl('kutupListeBos');
    filmMetin(bos, KUTUP_YAZI[kutup.kol].bos);
    filmGoster(bos, !liste.length);
  }

  function kutupCiz() {
    if (!kutup.tanim || !kutupEl('kutupAlanlar')) return;
    kutupEl('kutupSekmeler').querySelectorAll('[data-kol]').forEach(b => {
      const secili = b.dataset.kol === kutup.kol;
      b.setAttribute('aria-selected', String(secili));
      b.tabIndex = secili ? 0 : -1;
    });
    const yeni = kutupEl('btnKutupYeni');
    yeni.title = KUTUP_YAZI[kutup.kol].yeni;
    yeni.setAttribute('aria-label', yeni.title);
    const t = kutupTaslak();
    const anlat = kutupEl('kutupAnlat');
    if (anlat.value !== t.anlat) anlat.value = t.anlat;
    anlat.placeholder = `Kısaca anlatın: ${KUTUP_YAZI[kutup.kol].ornek}`;
    kutupListeyiYaz();
    kutupAgaciYaz();
    kutupAlanlariYaz();
    kutupSagiYaz();
  }

  // Taslak değişti: liste satırı, sayılar ve İngilizce tarif tazelenir
  function kutupDegisti() {
    const t = kutupTaslak();
    t.kirli = true;
    kutupListeyiYaz();
    kutupTarifiIste();
    kutupDugmeleriYaz();
  }

  // =========================================================================
  // 31.2 KAYDET, AÇ, ÇOĞALT, SİL
  // =========================================================================
  function kutupGovdesi(t = kutupTaslak()) {
    return { koleksiyon: t.koleksiyon, id: t.id, anlat: t.anlat, agac: t.agac, alanlar: t.alanlar, el: t.el, ceviri: t.ceviri, tarif_el: t.tarif_el, giyili: t.giyili, giyim: t.giyim };
  }

  // Sunucunun kaydı listeye ve, aynı kayıt açıksa, taslağa geçer. koru: elde yazılan alanlar kalır (fotoğraf çekilirken düzenlenmiş olabilir)
  function kutupKayitGeldi(k, koru = false) {
    const liste = kutup.kayitlar[k.koleksiyon] || (kutup.kayitlar[k.koleksiyon] = []);
    const i = liste.findIndex(x => x.id === k.id);
    if (i === -1) liste.unshift(k); else liste[i] = k;
    const t = kutup.taslak[k.koleksiyon];
    if (!t || (t.id && t.id !== k.id)) return;
    if (koru && t.id === k.id && t.kirli) {
      ['fotolar', 'kendi', 'cekim', 'giydirmeler', 'giyili', 'ses'].forEach(a => { t[a] = k[a]; });
      t.ceviri = { ...k.ceviri, ...t.ceviri };
    } else if (t.id === k.id || !koru) {
      kutup.taslak[k.koleksiyon] = { ...kutupTaslakYap(k), agacAcik: t.agacAcik && !kutupAgacTamamMi(k.koleksiyon, k.agac) };
    }
  }

  function kutupAdHatasi() {
    const g = kutupEl('kutupAlan_ad');
    ['kutupGovde', 'kutupYan'].forEach(id => { kutupEl(id).scrollTop = 0; });
    vtAlanHatasi(g, 'Ad boş, bir ad yazın.');
  }

  // Kaydeder ve kimliği döndürür; ad yoksa ya da kayıt olmazsa ''. sessiz: bildirim gösterme
  async function kutupKaydet({ sessiz = false } = {}) {
    const t = kutupTaslak();
    if (t.id && !t.kirli) return t.id;
    if (!String(t.alanlar.ad || '').trim()) { kutupAdHatasi(); return ''; }
    if (kutup.kaydediliyor) return '';
    kutup.kaydediliyor = true;
    kutupDugmeleriYaz();
    const gonderilen = JSON.stringify(kutupGovdesi(t));
    try {
      const { kayit } = await filmIste('/api/library/save', JSON.parse(gonderilen));
      const buAra = JSON.stringify(kutupGovdesi(t)) !== gonderilen;      // yanıt beklenirken yazılanlar kaybolmasın
      if (buAra) { t.id = kayit.id; }
      kutupKayitGeldi(kayit, buAra);
      if (t.koleksiyon === 'karakter') fetchCharacters();
      if (!sessiz) vtBildir(`${kayit.ad} kaydedildi.`, 'hazir');
      if (t.koleksiyon === kutup.kol) kutupCiz();
      return kayit.id;
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Kaydedilemedi' });
      return '';
    } finally {
      kutup.kaydediliyor = false;
      kutupDugmeleriYaz();
    }
  }

  // Açık kaydı bırakmadan önce: adı olan kendiliğinden kaydedilir, adsız taslak sorulur
  async function kutupBirakilsinMi() {
    const t = kutupTaslak();
    if (!t.kirli) return true;
    if (String(t.alanlar.ad || '').trim()) return !!(await kutupKaydet({ sessiz: true }));
    if (!Object.keys(t.alanlar).length && !t.anlat.trim()) return true;
    return vtOnay({ baslik: 'Yazdıklarınız silinsin mi?', metin: 'Bu taslağın adı yok, bu yüzden kaydedilmedi. Kalsın isterseniz önce bir ad yazın.', onayMetni: 'Taslağı sil', yikici: true });
  }

  async function kutupKaydiAc(id) {
    if (id === kutupTaslak().id || !(await kutupBirakilsinMi())) return;
    const k = (kutup.kayitlar[kutup.kol] || []).find(x => x.id === id);
    kutup.taslak[kutup.kol] = k ? kutupTaslakYap(k) : kutupBos(kutup.kol);
    ['kutupGovde', 'kutupYan'].forEach(id => { kutupEl(id).scrollTop = 0; });
    kutupCiz();
    if (!k) kutupEl('kutupAnlat').focus();
  }

  async function kutupSekmeAc(kol) {
    if (!KUTUP_YAZI[kol] || (kol === kutup.kol && kutup.kayitlar[kol])) return;
    kutup.kol = kol;
    ['kutupGovde', 'kutupYan'].forEach(id => { kutupEl(id).scrollTop = 0; });
    await kutupAc();
  }

  async function kutupCogalt() {
    const id = await kutupKaydet({ sessiz: true });
    if (!id) return;
    try {
      const { kayit } = await filmIste('/api/library/copy', { koleksiyon: kutup.kol, id });
      kutup.kayitlar[kutup.kol].unshift(kayit);
      kutup.taslak[kutup.kol] = kutupTaslakYap(kayit);
      if (kutup.kol === 'karakter') fetchCharacters();
      kutupCiz();
      vtBildir(`${kayit.ad} eklendi.`, 'hazir');
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Çoğaltılamadı' });
    }
  }

  async function kutupSil() {
    const t = kutupTaslak();
    const evet = await vtOnay({ baslik: KUTUP_YAZI[kutup.kol].sil, metin: `${t.ad || 'Taslak'} silinir, geri alınamaz.${t.id ? ' Fotoğraf dosyaları ve üretilmiş videolar durur.' : ''}`, onayMetni: 'Sil', yikici: true });
    if (!evet) return;
    try {
      if (t.id) await filmIste('/api/library/delete', { koleksiyon: kutup.kol, id: t.id });
      kutup.kayitlar[kutup.kol] = kutup.kayitlar[kutup.kol].filter(k => k.id !== t.id);
      const ilk = kutup.kayitlar[kutup.kol][0];
      kutup.taslak[kutup.kol] = ilk ? kutupTaslakYap(ilk) : kutupBos(kutup.kol);
      if (kutup.kol === 'karakter') fetchCharacters();
      kutupCiz();
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Silinemedi' });
    }
  }

  // =========================================================================
  // 31.3 KURULUM
  // =========================================================================
  function initKutuphane() {
    if (!kutupEl('kutuphaneMasasi') || !kutupEl('kutuphaneMasasi').querySelector) return;
    const dinle = (id, olay, islev) => kutupEl(id).addEventListener(olay, islev);
    document.addEventListener('vt:alan', (e) => { if (e.detail.alan === 'karakter') kutupAc(); });
    if (vtAlan === 'karakter') kutupAc();
    dinle('kutupSekmeler', 'click', (e) => { const b = e.target.closest('[data-kol]'); if (b) kutupSekmeAc(b.dataset.kol); });
    dinle('kutupSekmeler', 'keydown', (e) => {
      const adim = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!adim) return;
      const liste = [...e.currentTarget.querySelectorAll('[data-kol]')];
      const b = liste[(liste.findIndex(x => x.dataset.kol === kutup.kol) + adim + liste.length) % liste.length];
      e.preventDefault();
      kutupSekmeAc(b.dataset.kol).then(() => b.focus());
    });
    dinle('kutupListe', 'click', (e) => { const b = e.target.closest('[data-kayit]'); if (b) kutupKaydiAc(b.dataset.kayit); });
    dinle('btnKutupYeni', 'click', () => kutupKaydiAc(null));
    dinle('btnKutupKaydet', 'click', () => kutupKaydet());
    dinle('btnKutupKopya', 'click', kutupCogalt);
    dinle('btnKutupSil', 'click', kutupSil);
    document.addEventListener('keydown', (e) => {
      if (vtAlan !== 'karakter' || !(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 's') return;
      e.preventDefault();
      kutupKaydet();
    });
    if (typeof window.addEventListener === 'function') window.addEventListener('beforeunload', (e) => {
      if (Object.values(kutup.taslak).some(t => t.kirli)) e.preventDefault();
    });
    initKutupAlanlari();
    initKutupFotolari();
    initKutupGiyim();
    initKutupKullan();
  }
