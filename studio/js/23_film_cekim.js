// VideoTurko Studio: 23f. Çekimler ve karar yeri (izle, filmde kullan, yeniden çek, onayla)

  // =========================================================================
  // 23f.1 ÇEKİMLER LİSTESİ (yeni olan üstte; satıra basınca ortada izlenir, işlemleri açılır)
  // =========================================================================
  function filmCekimBilgisi(c, t) {
    const parcalar = [c.tarih ? vtTarih(c.tarih) : '', c.sure_sn ? `${vtSayac(c.sure_sn)} sürdü` : ''];
    if (c.onbellekten) parcalar.push('önceki üretimden alındı');
    if (String(c.istem || '').trim() !== String(t.istem || '').trim()) parcalar.push('farklı istem');
    if (c.uc_kilitli) parcalar.push('sonu sonraki sahneye bağlı');
    return parcalar.filter(Boolean).join(', ');
  }

  function filmCekimleriYaz(i) {
    const t = filmdekiCekimler(i);
    const x = filmdekiSahne(i);
    const liste = ((t && t.cekimler) || []).slice().sort((a, b) => b.no - a.no);
    filmGoster(el.filmBolumCekimler, liste.length > 0);
    if (!liste.length) return;
    const izlenen = filmIzlenenCekimi(i);
    const kilitli = filmKilitli();
    const onayda = filmOnaydaMi(i);
    filmMetin(el.filmCekimSayisi, String(liste.length));
    filmGoster(el.filmTekCekim, liste.length === 1 && !kilitli && !filmSahneYapisiDegisti(i));
    filmYaz(el.filmCekimler, liste.map(c => {
      const secili = !!izlenen && izlenen.no === c.no;
      const filmde = c.etkin && x && x.durum === 'hazir';
      const isaret = c.kapi === 'RED' ? '<small><span class="lamba" data-durum="hata"></span>Denetimden geçmedi</small>'
        : (filmde ? '<small><span class="lamba" data-durum="hazir"></span>Filmdeki çekim</small>' : '');
      return `<li class="cekim">
        <button type="button" class="satir" data-cekim="${c.no}"${secili ? ' aria-current="true"' : ''} title="${vtKacis(`Tohum ${c.tohum}\n${c.istem || ''}`.trim())}">
          ${c.thumb_url ? `<img class="satir-gorsel" src="${vtKacis(c.thumb_url)}" alt="">` : `<span class="satir-gorsel">${c.no}</span>`}
          <span class="satir-govde"><span class="satir-ad">Çekim ${c.no}${isaret}</span>
          <span class="satir-bilgi">${vtKacis(filmCekimBilgisi(c, t))}</span></span>
        </button>
        ${secili && liste.length > 1 ? `<div class="cekim-islem">
          ${c.etkin || kilitli ? '' : '<button type="button" class="dugme dugme-dar dugme-acik" data-cekim-is="kullan">Filmde kullan</button>'}
          ${kilitli && !onayda ? '' : '<button type="button" class="dugme dugme-dar" data-cekim-is="tohum">Bu tohumu kullan</button>'}
          <button type="button" class="dugme dugme-simge dugme-dar" data-cekim-is="indir" aria-label="Çekimi indir" title="Çekimi indir">${ikon('indir')}</button></div>` : ''}
      </li>`;
    }).join(''));
  }

  function filmCekimIzle(no) {
    filmSiraliBitir();
    filmMasa.izle = 'sahne';
    filmMasa.izlenenCekim = no;
    filmEkraniYaz();
  }

  async function filmCekimiKullan(no) {
    const t = filmdekiCekimler(filmMasa.secili);
    if (!t || filmMasa.etkin || filmMasa.istek) return;
    const sonraki = (t.bagli_sahneler || []).length > 0;
    if (sonraki || t.baglanti === 'zincir') {
      const evet = await vtOnay({
        baslik: `Çekim ${no} filme alınsın mı?`,
        metin: sonraki ? 'Sonraki sahne şimdiki çekimin son karesinden başlıyor; geçişte görüntü sıçrayabilir.'
          : 'Bu sahne öncekinin son karesinden devam ediyor; geçişte görüntü sıçrayabilir.',
        onayMetni: 'Filmde kullan',
      });
      if (!evet) return;
    }
    filmIsYolla('/api/film/take_select', { film_id: filmMasa.id, sahne: t.sahne, cekim: no }, { hafif: true });
  }

  // Tarayıcıda açılan MP4 iner; hazırlanamıyorsa ham AVI
  async function filmCekimiIndir(c, ad) {
    if (!c) return;
    let adres = c.preview_mp4_url;
    if (!adres && c.preview_url) {
      try { adres = (await filmIste(c.preview_url)).video_url; } catch (e) { adres = ''; }
    }
    adres = adres || c.video_url;
    if (!adres) { vtBildir('Bu çekimin video dosyası bulunamadı.', 'dikkat'); return; }
    const a = document.createElement('a');
    a.href = adres;
    a.download = `${filmDosyaAdi(ad)}${/\.avi/i.test(adres) ? '.avi' : '.mp4'}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  const filmIzleneniIndir = () => filmCekimiIndir(filmIzlenenCekimi(), `${filmAdi()} sahne ${filmMasa.secili + 1}`);

  // =========================================================================
  // 23f.2 SÜRE TAHMİNİ (yeniden çekilecek sahneler için)
  // =========================================================================
  const filmSureleri = new Map();     // ayar -> saniye; null: soruldu, yanıt yok

  function filmSahneTahmini(i) {
    const x = filmdekiSahne(i);
    const s = state.autoFilmScenes[i];
    if (!x || !s) return null;
    const a = (filmMasa.cekimler && filmMasa.cekimler.ayarlar) || {};
    const sorgu = `kare=${x.kare}&genislik=${a.genislik || 640}&yukseklik=${a.yukseklik || 384}&tek_asama=${a.tek_asama === false ? 0 : 1}&ilk_kare=${x.baglanti === 'zincir' || filmIlkKaresi(s) ? 1 : 0}`;
    if (!filmSureleri.has(sorgu)) {
      filmSureleri.set(sorgu, null);
      filmIste(`/api/estimate?${sorgu}`).then((d) => {
        filmSureleri.set(sorgu, (d.tahmin && d.tahmin.sn) || null);
        filmSahneAyagiYaz();
      }).catch(() => { /* süre yazılmaz */ });
    }
    return filmSureleri.get(sorgu);
  }

  // =========================================================================
  // 23f.3 KARAR YERİ
  // =========================================================================
  const FILM_KAPSAM_NOTU = {
    yalniz: () => 'Diğer sahnelere dokunulmaz; sonraki sahneye geçişte görüntü sıçrayabilir.',
    bagli: (n) => `Zincirle bağlı ${n} sahne daha sırayla çekilir, geçişler düzgün kalır.`,
    uc_kilitli: () => 'Yalnız bu sahne çekilir ve sonraki sahnenin ilk karesinde biter.',
  };

  function filmKapsami(t) {
    if (!t || !(t.bagli_sahneler || []).length) return 'yalniz';
    return filmMasa.kapsam === 'uc_kilitli' && !t.uc_kilitli_olur ? 'yalniz' : filmMasa.kapsam;
  }

  // İstekte gidecek tohum; null: yeni rastgele tohum
  function filmIstekTohumu(i) {
    const kip = filmTohumKipi(i);
    if (kip === 'elle') return filmTohumOku(state.autoFilmScenes[i].seed);
    const c = filmIzlenenCekimi(i);
    return kip === 'ayni' && c && c.tohum !== undefined ? c.tohum : null;
  }

  // İstem, tohum ve kareler filmdekiyle aynı: sonuç da aynı olur, sunucu da kabul etmez
  function filmAyniCekimMi(i) {
    const t = filmdekiCekimler(i);
    const c = t && t.cekimler.find(x => x.etkin);
    if (!c || filmIstemDegisti(i) || filmIstekTohumu(i) !== c.tohum) return false;
    return !t.gecis_kopuk && (filmKapsami(t) === 'uc_kilitli') === !!c.uc_kilitli;
  }

  function filmSahneAyagiYaz() {
    if (!el.filmSahneAyak) return;
    const i = filmMasa.secili;
    const x = filmdekiSahne(i);
    const t = filmdekiCekimler(i);
    const onayda = filmOnaydaMi(i);
    const cekilebilir = !filmMasa.etkin && !!t && t.cekimler.length > 0 && !filmSahneYapisiDegisti(i);
    const acik = filmAcikSekme() === 'sahne' && !!x && (onayda || cekilebilir);
    filmGoster(el.filmSahneAyak, acik);
    if (!acik) return;

    const bagli = (t && t.bagli_sahneler) || [];
    const kapsam = filmKapsami(t);
    filmGoster(el.filmKapsamYeri, !onayda && bagli.length > 0);
    if (!onayda && bagli.length) {
      el.filmKapsam.querySelectorAll('input').forEach(g => {
        const kapali = g.value === 'uc_kilitli' && !t.uc_kilitli_olur;
        g.checked = g.value === kapsam;
        g.disabled = kapali;
        g.closest('.kutu').title = kapali ? t.uc_kilitli_neden : FILM_KAPSAM_NOTU[g.value](bagli.length);
      });
      filmMetin(el.filmKapsamNotu, FILM_KAPSAM_NOTU[kapsam](bagli.length));
    }

    const f = filmMasa.film;
    const sonuncu = onayda && f.bekleyen_sahne >= f.toplam_sahne;
    filmGoster(el.btnApproveScene, onayda);
    filmMetin(el.btnApproveSceneText, sonuncu ? 'Onayla ve birleştir' : 'Onayla');
    filmGoster(el.btnStitchEarly, onayda && !sonuncu);

    const ayni = filmAyniCekimMi(i);
    const mesgul = filmMasa.istek || !!(filmCalisan.id && filmCalisan.id !== filmMasa.id);
    if (el.btnRetryScene) {
      // Kırmızı düğme ekranda bir tanedir: solda "Filmi üret" ya da "Devam et" varken bu düğme gridir
      el.btnRetryScene.className = `${onayda || filmSolEylem() ? 'dugme' : 'dugme-ana'} dugme-buyuk`;
      el.btnRetryScene.disabled = ayni || mesgul;
    }
    [el.btnApproveScene, el.btnStitchEarly].forEach(b => { if (b) b.disabled = filmMasa.istek; });
    filmMetin(el.filmYenidenNotu, filmYenidenNotu(i, { ayni, onayda, kapsam, bagli }));
  }

  function filmYenidenNotu(i, { ayni, onayda, kapsam, bagli }) {
    if (ayni) return 'Bu istem ve tohumla aynı görüntü çıkar. İstemi ya da tohumu değiştirin.';
    if (onayda) return 'Bu çekim de saklanır.';
    const hedef = [i];
    if (kapsam === 'bagli') bagli.forEach(no => { const k = state.autoFilmScenes.findIndex(s => s.film_no === no); if (k !== -1) hedef.push(k); });
    const sureler = hedef.map(filmSahneTahmini);
    const sure = sureler.every(Boolean) ? vtSureMetni(sureler.reduce((a, b) => a + b, 0)) : '';
    const is = [hedef.length > 1 ? `${hedef.length} sahne` : '', sure].filter(Boolean).join(', ');
    return `${is ? `${is.replace(/^./, h => h.toLocaleUpperCase('tr'))}. ` : ''}Şimdiki çekim silinmez.`;
  }

  // =========================================================================
  // 23f.4 YENİDEN ÇEK, ONAYLA, BURADA BİTİR
  // =========================================================================
  function filmYenidenCek() {
    const i = filmMasa.secili;
    const t = filmdekiCekimler(i);
    if (filmOnaydaMi(i)) { filmOnayla('retry'); return; }
    if (!t || filmMasa.etkin || filmMasa.istek || !filmTohumDenetle(i)) return;
    if (!state.autoFilmScenes[i].prompt.trim()) { vtAlanHatasi(el.filmSahneIstem, `Sahne ${i + 1} istemi boş.`); return; }
    filmIsYolla('/api/film/retake', {
      film_id: filmMasa.id,
      sahne: t.sahne,
      tohum: filmIstekTohumu(i),
      istem: filmIstemDegisti(i) ? state.autoFilmScenes[i].prompt.trim() : '',
      kapsam: filmKapsami(t),
    });
  }

  // Son işlem olmadıysa aynı isteği yineler. Yarıda kaldıysa aynı tohumla: biten sahneler yeniden çekilmez.
  function filmSonucuYinele() {
    const r = filmMasa.film && filmMasa.film.son_islem;
    if (!r || filmMasa.etkin || filmMasa.istek) return;
    if (r.tur === 'cekim_sec') { filmCekimiKullan((r.cekimler || {})[String(r.sahne)]); return; }
    filmIsYolla('/api/film/retake', {
      film_id: filmMasa.id,
      sahne: r.sahne,
      tohum: r.sonuc === 'yarida_kaldi' && r.tohum !== undefined ? r.tohum : null,
      istem: r.istem || '',
      kapsam: r.kapsam || 'yalniz',
    });
  }

  // eylem: 'approve' | 'retry' | 'stitch'
  async function filmOnayla(eylem) {
    const i = filmMasa.secili;
    if (!filmOnaydaMi(i) || filmMasa.istek) return;
    const f = filmMasa.film;
    const govde = { film_id: filmMasa.id, action: eylem };
    if (eylem === 'retry') {
      if (!filmTohumDenetle(i)) return;
      govde.prompt = filmIstemDegisti(i) ? state.autoFilmScenes[i].prompt.trim() : '';
      // Film sürerken istem değişip tohum verilmezse motor eski tohumu kullanır; "Yeni tohum" seçiliyken sayı da gönderilir
      const tohum = filmIstekTohumu(i);
      govde.seed = tohum !== null ? tohum : Math.floor(Math.random() * 2147483647);
    }
    if (eylem === 'stitch') {
      const n = f.bekleyen_sahne;
      const kalan = f.toplam_sahne - n;
      const evet = await vtOnay({
        baslik: 'Film burada bitsin mi?',
        metin: `${n > 1 ? `Onaylanan ${n} sahne birleştirilir` : 'Film yalnız bu sahneden oluşur'}, kalan ${kalan} sahne çekilmez.`,
        onayMetni: 'Filmi bitir',
      });
      if (!evet || !filmOnaydaMi(i)) return;
    }
    filmIsYolla('/api/film/action', govde, { onaydan: filmOnayAni(f) });
  }

  // Onay isteği işlenene kadar durum aynı görünür; bu değer değişince düğmeler yeniden açılır
  function filmOnayAni(f) {
    const x = f && (f.sahneler || []).find(s => s.sahne === f.bekleyen_sahne);
    return f && f.durum === 'onay_bekliyor' ? `${f.bekleyen_sahne} ${x ? x.cekim_sayisi : 0}` : '';
  }

  // =========================================================================
  // 23f.5 OLAYLAR
  // =========================================================================
  function initFilmCekimleri() {
    const dinle = (d, olay, is) => { if (d) d.addEventListener(olay, is); };
    dinle(el.filmCekimler, 'click', (e) => {
      const satir = e.target.closest('[data-cekim]');
      if (satir) { filmCekimIzle(Number(satir.dataset.cekim)); return; }
      const b = e.target.closest('[data-cekim-is]');
      const c = b && filmIzlenenCekimi();
      if (!c) return;
      if (b.dataset.cekimIs === 'kullan') filmCekimiKullan(c.no);
      if (b.dataset.cekimIs === 'indir') filmIzleneniIndir();
      if (b.dataset.cekimIs === 'tohum') {
        filmTohumSec('elle', String(c.tohum));
        if (el.filmBolumTohum && el.filmBolumTohum.scrollIntoView) el.filmBolumTohum.scrollIntoView({ block: 'nearest' });
      }
    });
    dinle(el.filmKapsam, 'change', (e) => {
      if (!e.target.checked) return;
      filmMasa.kapsam = e.target.value;
      filmSahneAyagiYaz();
    });
    dinle(el.btnRetryScene, 'click', filmYenidenCek);
    dinle(el.btnApproveScene, 'click', () => filmOnayla('approve'));
    dinle(el.btnStitchEarly, 'click', () => filmOnayla('stitch'));
  }
