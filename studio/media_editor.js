/* VideoTurko Studio: Düzenle penceresi. Kesme, oran, hız ve ses değişiklikleri ön izlemede hemen görünür ve duyulur;
   kaydedince asıl video durur, sonuç ayrı bir dosya olur. Ortak işler js/24_medya_islem.js ve js/24_medya_kesit.js dosyasında. */
(function () {
  'use strict';

  const d = (id) => document.getElementById(id);
  const ORAN = { '9:16': [9, 16], '1:1': [1, 1], '16:9': [16, 9] };
  const acik = { kaynak: null, kesit: null, ses: null, sesYolu: '', ornekYolu: '', hata: '' };
  let pencere = null;
  let video = null;

  const secili = (ad) => (d('meForm').querySelector(`input[name="${ad}"]:checked`) || {}).value;
  const sesTuru = () => d('meAudioMode').value;
  const sure = () => (isFinite(video.duration) ? video.duration || 0 : 0);

  // =========================================================================
  // AYARLAR
  // =========================================================================
  function ayarlar() {
    const { bas, son } = acik.kesit;
    return {
      trim_start: bas > 0.01 ? Number(bas.toFixed(3)) : 0,
      trim_end: son < sure() - 0.01 ? Number(son.toFixed(3)) : null,
      crop_aspect: secili('oran'),
      speed: Number(secili('hiz')),
      reverse: d('chkMeReverse').checked,
      audio_mode: sesTuru() === 'ai_audio' ? 'keep' : sesTuru(),
      audio_path: acik.sesYolu,
    };
  }

  const degisti = (a) => a.trim_start > 0 || a.trim_end !== null || a.crop_aspect !== 'original'
    || a.speed !== 1 || a.reverse || a.audio_mode !== 'keep';

  // Sunucunun kırpma kuralı (studio/media_editor.py): ortadan, çift sayıya yuvarlanır
  function sonucOlcusu() {
    const [w, h] = [video.videoWidth, video.videoHeight];
    const o = ORAN[secili('oran')];
    if (!w || !o) return [w, h];
    const cift = (x) => Math.floor(x / 2) * 2;
    return [cift(Math.min(w, (h * o[0]) / o[1])), cift(Math.min(h, (w * o[1]) / o[0]))];
  }

  function sonucSuresi() {
    const sn = (acik.kesit.son - acik.kesit.bas) / Number(secili('hiz'));
    return sesTuru() === 'replace' && acik.ses && acik.ses.duration ? Math.min(sn, acik.ses.duration) : sn;
  }

  // =========================================================================
  // EKRAN
  // =========================================================================
  function yaz() {
    if (!pencere || pencere.style.display === 'none' || !acik.kaynak) return;
    const a = ayarlar();
    const sn = sonucSuresi();
    const [w, h] = sonucOlcusu();
    d('meSonuc').textContent = sure() ? `${sn < 60 ? `${vtSayi(sn)} sn` : vtKisaSure(sn)}, ${w}x${h}` : '';

    const o = ORAN[a.crop_aspect];
    const maske = d('meKirpma');
    maske.hidden = !o || !video.videoWidth;
    if (o) {
      const kap = maske.parentElement.style;
      kap.setProperty('--en', video.videoWidth);
      kap.setProperty('--boy', video.videoHeight);
      kap.setProperty('--ow', o[0]);
      kap.setProperty('--oh', o[1]);
    }

    const seslendir = sesTuru() === 'ai_audio';
    d('meAudioUploadRow').hidden = sesTuru() !== 'replace';
    d('meAiAudioPanel').hidden = !seslendir;
    const mms = d('meTtsEngine').value === 'mms';
    d('meMmsNot').hidden = !mms;
    d('meChatterboxAyar').hidden = mms;

    const dugme = d('btnRunMediaEdit');
    dugme.textContent = seslendir ? 'Seslendir' : 'Kaydet';
    dugme.disabled = !!medyaIsi || !sure() || (!seslendir && !degisti(a));
    d('meIlerleme').hidden = !medyaIsi;
    if (medyaIsi) d('meIlerleme').firstElementChild.style.setProperty('--dolu', `${medyaIsi.yuzde}%`);
    d('meNot').textContent = medyaIsi ? `${medyaIlerlemeMetni()}. Pencereyi kapatabilirsiniz, iş sürer.` : 'Sonuç ayrı bir video olarak kaydedilir.';
    d('btnCancelMediaEditor').textContent = medyaIsi ? 'Kapat' : 'Vazgeç';
    d('meHata').hidden = !acik.hata;
    d('meHata').innerHTML = acik.hata ? `${ikon('uyari')}<div>${acik.hata}</div>` : '';
  }

  function onizlemeyiAyarla() {
    video.playbackRate = Number(secili('hiz')) || 1;
    video.muted = sesTuru() === 'mute' || (sesTuru() === 'replace' && !!acik.sesYolu);
    sesiEsle();
  }

  // Dosyadan eklenen ses videoyla birlikte çalar; kendi hızında, kesilen yerin başından
  function sesiEsle() {
    if (!acik.ses) return;
    const an = Math.max(0, (video.currentTime - acik.kesit.bas) / (video.playbackRate || 1));
    const calsin = sesTuru() === 'replace' && !video.paused && an < (acik.ses.duration || 0);
    if (Math.abs(acik.ses.currentTime - an) > 0.25 || video.paused) acik.ses.currentTime = Math.min(an, acik.ses.duration || 0);
    if (calsin && acik.ses.paused) acik.ses.play().catch(() => {});
    if (!calsin && !acik.ses.paused) acik.ses.pause();
  }

  function kesitDegisti({ bas, son }) {
    [['meTrimStart', bas], ['meTrimEnd', son]].forEach(([id, sn]) => {
      const g = d(id);
      g.max = sure().toFixed(1);
      if (document.activeElement !== g) g.value = sn.toFixed(1);
    });
    yaz();
  }

  // =========================================================================
  // DOSYALAR
  // =========================================================================
  function dosyaOku(dosya) {
    return new Promise((tamam, hata) => {
      const okuyucu = new FileReader();
      okuyucu.onload = () => tamam(okuyucu.result);
      okuyucu.onerror = () => hata(new Error('Dosya okunamadı.'));
      okuyucu.readAsDataURL(dosya);
    });
  }

  async function sesYukle(dosya, durum, not) {
    if (dosya.size > 35e6) throw new Error('Dosya çok büyük, en çok 35 MB olabilir.');
    durum.textContent = 'Yükleniyor';
    not.hidden = true;
    const veri = await medyaIstek('/api/upload_audio', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: dosya.name, data: await dosyaOku(dosya) }),
    });
    durum.textContent = dosya.name;
    return veri.path;
  }

  function dosyaAlani(girdi, bosMetin, yuklendi) {
    const alan = girdi.closest('.yukleme');
    const durum = d(girdi.id.replace('Input', 'Status'));
    const not = d(girdi.id.replace('Input', 'Not'));
    const al = async (dosya) => {
      if (!dosya) return;
      vtAlanHatasi(alan, '');
      try {
        const yol = await sesYukle(dosya, durum, not);
        alan.classList.add('dolu');
        yuklendi(yol, dosya);
      } catch (hata) {
        durum.textContent = bosMetin;
        not.hidden = false;
        alan.classList.remove('dolu');
        yuklendi('', null);
        const metin = /formatı/.test(hata.message) ? 'Bu ses dosyası açılamadı. MP3, WAV ya da M4A kullanın.' : (hata.sunucu ? 'Ses dosyası yüklenemedi, yeniden deneyin.' : hata.message);
        vtAlanHatasi(alan, metin);
      }
      girdi.value = '';
      onizlemeyiAyarla();
      yaz();
    };
    girdi.addEventListener('change', () => al(girdi.files && girdi.files[0]));
    alan.addEventListener('dragover', (e) => { e.preventDefault(); alan.classList.add('dragover'); });
    alan.addEventListener('dragleave', () => alan.classList.remove('dragover'));
    alan.addEventListener('drop', (e) => { e.preventDefault(); alan.classList.remove('dragover'); al(e.dataTransfer.files[0]); });
  }

  function sesiBirak() {
    if (!acik.ses) return;
    acik.ses.pause();
    URL.revokeObjectURL(acik.ses.src);
    acik.ses = null;
  }

  // =========================================================================
  // KAYDET
  // =========================================================================
  function eksik() {
    if (sesTuru() === 'replace' && !acik.sesYolu) return [d('meSesAlani'), 'Ses dosyası seçin.'];
    if (sesTuru() !== 'ai_audio') return null;
    if (!d('meTtsText').value.trim() && !d('meSfxPrompt').value.trim()) return [d('meTtsText'), 'Konuşma ya da ses efekti yazın.'];
    const ornek = acik.ornekYolu && d('meTtsEngine').value === 'chatterbox';
    if (ornek && !d('chkMeSesIzni').checked) return [d('meIzinSatiri'), 'Ses örneğini kullanmak için izin kutusunu işaretleyin.'];
    return null;
  }

  // Seslendirirken kesme, oran ve hız da uygulanır: önce düzenlenir, sonra sonucun üstüne konuşma eklenir
  function adimlar(kaynak) {
    const a = ayarlar();
    const liste = [];
    if (degisti(a)) {
      liste.push({ rota: '/api/media/edit', evreler: ['Düzenleniyor'], istek: () => ({ video_path: kaynak.yol, ...a }) });
    }
    if (sesTuru() === 'ai_audio') {
      const chatterbox = d('meTtsEngine').value === 'chatterbox';
      const ses = {
        tts_text: d('meTtsText').value.trim(),
        tts_lang: d('meTtsLang').value,
        tts_engine: d('meTtsEngine').value,
        exaggeration: Number(secili('duygu')),
        voice_pitch: d('meVoicePitch').value,
        ref_audio_path: chatterbox ? acik.ornekYolu : '',
        sfx_prompt: d('meSfxPrompt').value.trim(),
        mix_mode: secili('karisim'),
      };
      liste.push({ rota: '/api/audio/generate', evreler: ['Seslendiriliyor'], istek: (once) => ({ video_path: once ? once.url : kaynak.yol, ...ses }) });
    }
    return liste;
  }

  async function kaydet() {
    const sorun = eksik();
    if (sorun) {
      vtAlanHatasi(...sorun);
      const girdi = sorun[0].querySelector('input');
      if (girdi) girdi.focus();
      return;
    }
    const kaynak = acik.kaynak;
    const seslendir = sesTuru() === 'ai_audio';
    video.pause();
    acik.hata = '';
    try {
      const veri = await medyaIsYurut({
        ad: seslendir ? 'Video seslendiriliyor' : 'Video düzenleniyor',
        gunluk: seslendir ? 'Seslendirme' : 'Düzenleme',
        alan: kaynak.alan,
      }, adimlar(kaynak));
      const acikti = acik.kaynak === kaynak;
      if (acikti) kapat();
      medyaSonucuVer(kaynak, veri, { oynat: acikti, ek: seslendir ? 'seslendirilmiş' : 'düzenlenmiş' });
      if (acikti) vtBildir(`${seslendir ? 'Seslendirilmiş' : 'Düzenlenmiş'} video kaydedildi. Aslı duruyor.`, 'hazir');
      else medyaHaberVer(`${seslendir ? 'Seslendirilmiş' : 'Düzenlenmiş'} video hazır`, kaynak);
    } catch (hata) {
      const baslik = seslendir ? 'Video seslendirilemedi.' : 'Video düzenlenemedi.';
      if (acik.kaynak === kaynak) {
        acik.hata = `<strong>${baslik}</strong> ${vtKacis(medyaHataMetni(hata))}`;
        yaz();
      } else vtBildir(medyaHataMetni(hata), 'dikkat', { baslik });
    }
  }

  // =========================================================================
  // AÇ, KAPAT
  // =========================================================================
  function ac(yol, hedef = 'main') {
    if (!yol) { vtBildir('Önce bir video açın.', 'bilgi'); return; }
    const kaynak = medyaKaynagi(yol, hedef);
    d('meForm').reset();
    sesiBirak();
    Object.assign(acik, { kaynak, sesYolu: '', ornekYolu: '', hata: '' });
    [['meAudioFileInput', 'Ses dosyası seçin'], ['meRefAudioInput', 'Ses örneği ekle']].forEach(([id, metin]) => {
      d(id.replace('Input', 'Status')).textContent = metin;
      d(id.replace('Input', 'Not')).hidden = false;
      d(id).closest('.yukleme').classList.remove('dolu');
    });
    ['meSesAlani', 'meOrnekAlani', 'meTtsText', 'meIzinSatiri'].forEach(id => vtAlanHatasi(d(id), ''));
    d('meIzinSatiri').hidden = true;
    d('meAd').textContent = kaynak.ad;
    pencere.style.display = 'flex';
    acik.kesit.sifirla();
    onizlemeyiAyarla();
    medyaOnizle(video, kaynak, d('meHazirlik'));
    yaz();
  }

  function kapat() {
    acik.kaynak = null;
    sesiBirak();
    medyaBirak(video);
    pencere.style.display = 'none';
  }

  document.addEventListener('DOMContentLoaded', () => {
    pencere = d('mediaEditorModal');
    video = d('mediaEditorPreview');
    if (!pencere || !pencere.toggleAttribute || !d('meForm')) return;      // birim testlerin eksik sayfasında kurulmaz
    window.vtOpenMediaEditor = ac;

    vtOynatici(video, d('meCubuk'));
    acik.kesit = medyaKesit(d('meKesit'), video, kesitDegisti);
    video.addEventListener('loadedmetadata', () => {
      acik.kesit.sifirla();
      onizlemeyiAyarla();
      yaz();
      acik.kesit.kareleriCiz(video.currentSrc);
    });
    video.addEventListener('error', () => { if (video.getAttribute('src')) medyaHazirlik(d('meHazirlik'), 'Video açılamadı. Dosya bozuk ya da silinmiş olabilir.'); });
    ['play', 'pause', 'seeked', 'timeupdate', 'ratechange'].forEach(olay => video.addEventListener(olay, sesiEsle));

    d('meForm').addEventListener('submit', (e) => e.preventDefault());
    d('meForm').addEventListener('change', () => { onizlemeyiAyarla(); yaz(); });
    [['meTrimStart', 'bas'], ['meTrimEnd', 'son']].forEach(([id, uc]) => {
      d(id).addEventListener('input', () => { const n = parseFloat(d(id).value); if (isFinite(n) && sure()) acik.kesit.ayarla(uc, n); });
      d(id).addEventListener('change', () => { d(id).value = acik.kesit[uc].toFixed(1); });
    });
    d('btnMeSetStart').addEventListener('click', () => acik.kesit.ayarla('bas', video.currentTime));
    d('btnMeSetEnd').addEventListener('click', () => acik.kesit.ayarla('son', video.currentTime));

    dosyaAlani(d('meAudioFileInput'), 'Ses dosyası seçin', (yol, dosya) => {
      sesiBirak();
      acik.sesYolu = yol;
      if (!yol) return;
      acik.ses = new Audio(URL.createObjectURL(dosya));
      acik.ses.addEventListener('loadedmetadata', yaz);
    });
    dosyaAlani(d('meRefAudioInput'), 'Ses örneği ekle', (yol) => {
      acik.ornekYolu = yol;
      d('meIzinSatiri').hidden = !yol;
    });

    d('btnRunMediaEdit').addEventListener('click', kaydet);
    [d('btnCloseMediaEditor'), d('btnCancelMediaEditor')].forEach(b => b.addEventListener('click', kapat));
    pencere.addEventListener('pointerdown', (e) => { if (e.target === pencere) kapat(); });
    d('btnMeSwitchToEnhance').addEventListener('click', () => {
      const { yol, hedef } = acik.kaynak;
      kapat();
      window.vtOpenEnhanceForSource(yol, hedef);
    });
    medyaPencereleri.push(yaz);

    const ana = d('btnOpenMediaEditor');
    if (ana) ana.addEventListener('click', () => ac(medyaAnaVideo(), 'main'));
    const birlesik = d('btnOpenStitchedMediaEditor');
    if (birlesik) birlesik.addEventListener('click', () => ac(medyaBirlesikVideo(), 'stitched'));
  });
})();
