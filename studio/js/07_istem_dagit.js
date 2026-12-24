// VideoTurko Studio: 6b. Hazır istemi alanlara dağıtma
// Başka bir yapay zekânın çıktısındaki süre, kare hızı, ses katmanları ve zaman dilimleri kendi alanlarına yazılır.
  // =========================================================================
  // 6b. ALANLARA DAĞIT
  // =========================================================================
  const DAGIT_ISTEM = '[DIRECT GENERATION PROMPT]';
  const DAGIT_ALANLAR = '[VIDEOTURKO STUDIO FORM FIELDS]';
  const kodCitiniSoy = (metin) => metin.replace(/^```[a-z]*\s*/i, '').replace(/```\s*$/i, '').trim();

  async function optimizeAndDistributePrompt() {
    const metin = el.promptInput.value.trim() || await panodanIstemAl();
    if (!metin) {
      vtAlanHatasi(el.promptInput, 'İstem boş. Dağıtılacak metni buraya yapıştırın.');
      return;
    }
    const parcalar = metin.split(DAGIT_ALANLAR);
    const istem = kodCitiniSoy(parcalar[0].replace(DAGIT_ISTEM, '').trim());
    const alanlar = (parcalar[1] || '').trim();
    const dagitilan = [];

    const kare = dagitKareBul(alanlar, metin, istem);
    if (kare) {
      setFrameIndex(FRAME_SEQUENCE.indexOf(kare));
      dagitilan.push('süre');
    }
    const fps = (alanlar.match(/FPS(?:[^\d]*)\s*[:=]?\s*(\d{2})/i) || metin.match(/FPS(?:[^\d]*)\s*[:=]?\s*(\d{2})/i) || [])[1];
    if ([24, 30, 60].includes(parseInt(fps, 10))) {
      setFps(parseInt(fps, 10));
      dagitilan.push('kare hızı');
    }
    if (dagitSesleri(alanlar, istem)) dagitilan.push('ses');
    if (dagitDilimleri(istem)) dagitilan.push('zaman dilimleri');

    // Model tek paragraf bekler; ses katmanı varsa "no music" ile biter
    let temiz = istem;
    if (/audio:/i.test(temiz) && !/no music/i.test(temiz)) temiz = temiz.replace(/;?\s*$/, '; no music');
    temiz = temiz.replace(/\s+/g, ' ').trim();

    const sonuc = dagitilan.length
      ? `Alanlara dağıtıldı: ${dagitilan.join(', ')}.`
      : 'İstemde süre, ses ya da zaman dilimi bulunamadı.';
    if (temiz !== el.promptInput.value.trim() && el.promptInput.value.trim()) istemiDegistir(temiz, sonuc);
    else {
      istemiDegistir(temiz);
      vtBildir(sonuc, dagitilan.length ? 'hazir' : 'bilgi');
    }
  }

  // İstem alanı boşsa panodaki metin alınır, ama yalnız bir istem çıktısına benziyorsa
  async function panodanIstemAl() {
    try {
      const pano = await navigator.clipboard.readText();
      if (/One continuous shot/i.test(pano) || pano.includes(DAGIT_ISTEM) || pano.includes(DAGIT_ALANLAR)) return pano.trim();
    } catch (e) { /* tarayıcı panoya izin vermedi */ }
    return '';
  }

  // Yazılı kare sayısı; yoksa son zaman diliminin bittiği saniyeye en yakın uzunluk
  function dagitKareBul(alanlar, metin, istem) {
    const kalip = /(?:Hedef\s*Kare|Kare|Frames?)[^:\d]*[:=]?\s*(\d{2,3})/i;
    const yazili = parseInt((alanlar.match(kalip) || metin.match(kalip) || [])[1], 10);
    if (FRAME_SEQUENCE.includes(yazili)) return yazili;
    const sonlar = [...istem.matchAll(/\[[0-9.]+\s*to\s*([0-9.]+)\s*s\]/gi)].map(m => parseFloat(m[1]));
    if (!sonlar.length) return 0;
    const hedef = sonlar[sonlar.length - 1] * 24;
    return FRAME_SEQUENCE.reduce((a, b) => (Math.abs(b - hedef) < Math.abs(a - hedef) ? b : a));
  }

  function dagitSesleri(alanlar, istem) {
    const oku = (kalip) => ((alanlar.match(kalip) || [])[1] || '').trim();
    let konusma = oku(/(?:Konuşma|Replik|Voice)[^:]*:\s*([^\r\n]+)/i);
    let hareket = oku(/(?:Aksiyon|Hareket|Action)[^:]*:\s*([^\r\n]+)/i);
    let ortam = oku(/(?:Oda\s*Akustiği|Ortam|Ambiyans|Ambience)[^:]*:\s*([^\r\n]+)/i);
    const katman = istem.match(/audio:\s*(?:foreground\s+([^,;]+))?(?:,\s*mid\s+([^,;]+))?(?:,\s*background\s+([^;]+))?/i) || [];
    konusma = konusma || (katman[1] || '').trim();
    hareket = hareket || (katman[2] || '').trim();
    ortam = ortam || (katman[3] || '').trim();
    if (!konusma && !hareket && !ortam) return false;
    if (konusma) el.audioVoice.value = konusma;
    if (hareket) el.audioAction.value = hareket;
    if (ortam) el.audioAmbience.value = ortam;
    sesiAc(true);
    return true;
  }

  function dagitDilimleri(istem) {
    const bulunan = [...istem.matchAll(/\[([0-9.]+)\s*to\s*([0-9.]+)\s*s\]\s*([^;\[\.\n]+(?:;[^;\[\.\n]+)?)/gi)];
    if (bulunan.length < 4) return false;
    [el.sliceInput1, el.sliceInput2, el.sliceInput3, el.sliceInput4].forEach((girdi, i) => {
      girdi.value = bulunan[i][3].trim().replace(/;$/, '');
    });
    // Dördüncü dilimden sonra, ses katmanından önce gelen kısım kişi ve ortam tarifidir
    const kalan = istem.slice(bulunan[3].index + bulunan[3][0].length);
    const ortam = kalan.split(/;\s*audio:/i)[0].replace(/^[;,. ]+/, '').trim();
    if (ortam) el.sliceDesc.value = ortam;
    dilimleriAc(true);
    return true;
  }
