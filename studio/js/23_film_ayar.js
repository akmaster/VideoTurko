// VideoTurko Studio: 23h. "Film ayarları" sekmesi (ad, not, anahtarlar, boyut, sürümler, ses düzeyi)

  const FILM_ANAHTARLARI = { filmSesEsitle: 'ses', autoFilmApprovalMode: 'onay', filmOnbellek: 'onbellek', autoFilmSingleProcess: 'tekAsama' };
  const FILM_HIZLARI = [24, 30, 60];

  // =========================================================================
  // 23h.1 AYARLAR
  // =========================================================================
  // İki aşamalı motorda "Tek aşamada üret" seçilebilir; kendi motorumuz hep tek aşamada üretir, orada sorulmaz
  function filmTekAsamaSorulurMu() {
    const p = state.statusData && state.statusData.profiles;
    return !!(p && p.engine_type && p.engine_type !== 'stock');
  }

  // Motor bilgisi sayfa açıldıktan biraz sonra gelir
  function filmMotoruBekle(deneme = 0) {
    if (state.statusData || deneme > 20) { filmAyariYaz(); return; }
    const z = setTimeout(() => filmMotoruBekle(deneme + 1), 500);
    if (z && z.unref) z.unref();
  }

  function filmBoyutSec(kutu, en, boy) {
    if (!kutu) return;
    const deger = `${en}x${boy}`;
    if (![...kutu.options].some(o => o.value === deger)) {      // eski bir filmin listede olmayan boyutu
      const o = document.createElement('option');
      o.value = deger;
      o.textContent = `${en >= boy ? 'Yatay' : 'Dikey'} ${deger}`;
      kutu.appendChild(o);
    }
    if (kutu.value !== deger) kutu.value = deger;
  }

  function filmBoyutNotuMetni() {
    if (filmAyar.fps !== 24) return 'Ara kare eklenir; film uzamaz, hareket daha akıcı görünür.';
    return filmAyar.en * filmAyar.boy > 640 * 384 ? 'Daha ayrıntılı, daha uzun sürer.' : '';
  }

  function filmAyariYaz() {
    const kilitli = filmKilitli();
    if (el.autoFilmTitle) {
      filmDeger(el.autoFilmTitle, filmAyar.ad);
      el.autoFilmTitle.readOnly = kilitli;
    }
    Object.entries(FILM_ANAHTARLARI).forEach(([kimlik, ad]) => {
      if (!el[kimlik]) return;
      el[kimlik].checked = filmAyar[ad];
      el[kimlik].disabled = kilitli;
    });
    filmGoster(el.filmTekAsamaSatiri, filmTekAsamaSorulurMu());
    if (el.filmBoyut && el.filmBoyut.options) {
      filmBoyutSec(el.filmBoyut, filmAyar.en, filmAyar.boy);
      el.filmBoyut.disabled = kilitli;
    }
    if (el.filmHiz) {
      filmDeger(el.filmHiz, String(filmAyar.fps));
      el.filmHiz.disabled = kilitli;
    }
    const not = filmBoyutNotuMetni();
    filmGoster(el.filmBoyutNotu, !!not);
    filmMetin(el.filmBoyutNotu, not);
    filmSurumleriYaz(kilitli);
    filmSesRaporunuYaz();
  }

  // =========================================================================
  // 23h.2 SÜRÜMLER (satıra basınca ortada izlenir; önceki film dosyaları burada durur)
  // =========================================================================
  function filmSurumBilgisi(s) {
    const neden = { yeniden_cek: `sahne ${s.sahne} yeniden çekildi`, cekim_sec: `sahne ${s.sahne}, başka çekim`, birlestir: 'yeniden birleştirildi' }[s.neden];
    return [s.tarih ? vtTarih(s.tarih) : '', s.sure_sn ? vtSayac(s.sure_sn) : '', s.boyut_mb ? `${vtSayi(s.boyut_mb)} MB` : '', neden].filter(Boolean).join(', ');
  }

  function filmSurumleriYaz(kilitli) {
    const liste = ((filmMasa.cekimler && filmMasa.cekimler.surumler) || []).slice().sort((a, b) => b.no - a.no);
    filmGoster(el.filmSurumler, liste.length > 0);
    if (!liste.length) return;
    const izlenen = filmMasa.izle === 'film' && !filmIslenmis ? (filmMasa.izlenenSurum || (liste.find(s => s.etkin) || {}).no) : null;
    filmYaz(el.filmSurumListe, liste.map(s => {
      const secili = s.no === izlenen;
      return `<li class="cekim">
        <button type="button" class="satir" data-surum="${s.no}"${secili ? ' aria-current="true"' : ''}>
          <span class="satir-govde"><span class="satir-ad">Sürüm ${s.no}${s.etkin ? '<small><span class="lamba" data-durum="hazir"></span>Şimdiki film</small>' : ''}</span>
          <span class="satir-bilgi">${vtKacis(filmSurumBilgisi(s))}</span></span>
        </button>
        ${secili ? `<div class="cekim-islem">
          ${s.etkin || kilitli ? '' : `<button type="button" class="dugme dugme-dar dugme-acik" data-surum-is="${s.no}">Bu sürüme dön</button>`}
          <a class="dugme dugme-dar" href="${vtKacis(s.video_url)}" download="${vtKacis(`${filmDosyaAdi(filmMasa.film && filmMasa.film.baslik)} sürüm ${s.no}.mp4`)}">${ikon('indir')}İndir</a></div>` : ''}
      </li>`;
    }).join(''));
    const a = (filmMasa.cekimler && filmMasa.cekimler.ayarlar) || {};
    const degisti = a.ses_esitle !== undefined && a.ses_esitle !== filmAyar.ses;
    if (el.btnYenidenBirlestir) {
      el.btnYenidenBirlestir.disabled = kilitli || filmMasa.istek;
      el.btnYenidenBirlestir.className = `dugme dugme-dar ${degisti ? 'dugme-acik' : 'dugme-sessiz'}`;
      el.btnYenidenBirlestir.title = degisti ? 'Ses ayarı değişti. Yeniden birleştirince filme uygulanır, sahneler yeniden çekilmez.'
        : 'Sahneler yeniden çekilmez; ses eşitleme ve erime uygulanır.';
    }
  }

  async function filmSurumeDon(no) {
    if (filmMasa.etkin || filmMasa.istek) return;
    const data = await filmIsYolla('/api/film/version_select', { film_id: filmMasa.id, surum: no }, { hafif: true });
    if (data && data.uyari) vtBildir(data.uyari, 'dikkat');
  }

  // =========================================================================
  // 23h.3 SES DÜZEYİ RAPORU
  // =========================================================================
  function filmSesRaporunuYaz() {
    const r = filmMasa.film && filmMasa.film.rapor;
    const satirlar = r && Array.isArray(r.sahneler) ? r.sahneler.filter(x => x.once_lufs !== null && x.once_lufs !== undefined) : [];
    filmGoster(el.filmSesRaporu, satirlar.length > 0);
    if (!satirlar.length) return;
    const duzelen = satirlar.filter(x => Math.abs(x.kazanc_db || 0) >= 0.5).length;
    filmMetin(el.filmSesOzet, duzelen ? `${duzelen} sahnenin ses düzeyi düzeltildi.` : 'Ses düzeyi zaten dengeli.');
    const lufs = (n) => (n === null || n === undefined ? 'sessiz' : vtSayi(n, 1));
    filmYaz(el.filmSesTablo, `<table class="film-ses-tablo">
      <thead><tr><th scope="col">Sahne</th><th scope="col">Önce (LUFS)</th><th scope="col">Sonra (LUFS)</th></tr></thead>
      <tbody>${satirlar.map(x => `<tr><th scope="row">${x.no}</th><td>${lufs(x.once_lufs)}</td><td>${lufs(x.sonra_lufs)}</td></tr>
        ${x.not ? `<tr class="film-ses-not"><td colspan="3">${vtKacis(x.not)}</td></tr>` : ''}`).join('')}</tbody></table>
      ${r.not ? `<p class="alan-ipucu">${vtKacis(r.not)}</p>` : ''}`);
  }

  // =========================================================================
  // 23h.4 OLAYLAR
  // =========================================================================
  function initFilmAyarlari() {
    filmMotoruBekle();
    const dinle = (d, olay, is) => { if (d) d.addEventListener(olay, is); };
    dinle(el.autoFilmTitle, 'input', () => { filmAyar.ad = el.autoFilmTitle.value; filmKaydet(); });
    dinle(el.autoFilmCharacterNote, 'input', filmKaydet);
    Object.entries(FILM_ANAHTARLARI).forEach(([kimlik, ad]) => dinle(el[kimlik], 'change', () => { filmAyar[ad] = el[kimlik].checked; filmDegisti(); }));
    dinle(el.filmBoyut, 'change', () => { [filmAyar.en, filmAyar.boy] = el.filmBoyut.value.split('x').map(Number); filmDegisti(); });
    dinle(el.filmHiz, 'change', () => { filmAyar.fps = FILM_HIZLARI.includes(Number(el.filmHiz.value)) ? Number(el.filmHiz.value) : 24; filmDegisti(); });
    dinle(el.btnYenidenBirlestir, 'click', filmYenidenBirlestir);
    dinle(el.filmSurumListe, 'click', (e) => {
      const don = e.target.closest('[data-surum-is]');
      const satir = e.target.closest('[data-surum]');
      if (don) { filmSurumeDon(Number(don.dataset.surumIs)); return; }
      if (!satir) return;
      const no = Number(satir.dataset.surum);
      const etkin = filmMasa.cekimler.surumler.find(s => s.no === no && s.etkin);
      filmiIzle({ surum: etkin ? null : no });
    });
  }
