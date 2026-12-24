// VideoTurko Studio: 24a. Medya işlemleri: kaynak, süren iş, sonucun gideceği yer
// İyileştir (24_iyilestir.js) ve Düzenle (media_editor.js) kullanır. Aynı anda tek iş yürür. Pencere kapansa da iş
// sunucuda sürer; ilerleme üst çubukta, sonuç kaynağın açıldığı yerde görünür.

  let medyaIsi = null;              // { ad, alan, evre, yuzde, kalan }
  const medyaPencereleri = [];      // ilerlemeyi ayağında gösteren pencerelerin yaz() işlevleri

  // =========================================================================
  // 24a.1 KAYNAK
  // =========================================================================
  // Yol üç biçimde gelir: /media/runs/..., runs\... ve tam adres
  function medyaAdresi(yol) {
    const y = String(yol || '').replace(/\\/g, '/').replace(/^https?:\/\/[^/]+/, '').split('?')[0];
    return !y || y.startsWith('/') ? y : `/media/${y}`;
  }

  // hedef: main (Üret'in oynatıcısı) | film (Film alanındaki film) | stitched (Montaj'ın birleşik filmi) | galeri
  function medyaKaynagi(yol, hedef) {
    const adres = medyaAdresi(yol);
    const run = (state.allRuns || []).find(r => [r.video_url, r.mp4_url].some(u => u && medyaAdresi(u) === adres)) || null;
    return {
      yol, adres, hedef, run,
      film: hedef === 'film' ? filmMasa.id : null,
      alan: { main: 'uret', film: 'film', galeri: 'galeri' }[hedef] || vtAlan,
      ad: run ? uretimAdi(run) : (hedef === 'main' || hedef === 'galeri' ? 'Video' : 'Film'),
    };
  }

  // Üret'te açık olan video: MP4'ü varsa o, yoksa motorun yazdığı dosya
  function medyaAnaVideo() {
    const src = (el.activeVideoPlayer && el.activeVideoPlayer.getAttribute('src')) || '';
    const yol = state.lastLoadedVideoPath || '';
    return state.lastLoadedMp4Url || (yol && !/\.avi$/i.test(yol) ? yol : '') || (/\.mp4/i.test(src) ? src : '') || yol || src;
  }

  function medyaBirlesikVideo() {
    const v = el.stitchedVideoPlayer;
    return v ? v.dataset.videoPath || v.getAttribute('src') || '' : '';
  }

  function medyaHazirlik(p, metin, bekliyor) {
    p.hidden = !metin;
    p.innerHTML = metin ? `${bekliyor ? '<span class="doner"></span>' : ''}<span>${vtKacis(metin)}</span>` : '';
  }

  // Kaynağı pencerenin videosuna koyar. Motorun AVI'si tarayıcıda oynamaz; bir kez MP4 kopyası yazılır.
  function medyaOnizle(video, kaynak, hazirlik) {
    const ac = (adres) => {
      if (video.vtKaynak !== kaynak) return;
      medyaHazirlik(hazirlik, '');
      video.src = adres;
    };
    video.vtKaynak = kaynak;
    video.dataset.fps = Math.round((kaynak.run && kaynak.run.fps) || 24);
    medyaHazirlik(hazirlik, '');
    if (!/\.avi$/i.test(kaynak.adres)) {
      ac(kaynak.run ? uretimSurumlu(kaynak.adres, kaynak.run) : kaynak.adres);
      return;
    }
    video.removeAttribute('src');
    video.load();
    medyaHazirlik(hazirlik, 'Video hazırlanıyor', true);
    uretimOynat(kaynak.run || { video_url: kaynak.adres }).then(ac).catch((hata) => {
      if (video.vtKaynak === kaynak) medyaHazirlik(hazirlik, `Video açılamadı. ${hata.message}`);
    });
  }

  function medyaBirak(video) {
    video.vtKaynak = null;
    video.pause();
    video.removeAttribute('src');
    video.load();
  }

  // =========================================================================
  // 24a.2 SÜREN İŞ
  // =========================================================================
  function medyaIsYaz() {
    const is = medyaIsi;
    vtDurum('iyilestirme', is ? { metin: is.ad, kalan_sn: is.kalan, oran: is.yuzde / 100, alan: is.alan } : null);
    medyaPencereleri.forEach(yaz => yaz());
  }

  const medyaIlerlemeMetni = () => [
    medyaIsi.evre,
    medyaIsi.yuzde ? `%${medyaIsi.yuzde}` : '',
    medyaIsi.kalan ? `${vtKisaSure(medyaIsi.kalan)} kaldı` : '',
  ].filter(Boolean).join(', ');

  async function medyaIstek(adres, secenek) {
    const res = await fetch(adres, secenek);
    const veri = await res.json().catch(() => ({}));
    if (!res.ok || !veri.success) throw Object.assign(new Error(veri.error || `HTTP ${res.status}`), { sunucu: true });
    return veri;
  }

  // Bağlantı kısa süre koparsa iş sunucuda sürer: art arda beş kez yanıt gelmeyince bırakılır
  async function medyaIsiBekle(taskId, ilerle) {
    for (let kopuk = 0; ;) {
      await new Promise(r => setTimeout(r, 700));
      let st = null;
      try {
        st = await medyaIstek(`/api/postprocess_status?task_id=${encodeURIComponent(taskId)}`);
        kopuk = 0;
      } catch (hata) {
        kopuk += 1;
        if (hata.sunucu || kopuk >= 5) throw hata;
        continue;
      }
      if (st.status === 'done') return st.result;
      if (st.status === 'error') throw new Error(st.error || 'İşlem yarıda kaldı.');
      ilerle(st);
    }
  }

  // adimlar: [{ rota, istek: (oncekiSonuc) => ({...}), evreler: ['Büyütülüyor', 'Ara kareler ekleniyor'] }]
  // Sunucu her evrede yüzdeyi baştan sayar; toplam, evre sayısına bölünerek yazılır.
  async function medyaIsYurut({ ad, alan, gunluk }, adimlar) {
    const evreler = adimlar.flatMap(a => a.evreler);
    let veri = null;
    let biten = 0;
    medyaIsi = { ad, alan, evre: evreler[0], yuzde: 0, kalan: null };
    medyaIsYaz();
    appendLog(`${gunluk} başladı`);
    try {
      for (const adim of adimlar) {
        const ilk = await medyaIstek(adim.rota, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ...adim.istek(veri), async: true }),
        });
        let evre = 0;
        let enCok = 0;
        veri = !ilk.task_id ? ilk : await medyaIsiBekle(ilk.task_id, (st) => {
          const y = Number(st.percent) || 0;
          if (y < enCok - 30 && evre < adim.evreler.length - 1) { evre += 1; enCok = 0; }
          enCok = Math.max(enCok, y);
          const sira = biten + evre;
          Object.assign(medyaIsi, {
            evre: evreler[sira],
            yuzde: Math.min(99, Math.round((sira * 100 + enCok) / evreler.length)),
            kalan: sira === evreler.length - 1 && st.eta_sec > 0 ? st.eta_sec : null,
          });
          medyaIsYaz();
        });
        biten += adim.evreler.length;
      }
      appendLog(`${gunluk} bitti: ${veri.filename || veri.url}`, 'success');
      return veri;
    } catch (hata) {
      appendLog(`Hata: ${gunluk} yapılamadı: ${hata.message}`, 'error');
      throw hata;
    } finally {
      medyaIsi = null;
      medyaIsYaz();
    }
  }

  // Ham hata yalnız günlüğe gider; ekranda ne yapılacağı yazar
  const MEDYA_HATALARI = [
    [/kartı meşgul|gpu meşgul/i, 'Ekran kartı meşgul. Süren üretim bitince yeniden deneyin.'],
    [/ffmpeg bulunamad/i, "FFmpeg bulunamadı. Kurduktan sonra VideoTurko'yu yeniden açın."],
    [/rife.*bulunamad/i, 'RIFE kurulu değil. Ara kareler için başka bir yöntem seçin.'],
    [/real-esrgan.*bulunamad/i, 'Büyütme modeli (Real-ESRGAN) kurulu değil. "Ayrıntıyı yeniden çizerek büyüt" seçeneğini kapatıp yeniden deneyin.'],
    [/ses ortamı/i, 'Ses modeli kurulu değil, seslendirme yapılamaz.'],
    [/zaman aşım/i, 'Bir saatte bitmediği için durduruldu. Daha hızlı bir yöntem seçin.'],
    [/dosyası bulunamad/i, 'Dosya yerinde değil, silinmiş olabilir. Galeriyi yenileyip videoyu yeniden seçin.'],
    [/failed to fetch|networkerror/i, 'Sunucuya ulaşılamıyor. İş sürüyorsa sonuç galeride görünür.'],
  ];

  function medyaHataMetni(hata) {
    const eslesen = MEDYA_HATALARI.find(([kalip]) => kalip.test(hata.message));
    return eslesen ? eslesen[1] : 'Video değişmedi. Yeniden deneyin; yinelenirse günlüğe bakın.';
  }

  // =========================================================================
  // 24a.3 SONUÇ
  // =========================================================================
  // Aslı durur; sonuç, kaynağın açık olduğu yerde onun yerine görünür
  function medyaSonucuVer(kaynak, veri, { oynat = false, ek = '' } = {}) {
    if (kaynak.hedef === 'galeri') {
      galeridenGoster(veri.url, { oynat });
      return;
    }
    const yol = veri.output_path || veri.url;
    const dosya = uretimDosyaAdi({ ad: kaynak.ad }, ek, 'mp4');
    if (kaynak.hedef === 'film') {
      filmIslemSonucu(kaynak.film, { url: veri.url, path: yol, dosya });
      fetchRuns();
      return;
    }
    const birlesik = kaynak.hedef === 'stitched';
    const v = birlesik ? el.stitchedVideoPlayer : el.activeVideoPlayer;
    if (!v) return;
    v.dataset.videoPath = yol;
    if (veri.fps) v.dataset.fps = veri.fps;
    if (birlesik) {
      if (el.downloadStitchedBtn) { el.downloadStitchedBtn.href = veri.url; el.downloadStitchedBtn.download = dosya; }
      montajFilmiIslendi(kaynak, { url: veri.url, path: yol, dosya });
    } else {
      Object.assign(state, { lastLoadedMp4Url: veri.url, lastLoadedVideoPath: yol, lastLoadedJobId: null });
      const goster = (d, acik) => { if (d) d.style.display = acik ? 'inline-flex' : 'none'; };
      if (el.downloadMp4Btn) { el.downloadMp4Btn.href = veri.url; el.downloadMp4Btn.download = dosya; }
      goster(el.downloadMp4Btn, true);
      goster(el.btnConvertToMp4, false);
      goster(el.downloadVideoBtn, false);
    }
    v.src = veri.url;
    v.load();
    if (oynat) v.play().catch(() => {});
    fetchRuns();
  }

  // Pencere kapalıyken biten iş: sekme arkadaysa masaüstü bildirimi de çıkar
  function medyaHaberVer(baslik, kaynak) {
    sendDesktopNotification(baslik, 'Aslı duruyor.', 'success', kaynak.alan);
    if (kaynak.alan === vtAlan && !document.hidden) vtBildir('Aslı duruyor.', 'hazir', { baslik });
  }
