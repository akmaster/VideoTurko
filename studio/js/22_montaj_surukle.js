// VideoTurko Studio: 15.5d Montajda sürükleme: klibi şeritte taşır, havuzdaki videoyu şeride bırakır
// Fare ve kalem için. Dokunmatikte liste kaydırılabilsin diye çalışmaz; orada düğmeler kullanılır.

  let montajSuruk = null;   // { x, y, klip: sıra|null, anahtar, resim, golge, yer }

  // Farenin altındaki yer: 0..n. Şeridin üstünde değilse -1
  function montajBirakYeri(x, y) {
    const alan = document.getElementById('montajAlt').getBoundingClientRect();
    if (y < alan.top || x < alan.left || x > alan.right) return -1;
    const klipler = [...el.storyboardTrack.querySelectorAll('.klip-yer')];
    const i = klipler.findIndex(k => { const r = k.getBoundingClientRect(); return x < r.left + r.width / 2; });
    return i < 0 ? klipler.length : i;
  }

  function montajBirakCizgisi(yer) {
    const ic = el.storyboardTrack.querySelector('.serit-ic');
    document.getElementById('montajBos').toggleAttribute('data-birak', yer >= 0);
    let cizgi = ic && ic.querySelector('.montaj-birak');
    if (yer < 0 || !state.storyboardClips.length) { if (cizgi) cizgi.remove(); return; }
    if (!cizgi) { cizgi = document.createElement('span'); cizgi.className = 'montaj-birak'; ic.appendChild(cizgi); }
    const klipler = [...ic.querySelectorAll('.klip-yer')];
    const kok = ic.getBoundingClientRect();
    const x = yer < klipler.length ? klipler[yer].getBoundingClientRect().left : klipler[klipler.length - 1].getBoundingClientRect().right;
    cizgi.style.setProperty('--x', `${Math.round(x - kok.left)}px`);
  }

  function montajGolgeKur(s) {
    const g = document.createElement('div');
    g.className = 'montaj-golge';
    g.innerHTML = '<img alt="">';
    g.firstChild.src = s.resim;
    document.body.appendChild(g);
    return g;
  }

  function montajSurukleBitir(birak) {
    const s = montajSuruk;
    montajSuruk = null;
    if (!s) return;
    document.documentElement.classList.remove('montaj-surukleniyor');
    montajBirakCizgisi(-1);
    if (!s.golge) return;
    s.golge.remove();
    // Bırakınca gelen tıklama öğeyi açmasın
    const yut = (e) => { e.stopPropagation(); e.preventDefault(); };
    document.addEventListener('click', yut, { capture: true, once: true });
    setTimeout(() => document.removeEventListener('click', yut, true), 0);
    if (!birak || s.yer < 0) return;
    if (s.klip === null) montajHavuzdanEkle(s.anahtar, s.yer);
    else {
      vtMontaj.secili = s.klip;
      montajTasi(s.klip, s.yer > s.klip ? s.yer - 1 : s.yer);
      if (montajVideosu().paused) montajKlipAc(vtMontaj.secili);
      montajOdakla(vtMontaj.secili);
    }
  }

  function montajSurukleKur() {
    const masa = document.getElementById('montajMasa');
    masa.addEventListener('dragstart', (e) => e.preventDefault());
    masa.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || e.pointerType === 'touch') return;
      const klip = e.target.closest('#storyboardTrack .klip');
      const oge = klip ? null : e.target.closest('#sbPickerGrid .izgara-gorsel');
      if (!klip && !oge) return;
      const sira = klip ? Number(klip.dataset.sira) : null;
      montajSuruk = {
        x: e.clientX, y: e.clientY, klip: sira, yer: -1, golge: null,
        anahtar: oge ? oge.closest('.izgara-oge').dataset.anahtar : '',
        resim: klip ? state.storyboardClips[sira].thumbUrl : oge.querySelector('img').src,
      };
    });
    document.addEventListener('pointermove', (e) => {
      const s = montajSuruk;
      if (!s) return;
      if (!(e.buttons & 1)) { montajSurukleBitir(false); return; }
      if (!s.golge) {
        if (Math.hypot(e.clientX - s.x, e.clientY - s.y) < 6) return;
        s.golge = montajGolgeKur(s);
        document.documentElement.classList.add('montaj-surukleniyor');
      }
      s.golge.style.transform = `translate(${e.clientX + 10}px, ${e.clientY + 10}px)`;
      s.yer = montajBirakYeri(e.clientX, e.clientY);
      montajBirakCizgisi(s.yer);
      const r = el.storyboardTrack.getBoundingClientRect();      // uzun şeritte kenara gelince kaydır
      if (s.yer >= 0 && e.clientX < r.left + 48) el.storyboardTrack.scrollLeft -= 16;
      else if (s.yer >= 0 && e.clientX > r.right - 48) el.storyboardTrack.scrollLeft += 16;
    });
    document.addEventListener('pointerup', () => montajSurukleBitir(true));
    document.addEventListener('pointercancel', () => montajSurukleBitir(false));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && montajSuruk && montajSuruk.golge) { e.stopPropagation(); montajSurukleBitir(false); }
    }, true);
  }
