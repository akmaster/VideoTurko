// VideoTurko Studio: 15.5b Montajın video havuzu: arama, süzme, sıralama, çoklu seçim

  const montajHavuz = { liste: [], cizilen: 0, imza: '', suzgec: '', acik: '', sonKutu: '' };

  function getFilteredPickerRuns() {
    const suzgec = el.sbPickerFilter ? el.sbPickerFilter.value : 'all';
    const sira = el.sbPickerSort ? el.sbPickerSort.value : 'newest';
    const seritte = new Set(state.storyboardClips.map(k => k.anahtar));
    const videolar = (state.allRuns || []).filter(r => !uretimFotoMu(r) && (r.video_url || r.mp4_url));
    const liste = uretimleriSuz(videolar, '', el.sbPickerSearch ? el.sbPickerSearch.value : '')
      .filter(r => (suzgec === 'pass' ? !uretimGecmedi(r) : (suzgec === 'in_timeline' ? seritte.has(uretimAnahtari(r)) : true)));
    if (sira === 'oldest') liste.reverse();                       // sunucu yeniden eskiye sıralar
    else if (sira === 'longest') liste.sort((a, b) => uretimSuresi(b) - uretimSuresi(a));
    return liste;
  }

  function montajOgesi(run) {
    const ad = uretimAdi(run);
    const anahtar = vtKacis(uretimAnahtari(run));
    const sn = uretimSuresi(run);
    const gun = vtTarih(run.timestamp);
    return `<li class="izgara-oge" data-anahtar="${anahtar}">
      <button type="button" class="izgara-gorsel" tabindex="-1" aria-label="${vtKacis([ad, sn ? montajSure(sn) : '', uretimGecmedi(run) ? 'denetimden geçmedi' : ''].filter(Boolean).join(', '))}">
        <img src="${vtKacis(uretimKucukResmi(run))}" alt="" loading="lazy" decoding="async" draggable="false">
        <span class="montaj-sira"></span>
        ${sn ? `<span class="izgara-sure">${montajSure(sn)}</span>` : ''}
      </button>
      <input type="checkbox" class="izgara-sec" tabindex="-1" aria-label="${vtKacis(`Seç: ${ad}`)}">
      <button type="button" class="dugme dugme-dar dugme-simge montaj-ekle" tabindex="-1" aria-label="Şeride ekle" title="Şeride ekle (Enter)">${ikon('ekle')}</button>
      <span class="satir-ad" title="${vtKacis(ad)}">${vtKacis(ad)}</span>
      <span class="satir-bilgi">${vtKacis(gun)}</span></li>`;
  }

  function montajHavuzDevam(kadar = montajHavuz.cizilen + GALERI_PARCA) {
    const son = Math.min(kadar, montajHavuz.liste.length);
    if (son <= montajHavuz.cizilen) return;
    el.sbPickerGrid.insertAdjacentHTML('beforeend', montajHavuz.liste.slice(montajHavuz.cizilen, son).map(montajOgesi).join(''));
    montajHavuz.cizilen = son;
    montajHavuzIsaretle();
  }

  function renderStoryboardPicker(runs) {
    if (Array.isArray(runs)) state.allRuns = runs;
    if (!el.sbPickerGrid || !vtMontaj.serit) return;
    montajYukle();
    const liste = getFilteredPickerRuns();
    const hepsi = (state.allRuns || []).filter(r => !uretimFotoMu(r)).length;
    montajHavuz.liste = liste;
    if (el.sbPickerCountLabel) el.sbPickerCountLabel.textContent = liste.length || '';
    const suzgec = [el.sbPickerSearch, el.sbPickerFilter, el.sbPickerSort].map(g => (g ? g.value : '')).join('|');
    const imza = JSON.stringify([suzgec, hepsi, vtGaleri.hata, liste.map(r => [uretimAnahtari(r), r.surum])]);
    if (imza === montajHavuz.imza) { montajHavuzIsaretle(); return; }

    const govde = document.getElementById('montajHavuzGovde');
    const ayni = suzgec === montajHavuz.suzgec;
    const kadar = ayni ? Math.max(GALERI_PARCA, montajHavuz.cizilen) : GALERI_PARCA;
    const kaydirma = ayni ? govde.scrollTop : 0;
    Object.assign(montajHavuz, { imza, suzgec, cizilen: 0 });
    el.sbPickerGrid.innerHTML = '';
    if (liste.length) montajHavuzDevam(kadar);
    else {
      const [baslik, metin] = vtGaleri.hata ? ['Videolar yüklenemedi. Yenileyin.', '']
        : (hepsi ? ['Aramaya uyan video yok.', ''] : ['Henüz video yok.', 'İlk videoyu Üret alanında üretin.']);
      el.sbPickerGrid.innerHTML = `<li class="bos"><strong>${baslik}</strong>${metin ? `<p>${metin}</p>` : ''}</li>`;
    }
    govde.scrollTop = kaydirma;
    montajHavuzIsaretle();
  }

  // Seçim kutuları, şeritteki sıra plakaları ve izlenen öğe: liste yeniden kurulmadan yazılır
  function montajHavuzIsaretle() {
    if (!el.sbPickerGrid) return;
    const siralar = new Map();
    state.storyboardClips.forEach((k, i) => siralar.set(k.anahtar, [...(siralar.get(k.anahtar) || []), i + 1]));
    const secilenler = state.sbPickerSelectedIds;
    let odakta = null;
    el.sbPickerGrid.querySelectorAll('.izgara-oge').forEach((oge) => {
      const a = oge.dataset.anahtar;
      const run = galeriRun(a);
      const sira = siralar.get(a) || [];
      const gecmedi = run && uretimGecmedi(run);
      const plaka = sira.length
        ? sira.slice(0, 3).map(n => vtPlaka(n, gecmedi ? 'hata' : 'hazir')).join('') + (sira.length > 3 ? vtPlaka(`+${sira.length - 3}`, 'hazir') : '')
        : (gecmedi ? '<span class="plaka plaka-genis" data-durum="hata" title="Denetimden geçmedi">Geçmedi</span>' : '');
      const yer = oge.querySelector('.montaj-sira');
      if (yer.dataset.imza !== `${sira}|${gecmedi}`) { yer.innerHTML = plaka; yer.dataset.imza = `${sira}|${gecmedi}`; }
      oge.querySelector('.izgara-sec').checked = secilenler.has(a);
      if (a === montajHavuz.acik) { oge.setAttribute('aria-current', 'true'); odakta = oge; } else oge.removeAttribute('aria-current');
      oge.querySelector('.izgara-gorsel').tabIndex = -1;
    });
    const ilk = odakta || el.sbPickerGrid.querySelector('.izgara-oge');
    if (ilk) ilk.querySelector('.izgara-gorsel').tabIndex = 0;
    updateSbBatchUI();
  }

  function updateSbBatchUI() {
    const n = state.sbPickerSelectedIds.size;
    if (el.sbSelectedCount) el.sbSelectedCount.textContent = n;
    const ayak = document.getElementById('montajSecim');
    if (ayak) ayak.hidden = !n;
  }

  function montajHavuzdanEkle(anahtar, yer) {
    const run = galeriRun(anahtar);
    if (run) addClipToStoryboard(buildClipFromRun(run), yer);
  }

  function montajSecilenleriEkle() {
    const secilen = state.sbPickerSelectedIds;
    // Listede görünen sırayla, süzgecin gizledikleri sonda eklenir
    const sirali = [...montajHavuz.liste.map(uretimAnahtari).filter(a => secilen.has(a)), ...[...secilen].filter(a => !montajHavuz.liste.some(r => uretimAnahtari(r) === a))];
    const klipler = sirali.map(galeriRun).filter(Boolean).map(buildClipFromRun);
    if (!klipler.length) return;
    state.storyboardClips.push(...klipler);
    secilen.clear();
    montajDegisti();
    montajHazirla(klipler);
    vtBildir(`${klipler.length} klip eklendi.`);
  }

  // Kutu tek öğeyi, Shift ile basılınca son basılandan buraya kadar olan aralığı seçer
  function montajKutuSec(anahtar, aralik) {
    const secilen = state.sbPickerSelectedIds;
    const ekle = !secilen.has(anahtar);
    const l = montajHavuz.liste.map(uretimAnahtari);
    const a = l.indexOf(montajHavuz.sonKutu);
    const b = l.indexOf(anahtar);
    const hedef = aralik && a >= 0 ? l.slice(Math.min(a, b), Math.max(a, b) + 1) : [anahtar];
    hedef.forEach(x => (ekle ? secilen.add(x) : secilen.delete(x)));
    montajHavuz.sonKutu = anahtar;
    montajHavuzIsaretle();
  }

  function montajHavuzTus(e) {
    const d = e.target.closest('.izgara-gorsel');
    if (!d || e.altKey || e.ctrlKey || e.metaKey) return;
    const oge = d.closest('.izgara-oge');
    const yon = { ArrowRight: 'sag', ArrowLeft: 'sol', ArrowDown: 'alt', ArrowUp: 'ust' }[e.key];
    if (yon) {
      let dugmeler = [...el.sbPickerGrid.querySelectorAll('.izgara-gorsel')];
      const i = dugmeler.indexOf(d);
      if (i > dugmeler.length - 8) { montajHavuzDevam(); dugmeler = [...el.sbPickerGrid.querySelectorAll('.izgara-gorsel')]; }
      const hedef = galeriKomsu(dugmeler, i, yon);
      if (hedef) {
        montajKaynakAc(galeriRun(hedef.closest('.izgara-oge').dataset.anahtar));
        hedef.focus({ preventScroll: true });
        hedef.closest('.izgara-oge').scrollIntoView({ block: 'nearest' });
      }
    } else if (e.key === 'Enter') montajHavuzdanEkle(oge.dataset.anahtar);
    else if (e.key === ' ') montajKaynakAc(galeriRun(oge.dataset.anahtar), true);
    else return;
    e.preventDefault();
  }

  function montajHavuzKur() {
    const izgara = el.sbPickerGrid;
    izgara.addEventListener('click', (e) => {
      const oge = e.target.closest('.izgara-oge');
      if (!oge) return;
      if (e.target.closest('.izgara-sec')) montajKutuSec(oge.dataset.anahtar, e.shiftKey);
      else if (e.target.closest('.montaj-ekle')) montajHavuzdanEkle(oge.dataset.anahtar);
      else if (e.ctrlKey || e.metaKey || e.shiftKey) montajKutuSec(oge.dataset.anahtar, e.shiftKey);
      else montajKaynakAc(galeriRun(oge.dataset.anahtar), true);
    });
    izgara.addEventListener('dblclick', (e) => {
      const oge = e.target.closest('.izgara-gorsel') && e.target.closest('.izgara-oge');
      if (oge) montajHavuzdanEkle(oge.dataset.anahtar);
    });
    izgara.addEventListener('keydown', montajHavuzTus);
    kareGezdir(izgara);

    const degisince = (d, olay) => { if (d) d.addEventListener(olay, () => renderStoryboardPicker()); };
    degisince(el.sbPickerSearch, 'input');
    degisince(el.sbPickerFilter, 'change');
    degisince(el.sbPickerSort, 'change');
    const tikla = (d, is) => { if (d) d.addEventListener('click', is); };
    tikla(el.btnRefreshPicker, async () => { el.btnRefreshPicker.disabled = true; await fetchRuns(); el.btnRefreshPicker.disabled = false; });
    tikla(el.btnSelectAllVisiblePicker, () => { montajHavuz.liste.forEach(r => state.sbPickerSelectedIds.add(uretimAnahtari(r))); montajHavuzIsaretle(); });
    tikla(el.btnClearPickerSelection, () => { state.sbPickerSelectedIds.clear(); montajHavuzIsaretle(); });
    tikla(el.btnAddSelectedToSb, montajSecilenleriEkle);
    const govde = document.getElementById('montajHavuzGovde');
    const surer = () => {
      if (vtAlan === 'montaj' && montajHavuz.cizilen < montajHavuz.liste.length && izgara.getBoundingClientRect().bottom < innerHeight + 800) montajHavuzDevam();
    };
    govde.addEventListener('scroll', surer, { passive: true });
    document.addEventListener('scroll', surer, { passive: true });
  }
