// VideoTurko Studio: 13b. Galerinin sağ bölmesi: seçili üretimin görüntüsü, şeridi, künyesi ve işlemleri

  // =========================================================================
  // 13b.1 GÖRÜNTÜ
  // =========================================================================
  const galeriAcik = { run: null, imza: '', bekleyen: 0, serit: null, klipler: [], sahneler: [], etkin: -1, foto: '', surum: null };
  const galeriDugum = (id) => document.getElementById(id);
  const galeriOynuyor = () => { const v = galeriDugum('galeriVideo'); return !!v && !v.paused && !v.ended; };
  const galeriDuraklat = () => galeriDugum('galeriVideo').pause();

  function galeriHazirlikYaz(metin, yeniden) {
    const p = galeriDugum('galeriHazirlik');
    p.hidden = !metin;
    p.innerHTML = metin ? `${yeniden ? '' : '<span class="doner"></span>'}<span>${vtKacis(metin)}</span>${yeniden ? '<button type="button" class="dugme dugme-dar">Yeniden dene</button>' : ''}` : '';
    if (yeniden && metin) p.querySelector('button').addEventListener('click', yeniden);
  }

  function galeriVideoyuBosalt(video) {
    video.pause();
    video.removeAttribute('src');
    video.load();
  }

  // Tıklanınca hemen, ok tuşuyla geçerken yarım saniye durulunca yüklenir: aradaki videolar boşuna hazırlanmaz
  function galeriVideoyuYukle(run, oynat) {
    const video = galeriDugum('galeriVideo');
    clearTimeout(galeriAcik.bekleyen);
    galeriHazirlikYaz('');
    const benim = () => galeriAcik.run && uretimAnahtari(galeriAcik.run) === uretimAnahtari(run);
    const ac = (adres) => {
      video.src = adres;
      if (oynat) video.play().catch(() => {});
    };
    const hazir = uretimOynarAdresi(run);
    if (hazir) { ac(hazir); return; }
    galeriVideoyuBosalt(video);
    galeriAcik.bekleyen = setTimeout(() => {
      galeriHazirlikYaz('Video hazırlanıyor');
      uretimOynat(run).then((adres) => {
        if (!benim()) return;
        galeriHazirlikYaz('');
        ac(adres);
        galeriKunyeYaz(galeriAcik.run);
      }).catch((hata) => {
        if (benim()) galeriHazirlikYaz(`Video açılamadı. ${hata.message}`, () => galeriVideoyuYukle(run, true));
      });
    }, oynat ? 0 : 500);
  }

  // Akıcılaştırılan kopya ayrı bir kayıt değil, aslının sürümüdür: künyeden açılır, kaldığı andan sürer.
  // adres boşsa özgün sürüme döner.
  function galeriSurumuAc(adres, oynat = true) {
    const { run } = galeriAcik;
    const video = galeriDugum('galeriVideo');
    const an = video.currentTime || 0;
    galeriAcik.surum = (run.ek_surumler || []).find(s => adresinAnahtari(s.url) === adresinAnahtari(adres)) || null;
    const s = galeriAcik.surum;
    video.dataset.fps = s ? s.fps : Math.round(run.fps || 24);
    video.addEventListener('loadedmetadata', () => { video.currentTime = Math.min(an, video.duration || an); }, { once: true });
    if (s) {
      clearTimeout(galeriAcik.bekleyen);
      galeriHazirlikYaz('');
      video.src = `${s.url}?v=${s.file_size_bytes}`;
      if (oynat) video.play().catch(() => {});
    } else galeriVideoyuYukle(run, oynat);
    galeriKunyeYaz(run);
  }

  function galeriGoruntuYaz(run, oynat) {
    const foto = uretimFotoMu(run);
    const video = galeriDugum('galeriVideo');
    const resim = galeriDugum('galeriFoto');
    const kok = galeriDugum('galeriGoruntu');
    kok.dataset.tur = foto ? 'foto' : 'video';
    kok.style.setProperty('--en', run.width || 640);
    kok.style.setProperty('--boy', run.height || 384);
    video.hidden = foto;
    resim.hidden = !foto;
    if (foto) {
      clearTimeout(galeriAcik.bekleyen);
      galeriHazirlikYaz('');
      galeriVideoyuBosalt(video);
      galeriFotoyuGoster(run, run.photo_url);
      return;
    }
    video.dataset.fps = Math.round(run.fps || 24);
    vtKapak(video, uretimKucukResmi(run));
    video.loop = uretimSuresi(run) < 20;
    const dongu = galeriDugum('galeriCubuk').querySelector('[data-is="dongu"]');
    if (dongu) dongu.setAttribute('aria-pressed', String(video.loop));
    galeriVideoyuYukle(run, oynat);
  }

  // Aynı istemden birden çok fotoğraf: altta küçükleri, basınca büyüğü
  function galeriFotoyuGoster(run, adres) {
    galeriAcik.foto = adres;
    const resim = galeriDugum('galeriFoto');
    resim.src = uretimSurumlu(adres, run);
    resim.alt = uretimAdi(run);
    galeriDugum('galeriGorseller').querySelectorAll('button').forEach(b => {
      if (b.dataset.adres === adres) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
  }

  function galeriGorselleriYaz(run) {
    const kap = galeriDugum('galeriGorseller');
    const liste = uretimFotoMu(run) ? run.photo_urls || [] : [];
    kap.hidden = liste.length < 2;
    kap.innerHTML = liste.length < 2 ? '' : liste.map((adres, i) =>
      `<button type="button" data-adres="${vtKacis(adres)}" aria-label="Görsel ${i + 1}"><img src="/api/video_thumb?path=${encodeURIComponent(adres)}&v=${vtKacis(run.surum)}" alt=""></button>`).join('');
  }

  // =========================================================================
  // 13b.2 FİLMİN ŞERİDİ
  // =========================================================================
  // Filmde klip o sahnenin başına götürür; sahnede klip öteki sahneyi açar
  function galeriSeridiYaz(run) {
    const kap = galeriDugum('galeriSerit');
    const sahneler = run.film_id
      ? (state.allRuns || []).filter(r => r.tur === 'sahne' && r.film_id === run.film_id).sort((a, b) => a.sahne_no - b.sahne_no) : [];
    kap.hidden = sahneler.length < 2;
    // Filmde zaman şeridin cetvelinden okunur, oynatıcının kendi cetveli yinelenmez
    galeriDugum('galeriCubuk').classList.toggle('oynatici-seritli', !kap.hidden && run.tur === 'film');
    if (kap.hidden) { galeriAcik.klipler = []; galeriAcik.serit.yaz([]); return; }
    galeriAcik.sahneler = sahneler;
    galeriAcik.klipler = sahneler.map(s => ({
      no: s.sahne_no, ad: s.sahne_adi || `Sahne ${s.sahne_no}`, sn: uretimSuresi(s) || 1, durum: uretimGecmedi(s) ? 'hata' : 'hazir', gorsel: uretimKucukResmi(s),
    }));
    galeriAcik.etkin = run.tur === 'sahne' ? sahneler.findIndex(s => s.sahne_no === run.sahne_no) : 0;
    galeriAcik.serit.yaz(galeriAcik.klipler, galeriAcik.etkin);
    galeriImleciYaz();
  }

  // Sahnelerin filmdeki başlangıcı: birleştirme raporundan, yoksa sürelerin oranından
  function galeriSahneBasi(i) {
    const { run, klipler } = galeriAcik;
    const an = (run.sahne_anlari || []).find(a => a.no === klipler[i].no);
    if (an && typeof an.bas_sn === 'number') return an.bas_sn;
    const toplam = klipler.reduce((t, k) => t + k.sn, 0);
    return klipler.slice(0, i).reduce((t, k) => t + k.sn, 0) * ((uretimSuresi(run) || toplam) / toplam);
  }

  function galeriImleciYaz() {
    const { run, klipler, serit } = galeriAcik;
    if (!klipler.length) return;
    if (run.tur !== 'film') { serit.imlec(null); return; }
    const video = galeriDugum('galeriVideo');
    const sn = video.currentTime || 0;
    let i = klipler.length - 1;
    while (i > 0 && galeriSahneBasi(i) > sn + 0.02) i -= 1;
    const once = klipler.slice(0, i).reduce((t, k) => t + k.sn, 0);
    const bas = galeriSahneBasi(i);
    const son = i + 1 < klipler.length ? galeriSahneBasi(i + 1) : (video.duration || uretimSuresi(run));
    serit.imlec(once + klipler[i].sn * Math.min(1, Math.max(0, (sn - bas) / Math.max(0.1, son - bas))));
    if (i !== galeriAcik.etkin) { galeriAcik.etkin = i; serit.yaz(klipler, i); }
  }

  function galeriKlipSec(i) {
    const { run, sahneler } = galeriAcik;
    if (run.tur !== 'film') { galeriSec(uretimAnahtari(sahneler[i]), { oynat: true }); return; }
    const video = galeriDugum('galeriVideo');
    video.currentTime = galeriSahneBasi(i) + 0.01;
    galeriImleciYaz();
  }

  // Cetvel sahne süreleriyle çizilir; filmdeki ana, bulunduğu sahnenin içindeki orana göre çevrilir
  function galeriSerittenGit(sn) {
    const { run, klipler } = galeriAcik;
    if (run.tur !== 'film') return;
    let i = 0;
    let kalan = sn;
    while (i < klipler.length - 1 && kalan >= klipler[i].sn) { kalan -= klipler[i].sn; i += 1; }
    const bas = galeriSahneBasi(i);
    const son = i + 1 < klipler.length ? galeriSahneBasi(i + 1) : uretimSuresi(run);
    galeriDugum('galeriVideo').currentTime = bas + (son - bas) * Math.min(1, kalan / klipler[i].sn);
  }

  // =========================================================================
  // 13b.3 KÜNYE
  // =========================================================================
  function galeriKunyeYaz(run) {
    const foto = uretimFotoMu(run);
    const tohum = run.seed !== null && run.seed !== undefined ? run.seed : null;
    const denetim = { GECTI: 'Geçti', RED: `Geçmedi. ${goruntuDenetimNedeni({ noise: run.gate_noise, flow: run.gate_flow })}`, CALISMADI: 'Yapılamadı' }[run.gate_status];
    const uzanti = (String(run.photo_url || run.video_url || '').split('.').pop() || '').toUpperCase();
    const acik = galeriAcik.surum;
    const surumler = [...(acik ? [{ fps: Math.round(run.fps || 24), url: '' }] : []), ...(run.ek_surumler || []).filter(s => !acik || s.url !== acik.url)];
    const hiz = acik ? `${acik.fps} fps, akıcılaştırılmış` : `${vtSayi(run.fps, 0)} fps`;
    const satirlar = [
      ['Süre', uretimSureMetni(run)],
      ['Boyut', uretimOlcusu(run)],
      ['Kare hızı', foto || !run.fps ? '' : { html: `${hiz} ${surumler.map(s => `<button type="button" class="dugme dugme-sessiz dugme-dar" data-surum="${vtKacis(s.url)}">${s.fps} fps oynat</button>`).join('')}` }],
      ['Model', foto && run.photo_model !== 'Fotoğraf' ? run.photo_model : ''],
      ['Tohum', tohum === null ? '' : { html: `${vtKacis(tohum)} <button type="button" class="dugme dugme-sessiz dugme-dar" data-tohum>Bu tohumu kullan</button>` }],
      ['Denetim', denetim],
      ['Dosya', `${uzanti}, ${dosyaBoyu(run.file_size_bytes)}`],
      ['Klasör', run.klasor],
    ];
    galeriDugum('galeriKunye').innerHTML = satirlar.filter(([, d]) => d)
      .map(([ad, d]) => `<dt>${ad}</dt><dd>${d.html || vtKacis(d)}</dd>`).join('');
    const b = galeriDugum('galeriKunye').querySelector('[data-tohum]');
    if (b) b.addEventListener('click', () => galeriTohumuKullan(run));
    galeriDugum('galeriKunye').querySelectorAll('[data-surum]').forEach(d => d.addEventListener('click', () => {
      galeriSurumuAc(d.dataset.surum);
      galeriDugum('galeriKunye').querySelector('[data-surum]').focus();
    }));
    galeriIndirMenusuYaz(run);
  }

  // Adı istemin başı olan üretimde ad yinelenmez, başlıkta türü ve tarihi durur; istem hemen altındadır
  function galeriMetinleriYaz(run) {
    const istem = String(run.prompt || '').trim();
    const adIstemden = !!istem && run.kaynak === 'uretim';
    const film = run.tur === 'sahne' && (state.allRuns || []).find(r => r.tur === 'film' && r.film_id === run.film_id);
    const tur = GALERI_KAYNAK[run.kaynak] || { film: 'Film', sahne: run.sahne_adi || 'Film sahnesi', foto: 'Fotoğraf' }[run.tur] || 'Video';
    const kunye = `${tur}, ${vtTarih(run.timestamp).replace(/^[BD]/, h => h.toLocaleLowerCase('tr'))}`;
    galeriDugum('galeriAd').textContent = adIstemden ? kunye : uretimAdi(run);
    const satir = [
      uretimGecmedi(run) ? '<span class="plaka plaka-genis" data-durum="hata">Denetimden geçmedi</span>' : '',
      adIstemden ? '' : `<span>${vtKacis(kunye)}</span>`,
      film ? '<button type="button" class="dugme dugme-sessiz dugme-dar" data-film>Filmin tamamı</button>' : '',
    ].join('');
    galeriDugum('galeriBilgi').hidden = !satir;
    galeriDugum('galeriBilgi').innerHTML = satir;
    if (film) galeriDugum('galeriBilgi').querySelector('[data-film]').addEventListener('click', () => galeriSec(uretimAnahtari(film), { oynat: true }));
    galeriDugum('galeriIstemBolumu').hidden = !istem;
    galeriDugum('galeriIstem').textContent = istem;
    galeriIstemiAc(false);
  }

  function galeriIstemiAc(acik) {
    const p = galeriDugum('galeriIstem');
    const b = galeriDugum('btnGaleriIstemAc');
    p.classList.toggle('acik', acik);
    b.hidden = !acik && p.scrollHeight <= p.clientHeight + 2;
    b.textContent = acik ? 'Kısalt' : 'Tamamını göster';
    b.setAttribute('aria-expanded', String(acik));
  }

  function galeriIndirMenusuYaz(run) {
    const foto = uretimFotoMu(run);
    const avi = /\.avi$/i.test(run.video_url || '');
    const mp4 = uretimOynarAdresi(run);
    const satir = (ad, adres, dosya, bayt) => `<a class="menu-oge" href="${vtKacis(adres)}" download="${vtKacis(dosya)}">${ad}${bayt ? `<span class="menu-sag">${dosyaBoyu(bayt)}</span>` : ''}</a>`;
    galeriDugum('galeriIndirMenu').innerHTML = foto
      ? (run.photo_urls || [run.photo_url]).map((u, i, l) => satir(l.length > 1 ? `Görsel ${i + 1}` : 'PNG', u, uretimDosyaAdi(run, l.length > 1 ? i + 1 : '', 'png'), l.length > 1 ? 0 : run.file_size_bytes)).join('')
      : [
        mp4 ? satir('MP4', mp4, uretimDosyaAdi(run, '', 'mp4'), avi ? 0 : run.file_size_bytes) : '<button type="button" class="menu-oge" data-hazirla>MP4</button>',
        avi ? satir('AVI, özgün dosya', run.video_url, uretimDosyaAdi(run, '', 'avi'), run.file_size_bytes) : '',
        ...(run.ek_surumler || []).map(s => satir(`MP4, ${s.fps} fps`, s.url, uretimDosyaAdi(run, `${s.fps} fps`, 'mp4'), s.file_size_bytes)),
      ].join('');
    const hazirla = galeriDugum('galeriIndirMenu').querySelector('[data-hazirla]');
    if (hazirla) {
      hazirla.addEventListener('click', () => uretimOynat(run).then((adres) => {
        const a = document.createElement('a');
        a.href = adres;
        a.download = uretimDosyaAdi(run, '', 'mp4');
        a.click();
      }).catch((hata) => vtBildir(`MP4 hazırlanamadı. ${hata.message}`, 'dikkat')));
    }
  }

  // Aynı üretim yeniden yazılırken görüntüye dokunulmaz: oynatma yerinde sürer
  function galeriAyrintiYaz(run, { oynat = false } = {}) {
    const imza = `${uretimAnahtari(run)}|${run.surum}`;
    const ayni = imza === galeriAcik.imza;
    const yeniSurum = ayni && (run.ek_surumler || []).length !== (galeriAcik.run.ek_surumler || []).length;
    Object.assign(galeriAcik, { run, imza });
    if (ayni) {
      galeriSeridiYaz(run);
      if (yeniSurum) galeriKunyeYaz(run);
      if (oynat) galeriDugum('galeriVideo').play().catch(() => {});
      return;
    }
    const foto = uretimFotoMu(run);
    galeriAcik.surum = null;
    galeriGorselleriYaz(run);
    galeriGoruntuYaz(run, oynat);
    galeriSeridiYaz(run);
    galeriMetinleriYaz(run);
    galeriKunyeYaz(run);
    galeriDugum('btnGaleriIyilestir').hidden = foto;
    galeriDugum('btnGaleriDuzenle').hidden = foto;
    galeriDugum('btnGaleriKareler').hidden = !foto && !run.pafta_url;
    galeriDugum('btnGaleriKareler').textContent = foto ? 'Büyüt' : '12 kare';
    galeriDugum('btnGaleriAyarlar').hidden = !run.prompt;
    galeriDugum('btnGaleriMontaj').textContent = foto ? 'İlk kare yap' : 'Montaja ekle';
  }

  // =========================================================================
  // 13b.4 İŞLEMLER
  // =========================================================================
  function galeriTohumuKullan(run) {
    applySeedLockState(true, run.seed);
    savePersistedInputs();
    openAdvanced();
    vtBildir(`Yeni üretimler ${run.seed} tohumuyla yapılacak.`, 'bilgi', { eylem: { metin: 'Üret alanına geç', calistir: () => alanAc('uret') } });
  }

  function galeriMontajaEkle(run) {
    addClipToStoryboard(buildClipFromRun(run));
    const n = state.storyboardClips.length;
    vtBildir(n > 1 ? `Montaja eklendi, şeritte ${n} klip var.` : 'Montaja eklendi.', 'bilgi', { eylem: { metin: 'Montajı aç', calistir: () => alanAc('montaj') } });
  }

  function galeriFotoyuKareYap(run) {
    const adres = galeriAcik.foto || run.photo_url;
    setProductionMode('video');
    applyInitImage(adres.replace(/^\/media\//, ''), adres);
    savePersistedInputs();
    alanAc('uret');
  }

  function galeriAyrintiKur() {
    const video = galeriDugum('galeriVideo');
    vtOynatici(video, galeriDugum('galeriCubuk'));
    galeriAcik.serit = seritKur(galeriDugum('galeriSerit'), { sec: galeriKlipSec, git: galeriSerittenGit });
    video.addEventListener('timeupdate', galeriImleciYaz);
    video.addEventListener('seeked', galeriImleciYaz);
    const ilerle = () => { if (galeriOynuyor() && galeriAcik.klipler.length) { galeriImleciYaz(); requestAnimationFrame(ilerle); } };
    video.addEventListener('play', ilerle);
    video.addEventListener('error', () => {
      if (video.getAttribute('src')) galeriHazirlikYaz('Video açılamadı. Dosya bozuk ya da silinmiş olabilir.', () => galeriVideoyuYukle(galeriAcik.run, true));
    });

    const tikla = (id, is) => galeriDugum(id).addEventListener('click', () => { if (galeriAcik.run) is(galeriAcik.run); });
    tikla('btnGaleriAyarlar', (run) => {
      loadRunToEditor(run);
      alanAc('uret');
      vtBildir('Ayarlar yazıldı. Üretmeden önce istemi değiştirebilirsiniz.');
    });
    tikla('btnGaleriMontaj', (run) => (uretimFotoMu(run) ? galeriFotoyuKareYap(run) : galeriMontajaEkle(run)));
    tikla('btnGaleriUret', loadRunToPlayer);
    tikla('btnGaleriKareler', (run) => openPaftaModal(uretimFotoMu(run) ? galeriAcik.foto : uretimSurumlu(run.pafta_url, run)));
    tikla('btnGaleriIyilestir', (run) => { galeriDuraklat(); window.vtOpenEnhanceForSource(run.video_url, 'galeri', 'quality'); });
    tikla('btnGaleriDuzenle', (run) => { galeriDuraklat(); window.vtOpenMediaEditor(run.video_url, 'galeri'); });
    // Dar ekranda ayrıntı bütün ekranı kaplar: geri düğmesi ve Esc ızgaraya döner
    const don = () => { galeriDuraklat(); galeriDugum('galeriMasa').removeAttribute('data-ayrinti'); galeriOdakla(vtGaleri.secili); };
    galeriDugum('btnGaleriDon').addEventListener('click', don);
    galeriDugum('galeriAyrinti').addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && galeriDugum('btnGaleriDon').offsetParent) don();
    });
    galeriDugum('btnGaleriIstemAc').addEventListener('click', () => galeriIstemiAc(!galeriDugum('galeriIstem').classList.contains('acik')));
    galeriDugum('galeriGorseller').addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (b) galeriFotoyuGoster(galeriAcik.run, b.dataset.adres);
    });
  }
