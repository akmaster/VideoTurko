// VideoTurko Studio: 30j. Mini dizi: seslendirme (durum, bölme, başlat, durdur, sürdür)
// Karakterin sesi ve "Dinle" 30_dizi_ses_karakter.js dosyasındadır. Asıl filme dokunulmaz, seslendirilmiş bölüm ayrı dosyadır.

  const diziSes = {
    anahtar: '',          // hangi bölümün bilgisi: "dizi|bölüm"
    durum: null,          // /api/series/episode/voice_status
    hazir: null,          // /api/series/voice/ready
    sigma: {},            // sahne numarası -> süre, sığma, öneri (/api/series/episode/dialogue)
    sigmaImzasi: '',
    suruyor: false,       // açık bölüm şu an seslendiriliyor
    duruyor: false,
    dinleniyor: false,    // "Dinle" için ses hazırlanıyor
  };
  // Süren seslendirme; açık bölümünki olmayabilir
  const diziSesIsi = { seriId: null, bolumNo: 0, soruluyor: false, zaman: null };

  // Sorulana kadar kurulu sayılır: düğme boşuna kapanıp açılmaz, sunucu zaten denetler
  const diziSesHazir = () => !(diziSes.hazir && diziSes.hazir.tts && diziSes.hazir.tts.hazir === false);
  const diziDudakHazir = () => !(diziSes.hazir && diziSes.hazir.dudak && diziSes.hazir.dudak.hazir === false);
  const diziSesSorgusu = (id, no) => `series_id=${encodeURIComponent(id)}&episode_no=${encodeURIComponent(no)}`;

  // =========================================================================
  // 30j.1 SUNUCUDAN AL
  // =========================================================================
  // Açılan bölümün seslendirme durumu, bütün sahnelerin süreleri ve modellerin kurulu olup olmadığı
  async function diziSesleriAl() {
    const b = diziBolum();
    const anahtar = b && diziMasa.id ? `${diziMasa.id}|${b.episode_no}` : '';
    const yeni = anahtar !== diziSes.anahtar;
    if (yeni) Object.assign(diziSes, { anahtar, durum: null, sigma: {}, sigmaImzasi: '', suruyor: false, duruyor: false });
    if (!anahtar || !diziMasasiVar()) return;
    const sorgu = diziSesSorgusu(diziMasa.id, b.episode_no);
    const al = (yol) => filmIste(yol).catch(() => null);
    const [hazir, konusma, durum] = await Promise.all([
      al('/api/series/voice/ready'), al(`/api/series/episode/dialogue?${sorgu}`), al(`/api/series/episode/voice_status?${sorgu}`),
    ]);
    if (diziSes.anahtar !== anahtar) return;
    if (hazir) diziSes.hazir = hazir;
    if (konusma) Object.assign(diziSes, { sigma: Object.fromEntries((konusma.sahneler || []).map(x => [x.sahne, x])), sigmaImzasi: '' });
    if (durum) {
      if (yeni) diziSesAyariniKoy(durum.istek);
      diziSesDurumunuAl(durum);
    }
    diziEkraniYaz();
  }

  // Replik, ses ya da sahne değişip kaydedildiyse seslendirme eskimiş olabilir; ayarlar yerinde kalır
  async function diziSesiTazele() {
    const { anahtar, durum } = diziSes;
    if (!anahtar || !durum || durum.durum === 'yok' || diziSes.suruyor) return;
    const d = await filmIste(`/api/series/episode/voice_status?${diziSesSorgusu(...anahtar.split('|'))}`).catch(() => null);
    if (!d || diziSes.anahtar !== anahtar || diziSes.suruyor) return;
    diziSesDurumunuAl(d);
    diziEkraniYaz();
  }

  // Son seslendirmede kullanılan ayarlar; hiç yapılmadıysa varsayılanlar
  function diziSesAyariniKoy(istek) {
    const dudak = diziEl('diziDudak');
    const ortam = diziEl('diziOrtam');
    if (dudak) dudak.checked = !istek || istek.dudak !== false;
    if (ortam) ortam.value = String(Math.round((istek && istek.ortam_sesi !== undefined && istek.ortam_sesi !== null ? istek.ortam_sesi : 0.25) * 100));
  }

  const diziSesAyari = () => {
    const dudak = diziEl('diziDudak');
    const ortam = diziEl('diziOrtam');
    return { dudak: diziDudakHazir() && !!(dudak && dudak.checked), ortam_sesi: ortam ? Number(ortam.value) / 100 : 0.25 };
  };

  function diziSesDurumunuAl(durum) {
    diziSes.durum = durum;
    diziSes.suruyor = durum.durum === 'calisiyor';
    if (diziSes.suruyor) {
      const [seriId, bolumNo] = diziSes.anahtar.split('|');
      diziSesiIzle(seriId, Number(bolumNo));
    }
  }

  // Bölüm yeniden üretilince eski seslendirme düşer
  function diziSesiSifirla() {
    Object.assign(diziSes, { durum: null, suruyor: false, duruyor: false });
  }

  // =========================================================================
  // 30j.2 SÜREN İŞİ İZLEME
  // =========================================================================
  function diziSesiIzle(seriId, bolumNo) {
    if (diziSesIsi.zaman && diziSesIsi.seriId === seriId && diziSesIsi.bolumNo === bolumNo) return;
    clearInterval(diziSesIsi.zaman);
    Object.assign(diziSesIsi, { seriId, bolumNo });
    diziSesIsi.zaman = setInterval(diziSesYokla, 1500);
    if (diziSesIsi.zaman && diziSesIsi.zaman.unref) diziSesIsi.zaman.unref();
    diziSesCubugu(diziSes.durum);
  }

  function diziSesiBirak() {
    clearInterval(diziSesIsi.zaman);
    Object.assign(diziSesIsi, { seriId: null, bolumNo: 0, zaman: null });
    vtDurum('ses', null);
    if (typeof fetchStatus === 'function') fetchStatus();
  }

  // Tek cümlenin sonundaki nokta başlıkta ve üst çubukta yazılmaz
  const diziSesMesaji = (d) => String((d && d.mesaj) || 'Seslendirme başlıyor').replace(/^([^.]*)\.$/, '$1');
  const diziSesCubugu = (d) => vtDurum('ses', { metin: diziSesMesaji(d), oran: ((d && d.yuzde) || 0) / 100, durum: 'cekiliyor', alan: 'dizi' });

  async function diziSesYokla() {
    const { seriId, bolumNo } = diziSesIsi;
    if (!seriId || diziSesIsi.soruluyor) return;
    diziSesIsi.soruluyor = true;
    try {
      const d = await filmIste(`/api/series/episode/voice_status?${diziSesSorgusu(seriId, bolumNo)}`);
      if (seriId !== diziSesIsi.seriId || bolumNo !== diziSesIsi.bolumNo) return;
      const ekranda = diziSes.anahtar === `${seriId}|${bolumNo}`;
      if (ekranda) Object.assign(diziSes, { durum: d, suruyor: d.durum === 'calisiyor' });
      if (d.durum === 'calisiyor') diziSesCubugu(d); else await diziSesBitti(d, ekranda, seriId);
      diziEkraniYaz();
    } catch (e) {
      if (e.kod === 404) { diziSesiBirak(); diziSesiSifirla(); diziEkraniYaz(); }      // dizi ya da bölüm silindi
    } finally {
      diziSesIsi.soruluyor = false;
    }
  }

  async function diziSesBitti(d, ekranda, seriId) {
    diziSesiBirak();
    await diziTazele(seriId);
    if (d.durum === 'tamamlandi') {
      if (ekranda && d.film_url) { Object.assign(diziMasa, { gorunum: 'sesli', izle: 'bolum' }); diziOynatici.anahtar = ''; }
      diziBildir(diziSesMesaji(d), d.uyari || '', d.uyari ? 'warn' : 'success');
    } else if (d.durum === 'hata') diziBildir('Bölüm seslendirilemedi', d.hata || '', 'error');
    else if (d.durum === 'durduruldu') diziBildir(diziSesMesaji(d), '', 'info');
  }

  // =========================================================================
  // 30j.3 BAŞLAT, DURDUR
  // =========================================================================
  // Devam et, yeniden dene ve yeniden seslendir de aynı istektir: hazır sahneler yeniden yapılmaz
  async function diziSeslendir() {
    const s = diziSeri();
    const b = diziBolum();
    if (!s || !b || diziSes.suruyor) return;
    await diziIstek('ses', async () => {
      const d = await filmIste('/api/series/episode/voice_start', { series_id: s.series_id, episode_no: b.episode_no, sahneler: null, ...diziSesAyari() });
      diziSesDurumunuAl(d);
      diziMasa.gorunum = 'sesli';
      if (!diziSesliFilm()) diziMasa.izle = 'bolum';
    }, { hata: diziSesHatasi });
  }

  // "Deniz için ses seçilmedi." hatasında ses penceresi tek dokunuşla açılır
  function diziSesHatasi(e) {
    const metin = diziHataMetni(e);
    const kim = diziKarakterler().find(k => metin.startsWith(`${k.name} için ses`));
    vtBildir(metin, 'dikkat', kim ? { eylem: { metin: 'Ses ver', calistir: () => diziSesPenceresiniAc(kim.id) } } : {});
  }

  async function diziSesiDurdur() {
    if (!diziSes.suruyor || diziSes.duruyor) return;
    const [seriId, bolumNo] = diziSes.anahtar.split('|');
    diziSes.duruyor = true;
    diziEkraniYaz();
    try {
      await filmIste('/api/series/episode/voice_cancel', { series_id: seriId, episode_no: Number(bolumNo) });
    } catch (e) {
      vtBildir(diziHataMetni(e), 'dikkat');
    }
    await diziSesYokla();
    diziSes.duruyor = false;
    diziEkraniYaz();
  }

  // =========================================================================
  // 30j.4 SESLENDİRME BÖLMESİ
  // =========================================================================
  function diziSesUyarilari() {
    const d = diziSes.durum || {};
    const satirlar = [];
    if (!diziSesHazir()) satirlar.push(['dikkat', diziSes.hazir.tts.neden || 'Ses modeli kurulu değil, seslendirme yapılamaz.']);
    if (d.durum === 'hata' && d.hata) satirlar.push(['dikkat', d.hata]);
    if (d.engel && !diziSes.suruyor && diziRepliklerVar()) satirlar.push(['bilgi', d.engel]);
    if (d.film_url && d.guncel === false && !diziSes.suruyor) (d.guncel_degil || []).slice(0, 4).forEach(x => satirlar.push(['dikkat', x.neden]));
    if (d.uyari && !diziSes.suruyor) satirlar.push(['bilgi', d.uyari]);
    return satirlar;
  }

  const diziRepliklerVar = () => diziSahneler().some(s => diziReplikleri(s).some(r => (r.metin || '').trim()));

  function diziSesPaneliniYaz() {
    filmYaz(diziEl('diziSesUyari'), diziSesUyarilari().map(([tur, metin]) =>
      `<div class="uyari${tur === 'bilgi' ? ' uyari-bilgi' : ''}">${ikon(tur === 'bilgi' ? 'bilgi' : 'uyari')}<div>${vtKacis(metin)}</div></div>`).join(''));

    const karakterler = diziKarakterler();
    filmYaz(diziEl('diziSesler'), karakterler.length ? karakterler.map(k => `<li class="satir">
        ${diziYuzu(k)}
        <span class="satir-govde"><span class="satir-ad">${vtKacis(k.name)}</span><span class="satir-bilgi">${diziSesOzeti(k.ses)}</span></span>
        ${k.ses ? `<button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-dinlet="${vtKacis(k.id)}" aria-label="${vtKacis(k.name)}, sesi dinle" title="Dinle"${diziSes.dinleniyor || !diziSesHazir() ? ' disabled' : ''}>${ikon('oynat')}</button>` : ''}
        <button type="button" class="dugme dugme-dar" data-ses-ver="${vtKacis(k.id)}" aria-label="${vtKacis(k.name)}, ${k.ses ? 'sesi değiştir' : 'ses ver'}">${k.ses ? 'Değiştir' : 'Ses ver'}</button>
      </li>`).join('') : `<li class="dizi-bos-satir"><p class="alan-ipucu">Kadroda karakter yok.</p><button type="button" class="dugme dugme-dar" data-karakter-ekle>Karakter ekle</button></li>`);

    diziReplikOzetiniYaz();

    const dudak = diziEl('diziDudak');
    if (dudak) { dudak.disabled = !diziDudakHazir() || diziSes.suruyor; if (!diziDudakHazir()) dudak.checked = false; }
    const not = diziEl('diziDudakNotu');
    if (not) {
      filmMetin(not, diziDudakHazir() ? 'Ağız hareketini konuşmaya uydurur. Yüzün görünmediği sahnede kapatın.' : (diziSes.hazir.dudak.neden || 'Dudak senkronu kurulu değil. Bölüm yalnız sesle hazırlanabilir.'));
      not.title = diziDudakHazir() ? '' : (diziSes.hazir.dudak.ayrinti || '');
    }
    const ortam = diziEl('diziOrtam');
    if (ortam) { ortam.disabled = diziSes.suruyor; diziMetin('diziOrtamYazi', `%${ortam.value}`); }
  }

  // Sahne sahne: kaç replik var, sığıyor mu, seslendirildi mi
  function diziReplikOzetiniYaz() {
    let toplam = 0;
    const sonuclar = (diziSes.durum && diziSes.durum.sahneler) || [];
    filmYaz(diziEl('diziReplikListesi'), diziSahneler().map((s, i) => {
      const adet = diziReplikleri(s).filter(r => (r.metin || '').trim()).length;
      toplam += adet;
      const x = diziSigma(i) || {};
      const r = sonuclar.find(y => y.sahne === i + 1);
      let hal = 'Konuşma yok';
      let dikkat = false;
      if (adet) {
        const sure = x.tahmini_sn && x.durum !== 'bos' ? `, ${vtSayi(x.tahmini_sn)} sn` : '';
        hal = `${adet} replik${sure}`;
        if (x.durum === 'sigmaz') { hal = `${adet} replik, sahneye sığmıyor`; dikkat = true; }
        else if (r && r.durum === 'hata') { hal = `${adet} replik, seslendirilemedi`; dikkat = true; }
        else if (r && r.durum === 'hazir') hal += r.guncel ? ', seslendirildi' : ', değişti';
      } else if ((x.oneri || []).length) hal = `İstemde ${x.oneri.length} replik var`;
      return `<li><button type="button" class="satir" data-sahne="${i}">
        <span class="satir-no">${i + 1}</span>
        <span class="satir-govde"><span class="satir-ad">${vtKacis(s.name || `Sahne ${i + 1}`)}</span><span class="satir-bilgi">${hal}</span></span>
        ${dikkat ? ikon('uyari') : ''}</button></li>`;
    }).join(''));
    diziMetin('diziReplikToplam', toplam ? String(toplam) : '');
  }

  // Son seslendirmeden sonra ayar değiştiyse yeniden seslendirmenin anlamı vardır
  function diziSesAyariDegisti() {
    const i = (diziSes.durum && diziSes.durum.istek) || null;
    const a = diziSesAyari();
    return !!i && ((i.dudak !== false) !== a.dudak || Math.abs((i.ortam_sesi === undefined || i.ortam_sesi === null ? 0.25 : i.ortam_sesi) - a.ortam_sesi) > 0.001);
  }

  function diziSesAyaginiYaz(acik) {
    diziGoster('diziSesAyagi', acik);
    if (!acik) return;
    const d = diziSes.durum || { durum: 'yok' };
    const baslat = diziEl('btnDiziSeslendir');
    const kirmizi = diziSolEylem() === '';
    if (baslat) baslat.className = `${kirmizi ? 'dugme-ana' : 'dugme dugme-acik'} dugme-buyuk dugme-tam`;
    diziGoster('btnDiziSeslendir', !diziSes.suruyor);
    diziGoster('btnDiziSesDurdur', diziSes.suruyor);
    diziKapali('btnDiziSesDurdur', diziSes.duruyor);
    const guncel = d.durum === 'tamamlandi' && d.guncel !== false && !diziSesAyariDegisti();
    diziMetin('btnDiziSeslendir', { durduruldu: 'Devam et', hata: 'Yeniden dene', tamamlandi: 'Yeniden seslendir' }[d.durum] || 'Bölümü seslendir');
    let not = '';
    if (diziSes.suruyor) not = diziSesMesaji(d).includes('%') ? diziSesMesaji(d) : `${diziSesMesaji(d)}, %${Math.round(d.yuzde || 0)}`;
    else if (!diziRepliklerVar()) not = 'Bölümde replik yok. Önce sahnelere replik yazın.';
    else if (guncel) not = 'Seslendirilmiş bölüm hazır. Asıl bölüm de duruyor.';
    else if (d.durum === 'durduruldu') not = d.mesaj || '';
    diziMetin('diziSesAyakNotu', not);
    diziGoster('diziSesAyakNotu', !!not);
    const cizgi = diziEl('diziSesIlerleme');
    if (cizgi) {
      filmGoster(cizgi, diziSes.suruyor);
      if (cizgi.firstElementChild && cizgi.firstElementChild.style) cizgi.firstElementChild.style.setProperty('--dolu', `${Math.min(100, d.yuzde || 0)}%`);
    }
    diziKapali('btnDiziSeslendir', !diziRepliklerVar() || !!d.engel || !diziSesHazir() || diziFilm.etkin || !!diziMasa.istek || guncel);
  }

  function initDiziSesleri() {
    diziDinle('btnDiziSeslendir', 'click', diziSeslendir);
    diziDinle('btnDiziSesDurdur', 'click', diziSesiDurdur);
    diziDinle('diziDudak', 'change', diziEkraniYaz);
    diziDinle('diziOrtam', 'input', diziEkraniYaz);
    diziDinle('diziSesler', 'click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      if (b.dataset.dinlet) diziDinlet(b.dataset.dinlet);
      else if (b.dataset.sesVer) diziSesPenceresiniAc(b.dataset.sesVer);
      else if (b.dataset.karakterEkle !== undefined) diziKaydiAc('');
    });
    diziDinle('diziReplikListesi', 'click', (e) => {
      const b = e.target.closest('[data-sahne]');
      if (!b) return;
      diziSahneSec(Number(b.dataset.sahne), { sahnede: true });
      const bolum = diziEl('diziBolumReplik');
      if (bolum && bolum.scrollIntoView) bolum.scrollIntoView({ block: 'start' });
      const ilk = document.querySelector('#diziReplikler textarea') || diziEl('btnDiziReplikEkle');
      if (ilk) ilk.focus();
    });
    initDiziSesPenceresi();
  }
