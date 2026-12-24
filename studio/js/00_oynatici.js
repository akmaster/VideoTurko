// VideoTurko Studio: 0c. Oynatıcı çubuğu
// Kullanım: <video id="x" data-oynatici="cubuk"> + <div class="oynatici" id="cubuk"></div>
// Kare kare gezinme fps değerine göredir: video.dataset.fps (yoksa 24).

  function vtOynatici(video, cubuk) {
    if (!video || !cubuk || video.dataset.vtHazir) return;
    video.dataset.vtHazir = '1';
    video.controls = false;
    const d = (ad, simge, etiket, sinif = '') =>
      `<button type="button" class="dugme dugme-sessiz dugme-simge ${sinif}" data-is="${ad}" aria-label="${etiket}" title="${etiket}">${ikon(simge)}</button>`;
    cubuk.innerHTML = `
      ${d('oynat', 'oynat', 'Oynat')}
      ${d('geri', 'kare-geri', 'Bir kare geri')}
      ${d('ileri', 'kare-ileri', 'Bir kare ileri')}
      <span class="zaman-kodu"><span data-simdi>00:00:00:00</span> <span class="soluk" data-toplam></span></span>
      <input type="range" class="oynatici-iz" min="0" max="1" step="1" value="0" aria-label="Zaman">
      ${d('dongu', 'dongu', 'Döngü')}
      ${d('ses', 'ses', 'Sesi kapat')}
      ${d('tam', 'tam-ekran', 'Tam ekran')}`;
    const iz = cubuk.querySelector('.oynatici-iz');
    const simdi = cubuk.querySelector('[data-simdi]');
    const toplam = cubuk.querySelector('[data-toplam]');
    const dugme = (ad) => cubuk.querySelector(`[data-is="${ad}"]`);
    const fps = () => parseInt(video.dataset.fps, 10) || 24;
    const kareSayisi = () => Math.max(1, Math.round((video.duration || 0) * fps()));
    let suruyor = false;

    const degistir = (b, simge, etiket) => {
      b.innerHTML = ikon(simge);
      b.setAttribute('aria-label', etiket);
      b.title = etiket;
    };
    const yaz = () => {
      const sn = video.currentTime || 0;
      const kod = vtZaman(Math.min(sn, video.duration || sn), fps());
      simdi.textContent = kod;
      if (!suruyor) iz.value = Math.round(sn * fps());
      iz.setAttribute('aria-valuetext', kod);
    };
    const boyutla = () => {
      const var_ = isFinite(video.duration) && video.duration > 0;
      cubuk.toggleAttribute('data-bos', !var_);
      iz.max = kareSayisi();
      iz.style.setProperty('--sn', `${100 / Math.max(1, video.duration || 1)}%`);
      toplam.textContent = var_ ? vtZaman(video.duration, fps()) : '';
      cubuk.querySelectorAll('button, input').forEach(x => { x.disabled = !var_; });
      yaz();
    };
    const oynatDurdur = () => { if (video.paused) video.play().catch(() => {}); else video.pause(); };
    const kareGit = (n) => {
      video.pause();
      video.currentTime = Math.min(video.duration || 0, Math.max(0, (Math.round(video.currentTime * fps()) + n + 0.01) / fps()));
    };
    // timeupdate saniyede 4 kez gelir; imleç akıcı olsun diye oynarken her karede yazılır
    const dongu = () => { yaz(); if (!video.paused && !video.ended) requestAnimationFrame(dongu); };

    video.addEventListener('loadedmetadata', boyutla);
    video.addEventListener('durationchange', boyutla);
    video.addEventListener('emptied', boyutla);
    video.addEventListener('timeupdate', yaz);
    video.addEventListener('seeked', yaz);
    video.addEventListener('play', () => { degistir(dugme('oynat'), 'duraklat', 'Duraklat'); dongu(); });
    video.addEventListener('pause', () => degistir(dugme('oynat'), 'oynat', 'Oynat'));
    video.addEventListener('volumechange', () => degistir(dugme('ses'), video.muted ? 'sessiz' : 'ses', video.muted ? 'Sesi aç' : 'Sesi kapat'));
    video.addEventListener('click', oynatDurdur);

    iz.addEventListener('input', () => { suruyor = true; video.currentTime = iz.value / fps(); });
    iz.addEventListener('change', () => { suruyor = false; });
    dugme('oynat').addEventListener('click', oynatDurdur);
    dugme('geri').addEventListener('click', () => kareGit(-1));
    dugme('ileri').addEventListener('click', () => kareGit(1));
    dugme('ses').addEventListener('click', () => { video.muted = !video.muted; });
    dugme('dongu').addEventListener('click', () => { video.loop = !video.loop; dugme('dongu').setAttribute('aria-pressed', String(video.loop)); });
    dugme('dongu').setAttribute('aria-pressed', String(video.loop));
    dugme('tam').addEventListener('click', () => {
      const kap = video.closest('[data-tam-ekran]') || video;
      if (document.fullscreenElement) document.exitFullscreen(); else kap.requestFullscreen().catch(() => {});
    });

    // Klavye: görüntü alanında odak varken boşluk ve K oynatır, ok tuşları kare kare gezer, Home/End uçlara gider
    const kap = video.closest('.goruntu') || cubuk;
    kap.addEventListener('keydown', (e) => {
      if (!isFinite(video.duration) || !video.duration || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.target.closest('input:not([type="range"]), textarea, select, [contenteditable]')) return;
      const dugmede = e.target.closest('button, a, summary');
      const is = { k: oynatDurdur, K: oynatDurdur, ArrowLeft: () => kareGit(-1), ArrowRight: () => kareGit(1), Home: () => { video.currentTime = 0; }, End: () => { video.currentTime = video.duration; } }[e.key]
        || (e.key === ' ' && !dugmede ? oynatDurdur : null);
      if (!is) return;
      e.preventDefault();
      is();
    });
    boyutla();
  }

  function initOynaticilar(kok = document) {
    if (typeof kok.querySelectorAll !== 'function') return;
    kok.querySelectorAll('video[data-oynatici]').forEach(v => vtOynatici(v, document.getElementById(v.dataset.oynatici)));
  }
