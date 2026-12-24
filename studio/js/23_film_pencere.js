// VideoTurko Studio: 23i. Film pencereleri (senaryoyu yaz, senaryo yapıştır, senaryo özeti, son filmler, günlük) ve film menüsü

  const filmPencereAc = (p) => { if (p) p.style.display = 'flex'; };
  const filmPencereKapat = (p) => { if (p) p.style.display = 'none'; };

  // =========================================================================
  // 23i.1 YENİ SENARYO MASAYA GELİR
  // =========================================================================
  // Masadaki taslağın yerine geçer; önceki hâl bildirimdeki düğmeyle geri gelir. Süren film etkilenmez.
  function filmSenaryoKoy({ sahneler, ad = '', not, tohum = null, en, boy }, mesaj) {
    const onceki = state.autoFilmScenes.length ? filmTaslagiAl() : null;
    const boyut = en && boy ? { en, boy } : { en: filmAyar.en, boy: filmAyar.boy };
    filmTaslagiKoy({ sahneler, ayar: { ...filmAyar, ...boyut, ad, tohum }, not, id: null, secili: 0 });
    filmMasa.sekme = 'sahne';
    filmSirayiDuzelt();
    filmDegisti();
    vtBildir(mesaj, 'hazir', onceki ? { sure: 12000, eylem: { metin: 'Önceki taslağa dön', calistir: () => filmTaslagaDon(onceki) } } : {});
  }

  async function filmTaslagaDon(taslak) {
    filmTaslagiKoy(taslak);
    if (taslak.id) await filmiTazele();
    filmDegisti();
  }

  // Boş masa: süren film sürmeye devam eder, solda "Filmi aç" ile dönülür
  function filmYeni() {
    if (!state.autoFilmScenes.length && !filmMasa.id) { el.autoFilmTitle.focus(); return; }
    const onceki = filmTaslagiAl();
    filmTaslagiKoy({ sahneler: [], ayar: { ...FILM_AYAR_ILK, en: filmAyar.en, boy: filmAyar.boy, fps: filmAyar.fps, tekAsama: filmAyar.tekAsama }, not: '', id: null });
    filmDegisti();
    if (onceki.sahneler.length) vtBildir('Yeni film açıldı.', 'bilgi', { sure: 9000, eylem: { metin: 'Öncekine dön', calistir: () => filmTaslagaDon(onceki) } });
    el.autoFilmTitle.focus();
  }

  function filmOrnekKoy() {
    const ornek = JSON.parse(JSON.stringify(FILM_ORNEK));
    filmSenaryoKoy({ ad: ornek.baslik, sahneler: ornek.sahneler.map((s, i) => filmSahneKur(s, i)), not: el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value : '' }, 'Örnek senaryo masada.');
  }

  async function filmTemizle() {
    const n = state.autoFilmScenes.length;
    if (!n || filmKilitli()) return;
    const evet = await vtOnay({
      baslik: 'Sahneler temizlensin mi?',
      metin: `${n} sahnenin istemi ve ayarları silinir, geri alınamaz. Üretilmiş videolar durur.`,
      onayMetni: 'Sahneleri temizle',
      yikici: true,
    });
    if (!evet || filmKilitli()) return;
    filmTaslagiKoy({ sahneler: [], ayar: { ...filmAyar, ad: '', tohum: null }, id: null });
    filmDegisti();
  }

  // =========================================================================
  // 23i.2 SENARYOYU YAZ
  // =========================================================================
  function filmYazarModeliSec(ad) {
    state.aiFilmModelVariant = ad === 'uncensored' ? 'uncensored' : 'censored';
    document.querySelectorAll('#aiFilmVariantGrid button').forEach((b) => {
      const secili = b.dataset.aiFilmVariant === state.aiFilmModelVariant;
      b.classList.toggle('active', secili);
      b.setAttribute('aria-pressed', String(secili));
    });
  }

  function filmYazarHatasi(metin) {
    filmGoster(document.getElementById('aiFilmHatasi'), !!metin);
    filmMetin(document.getElementById('aiFilmHataMetni'), metin);
  }

  async function filmYazariAc() {
    filmYazarModeliSec(state.aiModelVariant);
    filmYazarHatasi('');
    filmPencereAc(el.autoFilmAiWriterModal);
    if (el.aiFilmStoryInput) el.aiFilmStoryInput.focus();
    let v = null;
    try { v = (await filmIste('/api/prompt/status')).variants; } catch (e) { v = null; }
    if (!v) return;
    const yok = (ad) => !!v[ad] && v[ad].ready === false;
    document.querySelectorAll('#aiFilmVariantGrid button').forEach((b) => {
      b.disabled = yok(b.dataset.aiFilmVariant);
      b.title = b.disabled ? 'Kurulu değil' : '';
    });
    if (yok('censored') && yok('uncensored')) filmYazarHatasi('Senaryo modeli kurulu değil. Kurmak için: py -3 scripts/llm_hazirla.py');
    else if (yok(state.aiFilmModelVariant)) filmYazarModeliSec(yok('censored') ? 'uncensored' : 'censored');
  }

  function filmYazarSuruyor(evet) {
    filmGoster(document.getElementById('aiFilmDoner'), evet);
    filmMetin(el.btnConfirmAutoFilmAiWriterText, evet ? 'Senaryo yazılıyor' : 'Senaryoyu yaz');
    if (el.btnConfirmAutoFilmAiWriter) el.btnConfirmAutoFilmAiWriter.disabled = evet;
  }

  async function filmSenaryoYaz() {
    const hikaye = el.aiFilmStoryInput ? el.aiFilmStoryInput.value.trim() : '';
    if (!hikaye) { vtAlanHatasi(el.aiFilmStoryInput, 'Hikâye boş. Bir iki cümle yazın.'); return; }
    filmYazarHatasi('');
    filmYazarSuruyor(true);
    try {
      const data = await filmIste('/api/film/generate_script', {
        story: hikaye,
        scene_count: parseInt(el.aiFilmSceneCount.value, 10) || 3,
        model_variant: state.aiFilmModelVariant || 'censored',
        connection_mode: el.aiFilmConnectionMode.value,
        visual_style: el.aiFilmVisualStyle.value,
        include_audio: el.chkAiFilmIncludeAudio.checked,
      });
      const sahneler = (data.scenes || []).slice(0, FILM_SAHNE_SINIRI).map((s, i) => filmSahneKur(s, i));
      if (!sahneler.length) throw Object.assign(new Error('Model yanıt vermedi, yeniden deneyin.'), { kod: 500 });
      filmPencereKapat(el.autoFilmAiWriterModal);
      filmSenaryoKoy({ sahneler, ad: data.title || '', not: data.character_note || (el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value : '') }, `${sahneler.length} sahnelik senaryo hazır.`);
    } catch (e) {
      const metin = e.kod === 409 ? 'Üretim sürerken senaryo yazılamaz, bitince deneyin.'
        : (/kurulu|bulunamad|hazirla/i.test(e.message) ? 'Senaryo modeli kurulu değil. Kurmak için: py -3 scripts/llm_hazirla.py' : e.message);
      if (el.autoFilmAiWriterModal.style.display === 'none') vtBildir(metin, 'dikkat'); else filmYazarHatasi(metin);
    } finally {
      filmYazarSuruyor(false);
    }
  }

  // =========================================================================
  // 23i.3 SENARYO YAPIŞTIR
  // =========================================================================
  function filmYapistirAc() {
    if (el.autoFilmImportTextarea) { el.autoFilmImportTextarea.value = ''; vtAlanHatasi(el.autoFilmImportTextarea, ''); }
    filmPencereAc(el.autoFilmImportModal);
    if (el.autoFilmImportTextarea) el.autoFilmImportTextarea.focus();
  }

  function filmYapistirilaniKoy() {
    const okunan = filmSenaryoAyristir(el.autoFilmImportTextarea.value);
    if (!okunan.sahneler.length) {
      vtAlanHatasi(el.autoFilmImportTextarea, 'Metinde sahne bulunamadı. Senaryonun tamamını yapıştırdığınızı denetleyin.');
      return;
    }
    const fazla = okunan.sahneler.length - FILM_SAHNE_SINIRI;
    const sahneler = okunan.sahneler.slice(0, FILM_SAHNE_SINIRI);
    filmPencereKapat(el.autoFilmImportModal);
    filmSenaryoKoy({
      sahneler, ad: okunan.baslik || '', tohum: okunan.tohum, en: okunan.en, boy: okunan.boy,
      not: el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value : '',
    }, fazla > 0 ? `İlk ${FILM_SAHNE_SINIRI} sahne alındı; bir filmde en çok ${FILM_SAHNE_SINIRI} sahne olur.` : `${sahneler.length} sahne ayrıldı.`);
    filmOzetiAc(okunan.aciklama);
  }

  // =========================================================================
  // 23i.4 SENARYO ÖZETİ
  // =========================================================================
  // Sahnede ne olduğu: Türkçe anlatım varsa o, yoksa istemin ses tarifinden önceki kısmı
  function filmSahneOzeti(s) {
    const a = s.anlatim_tr || {};
    const dilimler = (Array.isArray(a.dilimler) ? a.dilimler : []).map(d => String(d.aksiyon || d.eylem || d.metin || d.aciklama || '').trim()).filter(Boolean);
    const ozet = String(a.ozet || '').trim();
    if (ozet && dilimler.length && !ozet.includes(dilimler[0]) && ozet.length < 60) return `${ozet} ${dilimler.join(' ')}`;
    return ozet || dilimler.join(' ') || s.prompt.replace(/audio:[\s\S]*$/i, '').trim();
  }

  function filmOzetiYaz() {
    const s = state.autoFilmScenes;
    const tohumlar = new Set(s.map((_, i) => (filmdekiSahne(i) || {}).tohum).filter(t => t !== null && t !== undefined));
    filmMetin(el.spMetaScenes, String(s.length));
    filmMetin(el.spMetaDuration, vtSayac(filmToplamSn()));
    filmMetin(el.spMetaSeed, filmAyar.tohum !== null ? String(filmAyar.tohum) : (tohumlar.size === 1 ? String([...tohumlar][0]) : (tohumlar.size ? 'sahneye göre' : 'rastgele')));
    filmBoyutSec(el.spSettingResolution, filmAyar.en, filmAyar.boy);
    if (el.spSettingFps) el.spSettingFps.value = String(filmAyar.fps);
    if (el.spSettingTurbo) el.spSettingTurbo.checked = filmAyar.tekAsama;
    filmGoster(el.spTekAsamaSatiri, filmTekAsamaSorulurMu());
    const kilitli = filmKilitli();
    [el.spSettingResolution, el.spSettingFps, el.spSettingTurbo].forEach(d => { if (d) d.disabled = kilitli; });
    filmGoster(el.btnStartFromScriptPreview, filmUretimGerekli());
    filmYaz(el.scriptPreviewScenesContainer, s.map((x, i) => {
      const ses = String((x.anlatim_tr && x.anlatim_tr.sesler) || filmSesTarifi(x) || '').trim();
      return `<li>
        ${vtPlaka(i + 1, filmSahneDurumu(i))}
        <div>
          <p class="film-ozet-bas-satir"><strong>${vtKacis(x.name)}</strong><span>${i ? `Geçiş: ${VT_GECIS_ADI[x.baglanti] || ''}, ` : ''}${vtSureKare(x.frames)}</span></p>
          <p>${vtKacis(filmSahneOzeti(x)) || 'İstemi boş.'}</p>
          ${ses ? `<p class="film-ozet-ses">Ses: ${vtKacis(ses)}</p>` : ''}
          ${x.prompt.trim() ? `<details class="katlanir"><summary>İstemi göster</summary><p class="film-ozet-istem">${vtKacis(x.prompt)}</p></details>` : ''}
        </div>
      </li>`;
    }).join(''));
  }

  function filmOzetiAc(aciklama = '') {
    if (!state.autoFilmScenes.length) { vtBildir('Henüz sahne yok. Sahne ekleyin ya da senaryo yapıştırın.', 'dikkat'); return; }
    filmMetin(el.scriptPreviewModalSubtitle, [filmAyar.ad.trim(), String(aciklama || '').trim()].filter(Boolean).join('. '));
    filmGoster(el.scriptPreviewModalSubtitle, !!(filmAyar.ad.trim() || aciklama));
    filmOzetiYaz();
    filmPencereAc(el.autoFilmScriptPreviewModal);
    const govde = el.scriptPreviewScenesContainer && el.scriptPreviewScenesContainer.parentElement;
    if (govde) govde.scrollTop = 0;
  }

  // =========================================================================
  // 23i.5 SON FİLMLER VE GÜNLÜK
  // =========================================================================
  async function filmSonlariAc() {
    const filmler = await filmSonlariAl();
    if (!filmler.length) { vtBildir('Henüz film yok.', 'bilgi'); return; }
    const p = vtPencere({
      baslik: 'Son filmler',
      sinif: 'film-pencere-sonlar',
      govde: `<div class="liste">${filmler.map(f => filmSatiriHtml(f, f.film_id)).join('')}</div>`,
      dugmeler: '<button class="dugme" value="">Kapat</button>',
    });
    if (!p) return;
    const { deger } = await p.sonuc;
    if (deger && deger !== filmMasa.id) filmAc(deger);
  }

  function filmGunlukAc() {
    const f = filmMasa.film || {};
    const metin = Array.isArray(f.log_tail) ? f.log_tail.join('\n') : String(f.log_tail || '');
    vtPencere({
      baslik: 'Günlük',
      sinif: 'film-pencere-gunluk',
      govde: `<pre class="gunluk-govde" tabindex="0">${vtKacis(metin.trim() || 'Günlük boş.')}</pre>`,
      dugmeler: '<button type="button" class="dugme" data-kopyala=".film-pencere-gunluk .gunluk-govde">Kopyala</button><button class="dugme" value="" autofocus>Kapat</button>',
    });
  }

  // =========================================================================
  // 23i.6 OLAYLAR
  // =========================================================================
  function initFilmPencereleri() {
    const tikla = (d, is) => { if (d) d.addEventListener('click', is); };
    const kapananlar = [
      [el.autoFilmAiWriterModal, el.btnCloseAutoFilmAiWriterModal, el.btnCancelAutoFilmAiWriterModal],
      [el.autoFilmImportModal, el.btnCloseAutoFilmImportModal, el.btnCancelAutoFilmImportModal],
      [el.autoFilmScriptPreviewModal, el.btnCloseScriptPreviewModal, el.btnDismissScriptPreview],
    ];
    kapananlar.forEach(([p, ...dugmeler]) => {
      dugmeler.forEach(d => tikla(d, () => filmPencereKapat(p)));
      tikla(p, (e) => { if (e.target === p) filmPencereKapat(p); });
    });
    tikla(el.btnAutoFilmAiWriter, filmYazariAc);
    tikla(el.btnFilmBosYaz, filmYazariAc);
    tikla(el.btnConfirmAutoFilmAiWriter, filmSenaryoYaz);
    document.querySelectorAll('#aiFilmVariantGrid button').forEach(b => tikla(b, () => filmYazarModeliSec(b.dataset.aiFilmVariant)));
    tikla(el.btnAutoFilmImport, filmYapistirAc);
    tikla(el.btnFilmBosYapistir, filmYapistirAc);
    tikla(el.btnConfirmAutoFilmImport, filmYapistirilaniKoy);
    tikla(el.btnAutoFilmSample, filmOrnekKoy);
    tikla(el.btnAutoFilmBatchEnhance, filmSahneleriCevir);
    tikla(el.btnAutoFilmClear, filmTemizle);
    tikla(el.btnFilmOzeti, () => filmOzetiAc());
    tikla(el.btnYeniFilm, filmYeni);
    tikla(el.btnSonFilmler, filmSonlariAc);
    tikla(el.btnStartFromScriptPreview, () => { filmPencereKapat(el.autoFilmScriptPreviewModal); filmUret(); });
    const ayar = (d, yaz) => { if (d) d.addEventListener('change', () => { yaz(); filmDegisti(); filmOzetiYaz(); }); };
    ayar(el.spSettingResolution, () => { [filmAyar.en, filmAyar.boy] = el.spSettingResolution.value.split('x').map(Number); });
    ayar(el.spSettingFps, () => { filmAyar.fps = Number(el.spSettingFps.value) || 24; });
    ayar(el.spSettingTurbo, () => { filmAyar.tekAsama = el.spSettingTurbo.checked; });
    if (el.filmSonlarListe) el.filmSonlarListe.addEventListener('click', (e) => {
      const b = e.target.closest('[data-film]');
      if (b) filmAc(b.dataset.film);
    });
    document.querySelectorAll('[data-film-gunluk]').forEach(b => tikla(b, filmGunlukAc));
  }
