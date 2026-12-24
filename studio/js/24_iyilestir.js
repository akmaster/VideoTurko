// VideoTurko Studio: 24c. İyileştir penceresi: netlik ve boyut, akıcılık, önce ve sonra karşılaştırması
// Kaynak, süren iş ve sonucun yeri 24_medya_islem.js, karşılaştırma çizgisi 24_once_sonra.js dosyasındadır.

  // Kutular: listede olan açılır, olmayan kapanır
  const IYILESTIR_PAKETLERI = {
    sinema: { olcek: '1080p', fps: '60', yontem: 'rife', crf: '17', acik: ['AiUpscale', 'Cas', 'Deband', 'Color', 'Grain', 'AudioNorm'] },
    sosyal: { olcek: '1080p', fps: '60', yontem: 'framerate', crf: '17', acik: ['Cas', 'Color', 'AudioNorm'] },
    bulanik: { olcek: '1080p', fps: '0', yontem: 'mci', crf: '15', acik: ['AiUpscale', 'Cas', 'Denoise', 'Deband', 'Deshake'] },
    dortk: { olcek: '4k', fps: '60', yontem: 'rife', crf: '15', acik: ['AiUpscale', 'Cas', 'Deband', 'AudioNorm'] },
  };

  const IYILESTIR_KUTULARI = {
    AiUpscale: 'chkEnhanceAiUpscale', Cas: 'chkEnhanceCas', Sharpen: 'chkSharpen', Denoise: 'chkEnhanceDenoise', Deband: 'chkEnhanceDeband',
    Deshake: 'chkEnhanceDeshake', Color: 'chkEnhanceColor', Grain: 'chkEnhanceGrain', AudioNorm: 'chkEnhanceAudioNorm',
  };

  const ARA_KARE_NOTU = {
    rife: 'Üretim sürerken çalışmaz.',
    mci: 'Üretim sürerken de çalışır, birkaç dakika alır.',
    framerate: 'Saniyeler sürer, işlemciyi az yorar.',
    blend: 'Hızlı harekette iz bırakabilir.',
  };

  const iyilestir = { kaynak: null, sonuc: null, akici: false, istek: null, hata: '', karsilastir: null };

  const iyilestirDugumu = (id) => document.getElementById(id);
  const iyilestirKutusu = (ad) => iyilestirDugumu(IYILESTIR_KUTULARI[ad]);
  const iyilestirSecili = (ad) => (iyilestirDugumu('enhanceForm').querySelector(`input[name="${ad}"]:checked`) || {}).value;

  function iyilestirSec(ad, deger) {
    const g = iyilestirDugumu('enhanceForm').querySelector(`input[name="${ad}"][value="${deger}"]`);
    if (g) g.checked = true;
  }

  function iyilestirPaketi(ad) {
    const p = IYILESTIR_PAKETLERI[ad];
    if (!p) return;
    ['olcek', 'fps', 'crf'].forEach(k => iyilestirSec(k, p[k]));
    iyilestirDugumu('enhanceYontem').value = p.yontem;
    Object.keys(IYILESTIR_KUTULARI).forEach(k => { iyilestirKutusu(k).checked = p.acik.includes(k); });
    iyilestirYaz();
  }

  // Ayarlar elle değişince de hangi pakete denk geldiği görünür
  function iyilestirEslesenPaket() {
    const acik = Object.keys(IYILESTIR_KUTULARI).filter(k => iyilestirKutusu(k).checked);
    return Object.keys(IYILESTIR_PAKETLERI).find((ad) => {
      const p = IYILESTIR_PAKETLERI[ad];
      return ['olcek', 'fps', 'crf'].every(k => iyilestirSecili(k) === p[k])
        && (p.fps === '0' || iyilestirDugumu('enhanceYontem').value === p.yontem)
        && acik.length === p.acik.length && acik.every(k => p.acik.includes(k));
    });
  }

  // Sunucu uzun kenarı 1280, 1920 ya da 3840 yapar, ötekini çift sayıya yuvarlar
  function iyilestirOlcusu() {
    const v = iyilestirDugumu(iyilestir.sonuc ? 'enhanceOnce' : 'enhancePreview');
    const [w, h] = [v.videoWidth, v.videoHeight];
    const uzun = { '720p': 1280, '1080p': 1920, '4k': 3840 }[iyilestirSecili('olcek')];
    if (!w) return '';
    if (!uzun) return `${w}x${h}`;
    const cift = (x) => Math.round(x / 2) * 2;
    return w > h ? `${uzun}x${cift((h * uzun) / w)}` : `${cift((w * uzun) / h)}x${uzun}`;
  }

  // =========================================================================
  // EKRAN
  // =========================================================================
  function iyilestirYaz() {
    if (!iyilestir.kaynak || el.enhanceModal.style.display === 'none') return;
    const { akici, sonuc } = iyilestir;
    [['enhanceTabQuality', 'enhancePaneQuality', !akici], ['enhanceTabFps', 'enhancePaneFps', akici]].forEach(([sekme, bolum, on]) => {
      iyilestirDugumu(sekme).setAttribute('aria-selected', String(on));
      iyilestirDugumu(sekme).tabIndex = on ? 0 : -1;
      iyilestirDugumu(bolum).hidden = !on;
    });

    const paket = iyilestirEslesenPaket();
    iyilestirDugumu('enhancePresetGrid').querySelectorAll('[data-paket]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.paket === paket));
      b.classList.toggle('secili', b.dataset.paket === paket);
    });
    iyilestirDugumu('enhanceOlcu').textContent = iyilestirOlcusu();
    iyilestirDugumu('enhanceYontemAlani').hidden = iyilestirSecili('fps') === '0';
    iyilestirDugumu('enhanceYontemNot').textContent = ARA_KARE_NOTU[iyilestirDugumu('enhanceYontem').value];
    // Sunucu ikisini birden uygulamaz: Netleştir öne geçer
    iyilestirKutusu('Sharpen').disabled = iyilestirKutusu('Cas').checked;
    const acik = Object.keys(IYILESTIR_KUTULARI).filter(k => iyilestirKutusu(k).checked && !iyilestirKutusu(k).disabled).length;
    iyilestirDugumu('enhanceDuzeltmeOzet').textContent = acik ? `${acik} açık` : 'Kapalı';

    const is = medyaIsi;
    el.btnRunEnhance.textContent = akici ? 'Akıcılaştır' : 'İyileştir';
    el.btnRunEnhance.disabled = !!is;
    iyilestirDugumu('btnCancelEnhanceModal').textContent = is || sonuc ? 'Kapat' : 'Vazgeç';
    iyilestirDugumu('enhanceIlerleme').hidden = !is;
    if (is) iyilestirDugumu('enhanceIlerleme').firstElementChild.style.setProperty('--dolu', `${is.yuzde}%`);
    iyilestirDugumu('enhanceNot').textContent = is ? `${medyaIlerlemeMetni()}. Pencereyi kapatabilirsiniz, iş sürer.`
      : (sonuc ? `${sonuc.akici ? 'Akıcılaştırılmış' : 'İyileştirilmiş'} video hazır. Aslı duruyor.` : 'Sonuç ayrı bir video olarak kaydedilir.');
    const indir = iyilestirDugumu('btnEnhanceIndir');
    indir.hidden = !sonuc || !!is;
    if (sonuc) { indir.href = sonuc.veri.url; indir.download = uretimDosyaAdi({ ad: iyilestir.kaynak.ad }, sonuc.ek, 'mp4'); }
    const hata = iyilestirDugumu('enhanceHata');
    hata.hidden = !iyilestir.hata;
    hata.innerHTML = iyilestir.hata ? `${ikon('uyari')}<div>${iyilestir.hata}</div>` : '';
  }

  function iyilestirBolumu(akici, odak) {
    iyilestir.akici = akici;
    iyilestir.hata = '';
    iyilestirYaz();
    if (odak) iyilestirDugumu(akici ? 'enhanceTabFps' : 'enhanceTabQuality').focus();
  }

  // =========================================================================
  // AÇ, KAPAT
  // =========================================================================
  // istek: akıcılaştırmada sunucuya giden kimlik (iş, film ya da dosya yolu)
  function iyilestirAc(yol, hedef, { akici = false, istek = null } = {}) {
    if (!yol) { vtBildir('Önce bir video açın.', 'bilgi'); return; }
    iyilestirSonucuBirak();
    Object.assign(iyilestir, { kaynak: medyaKaynagi(yol, hedef), sonuc: null, akici, istek, hata: '' });
    iyilestirDugumu('enhanceAd').textContent = iyilestir.kaynak.ad;
    iyilestir.karsilastir.kapat();
    el.enhanceModal.style.display = 'flex';
    medyaOnizle(iyilestirDugumu('enhancePreview'), iyilestir.kaynak, iyilestirDugumu('enhanceHazirlik'));
    iyilestirYaz();
  }

  // Sonuç, pencere kapanınca kaynağın açık olduğu yere geçer: iki yerde birden ses çıkmaz
  function iyilestirSonucuBirak() {
    const { kaynak, sonuc } = iyilestir;
    if (kaynak && sonuc) medyaSonucuVer(kaynak, sonuc.veri, { ek: sonuc.ek });
    iyilestir.sonuc = null;
  }

  function iyilestirKapat() {
    if (!iyilestir.kaynak) { el.enhanceModal.style.display = 'none'; return; }
    iyilestirSonucuBirak();
    iyilestir.kaynak = null;
    iyilestir.karsilastir.kapat();
    medyaBirak(iyilestirDugumu('enhancePreview'));
    el.enhanceModal.style.display = 'none';
  }

  // =========================================================================
  // BAŞLAT
  // =========================================================================
  function iyilestirAdimi() {
    const { kaynak, akici, istek } = iyilestir;
    if (akici) {
      return {
        rota: '/api/fps_boost',
        evreler: ['Ara kareler ekleniyor'],
        istek: () => ({ target_fps: Number(iyilestirSecili('akiciFps')), mode: iyilestirSecili('fpsAlgo'), ...(istek || { video_path: kaynak.yol }) }),
      };
    }
    const acik = (ad) => iyilestirKutusu(ad).checked;
    const govde = {
      video_path: kaynak.yol,
      scale_mode: iyilestirSecili('olcek'),
      target_fps: Number(iyilestirSecili('fps')),
      mi_mode: iyilestirDugumu('enhanceYontem').value,
      crf: Number(iyilestirSecili('crf')),
      ai_upscale: acik('AiUpscale'),
      cas_sharpen: acik('Cas'),
      sharpen: acik('Sharpen'),
      denoise: acik('Denoise'),
      deband: acik('Deband'),
      deshake: acik('Deshake'),
      color_grade: acik('Color'),
      film_grain: acik('Grain'),
      normalize_audio: acik('AudioNorm'),
    };
    // Büyütme ayrı geçiştir; ardından başka iş yoksa sunucu ikinci geçişi hiç yapmaz
    const ikinci = govde.target_fps > 0 || ['Cas', 'Sharpen', 'Denoise', 'Deband', 'Deshake', 'Color', 'Grain', 'AudioNorm'].some(acik);
    const son = govde.target_fps > 0 ? 'Ara kareler ekleniyor' : (govde.scale_mode === 'none' || govde.ai_upscale ? 'Düzeltmeler uygulanıyor' : 'Büyütülüyor');
    return { rota: '/api/enhance_video', evreler: govde.ai_upscale ? ['Ayrıntı çiziliyor', ...(ikinci ? [son] : [])] : [son], istek: () => govde };
  }

  async function iyilestirBaslat() {
    if (medyaIsi || !iyilestir.kaynak) return;
    const { kaynak, akici } = iyilestir;
    const adim = iyilestirAdimi();
    const fps = Number(iyilestirSecili(akici ? 'akiciFps' : 'fps')) || (kaynak.run && kaynak.run.fps) || 24;
    const ek = akici ? `${fps} fps` : 'iyileştirilmiş';
    iyilestir.hata = '';
    try {
      const veri = await medyaIsYurut({
        ad: akici ? 'Video akıcılaştırılıyor' : 'Video iyileştiriliyor',
        gunluk: akici ? 'Akıcılaştırma' : 'İyileştirme',
        alan: kaynak.alan,
      }, [adim]);
      veri.fps = fps;
      if (iyilestir.kaynak !== kaynak) {
        medyaSonucuVer(kaynak, veri, { ek });
        medyaHaberVer(`${akici ? 'Akıcılaştırılmış' : 'İyileştirilmiş'} video hazır`, kaynak);
        return;
      }
      iyilestir.sonuc = { veri, ek, akici };
      iyilestir.karsilastir.ac(veri.url, fps);
      if (document.hidden) sendDesktopNotification(`${akici ? 'Akıcılaştırılmış' : 'İyileştirilmiş'} video hazır`, 'Aslı duruyor.', 'success');
      iyilestirYaz();
    } catch (hata) {
      const baslik = akici ? 'Akıcılaştırma yapılamadı.' : 'Video iyileştirilemedi.';
      if (iyilestir.kaynak === kaynak) {
        iyilestir.hata = `<strong>${baslik}</strong> ${vtKacis(medyaHataMetni(hata))}`;
        iyilestirYaz();
      } else vtBildir(medyaHataMetni(hata), 'dikkat', { baslik });
    }
  }

  // =========================================================================
  // KURULUM
  // =========================================================================
  function initEnhanceModal() {
    const form = iyilestirDugumu('enhanceForm');
    if (!el.enhanceModal || !form || !form.toggleAttribute) return;      // birim testlerin eksik sayfasında kurulmaz
    const video = iyilestirDugumu('enhancePreview');
    vtOynatici(video, iyilestirDugumu('enhanceCubuk'));
    iyilestir.karsilastir = onceSonraKur(iyilestirDugumu('enhanceKarsilastir'), video, iyilestirDugumu('enhanceOnce'));
    [video, iyilestirDugumu('enhanceOnce')].forEach(v => v.addEventListener('loadedmetadata', iyilestirYaz));
    video.addEventListener('error', () => {
      if (video.getAttribute('src')) medyaHazirlik(iyilestirDugumu('enhanceHazirlik'), 'Video açılamadı. Dosya bozuk ya da silinmiş olabilir.');
    });
    medyaPencereleri.push(iyilestirYaz);

    // boostSourceSet: akıcılaştırma kaynağını 16_fps_artir.js seçti (iş ya da dosya)
    window.vtOpenEnhanceForSource = (yol, hedef = 'main', bolum = 'quality', boostSourceSet = false) => {
      const k = boostSourceSet ? currentBoostSource : (hedef === 'main' && !yol ? getMainBoostSource() : (hedef === 'stitched' ? getStitchedBoostSource() : null));
      const istek = !k ? null : (k.type === 'job' && k.id ? { job_id: k.id } : { video_path: k.path });
      const birlesik = hedef === 'stitched' ? medyaBirlesikVideo() : medyaAnaVideo();
      iyilestirAc(yol || (hedef === 'galeri' ? '' : birlesik) || (k && k.path), hedef, { akici: bolum === 'fps', istek });
    };
    window.vtSyncEditedMainVideo = (url, outputPath) => {
      state.lastLoadedMp4Url = url;
      state.lastLoadedVideoPath = outputPath || url;
      state.lastLoadedJobId = null;
    };

    iyilestirDugumu('enhancePresetGrid').addEventListener('click', (e) => {
      const b = e.target.closest('[data-paket]');
      if (b) iyilestirPaketi(b.dataset.paket);
    });
    form.addEventListener('change', iyilestirYaz);
    form.addEventListener('submit', (e) => e.preventDefault());
    [['enhanceTabQuality', false], ['enhanceTabFps', true]].forEach(([id, akici]) => {
      iyilestirDugumu(id).addEventListener('click', () => iyilestirBolumu(akici));
      iyilestirDugumu(id).addEventListener('keydown', (e) => {
        if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
        e.preventDefault();
        iyilestirBolumu(e.key === 'End' || (e.key !== 'Home' && !akici), true);
      });
    });
    el.btnRunEnhance.addEventListener('click', iyilestirBaslat);
    [el.btnCloseEnhanceModal, el.btnCancelEnhanceModal].forEach(b => b && b.addEventListener('click', iyilestirKapat));
    el.enhanceModal.addEventListener('pointerdown', (e) => { if (e.target === el.enhanceModal) iyilestirKapat(); });
    if (el.btnOpenEnhanceModal) el.btnOpenEnhanceModal.addEventListener('click', () => window.vtOpenEnhanceForSource(null, 'main', 'quality'));
    const film = iyilestirDugumu('btnEnhanceStitched');
    if (film) film.addEventListener('click', () => window.vtOpenEnhanceForSource(medyaBirlesikVideo(), 'stitched'));
  }
