// VideoTurko Studio: 15.5c Montajın görüntüsü: havuzdaki video, şeridin baştan sona oynatılması, birleşik film

  // kaynak: 'havuz' (tek video) | 'serit' (klipler sırayla)
  const montajIzle = { kaynak: '', run: null, klip: null, bekleyen: 0 };
  const montajVideosu = () => document.getElementById('montajVideo');
  const montajFilmKipi = () => document.getElementById('montajSag').dataset.kip === 'film';
  // Şerit yeniden sıralanınca izlenen klip aynı kalır, sıra numarası değişir
  const montajIzlenenSira = () => (montajIzle.kaynak === 'serit' ? state.storyboardClips.indexOf(montajIzle.klip) : -1);

  function montajHazirlikYaz(metin, yeniden) {
    const p = document.getElementById('montajHazirlik');
    p.hidden = !metin;
    p.innerHTML = metin ? `${yeniden ? '' : '<span class="doner"></span>'}<span>${vtKacis(metin)}</span>` : '';
  }

  function montajGoruntuyuBosalt() {
    const v = montajVideosu();
    v.pause();
    v.removeAttribute('src');
    v.load();
    Object.assign(montajIzle, { kaynak: '', run: null, klip: null });
    document.getElementById('montajGoruntu').dataset.durum = 'bos';
    vtMontaj.serit.imlec(null);
    montajHazirlikYaz('');
    montajBasligiYaz();
  }

  // Görüntüye bir video koyar; aynı video açıksa yalnız istenen ana gider
  function montajVideoyuAc(run, { oynat, an }) {
    const v = montajVideosu();
    const ayni = montajIzle.run && uretimAnahtari(montajIzle.run) === uretimAnahtari(run) && montajIzle.run.surum === run.surum && v.getAttribute('src');
    montajIzle.run = run;
    clearTimeout(montajIzle.bekleyen);
    document.getElementById('montajGoruntu').dataset.durum = 'hazir';
    const basla = () => {
      if (an || ayni) v.currentTime = an;
      if (oynat) v.play().catch(() => {}); else v.pause();
    };
    if (ayni) { basla(); return; }
    v.dataset.fps = Math.round(run.fps || 24);
    vtKapak(v, uretimKucukResmi(run));
    v.loop = false;
    const ac = (adres) => { v.src = adres; basla(); };
    const hazir = uretimOynarAdresi(run);
    if (hazir) { montajHazirlikYaz(''); ac(hazir); return; }
    v.pause();
    v.removeAttribute('src');
    v.load();
    montajIzle.bekleyen = setTimeout(() => {
      montajHazirlikYaz('Video hazırlanıyor');
      uretimOynat(run).then((adres) => {
        if (montajIzle.run !== run) return;
        montajHazirlikYaz('');
        ac(adres);
      }).catch((hata) => { if (montajIzle.run === run) montajHazirlikYaz(`Video açılamadı. ${hata.message}`, true); });
    }, oynat ? 0 : 350);
  }

  function montajKaynakAc(run, oynat = false) {
    if (!run) return;
    const v = montajVideosu();
    const acik = montajIzle.kaynak === 'havuz' && montajHavuz.acik === uretimAnahtari(run);
    if (acik && oynat && !v.paused) { v.pause(); return; }
    Object.assign(montajIzle, { kaynak: 'havuz', klip: null });
    montajHavuz.acik = uretimAnahtari(run);
    vtMontaj.secili = -1;
    vtMontaj.serit.imlec(null);
    montajKipSec('serit');
    montajVideoyuAc(run, { oynat, an: 0 });
    renderStoryboard();
    montajBasligiYaz();
  }

  function montajKlipAc(i, { oynat = null, an = 0 } = {}) {
    const klip = state.storyboardClips[i];
    if (!klip) return;
    const v = montajVideosu();
    const surer = oynat === null ? montajIzle.kaynak === 'serit' && !v.paused : oynat;
    Object.assign(montajIzle, { kaynak: 'serit', klip });
    montajHavuz.acik = '';
    vtMontaj.secili = i;
    montajKipSec('serit');
    montajVideoyuAc(montajRun(klip), { oynat: surer, an });
    renderStoryboard();
    vtMontaj.serit.imlec(montajOncesi(i) + an);
    montajBasligiYaz();
    const sonraki = state.storyboardClips[i + 1];
    if (sonraki) montajHazirla([sonraki]);
  }

  function montajOynatDurdur(i) {
    const v = montajVideosu();
    if (montajIzlenenSira() === i && v.getAttribute('src')) {
      if (v.paused) v.play().catch(() => {}); else v.pause();
    } else montajKlipAc(i, { oynat: true });
  }

  // Klibin bitmiş filmdeki başı; erimede klipler üst üste bindiği için şeritteki yerinden erken olur
  function montajFilmBasi(i) {
    const sahne = ((vtMontaj.film && (vtMontaj.film.rapor || {}).sahneler) || [])[i];
    return sahne && sahne.bas_sn !== undefined ? Number(sahne.bas_sn) : montajOncesi(i);
  }

  // Şerit filmden sonra değiştiyse ya da film kesildiyse zamanları tutmaz
  function montajFilmUyuyor() {
    const f = vtMontaj.film;
    return !!f && !vtMontaj.degisti && Math.abs((el.stitchedVideoPlayer.duration || f.sn || 0) - (f.sn || 0)) < 0.3;
  }

  // İyileştir ya da Düzenle sonucu, film kutusunda aslının yerini alır
  function montajFilmiIslendi(kaynak, sonuc) {
    if (vtMontaj.film && medyaAdresi(vtMontaj.film.path) === kaynak.adres) Object.assign(vtMontaj.film, sonuc);
  }

  function montajSerittenGit(sn) {
    const klipler = state.storyboardClips;
    let i = 0;
    let kalan = sn;
    while (i < klipler.length - 1 && kalan >= montajKlipSn(klipler[i])) { kalan -= montajKlipSn(klipler[i]); i += 1; }
    if (montajFilmKipi() && montajFilmUyuyor()) el.stitchedVideoPlayer.currentTime = montajFilmBasi(i) + kalan;
    else if (montajIzlenenSira() === i && montajVideosu().getAttribute('src')) montajVideosu().currentTime = kalan;
    else montajKlipAc(i, { an: kalan });
  }

  function montajImleciYaz() {
    if (montajFilmKipi()) { montajFilmImleciYaz(); return; }
    const i = montajIzlenenSira();
    vtMontaj.serit.imlec(i < 0 ? null : montajOncesi(i) + Math.min(montajVideosu().currentTime || 0, montajKlipSn(state.storyboardClips[i])));
  }

  // Film izlenirken şeritteki imleç, o an görünen klibin üstünde yürür
  function montajFilmImleciYaz() {
    const klipler = state.storyboardClips;
    if (!montajFilmUyuyor()) { vtMontaj.serit.imlec(null); return; }
    const sn = el.stitchedVideoPlayer.currentTime || 0;
    let i = klipler.length - 1;
    while (i > 0 && sn < montajFilmBasi(i)) i -= 1;
    vtMontaj.serit.imlec(montajOncesi(i) + Math.min(montajKlipSn(klipler[i]), Math.max(0, sn - montajFilmBasi(i))));
  }

  // ---- Şerit | Film -------------------------------------------------------------
  function montajKipSec(kip, { oynat = false } = {}) {
    const film = kip === 'film' && vtMontaj.film;
    document.getElementById('montajSag').dataset.kip = film ? 'film' : 'serit';
    document.getElementById('montajKip').hidden = !vtMontaj.film;
    document.querySelectorAll('#montajKip button').forEach(b => b.classList.toggle('active', b.dataset.kip === (film ? 'film' : 'serit')));
    const v = el.stitchedVideoPlayer;
    if (film) {
      montajVideosu().pause();
      if (v.dataset.videoPath !== film.path || !v.getAttribute('src')) {
        v.src = film.url;
        v.dataset.videoPath = film.path;
        v.dataset.fps = 24;
        el.downloadStitchedBtn.href = film.url;
        el.downloadStitchedBtn.download = film.dosya;
      }
      if (oynat) v.play().catch(() => {});
    } else if (v && !v.paused && vtAlan === 'montaj') v.pause();
    montajImleciYaz();
    montajBasligiYaz();
  }

  function montajBasligiYaz() {
    const p = document.getElementById('montajIzlenen');
    const kaynak = document.getElementById('btnMontajKaynakEkle');
    const film = montajFilmKipi();
    const { run } = montajIzle;
    const sira = montajIzlenenSira();
    const havuzda = !film && montajIzle.kaynak === 'havuz' && run;
    kaynak.hidden = !havuzda;
    if (film) p.textContent = vtMontaj.degisti ? 'Şerit bu filmden sonra değişti.' : '';
    else if (havuzda) p.textContent = uretimAdi(run);
    else p.textContent = sira >= 0 ? `${sira + 1}. klip: ${state.storyboardClips[sira].name}` : 'Görüntü';
    p.title = p.textContent;
    document.getElementById('montajCubuk').classList.toggle('oynatici-seritli', montajIzle.kaynak === 'serit');
  }

  function montajGoruntuKur() {
    const v = montajVideosu();
    vtOynatici(v, document.getElementById('montajCubuk'));
    [v, el.stitchedVideoPlayer].filter(Boolean).forEach((d) => {
      const yaz = () => { if (vtAlan === 'montaj') montajImleciYaz(); };
      const ilerle = () => { yaz(); if (!d.paused && !d.ended) requestAnimationFrame(ilerle); };
      d.addEventListener('play', ilerle);
      ['timeupdate', 'seeked'].forEach(olay => d.addEventListener(olay, yaz));
    });
    v.addEventListener('ended', () => {
      const sonraki = montajIzlenenSira() + 1;
      if (sonraki && state.storyboardClips[sonraki]) montajKlipAc(sonraki, { oynat: true });
    });
    v.addEventListener('error', () => { if (v.getAttribute('src')) montajHazirlikYaz('Video açılamadı. Dosya bozuk ya da silinmiş olabilir.', true); });
    document.querySelectorAll('#montajKip button').forEach(b => b.addEventListener('click', () => montajKipSec(b.dataset.kip)));
    document.getElementById('btnMontajKaynakEkle').addEventListener('click', () => {
      if (montajIzle.run) montajHavuzdanEkle(uretimAnahtari(montajIzle.run));
    });
    montajBasligiYaz();
  }
