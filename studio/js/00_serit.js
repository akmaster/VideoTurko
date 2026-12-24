// VideoTurko Studio: 0d. Film şeridi
// Film, mini dizi ve montaj aynı şeridi kullanır. Kap: <div class="serit" id="..." aria-label="Film şeridi"></div>
//
// const serit = vtSerit(kap, {
//   sec(i) {},                      klibe basılınca
//   git(sn) {},                     cetvelde sürükleyince
// });
// serit.yaz([{ no: 1, ad: 'Rıhtım', sn: 8.7, durum: 'hazir', gorsel: '/api/video_thumb?path=...', gecis: 'zincir', oran: 0.4 }], 2);
// serit.imlec(12.4);                oynatma imleci (saniye); null gizler

  const VT_GECIS_ADI = { acilis: 'Açılış', zincir: 'Zincir', kesme: 'Kesme', erime: 'Erime' };
  const VT_GECIS_IPUCU = {
    zincir: 'Zincir: sahne, öncekinin son karesinden devam eder.',
    kesme: 'Kesme: sahne yeni bir görüntüyle doğrudan başlar.',
    erime: 'Erime: önceki sahne silinirken yeni sahne belirir.',
  };

  function vtSerit(kap, { sec, git } = {}) {
    if (!kap || typeof kap.querySelector !== 'function') return { yaz() {}, imlec() {} };
    const KLIP_EN_AZ = 44;
    const FPS = 24;
    let klipler = [];
    let toplam = 0;
    let suruyor = false;

    kap.innerHTML = `
      <div class="serit-ic">
        <div class="serit-cetvel"><input type="range" class="oynatici-iz" min="0" max="1" step="1" value="0" aria-label="Filmde zaman"></div>
        <ol class="serit-klipler"></ol>
        <span class="serit-imlec" hidden></span>
      </div>`;
    const ic = kap.querySelector('.serit-ic');
    const cetvel = kap.querySelector('.serit-cetvel');
    const iz = kap.querySelector('.oynatici-iz');
    const liste = kap.querySelector('.serit-klipler');
    const imlecCizgi = kap.querySelector('.serit-imlec');

    // Saniye çentikleri: sığıyorsa her saniye, sığmıyorsa 5 ya da 10 saniyede bir; sayılar en az 56 px aralıkla
    function cetveliYaz() {
      cetvel.querySelectorAll('.serit-sn').forEach(x => x.remove());
      if (!toplam || ic.clientWidth <= 32) return;   // gizliyken genişlik 0: ölçek eksi çıkar, döngü bitmez
      const pxSn = (ic.clientWidth - 32) / toplam;
      const adim = [1, 5, 10, 30].find(a => a * pxSn >= 7) || 60;
      const etiket = [2, 5, 10, 15, 30, 60, 120].find(a => a >= adim && a * pxSn >= 56) || 300;
      iz.style.setProperty('--sn', `${(100 * adim) / toplam}%`);
      for (let s = etiket; s * pxSn < toplam * pxSn - 24; s += etiket) {
        const x = document.createElement('span');
        x.className = 'serit-sn';
        x.style.setProperty('--yer', `${(100 * s) / toplam}%`);
        x.textContent = vtSayac(s);
        cetvel.appendChild(x);
      }
    }

    function klipHtml(k, i) {
      const gecis = i > 0 && VT_GECIS_IPUCU[k.gecis]
        ? `<span class="klip-gecis" title="${VT_GECIS_IPUCU[k.gecis]}">${ikon(`gecis-${k.gecis}`)}</span>` : '';
      return `<li class="klip-yer">${gecis}
        <button type="button" class="klip" data-sira="${i}">
          <span class="klip-gorsel"></span>
          <span class="klip-ad"><span data-plaka></span><span>${vtKacis(k.ad || '')}</span><span class="sayi">${vtSayi(k.sn)}</span></span>
          <span class="ilerleme" hidden><span></span></span>
        </button></li>`;
    }

    // Aynı klipler için yalnız durum, görsel ve seçim güncellenir: odak ve kaydırma yerinde kalır
    function yaz(yeni, secili = -1) {
      const imza = (l) => JSON.stringify(l.map(k => [k.no, k.ad, k.sn, k.gecis]));
      const ayni = imza(yeni) === imza(klipler);
      klipler = yeni;
      if (!ayni) {
        toplam = klipler.reduce((t, k) => t + (Number(k.sn) || 0), 0);
        const enKisa = Math.min(...klipler.map(k => Number(k.sn) || 1));
        ic.style.setProperty('--en-az', klipler.length ? `${Math.ceil((toplam / enKisa) * KLIP_EN_AZ) + 32}px` : '0px');
        iz.max = Math.max(1, Math.round(toplam * FPS));
        liste.innerHTML = klipler.map(klipHtml).join('');
        cetveliYaz();
      }
      [...liste.children].forEach((li, i) => {
        const k = klipler[i];
        const d = li.querySelector('.klip');
        li.style.setProperty('--sn', k.sn);
        const plaka = vtPlaka(k.no, k.durum);
        const yer = li.querySelector('[data-plaka]');
        if (yer.dataset.durum !== k.durum) { yer.innerHTML = plaka; yer.dataset.durum = k.durum; }
        const gorsel = li.querySelector('.klip-gorsel');
        const url = k.gorsel ? `url("${String(k.gorsel).replace(/"/g, '%22')}")` : '';
        if (gorsel.dataset.url !== url) { gorsel.style.backgroundImage = url; gorsel.dataset.url = url; }
        const cizgi = li.querySelector('.ilerleme');
        cizgi.hidden = k.durum !== 'cekiliyor' || !(k.oran > 0);
        cizgi.style.setProperty('--dolu', `${Math.round(100 * (k.oran || 0))}%`);
        if (i === secili) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current');
        d.title = `${VT_GECIS_ADI[k.gecis] ? `${VT_GECIS_ADI[k.gecis]}, ` : ''}${vtSayi(k.sn)} sn`;
      });
    }

    function imlec(sn) {
      const var_ = sn !== null && sn !== undefined && toplam > 0;
      imlecCizgi.hidden = !var_;
      iz.disabled = !var_;
      if (!var_) return;
      const kare = Math.min(iz.max, Math.max(0, Math.round(sn * FPS)));      // çizgi ile sap aynı karede durur
      ic.style.setProperty('--oran', (kare / iz.max).toFixed(5));
      if (!suruyor) iz.value = kare;
      iz.setAttribute('aria-valuetext', vtZaman(Math.min(sn, toplam), FPS));
    }

    liste.addEventListener('click', (e) => {
      const d = e.target.closest('.klip');
      if (d && sec) sec(Number(d.dataset.sira));
    });
    liste.addEventListener('keydown', (e) => {
      const adim = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      const d = adim && e.target.closest('.klip');
      if (!d) return;
      const hepsi = [...liste.querySelectorAll('.klip')];
      const hedef = hepsi[hepsi.indexOf(d) + adim];
      if (!hedef) return;
      e.preventDefault();
      e.stopPropagation();        // oynatıcının ok tuşuyla kare gezmesi burada çalışmaz
      hedef.focus();
      if (sec) sec(Number(hedef.dataset.sira));
    });
    iz.addEventListener('input', () => {
      suruyor = true;
      const sn = iz.value / FPS;
      imlec(sn);
      if (git) git(sn);
    });
    iz.addEventListener('change', () => { suruyor = false; });
    if (typeof ResizeObserver !== 'undefined') new ResizeObserver(cetveliYaz).observe(kap);
    imlec(null);
    return { yaz, imlec };
  }
