// VideoTurko Studio: 13b. Görüntü alanı (Üret'in sağ yanı)
// #tabLiveMonitor[data-durum]: bos | cekim | hazir | hata, [data-tur]: video | foto
// Üretimi yürüten betikler yalnız üç işlevi çağırır: goruntuBasladi, goruntuIlerleme, goruntuBitti.

  const GORUNTU_EVRE = {
    hazirlik: 'Modeller yükleniyor',
    metin: 'İstem işleniyor',
    ornekleme: 'Görüntü üretiliyor',
    cozme: 'Video ve ses yazılıyor',
    kapi: 'Görüntü denetleniyor',
  };

  // Motorun hata kodu -> ne oldu, ne yapmalı (metin rehberi 6. bölüm). Film ve mini dizi de bunu kullanır.
  const VT_MOTOR_HATALARI = [
    [/VT-E-TILING/, 'Video yazılırken ekran kartı belleği yetmedi, bozuk çıktı kullanılmadı. Diğer programları kapatın ya da süreyi kısaltın.'],
    [/VT-E-VRAM/, 'Ekran kartı belleği (VRAM) yetmedi. Oyunları, tarayıcıdaki videoları ve kartı kullanan diğer programları kapatıp yeniden deneyin.'],
    [/VT-E-PY\b/, 'Görüntü denetimi çalışmadı: Python, OpenCV ya da NumPy eksik. Kurulmadan video üretilmez.'],
    [/VT-E-(DOSYA|MOTOR)/, 'Video motoru ya da model dosyası bulunamadı. VideoTurko klasöründeki kur.cmd dosyasını çalıştırın.'],
    [/VT-E-TAVAN/, 'Üretim beklenenden çok uzun sürdüğü için durduruldu. Kartı ve diski yoran programları kapatıp yeniden deneyin.'],
    [/VT-E-(CIKTI|KARESAYISI|SES|LATENT)/, 'Video eksik yazıldı, kullanılmadı. Yeniden deneyin.'],
    [/VT-E-KILIT/, 'Ekran kartında başka bir üretim sürüyor. Bitmesini bekleyin ya da önce onu durdurun.'],
    [/VT-E-BOYUT/, 'Genişlik ve yükseklik 32\'nin katı olmalı, görüntü 640x384\'ten küçük olmamalı.'],
    [/VT-E-ISTEM/, 'İstem boş. Çekilecek görüntüyü yazın.'],
    [/DUR dosyasi/i, 'Önceki durdurma henüz bitmedi. Birkaç saniye sonra yeniden deneyin. Sürerse VideoTurko klasöründeki DUR dosyasını silin.'],
  ];

  function vtMotorHatasi(metin) {
    const bulunan = VT_MOTOR_HATALARI.find(([kalip]) => kalip.test(String(metin || '')));
    return bulunan ? bulunan[1] : 'Video motoru beklenmedik biçimde kapandı. Yeniden deneyin; yinelenirse günlüğe bakın.';
  }

  let vtCekim = null;            // süren üretim
  let vtCekimSaati = null;
  let vtGoruntuHatasi = null;    // { baslik, metin }
  let vtTahmin = null;           // /api/estimate yanıtı, soldaki ayarlar için
  let vtAyarImzasi = '';
  let vtTahminBekle = null;

  // =========================================================================
  // 13b.1 ALANIN HÂLİ
  // =========================================================================
  function goruntuTazele() {
    const kok = document.getElementById('tabLiveMonitor');
    if (!kok || !kok.dataset) return;
    const fotoAcik = !!(el.photoShowcaseBox && el.photoShowcaseBox.style.display !== 'none');
    const video = el.activeVideoPlayer;
    const videoVar = !!(video && typeof video.getAttribute === 'function' && video.getAttribute('src'));
    const fotoVar = !!(el.photoShowcaseImg && typeof el.photoShowcaseImg.getAttribute === 'function'
      && el.photoShowcaseImg.getAttribute('src') && el.photoShowcaseImg.style.display !== 'none');
    const durum = vtCekim && !vtCekim.denetle ? 'cekim' : (vtGoruntuHatasi ? 'hata' : ((fotoAcik ? fotoVar : videoVar) ? 'hazir' : 'bos'));
    kok.dataset.durum = durum;
    kok.dataset.tur = fotoAcik ? 'foto' : 'video';
    if (durum === 'hata') {
      document.getElementById('goruntuHataBaslik').textContent = vtGoruntuHatasi.baslik;
      document.getElementById('goruntuHataMetni').textContent = vtGoruntuHatasi.metin;
    }
    if (durum !== 'hazir' && video && !video.paused && typeof video.pause === 'function') video.pause();
  }

  // Boşken: çekilecek kadraj, seçili süre ve boyutla
  function kadrajGuncelle() {
    const kadraj = document.getElementById('goruntuBos');
    if (!kadraj || !kadraj.style || !kadraj.style.setProperty) return;
    const foto = state.mode === 'photo';
    kadraj.style.setProperty('--en', state.width || 640);
    kadraj.style.setProperty('--boy', state.height || 384);
    document.getElementById('kadrajSure').textContent = foto ? '' : `${vtSayi(state.frames / 24)} sn`;
    document.getElementById('kadrajOlcu').textContent = `${state.width}x${state.height}`;
    document.getElementById('kadrajNot').textContent = foto
      ? 'Henüz fotoğraf yok. İstemi yazıp fotoğrafı üretin.'
      : 'Henüz video yok. İstemi yazıp videoyu üretin.';
  }

  // =========================================================================
  // 13b.2 SÜRE TAHMİNİ (Üret düğmesinin altı)
  // =========================================================================
  // Süre, boyut, ilk kare ya da model değişince çağrılır; aynı ayarda yeniden istek atmaz.
  function uretAyarDegisti() {
    const foto = state.mode === 'photo';
    const q = { genislik: state.width, yukseklik: state.height, mod: foto ? 'photo' : 'video' };
    if (foto) {
      Object.assign(q, { foto_model: state.photoEngine, adet: state.zImageBatchCount || 1, vram_mode: state.zImageVramMode || 'offload' });
    } else {
      Object.assign(q, { kare: state.frames, tek_asama: state.singleProcess === false ? 0 : 1, ilk_kare: state.initImgPath ? 1 : 0, son_kare: state.endImgPath ? 1 : 0 });
      if (state.activeProfileId) q.profil = state.activeProfileId;
    }
    const imza = Object.entries(q).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&');
    if (imza === vtAyarImzasi) return;
    vtAyarImzasi = imza;
    kadrajGuncelle();
    clearTimeout(vtTahminBekle);
    vtTahminBekle = setTimeout(() => tahminYaz(imza), 200);
  }

  async function tahminYaz(imza, tekrar = false) {
    const yer = document.getElementById('uretTahmin');
    if (!yer) return;
    let data = null;
    try {
      const res = await fetch(`/api/estimate?${imza}`);
      if (res.ok) data = await res.json();
    } catch (e) { /* sunucu yoksa üst çubuk söyler */ }
    if (imza !== vtAyarImzasi) return;
    vtTahmin = (data && data.tahmin) || null;
    const yazi = vtTahmin && vtTahmin.yazi;
    yer.textContent = vtTahmin ? ((yazi && yazi.gorunen) || vtSureMetni(vtTahmin.sn)) : (data ? 'Süre ilk üretimden sonra hesaplanır.' : '');
    yer.title = (yazi && yazi.ipucu) || '';
    if (data && data.taraniyor && !tekrar) setTimeout(() => { if (imza === vtAyarImzasi) tahminYaz(imza, true); }, 2000);
  }

  // =========================================================================
  // 13b.3 ÜRETİM SÜRERKEN
  // =========================================================================
  // bilgi: { foto, denetle, kare, en, boy }. tahmin yalnız soldaki ayarlarla başlayan üretimde bilinir;
  // kuyruktan ya da yenilenen sayfadan izlenen işin kalan süresi ilk yanıtla gelir.
  function goruntuBasladi({ tahmin = null, ...bilgi } = {}) {
    const simdi = Date.now();
    vtGoruntuHatasi = null;
    vtCekim = {
      foto: false, denetle: false, ...bilgi,
      basla: simdi, evre: 'hazirlik', evreBasi: simdi, adim: 0, adimBasi: simdi, toplam: 6,
      pay: tahmin && tahmin.metin_sn ? tahmin : { metin_sn: 75, ornekleme_sn: 160, diger_sn: 60 },
      kalan: tahmin ? tahmin.sn : null, olcum: simdi, oran: 0, asildi: false, sonIstek: 0, tahminYok: false,
    };
    const is = document.getElementById('beklemeIs');
    if (is) {
      const boyut = vtCekim.en ? `${vtCekim.en}x${vtCekim.boy}` : '';
      const sure = !vtCekim.foto && vtCekim.kare ? vtSureKare(vtCekim.kare) : '';
      is.textContent = [sure, boyut].filter(Boolean).join(', ');
    }
    goruntuSeridiKur();
    clearInterval(vtCekimSaati);
    vtCekimSaati = setInterval(goruntuCekimYaz, 1000);
    if (vtCekimSaati && typeof vtCekimSaati.unref === 'function') vtCekimSaati.unref();   // testler Node'da çalışır
    goruntuCekimYaz();
    goruntuTazele();
  }

  // Şerit süreyle orantılıdır: istem, adımlar, yazma, denetim
  function goruntuSeridiKur() {
    const serit = document.getElementById('beklemeSerit');
    if (!serit || !vtCekim) return;
    const { foto, pay, toplam } = vtCekim;
    const adim = foto ? 1 : toplam;
    const on = pay.metin_sn + pay.diger_sn * 0.2;
    const sonra = pay.diger_sn * 0.8;
    const kolonlar = [`minmax(48px, ${on}fr)`, `repeat(${adim}, minmax(0, ${pay.ornekleme_sn / adim}fr))`]
      .concat(foto ? [`minmax(56px, ${sonra}fr)`] : [`minmax(84px, ${sonra * 0.7}fr)`, `minmax(56px, ${sonra * 0.3}fr)`]);
    const adlar = foto ? ['İstem', 'Görüntü', 'Yazma'] : ['İstem', 'Görüntü', 'Video ve ses', 'Denetim'];
    serit.style.gridTemplateColumns = kolonlar.join(' ');
    serit.innerHTML = '<span class="bekleme-kare"></span>'.repeat(adlar.length - 1 + adim)
      + adlar.map((a, i) => `<span class="bekleme-ad"${i === 1 ? ` style="grid-column: span ${adim}"` : ''}>${a}</span>`).join('');
  }

  // /api/job yanıtı. Kalan süre /api/estimate/job'dan gelir; o yoksa işin kendi tahmininden.
  function goruntuIlerleme(job) {
    if (!job || ['done', 'rejected', 'failed', 'cancelled', 'gate_not_run'].includes(job.status)) return;
    if (!vtCekim) goruntuBasladi({ foto: !!job.is_photo, kare: job.frames, en: job.width, boy: job.height });
    const c = vtCekim;
    const simdi = Date.now();
    if (job.elapsed_sec > 0 && Math.abs(simdi - c.basla - job.elapsed_sec * 1000) > 3000) c.basla = simdi - job.elapsed_sec * 1000;
    if (c.tahminYok) {
      goruntuEvreYaz(c, job.stage === 2 ? 'cozme' : (job.step > 0 || job.segment > 0 ? 'ornekleme' : 'metin'), job.step || 0);
      if (job.eta_sec > 0) { c.kalan = job.eta_sec; c.olcum = simdi; }
      if (job.progress_pct) c.oran = Math.max(c.oran, job.progress_pct / 100);
    } else if (job.job_id && simdi - c.sonIstek > 2800) {
      c.sonIstek = simdi;
      goruntuKalaniIste(c, job.job_id);
    }
    goruntuCekimYaz();
  }

  async function goruntuKalaniIste(c, isNo) {
    try {
      const res = await fetch(`/api/estimate/job?job_id=${encodeURIComponent(isNo)}`);
      const data = res.ok ? await res.json() : null;
      if (c !== vtCekim) return;
      const t = data && data.tahmin;
      if (!data) c.tahminYok = true;
      if (!t) return;
      const toplamDegisti = t.toplam_adim && t.toplam_adim !== c.toplam;
      c.toplam = t.toplam_adim || c.toplam;
      goruntuEvreYaz(c, t.evre, t.adim || 0);
      c.kalan = t.kalan_sn;
      c.olcum = Date.now();
      c.asildi = !!t.asildi;
      c.oran = Math.max(c.oran, (t.yuzde || 0) / 100);
      if (toplamDegisti && !c.foto) goruntuSeridiKur();
      goruntuCekimYaz();
    } catch (e) { /* bir sonraki turda yeniden denenir */ }
  }

  function goruntuEvreYaz(c, evre, adim) {
    const simdi = Date.now();
    if (evre && evre !== c.evre && GORUNTU_EVRE[evre]) { c.evre = evre; c.evreBasi = simdi; c.adimBasi = simdi; }
    if (adim > c.adim) { c.adim = adim; c.adimBasi = simdi; }
  }

  // Saniyede bir: kalan süre, evre, şerit, üst çubuk
  function goruntuCekimYaz() {
    const c = vtCekim;
    if (!c) return;
    const simdi = Date.now();
    const kalan = c.kalan === null ? null : Math.max(1, c.kalan - (simdi - c.olcum) / 1000);
    const evre = c.foto && c.evre === 'cozme' ? 'Fotoğraf yazılıyor' : (c.foto && c.evre === 'ornekleme' ? 'Fotoğraf üretiliyor' : GORUNTU_EVRE[c.evre]);
    const adim = c.evre === 'ornekleme' ? `, adım ${Math.min(c.toplam, c.adim + 1)}/${c.toplam}` : '';
    const yaz = (id, metin) => { const x = document.getElementById(id); if (x && x.textContent !== metin) x.textContent = metin; };

    if (!c.denetle) {
      yaz('beklemeKalan', c.asildi ? 'Beklenenden uzun sürüyor' : (kalan === null ? evre : `${vtKisaSure(kalan)} kaldı`));
      yaz('beklemeEvre', kalan === null && !c.asildi ? '' : `${evre}${adim}`);
      yaz('beklemeGecen', `${vtSayac((simdi - c.basla) / 1000)} geçti`);
      yaz('beklemeBitis', kalan === null || c.asildi || kalan < 60 ? '' : `Bitiş yaklaşık ${new Date(simdi + kalan * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })}`);
      goruntuSeridiYaz(c, simdi);
    }
    vtDurum('uretim', {
      metin: c.denetle ? 'Ayarlar denetleniyor' : (c.foto ? 'Fotoğraf üretiliyor' : 'Video üretiliyor'),
      kalan_sn: c.denetle || c.asildi ? null : kalan,
      oran: c.oran,
      durum: 'cekiliyor',
      alan: 'uret',
    });
  }

  function goruntuSeridiYaz(c, simdi) {
    const serit = document.getElementById('beklemeSerit');
    if (!serit || typeof serit.querySelectorAll !== 'function') return;
    const kareler = [...serit.querySelectorAll('.bekleme-kare')];
    if (!kareler.length) return;
    const adimSayisi = c.foto ? 1 : c.toplam;
    const sonra = c.pay.diger_sn * 0.8;
    const etkin = { hazirlik: 0, metin: 0, ornekleme: 1 + (c.foto ? 0 : Math.min(c.adim, adimSayisi - 1)), cozme: 1 + adimSayisi, kapi: kareler.length - 1 }[c.evre] || 0;
    const sn = (t) => (simdi - t) / 1000;
    const pay = etkin === 0 ? sn(c.basla) / (c.pay.metin_sn + c.pay.diger_sn * 0.2)
      : c.evre === 'ornekleme' ? (c.foto ? (c.adim + 0.5) / c.toplam : sn(c.adimBasi) / (c.pay.ornekleme_sn / adimSayisi))
        : sn(c.evreBasi) / (sonra * (c.evre === 'kapi' ? 0.3 : 0.7));
    kareler.forEach((k, i) => {
      k.dataset.hal = i < etkin ? 'bitti' : (i === etkin ? 'simdi' : 'bekliyor');
      k.style.setProperty('--dolu', i === etkin ? `${Math.round(100 * Math.min(0.97, Math.max(0.02, pay)))}%` : '0%');
    });
  }

  // =========================================================================
  // 13b.4 ÜRETİM BİTİNCE
  // =========================================================================
  function goruntuBitti(durum, job = {}) {
    const c = vtCekim;
    vtCekim = null;
    clearInterval(vtCekimSaati);
    vtDurum('uretim', null);
    const ad = (c && c.foto) || job.is_photo ? 'Fotoğraf' : 'Video';
    if (durum === 'dry_run_done') {
      vtBildir('Ayarlar uygun, üretim başlayabilir.', 'hazir');
    } else if (durum === 'done' || durum === 'rejected') {
      const sn = job.elapsed_sec || (c ? (Date.now() - c.basla) / 1000 : 0);
      const surdu = sn ? `${vtSayac(sn)} sürdü` : '';
      goruntuKunyeYaz(durum === 'done' ? 'hazir' : 'onay_bekliyor', `${ad} hazır`, surdu);
      sendDesktopNotification(`${ad} hazır`, durum === 'done' ? surdu : `Görüntü denetiminden geçmedi. ${goruntuDenetimNedeni(job)}`, durum === 'done' ? 'success' : 'warn', 'uret');
    } else if (durum === 'cancelled') {
      vtBildir('Üretim durduruldu. İstem ve ayarlar duruyor.');
    } else if (c && c.denetle) {
      vtBildir(goruntuHataMetni(job), 'dikkat', { baslik: 'Ayarlar uygun değil' });
    } else {
      vtGoruntuHatasi = { baslik: `${ad} üretilemedi`, metin: goruntuHataMetni(job) };
      sendDesktopNotification(vtGoruntuHatasi.baslik, vtGoruntuHatasi.metin, 'error', 'uret');
    }
    goruntuTazele();
  }

  // Denetimden geçmeyen videoda neden ve ne yapılacağı (metin rehberi 6. bölüm)
  function goruntuDenetimNedeni(job) {
    if (parseFloat(job.noise) > 1.5) return `Görüntü fazla gürültülü (${vtSayi(job.noise, 2)}; sınır 1,5). Kum, çimen, yaprak gibi dokulu sahnelerde bu olağandır. İzleyip karar verin.`;
    if (parseFloat(job.flow) <= 0.05) return 'Görüntü neredeyse hareketsiz. İzleyip karar verin.';
    return 'İzleyip karar verin.';
  }

  function goruntuHataMetni(job) {
    const ham = `${job.hata || ''}\n${(state.rawLogLines || []).slice(-120).join('\n')}`;
    const mesgul = String(job.hata || '').match(/HTTP 409: (.*)/s);
    if (mesgul) {
      try { return JSON.parse(mesgul[1]).error.replace(/^GPU meşgul:\s*/, ''); } catch (e) { return vtMotorHatasi('VT-E-KILIT'); }
    }
    if (/Failed to fetch|NetworkError/i.test(job.hata || '')) return 'Sunucuya ulaşılamıyor. Siyah pencere kapandıysa studio.cmd ile yeniden açın.';
    if (String(job.exit_code) === '6' || job.status === 'gate_not_run') return vtMotorHatasi('VT-E-PY');
    return vtMotorHatasi(ham);
  }

  function goruntuKunyeYaz(durum, baslik, ek) {
    const plaka = document.getElementById('kunyePlaka');
    if (!plaka || !plaka.dataset) return;
    plaka.dataset.durum = durum;
    plaka.textContent = baslik;
    document.getElementById('kunyeSure').textContent = ek || '';
  }

  // =========================================================================
  // 13b.5 SON ÜRETİMLER ŞERİDİ
  // =========================================================================
  function sonUretimleriYaz(runs) {
    const kap = document.getElementById('sonCekimler');
    if (!kap || typeof kap.replaceChildren !== 'function') return;
    const liste = (runs || []).slice(0, 16);
    if (kap.parentNode) kap.parentNode.hidden = !liste.length;
    kap.replaceChildren(...liste.map(run => {
      const d = document.createElement('button');
      d.type = 'button';
      d.className = 'son-kare';
      const olcu = run.is_photo ? 'Fotoğraf' : `${vtSayi(run.duration_s || (run.frames || 0) / 24)} sn`;
      const gorsel = run.is_photo ? run.photo_url : (run.video_url ? `/api/video_thumb?path=${encodeURIComponent(run.video_url)}` : '');
      d.innerHTML = `${gorsel ? `<img src="${vtKacis(gorsel)}" alt="" loading="lazy">` : ''}<span><b>${olcu}</b> <time>${vtKacis(vtTarih(run.timestamp, true))}</time></span>`;
      d.title = [vtTarih(run.timestamp), String(run.prompt || '').slice(0, 160)].filter(Boolean).join('\n');
      d.addEventListener('click', () => {
        if (!run.is_photo) goruntuKunyeYaz('hazir', 'Video', vtTarih(run.timestamp));
        loadRunToPlayer(run);
        kap.querySelectorAll('[aria-current]').forEach(x => x.removeAttribute('aria-current'));
        d.setAttribute('aria-current', 'true');
      });
      return d;
    }));
  }

  // =========================================================================
  // 13b.6 KURULUM
  // =========================================================================
  function initGoruntuAlani() {
    const kok = document.getElementById('tabLiveMonitor');
    const video = el.activeVideoPlayer;
    if (!kok || !video || typeof video.addEventListener !== 'function') return;
    const tikla = (id, is) => { const d = document.getElementById(id); if (d) d.addEventListener('click', is); };

    // Galeriden açılan video fotoğraf kipinde de görünsün
    video.addEventListener('loadedmetadata', () => {
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'block';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'none';
      vtGoruntuHatasi = null;
      goruntuTazele();
    });
    video.addEventListener('emptied', goruntuTazele);
    if (typeof MutationObserver !== 'undefined') {
      const izle = new MutationObserver(goruntuTazele);
      [el.photoShowcaseImg, el.photoShowcaseBox, el.mediaPlayerBox].filter(Boolean)
        .forEach(x => izle.observe(x, { attributes: true, attributeFilter: ['src', 'style'] }));
    }

    tikla('btnGoruntuYeniden', () => startGeneration(false));
    tikla('btnGoruntuGunluk', () => gunluguAc());
    tikla('btnGaleridekiYeri', () => alanAc('galeri'));
    tikla('btnYenidenCek', () => { applySeedLockState(false); startGeneration(false); });

    ['click', 'input', 'change', 'drop'].forEach(ad => document.addEventListener(ad, () => setTimeout(uretAyarDegisti, 0)));
    uretAyarDegisti();
    goruntuTazele();
  }

  function gunluguAc() {
    const g = document.getElementById('mainTerminalCard');
    if (!g) return;
    g.open = true;
    g.scrollIntoView({ block: 'nearest' });
    if (el.logOutput) el.logOutput.scrollTop = el.logOutput.scrollHeight;
  }
