// VideoTurko Studio: 31d. Karakter alanı: insan karakterin tek kıyafet seçimi, notta geçen giysiyi Kıyafetlere ekleme
// Seçenekler: sade temel kıyafet, Kıyafet sekmesindeki kayıtlar, eski karakterde önceden yazılmış giysiler (studio/sunucu/kutuphane_giyim.py)

  const KUTUP_SADE = 'Düz gri tişört, düz gri uzun pantolon ve sade beyaz spor ayakkabı.';

  const kutupInsanMi = (t = kutupTaslak()) => t.koleksiyon === 'karakter' && t.agac.tur === 'İnsan';

  // Kayıtlı kıyafetin kimliği, 'yazili' ya da 'sade'. Silinmiş kıyafet seçili sayılmaz
  function kutupGiyimSecili(t = kutupTaslak()) {
    if (t.giyili && (kutup.kayitlar.kiyafet || []).some(k => k.id === t.giyili)) return t.giyili;
    return t.giyim === 'yazili' ? 'yazili' : 'sade';
  }

  // Ayrıntılı giyim alanları yalnız eski karakterin yazılmış giysileri kullanılırken görünür
  const kutupGiyimAlanlariAcik = (t = kutupTaslak()) => kutupInsanMi(t) && kutupGiyimSecili(t) === 'yazili';

  function kutupGiyimiYaz() {
    const kap = kutupEl('kutupGiyimSecimi');
    if (!kap) return;
    const t = kutupTaslak();
    const secili = kutupGiyimSecili(t);
    const kiyafetler = kutup.kayitlar.kiyafet || [];
    const secenek = (deger, ad) => `<option value="${vtKacis(deger)}"${deger === secili ? ' selected' : ''}>${vtKacis(ad)}</option>`;
    const not = t.not_giysisi;
    const aciklama = secili === 'sade' ? KUTUP_SADE
      : (secili === 'yazili' ? 'Bu karakter için daha önce yazılmış giysiler. Başka seçim yapsanız da silinmez.' : 'Kıyafeti Kıyafet sekmesinde değiştirebilirsiniz.');
    filmYaz(kap, `<select class="secim" id="kutupGiyimTuru" aria-label="Karakterin kıyafeti">${secenek('sade', 'Sade temel kıyafet')}${t.yazili_giysi ? secenek('yazili', 'Önceden yazılmış giysiler') : ''}<optgroup label="Kayıtlı kıyafet seç">${kiyafetler.length ? kiyafetler.map(k => secenek(k.id, k.ad)).join('') : '<option disabled>Kıyafet sekmesinde henüz kayıt yok</option>'}</optgroup></select><p class="alan-ipucu">${aciklama}</p>${not && !(not.giyili && secili === t.giyili) ? `<div class="not-giysisi"><span>Notunuzda geçen giysi: <strong>${vtKacis(not.ad)}</strong></span><button type="button" class="dugme" id="btnKutupNottanGiydir">${not.kayitli ? 'Bu giysiyi giydir' : 'Bu giysiyi Kıyafetlere ekle'}</button></div>` : ''}`);
    kutupEl('kutupGiyimTuru').value = secili;
  }

  function kutupGiyimSecildi(deger) {
    const t = kutupTaslak();
    const kayitli = deger !== 'sade' && deger !== 'yazili';
    t.giyili = kayitli ? deger : '';
    if (!kayitli) t.giyim = deger;
    kutup.giyimGoster = (t.giydirmeler || []).some(d => d.kiyafet_id === t.giyili);
    kutupAlanlariYaz();
    kutupDegisti();
    kutupSagiYaz();
    kutupEl('kutupGiyimTuru').focus();
  }

  // Kaydı yalnız bu düğme oluşturur. İkinci basış sunucuda aynı kaydı bulur
  async function kutupNottanGiydir() {
    if (kutup.giysiEkleniyor) return;
    kutup.giysiEkleniyor = true;
    try {
      const id = await kutupKaydet({ sessiz: true });
      if (!id) return;
      const d = await filmIste('/api/library/outfit_from_note', { id });
      kutupKayitGeldi(d.kiyafet, true);
      kutupKayitGeldi(d.kayit, true);
      fetchCharacters();
      kutupCiz();
      vtBildir(`${d.kiyafet.ad} Kıyafetler'de, karakter artık onu giyiyor.${Object.keys(d.kayit.fotolar).length && kutup.cekim.koru ? ' Giydir düğmesi bu kıyafetle fotoğrafını da çeker.' : ''}`, 'hazir');
    } catch (e) {
      vtBildir(e.message, 'dikkat', { baslik: 'Kıyafet eklenemedi' });
    } finally {
      kutup.giysiEkleniyor = false;
    }
  }

  function initKutupGiyim() {
    const alanlar = kutupEl('kutupAlanlar');
    alanlar.addEventListener('change', (e) => { if (e.target.id === 'kutupGiyimTuru') kutupGiyimSecildi(e.target.value); });
    alanlar.addEventListener('click', (e) => { if (e.target.closest('#btnKutupNottanGiydir')) kutupNottanGiydir(); });
  }
