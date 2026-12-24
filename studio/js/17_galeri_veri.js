// VideoTurko Studio: 13a. Galeri verisi
// Bir üretimin adı, bilgi satırı, araması ve tarayıcıda oynayan adresi. Galeri, montaj ve medya pencereleri kullanır.

  // =========================================================================
  // 13a.1 AD VE BİLGİ
  // =========================================================================
  const GALERI_KAYNAK = { montaj: 'Birleştirildi', iyilestirme: 'İyileştirildi', duzenleme: 'Düzenlendi', seslendirme: 'Seslendirildi' };

  // Sahne kimlikleri ("sahne_1") filmler arasında yinelenir; tekil olan runs/ altındaki yoldur
  const uretimAnahtari = (run) => run.anahtar || run.video_url || run.photo_url || run.id;
  const uretimFotoMu = (run) => run.tur === 'foto' || !!run.is_photo;
  const uretimAdi = (run) => run.ad || run.name || run.id || '';
  const uretimSuresi = (run) => (uretimFotoMu(run) ? 0 : run.duration_s || (run.frames ? run.frames / (run.fps || 24) : 0));
  const uretimGecmedi = (run) => run.gate_status === 'RED';

  function uretimOlcusu(run) {
    return run.width && run.height ? `${run.width}x${run.height}` : '';
  }

  // Kare sayısı yalnız modelin ürettiği videoda anlamlıdır: "8,7 sn (209 kare)"; birleştirilenlerde yalnız süre
  function uretimSureMetni(run) {
    const sn = uretimSuresi(run);
    if (!sn) return '';
    return ['uretim', 'film'].includes(run.kaynak || 'uretim') && run.tur !== 'film' && run.frames
      ? `${vtSayi(sn)} sn (${run.frames} kare)`
      : (sn < 60 ? `${vtSayi(sn)} sn` : vtKisaSure(sn));
  }

  // Kartın ikinci satırı: "14:05, 640x384", "14:05, 5 sahne", "14:05, 1920x1080, 60 fps"
  function uretimBilgisi(run) {
    const t = new Date(run.timestamp);
    const parca = [isNaN(t) ? '' : t.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })];
    const gorsel = (run.photo_urls || []).length;
    if (run.tur === 'film') parca.push(run.sahne_sayisi ? `${run.sahne_sayisi} sahne` : 'birleştirildi');
    else parca.push(uretimOlcusu(run));
    if (run.fps > 24) parca.push(`${Math.round(run.fps)} fps`);
    if (gorsel > 1) parca.push(`${gorsel} görsel`);
    return parca.filter(Boolean).join(', ');
  }

  const dosyaBoyu = (bayt) => (bayt >= 1e9 ? `${vtSayi(bayt / 1e9)} GB` : (bayt >= 1e6 ? `${vtSayi(bayt / 1e6, bayt < 1e7 ? 1 : 0)} MB` : `${Math.max(1, Math.round((bayt || 0) / 1000))} KB`));

  // İndirilen dosyanın adı: üretimin adından, dosya sisteminin kabul etmediği karakterler atılır
  function uretimDosyaAdi(run, ek, uzanti) {
    const ad = uretimAdi(run).replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 60).trim();
    return `${ad || 'video'}${ek ? ` ${ek}` : ''}.${uzanti}`;
  }

  function uretimKucukResmi(run) {
    if (run.thumb_url) return run.thumb_url;
    const yol = run.photo_url || run.video_url;
    return yol ? `/api/video_thumb?path=${encodeURIComponent(yol)}` : '';
  }

  // Gün başlığı: Bugün, Dün, 21 Aralık Pazartesi, 3 Mart 2025
  function uretimGunu(run) {
    const t = new Date(run.timestamp);
    if (isNaN(t)) return 'Tarihsiz';
    const gun = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const fark = Math.round((gun(new Date()) - gun(t)) / 86400000);
    if (fark === 0) return 'Bugün';
    if (fark === 1) return 'Dün';
    return t.getFullYear() === new Date().getFullYear()
      ? t.toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', weekday: 'long' })
      : t.toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' });
  }

  // =========================================================================
  // 13a.2 SÜZME VE ARAMA
  // =========================================================================
  // Büyük küçük harf ve Türkçe harf ayrımı yapmaz: "uzerinde" yazınca "üzerinde" bulunur
  function aramaMetni(metin) {
    return String(metin || '').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i');
  }

  const uretimMetinleri = new WeakMap();

  // Aranan her sözcük ad, istem, film, model ya da klasör adında geçmelidir
  function uretimUyuyor(run, sozcukler) {
    if (!sozcukler.length) return true;
    let metin = uretimMetinleri.get(run);
    if (metin === undefined) {
      metin = aramaMetni([run.ad, run.name, run.id, run.film_adi, run.sahne_adi, run.prompt, run.photo_model, GALERI_KAYNAK[run.kaynak]].join(' '));
      uretimMetinleri.set(run, metin);
    }
    return sozcukler.every(s => metin.includes(s));
  }

  function uretimleriSuz(runs, tur, arama) {
    const sozcukler = aramaMetni(arama).split(/\s+/).filter(Boolean);
    const turu = { video: r => !uretimFotoMu(r) && r.tur !== 'film', film: r => r.tur === 'film', foto: uretimFotoMu }[tur];
    return runs.filter(r => (!turu || turu(r)) && uretimUyuyor(r, sozcukler));
  }

  // =========================================================================
  // 13a.3 TARAYICIDA OYNAYAN ADRES
  // =========================================================================
  const uretimSurumlu = (adres, run) => (adres && run.surum && !adres.includes('?') ? `${adres}?v=${run.surum}` : adres);
  const uretimHazirlanan = new Map();   // anahtar + sürüm -> Promise<adres>

  // Hazırsa adres, değilse '' (motorun yazdığı AVI tarayıcıda oynamaz)
  function uretimOynarAdresi(run) {
    const mp4 = run.mp4_url || (/\.mp4(\?|$)/i.test(run.video_url || '') ? run.video_url : '');
    return mp4 ? uretimSurumlu(mp4, run) : '';
  }

  // AVI'nin yanına bir kez MP4 kopyası yazdırır. Aynı video için ikinci istek açılmaz.
  function uretimOynat(run) {
    const hazir = uretimOynarAdresi(run);
    if (hazir) return Promise.resolve(hazir);
    if (!run.video_url) return Promise.reject(new Error('Video dosyası yok.'));
    const anahtar = `${uretimAnahtari(run)}|${run.surum || ''}`;
    if (!uretimHazirlanan.has(anahtar)) {
      const is = run.tur === 'sahne'
        ? fetch(`/api/film/preview?path=${encodeURIComponent(run.video_url)}`)
        : fetch('/api/convert_to_mp4', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ video_path: run.video_url, fps: Math.round(run.fps || 24) }),
        });
      uretimHazirlanan.set(anahtar, is.then(async (res) => {
        const veri = await res.json().catch(() => ({}));
        const adres = veri.mp4_url || veri.video_url;
        if (!res.ok || !adres) throw new Error(veri.error || 'Video tarayıcı için hazırlanamadı.');
        run.mp4_url = adres.split('?')[0];
        run.has_mp4 = true;
        return uretimSurumlu(adres, run);
      }).catch((hata) => {
        uretimHazirlanan.delete(anahtar);
        throw hata;
      }));
    }
    return uretimHazirlanan.get(anahtar);
  }

  // Sunucunun verdiği adresten ("/media/runs/montaj/x.mp4?v=1") galeri anahtarı
  function adresinAnahtari(adres) {
    return decodeURIComponent(String(adres || '').split('?')[0]).replace(/^.*?\/media\/runs\//, '');
  }

  // =========================================================================
  // 13a.4 GİZLENEBİLEN ŞERİT
  // =========================================================================
  // vtSerit cetveli genişliği 0 olan kapta bitmeyen döngüye giriyor (00_serit.js cetveliYaz). Kap gizlenince şerit
  // boşaltılır, görününce geri yazılır. Bu gözlemci vtSerit'inkinden önce kurulduğu için ondan önce çalışır.
  function seritKur(kap, secenek) {
    let serit = null;
    let son = null;
    let an = null;
    let dolu = false;
    const uygula = () => {
      const gorunur = kap.offsetWidth > 32;
      if (gorunur === dolu || !serit) return;
      dolu = gorunur && !!son;
      serit.yaz(dolu ? son[0] : [], dolu ? son[1] : -1);
      serit.imlec(dolu ? an : null);
    };
    if (typeof ResizeObserver !== 'undefined') new ResizeObserver(uygula).observe(kap);
    serit = vtSerit(kap, secenek);
    return {
      yaz(klipler, secili = -1) {
        son = klipler.length ? [klipler, secili] : null;
        dolu = !!son && kap.offsetWidth > 32;
        serit.yaz(dolu ? klipler : [], secili);
      },
      imlec(sn) {
        an = sn;
        if (dolu || sn === null) serit.imlec(sn);
      },
    };
  }

  // =========================================================================
  // 13a.5 GÖRSELİN ÜSTÜNDE GEZİNME
  // =========================================================================
  // Fare görselin üstünde sağa gittikçe videonun ilerisi görünür. Kareler 12 kare sayfasından gelir; sayfası olmayan
  // (birleştirilmiş, düzenlenmiş) MP4'te videonun kendisi o ana sarılır.
  function kareGezdir(izgara) {
    izgara.addEventListener('pointermove', (e) => kareyiGezdir(izgara, e));
    izgara.addEventListener('pointerleave', () => gezinmeyiSil(izgara.querySelector('.izgara-kare')));
  }

  function gezinmeyiSil(kare) {
    if (!kare) return;
    const v = kare.querySelector('video');
    if (v) { v.removeAttribute('src'); v.load(); }
    kare.remove();
  }

  function kareyiGezdir(izgara, e) {
    const gorsel = e.pointerType !== 'touch' && e.target.closest('.izgara-gorsel');
    const eski = izgara.querySelector('.izgara-kare');
    const run = gorsel && galeriRun(gorsel.closest('.izgara-oge').dataset.anahtar);
    const sayfa = run && run.pafta_url && run.frames;
    if (!run || uretimFotoMu(run) || !(sayfa || uretimOynarAdresi(run))) { gezinmeyiSil(eski); return; }
    let kare = eski;
    if (!kare || kare.parentNode !== gorsel) {
      gezinmeyiSil(eski);
      kare = document.createElement('span');
      kare.className = 'izgara-kare';
      kare.style.setProperty('--en', run.width || 5);
      kare.style.setProperty('--boy', run.height || 3);
      kare.innerHTML = sayfa ? '<span></span>' : '<video muted playsinline preload="auto"></video>';
      if (sayfa) {
        const resim = new Image();
        resim.onload = () => { kare.firstChild.style.backgroundImage = `url("${resim.src}")`; };
        resim.src = uretimSurumlu(run.pafta_url, run);
      } else {
        const v = kare.firstChild;
        v.muted = true;
        // Sarma bitmeden yenisi istenmez; fare durunca son istenen kare görünür
        const sar = () => { if (v.duration && Math.abs(v.currentTime - v.vtOran * v.duration) > 0.05) v.currentTime = v.vtOran * v.duration; };
        v.addEventListener('loadeddata', sar);
        v.addEventListener('seeked', () => { v.dataset.hazir = ''; sar(); });
        v.src = uretimOynarAdresi(run);
      }
      gorsel.appendChild(kare);
    }
    const k = gorsel.getBoundingClientRect();
    const oran = Math.min(0.999, Math.max(0, (e.clientX - k.left) / k.width));
    kare.style.setProperty('--oran', oran.toFixed(3));
    if (!sayfa) {
      const v = kare.firstChild;
      v.vtOran = oran;
      if (v.readyState > 1 && !v.seeking) v.currentTime = oran * v.duration;
      return;
    }
    const sayi = Math.min(12, Math.ceil(run.frames / Math.ceil(run.frames / 12)));
    const no = Math.floor(oran * sayi);
    kare.style.setProperty('--sutun', no % 4);
    kare.style.setProperty('--satir', Math.floor(no / 4));
  }
