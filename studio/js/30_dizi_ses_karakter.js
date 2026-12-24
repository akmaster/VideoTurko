// VideoTurko Studio: 30k. Mini dizi: karakterin sesi (ses penceresi, ses örneği, izin kutusu, "Dinle")

  const DIZI_SES_VARSAYILAN = { motor: 'chatterbox', dil: 'tr', perde: 'dogal', duygu: 0.5, ref_wav: '', izin_onayi: false };
  const DIZI_SES_SINIRI = 35e6;       // yüklenecek ses dosyası, bayt
  // Penceredeki henüz kaydedilmemiş ayar
  // kitap: pencere Karakter alanından açıldıysa oradaki kayıt { id, name, ses, kaydedildi(kayit) }
  const diziSesFormu = { id: '', kitap: null, ses: null, ornekAdi: '', yukleniyor: false, kaydediliyor: false };
  let diziSesCalar = null;

  const diziSesKisisi = (id) => (diziSesFormu.kitap && diziSesFormu.kitap.id === id ? diziSesFormu.kitap : diziKadro().find(x => x.id === id));
  const diziKucukBas = (s) => s.charAt(0).toLocaleLowerCase('tr') + s.slice(1);

  // "Ses yok" | "Kalın, Türkçe" | "Ses örneğinden, Türkçe"
  function diziSesOzeti(ses) {
    if (!ses) return 'Ses yok';
    const dil = ses.dil === 'en' ? 'İngilizce' : 'Türkçe';
    if (ses.ref_wav && ses.motor !== 'mms') return `Ses örneğinden, ${dil}`;
    return `${{ kalin: 'Kalın', ince: 'İnce' }[ses.perde] || 'Doğal'}, ${dil}`;
  }

  // =========================================================================
  // 30k.1 DİNLE
  // =========================================================================
  function diziSesiCal(url) {
    diziSesiSustur();
    if (typeof Audio !== 'function') return;
    diziSesCalar = new Audio(url);
    ['ended', 'pause'].forEach(olay => diziSesCalar.addEventListener(olay, diziDinleDugmesiniYaz));
    diziSesCalar.play().then(diziDinleDugmesiniYaz).catch(() => vtBildir('Ses hazır. Dinlemek için Dinle düğmesine yeniden basın.', 'bilgi'));
  }

  function diziSesiSustur() {
    if (diziSesCalar) diziSesCalar.pause();
  }

  const diziSesCaliyor = () => !!diziSesCalar && !diziSesCalar.paused && !diziSesCalar.ended;

  // Bir cümleyi karakterin sesiyle söyletir. ses verilirse kaydedilmemiş ayar denenir. Dönen değer: hata metni ya da ''.
  async function diziDinlet(karakterId, { metin = '', duygu = null, ses = null, sessiz = false } = {}) {
    const k = diziSesKisisi(karakterId);
    if (!k || diziSes.dinleniyor) return '';
    if (diziSesCaliyor()) { diziSesiSustur(); return ''; }
    diziSes.dinleniyor = true;
    diziEkraniYaz();
    diziDinleDugmesiniYaz();
    vtDurum('dinle', { metin: 'Ses hazırlanıyor', durum: 'cekiliyor', alan: 'dizi' });
    // Hazır cümle anında döner; uzarsa ne beklendiği yazılır
    let kutu = null;
    const zaman = setTimeout(() => { if (!sessiz) kutu = vtBildir('Ses hazırlanıyor.', 'bilgi', { sure: 600000 }); }, 1200);
    try {
      const govde = { series_id: diziMasa.id, asset_id: karakterId, metin: (metin || '').trim() };
      if (ses) govde.ses = ses;
      else if (duygu !== null && duygu !== undefined && k.ses) govde.ses = { ...k.ses, duygu };
      const d = await filmIste(k === diziSesFormu.kitap ? '/api/library/voice/preview' : '/api/series/cast/voice/preview', k === diziSesFormu.kitap ? { ...govde, id: karakterId } : govde);
      if (d.series) diziYerineKoy(d.series);
      diziSesiCal(d.audio_url);
      diziSesleriAl();                  // cümlenin süresi artık ölçülmüştür, sığma hesabı kesinleşir
      return '';
    } catch (e) {
      const yazi = diziHataMetni(e);
      if (!sessiz) diziSesHatasi(e);
      return yazi;
    } finally {
      clearTimeout(zaman);
      if (kutu) kutu.kapat();
      diziSes.dinleniyor = false;
      vtDurum('dinle', null);
      diziEkraniYaz();
      diziDinleDugmesiniYaz();
    }
  }

  // =========================================================================
  // 30k.2 PENCERE
  // =========================================================================
  function diziSesPenceresiniAc(karakterId, kitap = null) {
    diziSesFormu.kitap = kitap;
    const k = diziSesKisisi(karakterId);
    const p = diziEl('diziSesModal');
    if (!k || !p) return;
    const ses = { ...DIZI_SES_VARSAYILAN };
    Object.keys(ses).forEach(a => { if (k.ses && k.ses[a] !== undefined && k.ses[a] !== null) ses[a] = k.ses[a]; });
    Object.assign(diziSesFormu, { id: karakterId, ses, ornekAdi: ses.ref_wav ? 'Kayıtlı ses örneği' : '', yukleniyor: false, kaydediliyor: false });
    diziMetin('diziSesKarakter', k.name);
    const cumle = diziEl('diziSesCumle');
    if (cumle) { cumle.value = ''; cumle.placeholder = `Merhaba, ben ${k.name}. Bu bölümde beni bu sesle duyacaksınız.`; }
    ['diziSesOrnekAlani', 'diziSesIzinAlani'].forEach(x => { const d = diziEl(x); if (d) vtAlanHatasi(d, ''); });
    diziMetin('diziSesDurumu', '');
    diziSesPenceresiniYaz();
    diziPencere('diziSesModal', true);
    if (!diziSes.hazir) filmIste('/api/series/voice/ready').then(d => { diziSes.hazir = d; diziSesPenceresiniYaz(); }).catch(() => {});
  }

  function diziSesPenceresiniKapat() {
    const p = diziEl('diziSesModal');
    if (p) p.style.display = 'none';
    diziSesiSustur();
  }

  function diziSesMotorNotu(motor) {
    const m = ((diziSes.hazir && diziSes.hazir.tts && diziSes.hazir.tts.motorlar) || {})[motor] || {};
    if (diziSes.hazir && !diziSesHazir()) return diziSes.hazir.tts.neden || 'Ses modeli kurulu değil, seslendirme yapılamaz.';
    if (m.hazir === false) return `${motor === 'mms' ? 'MMS' : 'Chatterbox'} kurulu değil. Öteki ses modelini seçin.`;
    return m.indirilecek_gb > 0 ? `İlk kullanımda ${vtSayi(m.indirilecek_gb)} GB indirilir.` : '';
  }

  function diziSesPenceresiniYaz() {
    const { ses } = diziSesFormu;
    if (!ses) return;
    const motorlar = ((diziSes.hazir && diziSes.hazir.tts && diziSes.hazir.tts.motorlar) || {});
    document.querySelectorAll('#diziSesModal [data-ses-alan] button').forEach(b => {
      const alan = b.closest('[data-ses-alan]').dataset.sesAlan;
      const secili = alan === 'duygu' ? Math.abs(Number(b.value) - ses.duygu) < 0.001 || (![0.3, 0.5, 0.8].includes(ses.duygu) && Number(b.value) === DIZI_DUYGULAR.reduce((en, x) => (Math.abs(x[0] - ses.duygu) < Math.abs(en[0] - ses.duygu) ? x : en))[0]) : b.value === ses[alan];
      b.setAttribute('aria-pressed', String(secili));
      if (alan === 'motor') b.disabled = !secili && (motorlar[b.value] || {}).hazir === false;
      if (alan === 'duygu') b.disabled = ses.motor === 'mms';
    });
    const mms = ses.motor === 'mms';
    const not = diziSesMotorNotu(ses.motor);
    diziMetin('diziSesMotorNotu', mms ? ['Bu modelde ses örneği ve duygu kullanılmaz.', not].filter(Boolean).join(' ') : not);
    diziGoster('diziSesMotorNotu', mms || !!not);
    diziGoster('diziSesOrnekBolumu', !mms);
    const alan = diziEl('diziSesOrnekAlani');
    const dolu = !!ses.ref_wav;
    if (alan) alan.classList.toggle('dolu', dolu);
    diziMetin('diziSesOrnekAdi', diziSesFormu.yukleniyor ? 'Yükleniyor' : (dolu ? diziSesFormu.ornekAdi : 'Ses dosyası seçin ya da buraya bırakın'));
    diziGoster('btnDiziSesOrnekCikar', dolu);
    diziGoster('diziSesIzinAlani', dolu && !mms);
    const izin = diziEl('diziSesIzin');
    if (izin) izin.checked = ses.izin_onayi === true;
    // Ses örneği seçiliyken ton, örneğe uygulanan kaydırmadır; yine seçilebilir
    const k = diziSesKisisi(diziSesFormu.id);
    diziGoster('btnDiziSesKaldir', !!(k && k.ses));
    const mesgul = diziSesFormu.kaydediliyor || diziSesFormu.yukleniyor;
    ['btnDiziSesKaydet', 'btnDiziSesKaldir'].forEach(x => diziKapali(x, mesgul));
    diziDinleDugmesiniYaz();
  }

  function diziDinleDugmesiniYaz() {
    const b = diziEl('btnDiziSesDene');
    if (!b) return;
    const caliyor = diziSesCaliyor();
    filmYaz(b, `${ikon(caliyor ? 'dur' : 'oynat')}<span>${caliyor ? 'Durdur' : 'Dinle'}</span>`);
    b.disabled = diziSes.dinleniyor || diziSesFormu.yukleniyor || !diziSesHazir();
    if (diziSes.dinleniyor) diziMetin('diziSesDurumu', 'Ses hazırlanıyor.');
    else if ((diziEl('diziSesDurumu') || {}).textContent === 'Ses hazırlanıyor.') diziMetin('diziSesDurumu', '');
  }

  // MMS ses örneğini kullanmaz; örnek kayda geçmez ki izin de istenmesin
  function diziSesGovdesi() {
    const s = diziSesFormu.ses;
    return s.motor === 'mms' ? { ...s, ref_wav: '', izin_onayi: false } : { ...s, izin_onayi: !!s.ref_wav && s.izin_onayi === true };
  }

  function diziIzinEksik() {
    const g = diziSesGovdesi();
    const eksik = !!g.ref_wav && !g.izin_onayi;
    vtAlanHatasi(diziEl('diziSesIzinAlani'), eksik ? 'Ses örneğini kullanmak için izin kutusunu işaretleyin.' : '');
    if (eksik) { const d = diziEl('diziSesIzin'); if (d) d.focus(); }
    return eksik;
  }

  async function diziSesiDene() {
    if (diziSesCaliyor()) { diziSesiSustur(); return; }
    if (diziIzinEksik()) return;
    const cumle = diziEl('diziSesCumle');
    vtAlanHatasi(cumle, '');
    const hata = await diziDinlet(diziSesFormu.id, { metin: cumle ? cumle.value : '', ses: diziSesGovdesi(), sessiz: true });
    if (hata) diziSesFormHatasi(hata);
  }

  function diziSesFormHatasi(metin) {
    if (/örne[kğ]/i.test(metin) && !/cümle/i.test(metin)) vtAlanHatasi(diziEl('diziSesOrnekAlani'), metin);
    else if (/cümle/i.test(metin)) vtAlanHatasi(diziEl('diziSesCumle'), metin);
    else diziMetin('diziSesDurumu', metin);
  }

  async function diziSesiKaydet(ses) {
    if (diziSesFormu.kaydediliyor || (ses && diziIzinEksik())) return;
    const id = diziSesFormu.id;
    diziSesFormu.kaydediliyor = true;
    diziSesPenceresiniYaz();
    try {
      const { kitap } = diziSesFormu;
      if (kitap) {
        const { kayit } = await filmIste('/api/library/voice', { id, ses });
        diziSesPenceresiniKapat();
        kitap.kaydedildi(kayit);
        vtBildir(ses ? `Ses kaydedildi. ${kitap.name} diziye bu sesle eklenir.` : `${kitap.name} için ses kaldırıldı.`, 'hazir');
        return;
      }
      const d = await filmIste('/api/series/cast/voice', { series_id: diziMasa.id, asset_id: id, ses });
      diziYerineKoy(d.series);
      diziSesPenceresiniKapat();
      const k = diziKadro().find(x => x.id === id) || {};
      vtBildir(ses ? (d.message || `Ses kaydedildi. ${k.name} bütün sahnelerde bu sesle konuşur.`) : `${k.name} için ses kaldırıldı.`, 'hazir');
      diziSesleriAl();
    } catch (e) {
      diziSesFormHatasi(diziHataMetni(e));
    } finally {
      diziSesFormu.kaydediliyor = false;
      diziSesPenceresiniYaz();
      diziEkraniYaz();
    }
  }

  // =========================================================================
  // 30k.3 SES ÖRNEĞİ
  // =========================================================================
  async function diziOrnekYukle(dosya) {
    if (!dosya || diziSesFormu.yukleniyor) return;
    const alan = diziEl('diziSesOrnekAlani');
    const id = diziSesFormu.id;
    vtAlanHatasi(alan, '');
    if (!/^(audio|video)\//.test(dosya.type || 'audio/') || dosya.size > DIZI_SES_SINIRI) {
      vtAlanHatasi(alan, dosya.size > DIZI_SES_SINIRI ? 'Dosya çok büyük, en çok 35 MB olabilir.' : 'Ses örneği açılamadı. WAV, MP3 ya da M4A kullanın.');
      return;
    }
    diziSesFormu.yukleniyor = true;
    diziSesPenceresiniYaz();
    try {
      const veri = await new Promise((tamam, hata) => {
        const o = new FileReader();
        o.onload = () => tamam(String(o.result));
        o.onerror = () => hata(new Error('Dosya okunamadı.'));
        o.readAsDataURL(dosya);
      });
      const d = await filmIste('/api/upload_audio', { filename: dosya.name, data: veri });
      if (diziSesFormu.id !== id) return;
      // Yeni örnek için izin yeniden sorulur
      Object.assign(diziSesFormu.ses, { ref_wav: d.path, izin_onayi: false });
      diziSesFormu.ornekAdi = dosya.name;
    } catch (e) {
      vtAlanHatasi(alan, diziHataMetni(e));
    } finally {
      diziSesFormu.yukleniyor = false;
      diziSesPenceresiniYaz();
    }
  }

  function initDiziSesPenceresi() {
    const p = diziEl('diziSesModal');
    if (!p || !p.querySelectorAll) return;
    p.querySelectorAll('[data-ses-alan]').forEach(kap => kap.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      diziSesFormu.ses[kap.dataset.sesAlan] = kap.dataset.sesAlan === 'duygu' ? Number(b.value) : b.value;
      diziMetin('diziSesDurumu', '');
      diziSesPenceresiniYaz();
    }));
    ['btnDiziSesKapat', 'btnDiziSesVazgec'].forEach(k => diziDinle(k, 'click', diziSesPenceresiniKapat));
    diziDinle('btnDiziSesKaydet', 'click', () => diziSesiKaydet(diziSesGovdesi()));
    diziDinle('btnDiziSesKaldir', 'click', () => diziSesiKaydet(null));
    diziDinle('btnDiziSesDene', 'click', diziSesiDene);
    diziDinle('diziSesIzin', 'change', (e) => { diziSesFormu.ses.izin_onayi = e.target.checked; vtAlanHatasi(diziEl('diziSesIzinAlani'), ''); });
    diziDinle('btnDiziSesOrnekCikar', 'click', () => {
      Object.assign(diziSesFormu.ses, { ref_wav: '', izin_onayi: false });
      diziSesFormu.ornekAdi = '';
      vtAlanHatasi(diziEl('diziSesOrnekAlani'), '');
      vtAlanHatasi(diziEl('diziSesIzinAlani'), '');
      diziSesPenceresiniYaz();
      const d = diziEl('diziSesOrnekAlani');
      if (d) d.focus();
    });
    yuklemeAlaniBagla(diziEl('diziSesOrnekAlani'), diziEl('diziSesOrnekDosya'), diziOrnekYukle);
  }
