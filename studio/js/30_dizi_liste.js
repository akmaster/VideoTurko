// VideoTurko Studio: 30b. Mini dizi masasının sol bölmesi (dizi seçimi, bölümler, kadro, ayak)

  const DIZI_KAYIT_TURU = { character: ['Karakter', 'kisi'], location: ['Mekân', 'mekan'], prop: ['Nesne', 'nesne'] };

  // =========================================================================
  // 30b.1 SOL BÖLME
  // =========================================================================
  function diziSoluYaz() {
    const seri = diziSeri();
    const sec = diziEl('seriesSelect');
    if (sec && filmYaz(sec, diziMasa.liste.map(s => `<option value="${vtKacis(s.series_id)}">${vtKacis(s.title || 'Adsız dizi')}</option>`).join(''))) sec.value = diziMasa.id || '';
    if (sec) {
      if (sec.value !== (diziMasa.id || '')) sec.value = diziMasa.id || '';
      sec.hidden = !seri;
      sec.title = seri ? seri.title : '';
    }
    document.querySelectorAll('#diziMenu [data-dizi-varken]').forEach(d => { d.hidden = !seri; });
    diziGoster('seriesEmptyHint', !seri && diziMasa.yuklendi);
    diziGoster('diziYokBaslik', !seri);
    diziEl('diziMasasi').toggleAttribute('data-bos', !seri);
    diziGoster('diziSolSekmeler', !!seri);
    diziGoster('diziPanelBolumler', !!seri && diziMasa.sol === 'bolumler');
    diziGoster('diziPanelKadro', !!seri && diziMasa.sol === 'kadro');
    diziSekmeleriYaz([['bolumler', 'diziSekmeBolumler'], ['kadro', 'diziSekmeKadro']], diziMasa.sol);
    if (seri) {
      diziMetin('diziBolumSayisi', String(diziBolumler().length));
      diziMetin('seriesCastCountBadge', String(diziKadro().length));
      diziBolumleriYaz();
      diziKadroyuYaz();
    }
    diziAyagiYaz();
  }

  function diziSekmeleriYaz(sekmeler, acik) {
    sekmeler.forEach(([ad, kimlik]) => {
      const d = diziEl(kimlik);
      if (!d) return;
      d.setAttribute('aria-selected', String(ad === acik));
      d.tabIndex = ad === acik ? 0 : -1;
    });
  }

  // Bölümün plakası: üretim durumu dizi kaydındaki ilerlemeden, açık bölümde filmin kendisinden gelir
  function diziBolumDurumu(b) {
    const acik = b === diziBolum() && diziFilm.id === b.film_id ? diziFilm.film : null;
    const durum = acik ? acik.durum : (b.render_progress && b.render_progress.status);
    if (diziFilm.etkin && diziFilm.id === b.film_id) return durum === 'onay_bekliyor' ? 'onay_bekliyor' : 'cekiliyor';
    return { tamamlandi: 'hazir', onay_bekliyor: 'onay_bekliyor', hata: 'hata', kismen_tamamlandi: 'hata', calisiyor: 'cekiliyor', birlestiriliyor: 'cekiliyor', durduruldu: 'durduruldu' }[durum] || 'sirada';
  }

  function diziBolumBilgisi(b) {
    const sahneler = b.scenes || [];
    if (!sahneler.length) return b.premise_tr ? 'Özeti yazıldı' : 'Boş';
    const durum = diziBolumDurumu(b);
    const p = b.render_progress;
    const son = { hazir: b.voiced_film_id && b.voiced_film_id === b.film_id ? 'seslendirildi' : 'hazır', onay_bekliyor: 'onay bekliyor', cekiliyor: 'üretiliyor', hata: 'yarım kaldı' }[durum]
      || (durum === 'durduruldu' && p ? `${p.done_count}/${p.total_count} hazır` : '');
    return [`${sahneler.length} sahne`, vtSayac(diziToplamSn(sahneler)), son].filter(Boolean).join(', ');
  }

  // İlk karesi olan ilk sahne; ilk kare hiç yoksa bölümün çekilen ilk sahnesi
  function diziBolumGorseli(b) {
    const s = (b.scenes || []).find(x => x.hero_url);
    if (s) return diziGorselAdresi(s.hero_url);
    const no = ((b.render_progress || {}).done_scenes || [])[0];
    return no && b.film_id ? `/media/runs/film_jobs/${encodeURIComponent(b.film_id)}/sahne_${no}/devir_kare_${no}.png` : '';
  }

  function diziBolumleriYaz() {
    const liste = diziEl('seriesEpisodeTabs');
    if (!liste) return;
    const acik = diziBolum();
    const html = diziBolumler().map(b => {
      const gorsel = diziBolumGorseli(b);
      return `<li class="sahne"><button type="button" class="satir" data-bolum="${b.episode_no}"${b === acik ? ' aria-current="true"' : ' tabindex="-1"'}>
        ${vtPlaka(Number(b.episode_no), diziBolumDurumu(b))}
        ${gorsel ? `<img class="satir-gorsel" src="${vtKacis(gorsel)}" alt="" loading="lazy" draggable="false">` : '<span class="satir-gorsel"></span>'}
        <span class="satir-govde"><span class="satir-ad">${vtKacis(diziBolumAdi(b))}</span><span class="satir-bilgi">${vtKacis(diziBolumBilgisi(b))}</span></span>
      </button></li>`;
    }).join('');
    const odakta = liste.contains(document.activeElement);
    if (filmYaz(liste, html) && odakta) diziListedeOdakla(liste, '[aria-current="true"]');
  }

  // Kaydın küçük görseli; yoksa türünün simgesi
  const diziYuzu = (k) => (k.ref_url ? `<img class="dizi-yuz" src="${vtKacis(diziGorselAdresi(k.ref_url))}" alt="" loading="lazy">`
    : `<span class="dizi-yuz">${ikon((DIZI_KAYIT_TURU[k.kind] || DIZI_KAYIT_TURU.character)[1])}</span>`);

  function diziKadroyuYaz() {
    const liste = diziEl('seriesCastGrid');
    if (!liste) return;
    const kadro = diziKadro();
    const acik = diziMasa.kayit ? diziMasa.kayit.id : null;
    const html = kadro.map((k, i) => {
      const [tur] = DIZI_KAYIT_TURU[k.kind] || DIZI_KAYIT_TURU.character;
      const bilgi = k.kind === 'character' ? `${tur}, ${diziKucukBas(diziSesOzeti(k.ses))}` : tur;
      return `<li><button type="button" class="satir" data-kayit="${vtKacis(k.id)}"${k.id === acik ? ' aria-current="true"' : (i || acik ? ' tabindex="-1"' : '')}>
        ${diziYuzu(k)}
        <span class="satir-govde"><span class="satir-ad">${vtKacis(k.name)}</span><span class="satir-bilgi">${vtKacis(bilgi)}</span></span>
      </button></li>`;
    }).join('');
    const odakta = liste.contains(document.activeElement);
    if (filmYaz(liste, html) && odakta) diziListedeOdakla(liste, '[aria-current="true"]');
    diziGoster('diziKadroBos', !kadro.length);
    const ekle = diziEl('btnDiziKadroEkle');
    if (ekle) ekle.setAttribute('aria-current', String(acik === ''));
  }

  function diziListedeOdakla(liste, secici) {
    const d = liste.querySelector(secici) || liste.querySelector('.satir');
    if (d) d.focus();
  }

  // =========================================================================
  // 30b.2 AYAK: bölümü üret, devam et, durdur
  // =========================================================================
  // 'uret' | 'devam' | '' : bölümde şimdi yapılacak üretim. Hepsi hazırsa düğme yoktur.
  function diziSolEylem() {
    const b = diziBolum();
    if (!b || !(b.scenes || []).length || diziFilm.etkin) return '';
    const f = diziFilm.id && diziFilm.id === b.film_id ? diziFilm.film : null;
    const p = diziFilm.plan && diziFilm.plan.imza === diziPlanImzasi() ? diziFilm.plan : null;
    if (!f) return b.film_id && !diziFilm.soruldu ? '' : 'uret';
    // Onayda "Burada bitir" denen bölümün kalan sahneleri sonra çekilebilir
    const bitti = f.durum === 'tamamlandi' && !(f.sahneler || []).some(x => x.durum === 'sirada');
    if (!p || p.hata || !Array.isArray(p.sahneler)) return bitti ? '' : (diziFilmUyumlu() ? 'devam' : 'uret');
    if (bitti) return p.cekilecek_sayisi || !diziFilmUyumlu() ? 'uret' : '';
    // Yarım bölümde yalnız çekilmemiş sahneler kaldıysa sürer; istem ya da sıra değiştiyse yeniden üretilir, değişmeyen sahne çekilmez
    return diziFilmUyumlu() && p.sahneler.every(x => x.hazir || ['yok', 'kapi', 'bozuk', 'onceki_sahne', 'rastgele'].includes(x.neden_kodu)) ? 'devam' : 'uret';
  }

  // Aynı anda tek üretim olur: başka bölüm ya da film sürüyorsa adı, yoksa ''
  function diziBaskaUretim() {
    if (diziCalisan.id && diziCalisan.id !== diziFilm.id) {
      const s = diziMasa.liste.find(x => x.series_id === diziCalisan.seriId);
      return `${s && s.series_id !== diziMasa.id ? `${s.title}, bölüm` : 'Bölüm'} ${diziCalisan.bolumNo} üretiliyor.`;
    }
    if (filmCalisan.id && filmCalisan.id !== diziFilm.id && filmCalisan.film) return `${filmCalisan.film.baslik || 'Bir film'} çekiliyor.`;
    return '';
  }

  function diziAyakCumlesi(eylem) {
    const b = diziBolum();
    const sahneler = b.scenes || [];
    const f = diziFilm.film;
    const baska = eylem ? diziBaskaUretim() : '';
    if (baska) return `${baska} Bitince bu bölümü üretebilirsiniz.`;
    if (diziFilm.etkin && f) {
      const hazir = (f.sahneler || []).filter(x => x.durum === 'hazir').length;
      return `${hazir}/${f.toplam_sahne || sahneler.length} sahne hazır${f.durum === 'onay_bekliyor' ? ', onayınız bekleniyor' : ''}`;
    }
    const bos = sahneler.map((s, i) => ((s.prompt || '').trim() ? 0 : i + 1)).filter(Boolean);
    if (bos.length) return bos.length === 1 ? `Sahne ${bos[0]} istemi boş.` : `${bos.length} sahnenin istemi boş.`;
    const ozet = `${sahneler.length} sahne, ${vtSayac(diziToplamSn(sahneler))}`;
    if (!eylem) return f && f.durum === 'tamamlandi' ? `${ozet}. Hepsi hazır.` : ozet;
    const p = diziFilm.plan && diziFilm.plan.imza === diziPlanImzasi() ? diziFilm.plan : null;
    if (!p || !Array.isArray(p.sahneler)) return p && p.hata ? p.hata : ozet;
    if (!p.cekilecek_sayisi) return 'Bütün sahneler hazır, yalnız birleştirilecek';
    const sure = p.toplam_tahmini_sn ? vtSureMetni(p.toplam_tahmini_sn) : '';
    const cekilecek = [p.hazir_sayisi ? `${p.hazir_sayisi} sahne hazır` : '', `${p.cekilecek_sayisi} sahne çekilecek`, sure].filter(Boolean).join(', ');
    const karesiz = diziEksikKareler().filter(i => !(p.sahneler[i] || {}).hazir).length;
    return karesiz ? `${cekilecek}. ${karesiz} sahnenin ilk karesi yok, yalnız istemden çekilir.` : cekilecek;
  }

  function diziAyagiYaz() {
    const ayak = diziEl('diziAyak');
    if (!ayak) return;
    const sahneVar = diziSahneler().length > 0;
    filmGoster(ayak, sahneVar);
    if (!sahneVar) return;
    const eylem = diziSolEylem();
    const p = diziFilm.plan && diziFilm.plan.imza === diziPlanImzasi() ? diziFilm.plan : null;
    const uret = diziEl('btnSeriesRenderEpisode');
    diziGoster('btnSeriesRenderEpisode', eylem === 'uret');
    diziGoster('btnSeriesResumeEpisode', eylem === 'devam');
    diziGoster('btnDiziDurdur', diziFilm.etkin);
    if (uret) uret.className = `${p && p.cekilecek_sayisi === 0 ? 'dugme dugme-acik' : 'dugme-ana'} dugme-buyuk dugme-tam`;
    const bosIstem = diziSahneler().some(s => !(s.prompt || '').trim());
    ['btnSeriesRenderEpisode', 'btnSeriesResumeEpisode'].forEach(k => diziKapali(k, !!diziMasa.istek || bosIstem || diziSes.suruyor || !!diziBaskaUretim()));
    diziKapali('btnDiziDurdur', diziFilm.duruyor);
    diziMetin('btnDiziDurdurYazi', diziFilm.duruyor ? 'Durduruluyor' : 'Durdur');
    diziMetin('diziAyakNotu', diziAyakCumlesi(eylem));
  }

  // =========================================================================
  // 30b.3 BÖLÜM EKLE, SİL; DİZİYİ SİL
  // =========================================================================
  function diziBolumEkle() {
    return diziIstek('bolum', async () => {
      const data = await filmIste('/api/series/update', { series_id: diziMasa.id, add_episode: true });
      diziYerineKoy(data.series);
      const son = diziBolumler()[diziBolumler().length - 1];
      diziMasa.sol = 'bolumler';
      diziMasa.kayit = null;
      diziBolumuAc(son.episode_no, { sag: 'bolum' });
      const ozet = diziEl('seriesEpisodePremise');
      if (ozet && ozet.focus) setTimeout(() => ozet.focus(), 0);
    });
  }

  async function diziBolumSil() {
    const b = diziBolum();
    if (!b) return;
    if (diziBolumler().length <= 1) { vtBildir('Dizide en az 1 bölüm kalmalı.', 'dikkat'); return; }
    const no = Number(b.episode_no);
    const evet = await vtOnay({
      baslik: `Bölüm ${no} silinsin mi?`,
      metin: `Senaryosu silinir, geri alınamaz. Üretilmiş videoları galeride durur.${no < diziBolumler().length ? ' Sonraki bölümlerin numarası bir azalır.' : ''}`,
      onayMetni: 'Bölümü sil',
      yikici: true,
    });
    if (!evet) return;
    await diziIstek('bolum', async () => {
      const data = await filmIste('/api/series/episode/delete', { series_id: diziMasa.id, episode_no: no });
      diziYerineKoy(data.series);
      diziBolumuAc(Math.min(no, diziBolumler().length), { sag: 'bolum' });
    });
  }

  async function diziyiSil() {
    const s = diziSeri();
    if (!s) return;
    const n = (s.episodes || []).length;
    const evet = await vtOnay({
      baslik: 'Dizi silinsin mi?',
      metin: `${s.title} dizisi ${n > 1 ? `${n} bölümü` : 'bölümü'}, kadrosu, görselleri ve bütün videolarıyla silinir. Geri alınamaz.`,
      onayMetni: 'Diziyi sil',
      yikici: true,
    });
    if (!evet) return;
    await diziIstek('sil', async () => {
      const data = await filmIste('/api/series/delete', { series_id: s.series_id });
      diziMasa.liste = diziMasa.liste.filter(x => x.series_id !== s.series_id);
      diziAc(diziMasa.liste.length ? diziMasa.liste[0].series_id : null);
      const mb = Number(data.freed_mb || 0);
      vtBildir(`Dizi silindi.${mb >= 1 ? ` Diskte ${vtSayi(mb, 0)} MB yer açıldı.` : ''}`, 'hazir');
    });
  }

  // =========================================================================
  // 30b.4 OLAYLAR
  // =========================================================================
  // Dikey listede ok tuşlarıyla gezme; seçim odakla birlikte gider
  function diziListeTuslari(liste, sec) {
    if (!liste) return;
    liste.addEventListener('click', (e) => { const d = e.target.closest('.satir'); if (d) sec(d); });
    liste.addEventListener('keydown', (e) => {
      const adim = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      const d = adim && e.target.closest('.satir');
      if (!d) return;
      const hepsi = [...liste.querySelectorAll('.satir')];
      const hedef = hepsi[hepsi.indexOf(d) + adim];
      if (!hedef) return;
      e.preventDefault();
      hedef.focus();
      sec(hedef);
    });
  }

  function diziSekmeTuslari(sekmeler, ac) {
    sekmeler.forEach(([ad, kimlik], i) => {
      diziDinle(kimlik, 'click', () => ac(ad));
      diziDinle(kimlik, 'keydown', (e) => {
        const adim = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (!adim) return;
        e.preventDefault();
        const [yeni, hedef] = sekmeler[(i + adim + sekmeler.length) % sekmeler.length];
        ac(yeni);
        diziEl(hedef).focus();
      });
    });
  }

  function diziSolSekmeAc(ad) {
    diziMasa.sol = ad;
    diziMasa.ayar = false;
    if (ad === 'bolumler') diziKaydiKapat();
    else if (!diziMasa.kayit && diziKadro().length) diziKaydiAc(diziKadro()[0].id);
    diziEkraniYaz();
  }

  function initDiziListesi() {
    diziDinle('seriesSelect', 'change', (e) => diziAc(e.target.value));
    diziSekmeTuslari([['bolumler', 'diziSekmeBolumler'], ['kadro', 'diziSekmeKadro']], diziSolSekmeAc);
    diziListeTuslari(diziEl('seriesEpisodeTabs'), (d) => { diziMasa.ayar = false; diziBolumuAc(d.dataset.bolum, { sag: diziMasa.sag === 'sahne' ? 'bolum' : null }); });
    diziListeTuslari(diziEl('seriesCastGrid'), (d) => { diziMasa.ayar = false; diziKaydiAc(d.dataset.kayit); });
    diziDinle('btnSeriesAddEpisode', 'click', diziBolumEkle);
    diziDinle('btnSeriesDeleteEpisode', 'click', diziBolumSil);
    diziDinle('btnSeriesDelete', 'click', diziyiSil);
    diziDinle('btnDiziKadroEkle', 'click', () => { diziMasa.ayar = false; diziKaydiAc(''); });
    diziDinle('btnSeriesSaveDraft', 'click', diziElleKaydet);
    document.addEventListener('keydown', (e) => {
      if (vtAlan !== 'dizi' || !(e.ctrlKey || e.metaKey) || e.altKey || String(e.key).toLowerCase() !== 's') return;
      e.preventDefault();
      diziElleKaydet();
    });
  }

  function diziElleKaydet() {
    if (!diziSeri()) return;
    if (diziMasa.kayit) { diziKaydiKaydet(); return; }
    diziKaydet().then(() => vtBildir('Dizi kaydedildi.', 'hazir')).catch(() => {});
  }
