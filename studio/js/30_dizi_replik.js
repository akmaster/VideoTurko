// VideoTurko Studio: 30i. Mini dizi: sahnenin replikleri, sahneye sığma, istemdeki konuşmadan replik alma
// Replikler sahnenin kaydındadır ve onunla birlikte kaydedilir. Süreyi sunucu hesaplar (/api/series/episode/dialogue).

  const DIZI_DUYGULAR = [[0.3, 'Sakin'], [0.5, 'Doğal'], [0.8, 'Yoğun']];
  const DIZI_REPLIK_SINIRI = 12;
  let diziSigmaZamani = null;

  const diziReplikleri = (s) => (s && Array.isArray(s.replikler) ? s.replikler : []);
  const diziSigma = (i) => diziSes.sigma[i + 1] || null;

  // =========================================================================
  // 30i.1 SAHNEDEKİ REPLİKLER
  // =========================================================================
  function diziReplikleriYaz(i, s) {
    const kap = diziEl('diziReplikler');
    if (!kap) return;
    const replikler = diziReplikleri(s);
    const karakterler = diziKarakterler();
    const duygular = `<option value="">Karakterinki</option>${DIZI_DUYGULAR.map(([v, ad]) => `<option value="${v}">${ad}</option>`).join('')}`;
    const kimler = `<option value="">Karakter seçin</option>${karakterler.map(k => `<option value="${vtKacis(k.id)}">${vtKacis(k.name)}</option>`).join('')}`;
    filmYaz(kap, replikler.map((r, n) => `<li class="replik" data-sira="${n}">
      <div class="replik-bas">
        <select class="secim girdi-dar" data-alan="karakter_id" aria-label="${n + 1}. replik, karakter">${kimler}</select>
        <select class="secim girdi-dar" data-alan="duygu" aria-label="${n + 1}. replik, duygu" title="Duygu">${duygular}</select>
        <button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-is="dinle" aria-label="${n + 1}. repliği dinle" title="Dinle">${ikon('oynat')}</button>
        <button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-is="cikar" aria-label="${n + 1}. repliği çıkar" title="Repliği çıkar">${ikon('kapat')}</button>
      </div>
      <textarea class="girdi" data-alan="metin" rows="2" maxlength="400" aria-label="${n + 1}. replik, metin" placeholder="Söyleyeceği söz"></textarea>
    </li>`).join(''));
    kap.querySelectorAll('.replik').forEach((li, n) => {
      const r = replikler[n];
      const k = karakterler.find(x => x.id === r.karakter_id);
      const kim = li.querySelector('[data-alan="karakter_id"]');
      const duygu = li.querySelector('[data-alan="duygu"]');
      kim.value = k ? r.karakter_id : '';
      const yakin = r.duygu === null || r.duygu === undefined || r.duygu === '' ? '' : String(DIZI_DUYGULAR.reduce((en, x) => (Math.abs(x[0] - r.duygu) < Math.abs(en[0] - r.duygu) ? x : en))[0]);
      duygu.value = yakin;
      duygu.disabled = !!(k && k.ses && k.ses.motor === 'mms');
      diziDeger(li.querySelector('textarea'), r.metin || '');
      const dinle = li.querySelector('[data-is="dinle"]');
      dinle.disabled = !k || !k.ses || !(r.metin || '').trim() || diziSes.dinleniyor || !diziSesHazir();
    });
    diziGoster('diziReplikBos', !replikler.length);
    diziKapali('btnDiziReplikEkle', replikler.length >= DIZI_REPLIK_SINIRI);
    diziSigmayiYaz(i, s);
    diziGoster('diziSahneSesAyari', replikler.length > 0);
    const ayar = s.seslendirme || {};
    const dudak = diziEl('diziSahneDudak');
    if (dudak) { dudak.checked = ayar.dudak !== false && diziDudakHazir(); dudak.disabled = !diziDudakHazir(); }
    const ortam = diziEl('diziSahneOrtam');
    if (ortam) ortam.value = ayar.ortam_sesi === null || ayar.ortam_sesi === undefined ? '' : String([0, 0.25, 0.5, 1].reduce((en, x) => (Math.abs(x - ayar.ortam_sesi) < Math.abs(en - ayar.ortam_sesi) ? x : en)));
  }

  // "5,2 sn konuşma, sahne 8 sn"; sığmıyorsa nedeni, sesi seçilmemiş karakter, istemdeki replikler
  function diziSigmayiYaz(i, s) {
    const x = diziSigma(i);
    const replikler = diziReplikleri(s);
    const dolu = replikler.some(r => (r.metin || '').trim());
    diziMetin('diziReplikSuresi', dolu && x && x.durum !== 'bos' ? `${vtSayi(x.tahmini_sn)} sn konuşma, sahne ${vtSayi(x.sahne_sn)} sn` : '');
    const satirlar = [];
    if (dolu && x && x.durum === 'sigmaz') satirlar.push(`<div class="uyari">${ikon('uyari')}<div>${vtKacis(x.not)}</div></div>`);
    if (dolu && x && x.durum === 'hizlandirilir') satirlar.push(`<div class="uyari uyari-bilgi">${ikon('bilgi')}<div>${vtKacis(x.not)}</div></div>`);
    [...new Set(replikler.map(r => r.karakter_id))].map(id => diziKarakterler().find(k => k.id === id)).filter(k => k && !k.ses).forEach(k => {
      satirlar.push(`<div class="uyari">${ikon('uyari')}<div>${vtKacis(k.name)} için ses seçilmedi.</div><button type="button" class="dugme dugme-dar" data-ses-ver="${vtKacis(k.id)}">Ses ver</button></div>`);
    });
    if (dolu && x) (x.uyarilar || []).filter(u => !/ses seçilmedi/i.test(u)).forEach(u => satirlar.push(`<div class="uyari uyari-bilgi">${ikon('bilgi')}<div>${vtKacis(u)}</div></div>`));
    const oneri = (!replikler.length && x && x.oneri) || [];
    if (oneri.length) satirlar.push(`<div class="uyari uyari-bilgi">${ikon('konusma')}<div>İstemde ${oneri.length} replik var.</div><button type="button" class="dugme dugme-dar" data-oneri-al>Replikleri al</button></div>`);
    if (!diziKarakterler().length && replikler.length) satirlar.push(`<div class="uyari">${ikon('uyari')}<div>Kadroda karakter yok. Önce konuşacak karakteri ekleyin.</div><button type="button" class="dugme dugme-dar" data-karakter-ekle>Karakter ekle</button></div>`);
    filmYaz(diziEl('diziReplikUyarilar'), satirlar.join(''));
  }

  // =========================================================================
  // 30i.2 SIĞMA HESABI
  // =========================================================================
  // Yazarken 400 ms bekler; yalnız seçili sahne, kaydetmeden
  function diziSigmayiIste() {
    clearTimeout(diziSigmaZamani);
    if (!diziMasasiVar() || !diziSahne()) return;
    diziSigmaZamani = setTimeout(diziSigmayiAl, 400);
  }

  async function diziSigmayiAl() {
    const b = diziBolum();
    const s = diziSahne();
    if (!b || !s) return;
    const no = diziMasa.sahne + 1;
    const replikler = diziReplikleri(s).filter(r => (r.metin || '').trim()).map(r => ({ karakter_id: r.karakter_id || '', metin: r.metin, duygu: r.duygu === undefined ? null : r.duygu }));
    const imza = JSON.stringify([diziMasa.id, b.episode_no, no, replikler, s.seslendirme || null, s.frames, s.prompt]);
    if (diziSes.sigmaImzasi === imza) return;
    try {
      const x = await filmIste('/api/series/episode/dialogue', { series_id: diziMasa.id, episode_no: b.episode_no, sahne: no, replikler, kaydet: false });
      if (diziBolum() !== b && (diziBolum() || {}).episode_no !== b.episode_no) return;
      diziSes.sigmaImzasi = imza;
      diziSes.sigma[no] = { ...(diziSes.sigma[no] || {}), ...x };
      if (diziMasa.sahne + 1 === no) { diziSigmayiYaz(diziMasa.sahne, diziSahne()); if (diziSagAcik() === 'ses') diziSesPaneliniYaz(); }
    } catch (e) { /* karakteri seçilmemiş satır: süre sonra hesaplanır */ }
  }

  // =========================================================================
  // 30i.3 DÜZENLEME
  // =========================================================================
  function diziReplikEkle() {
    const s = diziSahne();
    if (!s) return;
    const liste = diziReplikleri(s);
    if (liste.length >= DIZI_REPLIK_SINIRI) return;
    // Konuşma sırası: sahnedekilerden, bir önceki repliği söylemeyen ilk karakter
    const sahnede = diziKarakterler().filter(k => (s.cast_ids || []).includes(k.id));
    const adaylar = sahnede.length ? sahnede : diziKarakterler();
    const son = liste.length ? liste[liste.length - 1].karakter_id : '';
    const kim = adaylar.find(k => k.id !== son) || adaylar[0];
    s.replikler = [...liste, { karakter_id: kim ? kim.id : '', metin: '', duygu: null }];
    diziDegisti();
    diziEkraniYaz();
    const alanlar = document.querySelectorAll('#diziReplikler textarea');
    if (alanlar.length) alanlar[alanlar.length - 1].focus();
  }

  function diziReplikDegisti(e) {
    const li = e.target.closest('.replik');
    const s = diziSahne();
    const r = li && diziReplikleri(s)[Number(li.dataset.sira)];
    const alan = e.target.dataset.alan;
    if (!r || !alan) return;
    r[alan] = alan === 'duygu' ? (e.target.value === '' ? null : Number(e.target.value)) : e.target.value;
    diziDegisti();
    diziSigmayiIste();
    if (e.type === 'change' && alan !== 'metin') diziEkraniYaz();
    else { const d = li.querySelector('[data-is="dinle"]'); const k = diziKarakterler().find(x => x.id === r.karakter_id); if (d) d.disabled = !k || !k.ses || !(r.metin || '').trim() || diziSes.dinleniyor || !diziSesHazir(); }
  }

  function diziReplikTiklandi(e) {
    const b = e.target.closest('[data-is]');
    const li = b && b.closest('.replik');
    const s = diziSahne();
    if (!li) return;
    const n = Number(li.dataset.sira);
    const r = diziReplikleri(s)[n];
    if (b.dataset.is === 'dinle') { diziDinlet(r.karakter_id, { metin: r.metin, duygu: r.duygu }); return; }
    s.replikler = diziReplikleri(s).filter((_, i) => i !== n);
    diziDegisti();
    diziSigmayiIste();
    diziEkraniYaz();
    if ((r.metin || '').trim()) {
      vtBildir('Replik çıkarıldı.', 'bilgi', { sure: 8000, eylem: { metin: 'Geri al', calistir: () => { const l = [...diziReplikleri(s)]; l.splice(n, 0, r); s.replikler = l; diziDegisti(); diziSigmayiIste(); diziEkraniYaz(); } } });
    }
    const ekle = diziEl('btnDiziReplikEkle');
    if (ekle) ekle.focus();
  }

  function diziSahneSesiAyarla(degisen) {
    const s = diziSahne();
    if (!s) return;
    s.seslendirme = { ...(s.seslendirme || {}), ...degisen };
    diziDegisti();
    diziSigmayiIste();
  }

  function initDiziReplikleri() {
    const kap = diziEl('diziReplikler');
    if (kap) {
      kap.addEventListener('input', diziReplikDegisti);
      kap.addEventListener('change', diziReplikDegisti);
      kap.addEventListener('click', diziReplikTiklandi);
    }
    diziDinle('btnDiziReplikEkle', 'click', diziReplikEkle);
    diziDinle('diziSahneDudak', 'change', (e) => diziSahneSesiAyarla({ dudak: e.target.checked }));
    diziDinle('diziSahneOrtam', 'change', (e) => diziSahneSesiAyarla({ ortam_sesi: e.target.value === '' ? null : Number(e.target.value) }));
    diziDinle('diziReplikUyarilar', 'click', (e) => {
      const ses = e.target.closest('[data-ses-ver]');
      if (ses) { diziSesPenceresiniAc(ses.dataset.sesVer); return; }
      if (e.target.closest('[data-karakter-ekle]')) { diziKaydiAc(''); return; }
      if (!e.target.closest('[data-oneri-al]')) return;
      const x = diziSigma(diziMasa.sahne);
      diziSahne().replikler = ((x && x.oneri) || []).slice(0, DIZI_REPLIK_SINIRI).map(r => ({ karakter_id: r.karakter_id || '', metin: r.metin || '', duygu: r.duygu === undefined ? null : r.duygu }));
      diziDegisti();
      diziSigmayiIste();
      diziEkraniYaz();
    });
  }
