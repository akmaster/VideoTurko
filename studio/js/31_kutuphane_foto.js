// VideoTurko Studio: 31b. Karakter alanı: fotoğraflar, açılar, süren iş (/api/library/job)

  // Kart başına ölçülmüş tek değer: RTX 3070 Ti'de toplu kare 60 sn, fotoğrafa bakılarak çekilen açı 270 sn
  const KUTUP_SURE = { toplu: 60, tek: 20, bakarak: 270, giydir: 360 };
  const KUTUP_ANA = { karakter: 'onden', kiyafet: 'onden', mekan: 'genel', nesne: 'onden', stil: 'ornek' };
  const KUTUP_SAYI = ['', 'Bir', 'İki', 'Üç', 'Dört', 'Beş'];

  const kutupYolu = () => ((document.querySelector('input[name="kutupYol"]:checked') || {}).value === 'koru' ? 'koru' : 'hizli');

  // Tek açı: ana fotoğraf varsa ona bakılır. Yoksa hızlı çekilir; "koru" istenirse sunucu ana açıyı da çekerdi
  const kutupTekYolu = (aci, t = kutupTaslak()) => (kutup.cekim.koru && aci !== KUTUP_ANA[kutup.kol] && t.fotolar[KUTUP_ANA[kutup.kol]] ? 'koru' : 'hizli');

  function kutupSuresi(yol, acilar) {
    const ana = KUTUP_ANA[kutup.kol];
    if (yol === 'hizli') return kutup.kol === 'karakter' && acilar.length > 1 ? KUTUP_SURE.toplu : acilar.length * KUTUP_SURE.tek;
    return acilar.reduce((sn, a) => sn + (a === ana ? KUTUP_SURE.tek : KUTUP_SURE.bakarak), 0);
  }

  const kutupYaklasik = (sn) => `yaklaşık ${Math.max(1, Math.round(sn / 60))} dk`;

  // Yarım kalan çekimin eksik açıları; hiç fotoğraf yoksa boş
  function kutupKalanAcilar(t = kutupTaslak()) {
    const liste = kutupAcilari(t.koleksiyon).map(a => a.id);
    return liste.some(a => t.fotolar[a]) ? liste.filter(a => !t.fotolar[a]) : [];
  }

  // =========================================================================
  // 31b.1 SAĞ BÖLME
  // =========================================================================
  function kutupSagiYaz() {
    const t = kutupTaslak();
    const acilar = kutupAcilari();
    const secili = acilar.some(a => a.id === kutup.aci[kutup.kol]) ? kutup.aci[kutup.kol] : (acilar.find(a => t.fotolar[a.id]) || acilar[0]).id;
    kutup.aci[kutup.kol] = secili;
    const giyim = kutup.kol === 'karakter' && t.giyili ? (t.giydirmeler || []).find(d => d.kiyafet_id === t.giyili) : null;
    const giyimAcik = !!giyim && kutup.giyimGoster === true;
    const foto = giyimAcik ? giyim : t.fotolar[secili];
    const ad = giyimAcik ? giyim.ad : acilar.find(a => a.id === secili).ad;
    const portre = kutupEl('kutupPortre');
    portre.disabled = !foto;
    filmYaz(portre, foto ? `<img src="${vtKacis(foto.url)}" alt="${vtKacis(`${t.alanlar.ad || 'Kayıt'}, ${ad}`)}">` : `<span class="kadraj-not">${vtKacis(Object.keys(t.fotolar).length ? `${ad} henüz çekilmedi` : 'Alanları doldurun, açıyı seçin, sonra fotoğrafını çekin')}</span>`);
    const kareler = acilar.map(a => ({ id: a.id, ad: a.ad, url: (t.fotolar[a.id] || {}).url, secili: !giyimAcik && a.id === secili }));
    if (giyim) kareler.push({ id: '_giyim', ad: 'Kıyafetle', url: giyim.url, secili: giyimAcik });
    const kap = kutupEl('kutupAcilar');
    kap.style.setProperty('--aci', kareler.length);
    filmGoster(kap, kareler.length > 1);
    filmYaz(kap, kareler.map(a => `<button type="button" class="aci" data-aci="${a.id}" aria-pressed="${a.secili}">${a.url ? `<img src="${vtKacis(a.url)}" alt="" loading="lazy">` : '<i></i>'}<span>${vtKacis(a.ad)}</span></button>`).join(''));

    const dolu = !!t.fotolar[secili];
    filmGoster(kutupEl('kutupAciEylem'), !giyimAcik);
    filmGoster(kutupEl('btnKutupFotoCikar'), dolu);
    filmGoster(kutupEl('kutupAciAdi'), !giyimAcik && dolu && acilar.length > 1);
    filmYaz(kutupEl('kutupAciSec'), acilar.map(a => `<option value="${a.id}"${a.id === secili ? ' selected' : ''}>${vtKacis(a.ad)}</option>`).join(''));
    kutupEl('kutupAciSec').value = secili;
    filmGoster(kutupEl('kutupRiza'), kutup.kol === 'karakter' && t.agac.tur !== 'Hayvan');

    const n = acilar.length;
    filmGoster(kutupEl('kutupYollar'), n > 1);
    const hepsi = acilar.map(a => a.id);
    filmMetin(kutupEl('kutupHizliNotu'), `${kutup.kol === 'karakter' ? 'Açılar tek karede çekilir, bazı açılar çıkmayabilir.' : 'Her açı aynı tariften ayrı çekilir, ayrıntılar değişebilir.'} ${kutupBuyukBas(kutupYaklasik(kutupSuresi('hizli', hepsi)))}.`);
    filmMetin(kutupEl('kutupKoruNotu'), kutup.cekim.koru ? `Her açı ilk fotoğrafa bakılarak çekilir. ${kutupBuyukBas(kutupYaklasik(kutupSuresi('koru', hepsi)))}.` : 'Qwen-Image-Edit 2511 modeli kurulu değil.');
    document.querySelectorAll('input[name="kutupYol"]').forEach(r => { r.disabled = r.value === 'koru' && !kutup.cekim.koru; });
    kutupTarifiYaz();
    kutupKullanimiYaz();
    kutupDugmeleriYaz();
  }

  function kutupDugmeleriYaz() {
    const t = kutupTaslak();
    const suruyor = !!kutup.is && kutup.is.durum === 'suruyor';
    const kapat = (id, evet) => { const b = kutupEl(id); if (b) b.disabled = evet; };
    const n = kutupAcilari().length;
    const kalan = kutupKalanAcilar(t);
    const devam = kalan.length > 0 && kalan.length < n;
    const ana = kutupEl('btnKutupCek');
    const aci = kutupAcilari().find(a => a.id === kutup.aci[kutup.kol]) || kutupAcilari()[0];
    const varMi = !!t.fotolar[aci.id];
    // Ana düğme yalnız seçili açıyı çeker; hepsi birden ayrı düğmededir
    filmMetin(ana, n === 1 ? (varMi ? 'Örnek kareyi yeniden çek' : 'Örnek kare çek')
      : `${aci.ad}: ${varMi ? 'yeniden çek' : 'fotoğraf çek'}, ${kutupYaklasik(kutupSuresi(kutupTekYolu(aci.id, t), [aci.id]))}`);
    filmGoster(ana, !suruyor);
    filmGoster(kutupEl('kutupTopluCek'), !suruyor && n > 1);
    filmGoster(kutupEl('btnKutupEksik'), devam);
    filmMetin(kutupEl('btnKutupEksik'), `Eksik ${kalan.length} açıyı çek`);
    filmMetin(kutupEl('btnKutupHepsi'), `${KUTUP_SAYI[n]} açıyı birden çek`);
    const anaAci = kutupAcilari().find(a => a.id === KUTUP_ANA[kutup.kol]);
    filmGoster(kutupEl('kutupTekNotu'), !suruyor && n > 1 && !t.fotolar[anaAci.id] && aci.id !== anaAci.id);
    filmMetin(kutupEl('kutupTekNotu'), `Önce "${anaAci.ad}" çekilirse öteki açılar ona bakılarak çekilir ve birbirine benzer.`);
    filmGoster(kutupEl('kutupIs'), suruyor);
    const bos = !t.tarif && !Object.keys(t.agac).length;
    ['btnKutupCek', 'btnKutupEksik', 'btnKutupHepsi'].forEach(b => kapat(b, suruyor || bos || !kutup.cekim.hizli));
    ana.title = kutup.cekim.hizli ? '' : 'Z-Image-Turbo modeli kurulu değil';
    ['btnKutupGiydir', 'btnKutupCevir'].forEach(b => kapat(b, suruyor));
    const doldur = kutupEl('btnKutupDoldur');
    doldur.disabled = suruyor;
    filmMetin(doldur, suruyor && kutup.is.gorev === 'doldur' ? 'Dolduruluyor' : 'Alanları doldur');
    kapat('btnKutupKaydet', kutup.kaydediliyor || (!t.kirli && !!t.id));
    ['btnKutupUret', 'btnKutupDizi', 'btnKutupFilm'].forEach(b => kapat(b, bos));
    if (suruyor) {
      const i = kutup.is;
      const sayili = i.gorev === 'foto' && i.toplam > 1 && / çekiliyor$/.test(i.asama) && !/^(Toplu|Açılar) /.test(i.asama);
      filmMetin(kutupEl('kutupIsNe'), `${i.ad ? `${i.ad}: ` : ''}${i.asama || 'Başlıyor'}${sayili ? `, ${Math.min(i.biten + 1, i.toplam)}/${i.toplam}` : ''}`);
      filmMetin(kutupEl('kutupIsGecen'), vtSayac(i.gecen_sn));
      kutupEl('kutupIsCizgi').firstElementChild.style.width = `${Math.round((100 * i.biten) / Math.max(1, i.toplam))}%`;
    }
  }

  // =========================================================================
  // 31b.2 SÜREN İŞ
  // =========================================================================
  // Başlatır; taslak: doldurma bitince sonucun yazılacağı kayıt
  async function kutupIsBaslat(yol, govde, taslak = null) {
    try {
      const d = await filmIste(yol, govde);
      kutup.is = d.is;
      kutup.isTaslagi = taslak;
      kutup.sonIs = d.is.no;
      kutupIsiGoster();
      kutupIsiIzle();
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Başlatılamadı' });
    }
  }

  function kutupIsiGoster() {
    const i = kutup.is;
    vtDurum('kutuphane', i && i.durum === 'suruyor' ? { metin: `${i.ad ? `${i.ad}, ` : ''}${(i.asama || 'başlıyor').toLocaleLowerCase('tr')}`, oran: i.biten / Math.max(1, i.toplam), kalan_sn: i.gorev === 'giydir' ? KUTUP_SURE.giydir - i.gecen_sn : 0, durum: 'cekiliyor', alan: 'karakter' } : null);
    if (kutup.tanim) kutupDugmeleriYaz();
  }

  function kutupIsiIzle() {
    if (kutup.zaman) return;
    kutup.zaman = setInterval(kutupIsiSor, 1500);
  }

  async function kutupIsiSor() {
    if (kutup.soruluyor) return;
    kutup.soruluyor = true;
    try {
      const { is } = await filmIste('/api/library/job');
      const onceki = kutup.is;
      kutup.is = is;
      if (!is) return;
      if (is.durum === 'suruyor') {
        if (kutup.sonIs !== is.no) { kutup.sonIs = is.no; kutup.isTaslagi = null; }       // başka sekmede başlatıldı ya da sayfa yenilendi
        kutupIsiIzle();
        if (onceki && onceki.no === is.no && onceki.biten !== is.biten && is.gorev === 'foto') kutupKaydiTazele(is.koleksiyon, is.id);
      } else {
        clearInterval(kutup.zaman);
        kutup.zaman = null;
        if (kutup.sonIs === is.no) { kutup.sonIs = ''; kutupIsBitti(is); }
      }
    } catch (e) {
      if (e.kod !== 0) console.warn('İş durumu alınamadı:', e);
    } finally {
      kutup.soruluyor = false;
      kutupIsiGoster();
    }
  }

  async function kutupKaydiTazele(kol, id) {
    await kutupYukleSessiz(kol);
    const k = kutup.kayitlar[kol].find(x => x.id === id);
    if (k) kutupKayitGeldi(k, true);
    if (vtAlan === 'karakter') { kutupListeyiYaz(); kutupSagiYaz(); }
  }

  async function kutupIsBitti(is) {
    if (is.gorev === 'doldur') {
      // Sayfa bu arada yenilendiyse sonuç boş taslağa yazılır
      const bosTaslak = kutup.taslak[is.koleksiyon] && !Object.keys(kutup.taslak[is.koleksiyon].alanlar).length ? kutup.taslak[is.koleksiyon] : null;
      const hedef = kutup.isTaslagi || bosTaslak;
      if (is.durum === 'bitti' && hedef) kutupDolduruldu(hedef, is.sonuc);
      kutup.isTaslagi = null;
    } else {
      if (is.gorev === 'giydir' && is.durum === 'bitti') kutup.giyimGoster = true;
      await kutupKaydiTazele(is.koleksiyon, is.id);
      if (is.koleksiyon === 'karakter') fetchCharacters();
      const t = kutup.taslak[is.koleksiyon];
      if (is.durum === 'bitti' && is.gorev === 'foto' && is.toplam === 1) {
        vtBildir(`${is.ad} fotoğrafı hazır.`, 'hazir');
      } else if (is.durum === 'bitti' && is.gorev === 'foto') {
        const eksik = t && t.id === is.id ? kutupKalanAcilar(t).length : 0;
        vtBildir(eksik ? `${is.ad} için fotoğraflar hazır, ${eksik} açı çıkmadı. Eksik açıları ayrıca çekebilirsiniz.` : `${is.ad} için fotoğraflar hazır.`, 'hazir');
      } else if (is.durum === 'bitti' && is.gorev === 'giydir') {
        vtBildir(`${is.ad} yeni kıyafetiyle hazır.`, 'hazir', { sure: 60000, eylem: { metin: 'Fotoğrafı göster', calistir: () => kutupGiyimeGit(is.id) } });
      }
      if (is.gorev === 'ceviri' && kutup.ceviriSonrasi) {
        const sonra = kutup.ceviriSonrasi;
        kutup.ceviriSonrasi = null;
        if (is.durum === 'bitti') sonra();
      }
    }
    if (is.durum === 'hata') vtBildir(is.hata, 'dikkat', { baslik: is.gorev === 'doldur' ? 'Alanlar doldurulamadı' : 'Çekim tamamlanamadı' });
    else if (is.durum === 'durduruldu') vtBildir(is.gorev === 'foto' ? 'Durduruldu. Biten fotoğraflar kayıtta, kalanları sonra çekebilirsiniz.' : 'Durduruldu.', 'bilgi');
  }

  // =========================================================================
  // 31b.3 ÇEKİM VE KENDİ FOTOĞRAFI
  // =========================================================================
  async function kutupCek(acilar, yol) {
    const t = kutupTaslak();
    const uzerine = acilar.filter(a => (t.kendi || []).includes(a));
    if (uzerine.length) {
      const ana = KUTUP_ANA[kutup.kol];
      if (acilar.length > 1 && uzerine.includes(ana) && kutup.cekim.koru) {
        // Kendi koyduğu ilk fotoğraf değişmez, öteki açılar ona bakılarak çekilir
        acilar = acilar.filter(a => a !== ana);
        yol = 'koru';
      } else if (!(await vtOnay({ baslik: 'Koyduğunuz fotoğrafın yerine yenisi çekilsin mi?', metin: 'Dosyanız silinmez, kayıtta onun yerine yeni fotoğraf görünür.', onayMetni: 'Çek', cekim: true }))) {
        return;
      }
    }
    const id = await kutupKaydet({ sessiz: true });
    if (id) { kutup.giyimGoster = false; kutupIsBaslat('/api/library/photos', { koleksiyon: kutup.kol, id, yol, acilar }); }
  }

  async function kutupFotoKoy(dosya) {
    if (!dosya) return;
    const id = await kutupKaydet({ sessiz: true });
    if (!id) return;
    const kol = kutup.kol;
    const aci = kutup.aci[kol];
    let y;
    try { y = await gorselYukle(dosya, 'karakter'); } catch (e) { gorselHatasi(e); return; }
    kutupFotoIste({ koleksiyon: kol, id, aci, yol: y.yol });
  }

  async function kutupFotoIste(govde) {
    try {
      const { kayit } = await filmIste('/api/library/photo', govde);
      kutupKayitGeldi(kayit, true);
      if (kayit.koleksiyon === 'karakter') fetchCharacters();
      kutupListeyiYaz();
      kutupSagiYaz();
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Fotoğraf kaydedilemedi' });
    }
  }

  function initKutupFotolari() {
    const dinle = (id, olay, islev) => kutupEl(id).addEventListener(olay, islev);
    dinle('kutupAcilar', 'click', (e) => {
      const b = e.target.closest('[data-aci]');
      if (!b) return;
      kutup.giyimGoster = b.dataset.aci === '_giyim';
      if (!kutup.giyimGoster) kutup.aci[kutup.kol] = b.dataset.aci;
      kutupSagiYaz();
      const yeni = kutupEl('kutupAcilar').querySelector(`[data-aci="${b.dataset.aci}"]`);
      if (yeni) yeni.focus();
    });
    dinle('kutupPortre', 'click', () => { const img = kutupEl('kutupPortre').querySelector('img'); if (img) diziBuyut(img.getAttribute('src'), img.alt); });
    dinle('btnKutupCek', 'click', () => { const aci = kutup.aci[kutup.kol]; kutupCek([aci], kutupTekYolu(aci)); });
    dinle('btnKutupEksik', 'click', () => kutupCek(kutupKalanAcilar(), kutup.cekim.koru ? 'koru' : 'hizli'));
    dinle('btnKutupHepsi', 'click', () => kutupCek(kutupAcilari().map(a => a.id), kutupYolu()));
    dinle('btnKutupDurdur', 'click', async () => { try { await filmIste('/api/library/job/cancel', {}); } catch (e) { vtBildir(e.message, 'dikkat'); } kutupIsiSor(); });
    dinle('btnKutupFotoKoy', 'click', () => kutupEl('kutupFotoDosya').click());
    dinle('kutupFotoDosya', 'change', async (e) => { const f = e.target.files[0]; await kutupFotoKoy(f); e.target.value = ''; });
    dinle('btnKutupFotoCikar', 'click', () => kutupFotoIste({ koleksiyon: kutup.kol, id: kutupTaslak().id, aci: kutup.aci[kutup.kol], yol: '' }));
    dinle('kutupAciSec', 'change', (e) => {
      const eski = kutup.aci[kutup.kol];
      kutup.aci[kutup.kol] = e.target.value;
      kutupFotoIste({ koleksiyon: kutup.kol, id: kutupTaslak().id, aci: eski, yeni_aci: e.target.value });
    });
    if (window.vtImageClipboard) {
      window.vtImageClipboard.registerZone({
        id: 'kutup_foto', label: 'Fotoğraf', container: kutupEl('kutupYan'), priority: 40, enableDragDrop: true,
        isActive: () => vtAlan === 'karakter', isEmpty: () => true, onFile: kutupFotoKoy,
      });
    }
  }
