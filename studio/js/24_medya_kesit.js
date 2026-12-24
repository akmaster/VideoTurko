// VideoTurko Studio: 24b. Kesme şeridi: videonun kareleri, başlangıç ve bitiş tutamakları, oynatma imleci
// const kesit = medyaKesit(kap, video, (aralik) => {...});  kesit.bas, kesit.son (saniye); video yalnız bu aralıkta oynar

  const KESIT_EN_KISA = 0.2;

  function medyaKesit(kap, video, degisti) {
    kap.innerHTML = `
      <canvas class="kesit-kareler" aria-hidden="true"></canvas>
      <span class="kesit-disi" data-yan="bas"></span>
      <span class="kesit-disi" data-yan="son"></span>
      <span class="kesit-imlec"></span>
      <button type="button" class="kesit-tutamak" data-uc="bas" role="slider" aria-label="Başlangıç"></button>
      <button type="button" class="kesit-tutamak" data-uc="son" role="slider" aria-label="Bitiş"></button>`;
    const kesit = { bas: 0, son: 0, ayarla, sifirla, kareleriCiz };
    const tutamaklar = [...kap.querySelectorAll('.kesit-tutamak')];
    const sure = () => (isFinite(video.duration) ? video.duration || 0 : 0);
    const kare = () => 1 / (parseInt(video.dataset.fps, 10) || 24);
    const yer = (sn) => `${(100 * Math.min(1, sn / (sure() || 1))).toFixed(3)}%`;

    function yaz() {
      kap.style.setProperty('--bas', yer(kesit.bas));
      kap.style.setProperty('--son', sure() ? yer(kesit.son) : '100%');
      tutamaklar.forEach((t) => {
        const sn = kesit[t.dataset.uc];
        t.setAttribute('aria-valuemin', '0');
        t.setAttribute('aria-valuemax', sure().toFixed(1));
        t.setAttribute('aria-valuenow', sn.toFixed(2));
        t.setAttribute('aria-valuetext', `${vtSayi(sn)} sn`);
        t.disabled = !sure();
      });
    }

    // Tutamak oynadıkça görüntü o kareye gider: nereden kesildiği görülür
    function ayarla(uc, sn, goster = true) {
      const enKisa = Math.min(KESIT_EN_KISA, sure());
      if (uc === 'bas') kesit.bas = Math.max(0, Math.min(sn, kesit.son - enKisa));
      else kesit.son = Math.min(sure(), Math.max(sn, kesit.bas + enKisa));
      if (goster) {
        video.pause();
        video.currentTime = uc === 'bas' ? kesit.bas : Math.max(kesit.bas, kesit.son - kare());
      }
      yaz();
      degisti(kesit);
    }

    function sifirla() {
      kesit.bas = 0;
      kesit.son = sure();
      yaz();
      degisti(kesit);
    }

    function imleciYaz() {
      kap.style.setProperty('--an', yer(video.currentTime || 0));
    }

    kap.addEventListener('pointerdown', (e) => {
      if (e.button || !sure()) return;
      const t = e.target.closest('.kesit-tutamak');
      const r = kap.getBoundingClientRect();
      const an = (x) => (Math.min(1, Math.max(0, (x - r.left) / r.width))) * sure();
      const kayma = t ? e.clientX - (r.left + (r.width * kesit[t.dataset.uc]) / sure()) : 0;
      const git = (x) => { if (t) ayarla(t.dataset.uc, an(x - kayma)); else video.currentTime = an(x); };
      const surukle = (o) => git(o.clientX);
      const birak = () => {
        kap.removeEventListener('pointermove', surukle);
        kap.removeEventListener('pointerup', birak);
        kap.removeEventListener('pointercancel', birak);
      };
      kap.setPointerCapture(e.pointerId);
      kap.addEventListener('pointermove', surukle);
      kap.addEventListener('pointerup', birak);
      kap.addEventListener('pointercancel', birak);
      if (t) t.focus(); else git(e.clientX);
      e.preventDefault();
    });

    // Ok tuşu bir kare, Shift ile bir saniye oynatır
    kap.addEventListener('keydown', (e) => {
      const t = e.target.closest('.kesit-tutamak');
      if (!t || e.altKey || e.ctrlKey || e.metaKey) return;
      const uc = t.dataset.uc;
      const adim = e.shiftKey ? 1 : kare();
      const hedef = {
        ArrowLeft: kesit[uc] - adim, ArrowDown: kesit[uc] - adim, ArrowRight: kesit[uc] + adim, ArrowUp: kesit[uc] + adim,
        Home: uc === 'bas' ? 0 : kesit.bas, End: uc === 'bas' ? kesit.son : sure(),
      }[e.key];
      if (hedef === undefined) return;
      e.preventDefault();
      e.stopPropagation();
      ayarla(uc, hedef);
    });

    // Yalnız seçili aralık oynar
    const araligiKoru = () => {
      imleciYaz();
      if (video.paused || video.seeking || !kesit.son) return;
      const t = video.currentTime;
      if (t < kesit.bas - 0.05) video.currentTime = kesit.bas;
      else if (t >= kesit.son - 0.01 && kesit.son < sure() - 0.01) {
        if (!video.loop) video.pause();
        video.currentTime = video.loop ? kesit.bas : kesit.son;
      }
    };
    const dongu = () => { araligiKoru(); if (!video.paused && !video.ended) requestAnimationFrame(dongu); };
    video.addEventListener('play', () => {
      const t = video.currentTime;
      if (t < kesit.bas - 0.05 || t >= kesit.son - kare()) video.currentTime = kesit.bas;
      dongu();
    });
    ['timeupdate', 'seeked', 'seeking'].forEach(olay => video.addEventListener(olay, imleciYaz));

    // Kareler gizli bir ikinci videodan çizilir; başka video açılınca eski çizim bırakılır
    let cizim = 0;
    async function kareleriCiz(adres) {
      const no = ++cizim;
      const tuval = kap.querySelector('canvas');
      const oran = window.devicePixelRatio || 1;
      tuval.width = Math.round(kap.clientWidth * oran);
      tuval.height = Math.round(kap.clientHeight * oran);
      const v = document.createElement('video');
      v.muted = true;
      v.preload = 'auto';
      const bekle = (olay) => new Promise((tamam, hata) => {
        v.addEventListener(olay, tamam, { once: true });
        v.addEventListener('error', hata, { once: true });
      });
      try {
        const acildi = bekle('loadeddata');
        v.src = adres;
        await acildi;
        const en = tuval.height * ((v.videoWidth / v.videoHeight) || 1.67);
        const sayi = Math.ceil(tuval.width / en);
        for (let i = 0; i < sayi && no === cizim; i++) {
          const gitti = bekle('seeked');
          v.currentTime = Math.min(v.duration - 0.05, ((i + 0.5) * en * v.duration) / tuval.width);
          await gitti;
          if (no === cizim) tuval.getContext('2d').drawImage(v, Math.round(i * en), 0, Math.ceil(en), tuval.height);
        }
      } catch (hata) {
        // Kare okunamazsa şerit düz kalır, kesme yine çalışır
      } finally {
        v.removeAttribute('src');
        v.load();
      }
    }

    yaz();
    return kesit;
  }
