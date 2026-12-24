// VideoTurko Studio: 30e. Mini dizide ilk ve son kareler (üret, çıkar, eksikleri sırayla üret) ve istem çevirisi

  // suren: { bolum, sira, hedef: 'hero' | 'end', toplam, biten, bas }
  const diziKare = { suren: null, dur: false };
  const DIZI_KARE_IZI = 'vt_series_sb_batch';       // toplu üretim sayfa yenilenince durur; açılışta bildirilir

  // İlk karesi olmayan zincir sahnesi önceki sahnenin son karesinden başlar (sunucuda da kural budur)
  const diziZincirMi = (i) => { const s = diziSahne(i); return !!s && i > 0 && s.baglanti === 'zincir' && !s.hero_url; };

  // İlk karesi beklenen ama olmayan sahneler: zincir ve "ilk karesiz" sahneye kare üretilmez
  const diziEksikKareler = () => diziSahneler().map((s, i) => i).filter(i => {
    const s = diziSahne(i);
    return !s.hero_image && s.baglanti !== 'metin' && !(i > 0 && s.baglanti === 'zincir');
  });

  const diziGorselModeli = () => (diziSeri() || {}).storyboard_engine || 'z_image_turbo';

  function diziReferansEksik(i) {
    if (!diziGorselModeli().startsWith('qwen_edit')) return false;
    const kadro = diziKadro();
    const s = diziSahne(i) || {};
    return !(window.vtSeriesQwenRefs || []).some(Boolean) && !(s.cast_ids || []).some(id => (kadro.find(k => k.id === id) || {}).ref_image);
  }

  // =========================================================================
  // 30e.1 TEK KARE
  // =========================================================================
  async function diziKareCek(i, hedef, { toplam = 1, biten = 0 } = {}) {
    const b = diziBolum();
    const s = diziSahne(i);
    diziKare.suren = { bolum: b, sira: i, hedef, toplam, biten, bas: Date.now() };
    const kare = hedef === 'end' ? 'son karesi' : 'ilk karesi';
    vtDurum('dizi', { metin: `Sahne ${i + 1}, ${kare} üretiliyor`, oran: toplam > 1 ? biten / toplam : 0, durum: 'cekiliyor', alan: 'dizi' });
    diziEkraniYaz();
    try {
      const data = await filmIste('/api/series/episode/storyboard', {
        series_id: diziMasa.id,
        episode_no: b.episode_no,
        scene_no: s.scene_no || i + 1,
        target: hedef,
        ...(hedef === 'end' ? { end_prompt: s.end_prompt || '' } : { hero_prompt: s.hero_prompt || '' }),
        engine: diziGorselModeli(),
        ref_images: (window.vtSeriesQwenRefs || []).filter(Boolean),
      });
      const yeni = ((data.series.episodes || []).find(x => x.episode_no === b.episode_no) || { scenes: [] }).scenes[i] || {};
      diziGorselYenilendi(hedef === 'end' ? yeni.end_url : yeni.hero_url);
      diziYerineKoy(data.series);
      return true;
    } finally {
      diziKare.suren = null;
      if (!diziCalisan.id) vtDurum('dizi', null);
    }
  }

  // Ekran kartı hatasının cümlesi motor hata listesinden gelir; öteki iletiler olduğu gibi
  function diziKareHatasi(e, i, hedef) {
    const metin = e.kod === 409 || e.kod === 400 || e.kod === 0 ? diziHataMetni(e) : (/VT-E|VRAM|bellek/i.test(e.message) ? vtMotorHatasi(e.message) : diziHataMetni(e));
    vtBildir(metin, 'dikkat', { baslik: `Sahne ${i + 1}, ${hedef === 'end' ? 'son' : 'ilk'} karesi üretilemedi` });
  }

  function diziKareUret(i = diziMasa.sahne, hedef = 'hero') {
    const s = diziSahne(i);
    if (!s || diziMasa.istek) return null;
    const alan = diziEl(hedef === 'end' ? 'diziSonKareIstemi' : 'diziIlkKareIstemi');
    if (hedef === 'end' && !(s.end_prompt || '').trim()) { vtAlanHatasi(alan, 'Son karenin istemi boş. Sahnenin nasıl biteceğini yazın.'); return null; }
    if (hedef === 'hero' && !(s.hero_prompt || '').trim() && !(s.prompt || '').trim()) { vtAlanHatasi(alan, 'İlk karenin istemi boş. Görüntüyü yazın.'); return null; }
    if (diziReferansEksik(i) && !(hedef === 'end' && s.hero_image)) { vtBildir('Qwen-Image-Edit için en az 1 referans görseli ekleyin.', 'dikkat'); return null; }
    if (hedef === 'end') s.use_flf = true;
    diziMasa.izle = 'sahne';
    return diziIstek('kare', () => diziKareCek(i, hedef), { hata: (e) => diziKareHatasi(e, i, hedef) });
  }

  async function diziKareCikar(i = diziMasa.sahne, hedef = 'hero') {
    const s = diziSahne(i);
    if (!s || diziMasa.istek) return;
    const ad = hedef === 'end' ? 'Son kare' : 'İlk kare';
    const evet = await vtOnay({
      baslik: `${ad} çıkarılsın mı?`,
      metin: `Sahne ${i + 1} bu görseli kullanmaz. Dosyası dizinin klasöründe kalır; yenisini üretebilirsiniz.`,
      onayMetni: hedef === 'end' ? 'Son kareyi çıkar' : 'İlk kareyi çıkar',
    });
    if (!evet) return;
    await diziIstek('kare-cikar', async () => {
      const data = await filmIste('/api/series/episode/storyboard/delete', { series_id: diziMasa.id, episode_no: diziBolum().episode_no, scene_no: s.scene_no || i + 1, target: hedef });
      diziYerineKoy(data.series);
    });
  }

  // =========================================================================
  // 30e.2 EKSİK İLK KARELER
  // =========================================================================
  const diziKapanmaUyarisi = (e) => { e.preventDefault(); e.returnValue = ''; };

  function diziIziYaz(b) {
    try {
      if (b) localStorage.setItem(DIZI_KARE_IZI, JSON.stringify({ series_id: diziMasa.id, episode_no: b.episode_no, at: Date.now() }));
      else localStorage.removeItem(DIZI_KARE_IZI);
    } catch (e) { /* depolama kapalı */ }
    if (typeof window.addEventListener !== 'function') return;
    window[b ? 'addEventListener' : 'removeEventListener']('beforeunload', diziKapanmaUyarisi);
  }

  async function diziEksikKareleriUret() {
    const liste = diziEksikKareler();
    if (!liste.length || diziMasa.istek) return;
    const istemsiz = liste.find(i => !(diziSahne(i).hero_prompt || '').trim() && !(diziSahne(i).prompt || '').trim());
    if (istemsiz !== undefined) { diziSahneSec(istemsiz, { sahnede: true }); vtAlanHatasi(diziEl('diziIlkKareIstemi'), 'İlk karenin istemi boş. Görüntüyü yazın.'); return; }
    if (liste.some(diziReferansEksik)) { vtBildir('Qwen-Image-Edit için en az 1 referans görseli ekleyin.', 'dikkat'); return; }
    const b = diziBolum();
    let son = -1;
    let koptu = false;          // sayfa yenilendi ya da sunucu kapandı: iz kalır, açılınca söylenir
    diziKare.dur = false;
    diziIziYaz(b);
    await diziIstek('kare', async () => {
      for (let k = 0; k < liste.length && !diziKare.dur; k += 1) {
        son = liste[k];
        if (diziBolum().episode_no !== b.episode_no) break;
        diziMasa.sahne = son;
        diziMasa.izle = 'sahne';
        await diziKareCek(son, 'hero', { toplam: liste.length, biten: k });
      }
      const kalan = diziEksikKareler().length;
      diziHaberKare(kalan ? `İlk kare üretimi durduruldu, ${liste.length - kalan}/${liste.length} hazır.` : 'İlk kareler hazır.', kalan ? 'info' : 'success');
    }, { hata: (e) => { koptu = !e.kod; diziKareHatasi(e, son, 'hero'); } });
    if (koptu) window.removeEventListener('beforeunload', diziKapanmaUyarisi);
    else diziIziYaz(null);
  }

  function diziHaberKare(metin, tur) {
    if (vtAlan === 'dizi' && !document.hidden) vtBildir(metin, tur);
    sendDesktopNotification(metin, '', tur, 'dizi');
  }

  // Sayfa toplu üretim sürerken yenilendiyse kalan sayısı söylenir
  function diziYarimKareleriBildir() {
    let iz = null;
    try { iz = JSON.parse(localStorage.getItem(DIZI_KARE_IZI) || 'null'); } catch (e) { iz = null; }
    if (!iz || !iz.series_id) return;
    diziIziYaz(null);
    const s = diziMasa.liste.find(x => x.series_id === iz.series_id);
    const b = s && (s.episodes || []).find(x => Number(x.episode_no) === Number(iz.episode_no));
    if (!b) return;
    diziAc(s.series_id, b.episode_no);
    const kalan = diziEksikKareler().length;
    if (!kalan) return;
    vtBildir(`İlk kare üretimi yarıda kaldı, ${kalan} sahne daha var.`, 'dikkat', { sure: 15000, eylem: { metin: 'Kalanları üret', calistir: diziEksikKareleriUret } });
  }

  // =========================================================================
  // 30e.3 İNGİLİZCEYE ÇEVİR
  // =========================================================================
  async function diziCevir() {
    const s = diziSahne();
    if (!s) return;
    const alanlar = [['hero_prompt', 'hero_image'], ['prompt', 'video_prompt'], ['end_prompt', 'hero_image']].filter(([a]) => (s[a] || '').trim());
    if (!alanlar.length) { vtAlanHatasi(diziEl('diziVideoIstemi'), 'İstem boş. Çekilecek görüntüyü yazın.'); return; }
    await diziIstek('ceviri', async () => {
      const eski = {};
      let turkce = false;
      for (const [alan, tur] of alanlar) {
        const data = await filmIste('/api/series/translate_prompt', { series_id: diziMasa.id, text: s[alan], kind: tur, requested: true });
        if (data.translated && data.english_text) { eski[alan] = s[alan]; s[alan] = data.english_text; } else if (data.turkish) turkce = true;
      }
      if (turkce) { vtBildir('Çevrilemedi. Senaryo modeli kurulu değilse kurmak için: py -3 scripts/llm_hazirla.py', 'dikkat'); }
      if (!Object.keys(eski).length) { if (!turkce) vtBildir('İstem zaten İngilizce.', 'bilgi'); return; }
      const no = diziMasa.bolumNo;
      diziDegisti(no);
      vtBildir('İstemler İngilizceye çevrildi.', 'hazir', { sure: 9000, eylem: { metin: 'Geri al', calistir: () => { Object.assign(s, eski); diziDegisti(no); diziEkraniYaz(); } } });
    }, { hata: (e) => vtBildir(e.kod === 409 ? 'Üretim sürerken çeviri yapılamaz, bitince deneyin.' : diziHataMetni(e), 'dikkat') });
  }

  function initDiziKareleri() {
    diziDinle('btnDiziIlkKareUret', 'click', () => diziKareUret());
    diziDinle('btnDiziIlkKareCikar', 'click', () => diziKareCikar());
    diziDinle('btnDiziSonKareUret', 'click', () => diziKareUret(diziMasa.sahne, 'end'));
    diziDinle('btnDiziSonKareCikar', 'click', () => diziKareCikar(diziMasa.sahne, 'end'));
    diziDinle('btnSeriesDrawAllStoryboards', 'click', diziEksikKareleriUret);
    diziDinle('btnDiziKareleriDurdur', 'click', () => { diziKare.dur = true; diziEkraniYaz(); });
    diziDinle('btnDiziCevir', 'click', diziCevir);
  }
