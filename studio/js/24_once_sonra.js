// VideoTurko Studio: 24d. Önce ve sonra: iki video üst üste, eş zamanlı oynar; çizginin solunda önceki hâl görünür
// const k = onceSonraKur(kap, sonra, once);  k.ac(sonucAdresi, fps);  k.kapat();   Çizgi sürüklenir ya da ok tuşlarıyla gider.

  function onceSonraKur(kap, sonra, once) {
    const cizgi = kap.querySelector('.once-sonra');
    const adlar = [...kap.querySelectorAll('.once-sonra-ad')];
    let acik = false;

    function yaz(yuzde) {
      const y = Math.min(100, Math.max(0, yuzde));
      kap.style.setProperty('--cizgi', `${y}%`);
      cizgi.setAttribute('aria-valuenow', String(Math.round(y)));
      cizgi.setAttribute('aria-valuetext', y <= 0 ? 'Yalnız sonra' : (y >= 100 ? 'Yalnız önce' : `Solda önce, sağda sonra, %${Math.round(y)}`));
      adlar[0].style.opacity = y < 12 ? 0 : 1;
      adlar[1].style.opacity = y > 88 ? 0 : 1;
      cizgi.dataset.yer = String(y);
    }

    // Küçük kaymada hız biraz değişir, büyük kaymada önceki video sonrakinin anına atlar
    function esle() {
      if (!acik) return;
      const fark = sonra.currentTime - once.currentTime;
      if (sonra.paused || Math.abs(fark) > 0.12) once.currentTime = Math.min(sonra.currentTime, once.duration || sonra.currentTime);
      once.playbackRate = sonra.playbackRate * (sonra.paused || Math.abs(fark) < 0.02 ? 1 : (fark > 0 ? 1.08 : 0.92));
    }

    // Kutu videonun oranını alır (11_iyilestir_ai.css): çizgi ve adlar görüntünün dışına taşmaz
    sonra.addEventListener('loadedmetadata', () => {
      if (sonra.videoWidth) kap.style.setProperty('--oran', String(sonra.videoWidth / sonra.videoHeight));
    });
    sonra.addEventListener('play', () => { if (acik) { esle(); once.play().catch(() => {}); } });
    sonra.addEventListener('pause', () => { if (acik) { once.pause(); esle(); } });
    ['seeking', 'seeked', 'timeupdate', 'ratechange'].forEach(olay => sonra.addEventListener(olay, esle));

    cizgi.addEventListener('pointerdown', (e) => {
      if (e.button) return;
      const r = cizgi.parentElement.getBoundingClientRect();
      const surukle = (o) => yaz((100 * (o.clientX - r.left)) / r.width);
      const birak = () => {
        cizgi.removeEventListener('pointermove', surukle);
        cizgi.removeEventListener('pointerup', birak);
        cizgi.removeEventListener('pointercancel', birak);
      };
      cizgi.setPointerCapture(e.pointerId);
      cizgi.addEventListener('pointermove', surukle);
      cizgi.addEventListener('pointerup', birak);
      cizgi.addEventListener('pointercancel', birak);
    });
    cizgi.addEventListener('keydown', (e) => {
      const y = Number(cizgi.dataset.yer);
      const adim = e.shiftKey ? 20 : 4;
      const hedef = { ArrowLeft: y - adim, ArrowDown: y - adim, ArrowRight: y + adim, ArrowUp: y + adim, Home: 0, End: 100 }[e.key];
      if (hedef === undefined) return;
      e.preventDefault();
      e.stopPropagation();
      yaz(hedef);
    });

    function goster(var_) {
      acik = var_;
      [once, cizgi, ...adlar].forEach(x => { x.hidden = !var_; });
    }

    return {
      // Görünen video sonuca geçer; o anki kare ve oynatma sürer
      ac(adres, fps) {
        const an = sonra.currentTime || 0;
        const surer = !sonra.paused;
        once.src = sonra.currentSrc;
        sonra.dataset.fps = fps;
        sonra.addEventListener('loadedmetadata', () => {
          sonra.currentTime = Math.min(an, sonra.duration || an);
          if (surer) sonra.play().catch(() => {});
        }, { once: true });
        sonra.src = adres;
        yaz(50);
        goster(true);
      },
      kapat() {
        goster(false);
        once.pause();
        once.removeAttribute('src');
        once.load();
      },
    };
  }
