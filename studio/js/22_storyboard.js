// VideoTurko Studio: 15.5 Montaj: şeritteki klipler ve filmin birleştirilmesi
// Video havuzu 22_montaj_havuz.js, görüntü 22_montaj_goruntu.js, sürükleme 22_montaj_surukle.js dosyasındadır.
  // =========================================================================
  // 15.5 MONTAJ
  // =========================================================================
  const MONTAJ_ERIME_SN = 0.75;          // sunucunun erime süresi (scripts/film_birlestir.py)
  const MONTAJ_KAYIT = 'vt_montaj';
  const vtMontaj = { secili: -1, gecis: 'kesme', ses: true, serit: null, film: null, degisti: false, suruyor: false, yuklendi: false };

  // Birleştirmeye motorun yazdığı özgün dosya gider; oynatma için MP4 kopyası ayrıca hazırlanır
  function buildClipFromRun(run) {
    const url = run.video_url || run.mp4_url || '';
    return {
      id: run.id,
      anahtar: uretimAnahtari(run),
      name: uretimAdi(run),
      url,
      path: url.replace('/media/', ''),
      thumbUrl: uretimKucukResmi(run),
      paftaUrl: run.pafta_url || '',
      duration: uretimSuresi(run),
      frames: run.frames || null,
      run,
    };
  }

  const montajRun = (klip) => galeriRun(klip.anahtar) || klip.run;
  const montajKlipSn = (klip) => Number(klip.duration) || 1;
  const montajOncesi = (i) => state.storyboardClips.slice(0, i).reduce((t, k) => t + montajKlipSn(k), 0);
  const montajSure = (sn) => (sn < 60 ? `${vtSayi(sn)} sn` : vtKisaSure(sn));

  function montajToplam() {
    const n = state.storyboardClips.length;
    return Math.max(0, montajOncesi(n) - (vtMontaj.gecis === 'erime' ? Math.max(0, n - 1) * MONTAJ_ERIME_SN : 0));
  }

  // ---- Şerit ------------------------------------------------------------------
  function renderStoryboard() {
    const klipler = state.storyboardClips;
    const n = klipler.length;
    vtMontaj.secili = n ? Math.min(Math.max(vtMontaj.secili, -1), n - 1) : -1;
    if (!el.storyboardTrack || !vtMontaj.serit) return;

    el.storyboardTrack.hidden = !n;
    document.getElementById('montajBos').hidden = n > 0;
    vtMontaj.serit.yaz(klipler.map((k, i) => ({
      no: i + 1, ad: k.name, sn: montajKlipSn(k), durum: uretimGecmedi(montajRun(k)) ? 'hata' : 'hazir', gorsel: k.thumbUrl, gecis: vtMontaj.gecis,
    })), vtMontaj.secili);
    el.storyboardTrack.querySelectorAll('.klip').forEach(b => { b.setAttribute('aria-keyshortcuts', 'Shift+ArrowLeft Shift+ArrowRight Delete'); });

    el.sbTotalDuration.textContent = n ? `${n} klip, ${montajSure(montajToplam())}` : 'Şerit';
    document.querySelectorAll('#montajKlipIslem button').forEach(b => {
      const i = vtMontaj.secili;
      b.disabled = i < 0 || (b.dataset.klip === 'one' && i === 0) || (b.dataset.klip === 'geri' && i === n - 1);
    });
    el.btnReverseStoryboard.disabled = n < 2;
    el.btnClearStoryboard.disabled = !n;
    montajDugmeyiYaz();
    montajHavuzIsaretle();
    montajKaydet();
  }

  function montajDugmeyiYaz() {
    const b = el.btnStitchFilm;
    const n = state.storyboardClips.length;
    b.disabled = vtMontaj.suruyor || n < 2;
    b.innerHTML = vtMontaj.suruyor ? '<span class="doner"></span>Birleştiriliyor' : 'Filmi birleştir';
    if (vtMontaj.suruyor) return;
    const not = n === 1 ? 'Birleştirmek için en az 2 klip ekleyin.'
      : (n > 1 && vtMontaj.gecis === 'erime' ? `Önceki sahne silinirken yeni sahne belirir. Film her erimede ${vtSayi(MONTAJ_ERIME_SN, 2)} sn kısalır.` : '');
    montajNotYaz(vtMontaj.film && !vtMontaj.degisti ? vtMontaj.film.not : not);
  }

  function montajNotYaz(metin) {
    document.getElementById('montajNot').textContent = metin || '';
    document.getElementById('btnMontajRapor').hidden = !(vtMontaj.film && !vtMontaj.degisti && vtMontaj.film.rapor);
  }

  // Şerit değişince eldeki film eski sırayla kalır
  function montajDegisti(secili = vtMontaj.secili) {
    vtMontaj.degisti = true;
    vtMontaj.secili = secili;
    renderStoryboard();
    montajBasligiYaz();
  }

  function montajOdakla(i) {
    const d = el.storyboardTrack.querySelector(`.klip[data-sira="${i}"]`);
    if (d) { d.focus({ preventScroll: true }); d.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
  }

  function addClipToStoryboard(klip, yer = state.storyboardClips.length) {
    state.storyboardClips.splice(yer, 0, klip);
    montajDegisti(yer <= vtMontaj.secili ? vtMontaj.secili + 1 : vtMontaj.secili);
    montajHazirla([klip]);
    appendLog(`[Montaj] Klip eklendi: ${klip.name}`, 'info');
  }

  // Klipler sırayla tarayıcı için hazırlanır; şerit baştan sona beklemeden oynasın
  let montajSirasi = Promise.resolve();
  function montajHazirla(klipler) {
    klipler.forEach(k => { montajSirasi = montajSirasi.then(() => uretimOynat(montajRun(k))).catch(() => {}); });
  }

  function montajTasi(i, hedef) {
    const l = state.storyboardClips;
    if (i < 0 || hedef < 0 || hedef >= l.length || i === hedef) return;
    const [k] = l.splice(i, 1);
    l.splice(hedef, 0, k);
    const s = vtMontaj.secili;
    montajDegisti(s === i ? hedef : (s > i && s <= hedef ? s - 1 : (s < i && s >= hedef ? s + 1 : s)));
  }

  function montajKlipIslemi(is) {
    const i = vtMontaj.secili;
    const klip = state.storyboardClips[i];
    if (!klip) return;
    if (is === 'one') montajTasi(i, i - 1);
    else if (is === 'geri') montajTasi(i, i + 1);
    else if (is === 'cogalt') {
      state.storyboardClips.splice(i + 1, 0, { ...klip });
      montajDegisti(i + 1);
    } else {
      montajGeriAlinir(`${i + 1}. klip şeritten çıkarıldı.`, () => { state.storyboardClips.splice(i, 1); montajDegisti(Math.min(i, state.storyboardClips.length - 1)); });
      if (vtMontaj.secili >= 0) montajKlipAc(vtMontaj.secili); else montajGoruntuyuBosalt();
    }
  }

  // Onay sorulmaz: videolar galeride durur, bildirimdeki düğme eski şeridi geri getirir
  function montajGeriAlinir(metin, is) {
    const once = [...state.storyboardClips];
    const secili = vtMontaj.secili;
    is();
    vtBildir(metin, 'bilgi', { eylem: { metin: 'Geri al', calistir: () => { state.storyboardClips = once; montajDegisti(secili); if (secili >= 0) montajKlipAc(secili); } } });
  }

  // ---- Kalıcılık: sayfa yenilenince şerit yerinde kalır --------------------------
  function montajKaydet() {
    if (!vtMontaj.yuklendi) return;
    try {
      localStorage.setItem(MONTAJ_KAYIT, JSON.stringify({ klipler: state.storyboardClips.map(k => k.anahtar), gecis: vtMontaj.gecis, ses: vtMontaj.ses }));
    } catch (e) { /* depolama kapalı: şerit yalnız bu oturumda kalır */ }
  }

  function montajYukle() {
    if (vtMontaj.yuklendi || !(state.allRuns || []).length) return;
    vtMontaj.yuklendi = true;
    let kayit = null;
    try { kayit = JSON.parse(localStorage.getItem(MONTAJ_KAYIT) || 'null'); } catch (e) { kayit = null; }
    if (!kayit || state.storyboardClips.length) return;
    state.storyboardClips = (Array.isArray(kayit.klipler) ? kayit.klipler : []).map(galeriRun).filter(Boolean).map(buildClipFromRun);
    vtMontaj.ses = kayit.ses !== false;
    const ses = document.getElementById('montajSes');
    if (ses) ses.checked = vtMontaj.ses;
    montajGecisiSec(kayit.gecis === 'erime' ? 'erime' : 'kesme');
    vtMontaj.degisti = false;
  }

  function montajGecisiSec(gecis) {
    vtMontaj.gecis = gecis;
    document.querySelectorAll('#montajGecis button').forEach(b => b.classList.toggle('active', b.dataset.gecis === gecis));
    montajDegisti();
  }

  // ---- Birleştirme --------------------------------------------------------------
  async function montajBirlestir() {
    if (vtMontaj.suruyor || state.storyboardClips.length < 2) return;
    const klipler = [...state.storyboardClips];
    vtMontaj.suruyor = true;
    montajDugmeyiYaz();
    montajNotYaz('');
    vtDurum('montaj', { metin: 'Film birleştiriliyor', alan: 'montaj' });
    try {
      const res = await fetch('/api/stitch_clips', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clips: klipler.map(k => k.path || k.url), gecis: vtMontaj.gecis, ses_esitle: vtMontaj.ses }),
      });
      const veri = await res.json().catch(() => ({}));
      if (!res.ok || !veri.success) throw new Error(veri.error || 'Sunucu yanıt vermedi.');
      const ayni = klipler.length === state.storyboardClips.length && klipler.every((k, i) => k.anahtar === state.storyboardClips[i].anahtar);
      vtMontaj.film = { url: veri.url, path: veri.output_path || veri.url, dosya: veri.filename || 'film.mp4', rapor: veri.rapor, sn: (veri.rapor || {}).sure_sn, not: montajSonucMetni(veri.rapor || {}) };
      vtMontaj.degisti = !ayni;
      state.lastLoadedVideoPath = veri.output_path;
      state.lastLoadedMp4Url = veri.url;
      state.lastLoadedJobId = null;
      montajRaporuYaz(veri.rapor || {});
      montajKipSec('film', { oynat: vtAlan === 'montaj' });
      if (vtAlan !== 'montaj') vtBildir('Film hazır.', 'hazir', { eylem: { metin: 'Montajı aç', calistir: () => alanAc('montaj') } });
      appendLog(`[Montaj] Film hazır: ${vtMontaj.film.dosya}`, 'success');
      fetchRuns();
    } catch (hata) {
      appendLog(`[Hata] Montaj: ${hata.message}`, 'error');
      vtBildir(hata.message, 'dikkat', { baslik: 'Film birleştirilemedi.' });
    } finally {
      vtMontaj.suruyor = false;
      vtDurum('montaj', null);
      montajDugmeyiYaz();
    }
  }

  // "Film 39,3 sn. 2 sahnenin ses düzeyi düzeltildi. 3. sahne erime için çok kısa, kesme yapıldı."
  function montajSonucMetni(rapor) {
    const duzelen = (rapor.sahneler || []).filter(s => Math.abs(Number(s.kazanc_db) || 0) >= 0.1).length;
    const kisalar = (rapor.erimeler || []).filter(e => Number(e.sn) === 0).map(e => e.sahne);
    return [
      rapor.sure_sn ? `Film ${montajSure(rapor.sure_sn)}.` : 'Film hazır.',
      !vtMontaj.ses || !(rapor.sahneler || []).length ? '' : (duzelen ? `${duzelen} sahnenin ses düzeyi düzeltildi.` : 'Ses düzeyi zaten dengeli.'),
      kisalar.length ? `${kisalar.join(', ')}. sahne erime için çok kısa, kesme yapıldı.` : '',
    ].filter(Boolean).join(' ');
  }

  function montajRaporuYaz(rapor) {
    const lufs = (d) => (d === null || d === undefined ? '' : `${vtSayi(d)} LUFS`);
    const satirlar = (rapor.sahneler || []).map(s => `<tr><td>${vtPlaka(s.no, 'hazir')}</td><td>${lufs(s.once_lufs)}</td><td>${lufs(s.sonra_lufs)}</td><td>${vtKacis(s.not || '')}</td></tr>`).join('');
    document.getElementById('montajRapor').innerHTML = `<table><thead><tr><th>Sahne</th><th>Önce</th><th>Sonra</th><th></th></tr></thead><tbody>${satirlar}</tbody></table>
      ${rapor.film_lufs !== null && rapor.film_lufs !== undefined ? `<p>Filmin tamamı ${lufs(rapor.film_lufs)}</p>` : ''}${rapor.not ? `<p>${vtKacis(rapor.not)}</p>` : ''}`;
  }

  // Birleşik film kutusundaki "Üret alanında aç"
  function montajFilmiUretteAc() {
    const v = el.stitchedVideoPlayer;
    const adres = v && v.getAttribute('src');
    if (!adres) return;
    v.pause();
    loadRunToPlayer({ id: 'film', anahtar: adresinAnahtari(adres), ad: 'Film', video_url: v.dataset.videoPath ? `/media/${v.dataset.videoPath.replace(/\\/g, '/')}` : adres, mp4_url: adres, seed: null });
  }

  // ---- Kurulum --------------------------------------------------------------------
  function initStoryboard() {
    // Birim testlerin eksik sayfasında kurulmaz (toggleAttribute gerçek öğede her zaman vardır)
    if (!el.storyboardTrack || !el.storyboardTrack.toggleAttribute) return;
    vtMontaj.serit = seritKur(el.storyboardTrack, { sec: (i) => montajKlipAc(i), git: montajSerittenGit });
    // Shift ile ok klibi taşır; vtSerit'in seçim gezdiren dinleyicisinden önce yakalanır
    el.storyboardTrack.addEventListener('keydown', (e) => {
      const d = e.target.closest('.klip');
      const adim = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (!d || e.altKey || e.ctrlKey || e.metaKey) return;
      if (adim && e.shiftKey) {
        const i = Number(d.dataset.sira);
        vtMontaj.secili = i;
        montajTasi(i, i + adim);
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        vtMontaj.secili = Number(d.dataset.sira);
        montajKlipIslemi('cikar');
      } else if (e.key === ' ' || e.key === 'Enter') {
        montajOynatDurdur(Number(d.dataset.sira));
      } else return;
      e.preventDefault();
      e.stopPropagation();
      montajOdakla(vtMontaj.secili);
    }, true);

    const tikla = (d, is) => { if (d) d.addEventListener('click', is); };
    document.querySelectorAll('#montajKlipIslem button').forEach(b => tikla(b, () => {
      montajKlipIslemi(b.dataset.klip);
      if (b.disabled) montajOdakla(vtMontaj.secili);
    }));
    document.querySelectorAll('#montajGecis button').forEach(b => tikla(b, () => montajGecisiSec(b.dataset.gecis)));
    document.getElementById('montajSes').addEventListener('change', (e) => { vtMontaj.ses = e.target.checked; montajDegisti(); });
    tikla(el.btnReverseStoryboard, () => { state.storyboardClips.reverse(); montajDegisti(vtMontaj.secili < 0 ? -1 : state.storyboardClips.length - 1 - vtMontaj.secili); });
    tikla(el.btnClearStoryboard, () => {
      montajGeriAlinir('Şerit temizlendi.', () => { state.storyboardClips = []; montajDegisti(-1); });
      montajGoruntuyuBosalt();
    });
    tikla(el.btnStitchFilm, montajBirlestir);
    tikla(el.btnPlayStitchedInMain, montajFilmiUretteAc);
    montajHavuzKur();
    montajGoruntuKur();
    montajSurukleKur();
    renderStoryboard();
  }
