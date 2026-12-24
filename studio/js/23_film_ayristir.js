// VideoTurko Studio: 23a. Yapıştırılan senaryoyu sahnelere ayırma
// filmSenaryoAyristir(metin) -> { baslik, aciklama, tohum, en, boy, sahneler }
// JSON (tek blok, kod bloğu ya da açıklamanın ortasında) ve düz metin kabul eder. Sahne bulamazsa sahneler boştur.

  const FILM_BAGLANTILAR = ['metin', 'zincir', 'kesme', 'erime'];
  const FILM_TAN_BAS = 209;      // açılış, kesme ve erimede varsayılan süre
  const FILM_TAN_ZINCIR = 192;   // zincirde: ilk kare kullanılınca sınır 192 karedir

  function filmVarsayilanKare(baglanti) {
    return baglanti === 'zincir' ? FILM_TAN_ZINCIR : FILM_TAN_BAS;
  }

  // Motorun kabul ettiği en yakın kare sayısı (17k + 5)
  function filmKareyeYuvarla(kare, varsayilan) {
    const n = parseInt(kare, 10);
    if (!isFinite(n) || n <= 0) return varsayilan;
    return FRAME_SEQUENCE.reduce((en, k) => (Math.abs(k - n) < Math.abs(en - n) ? k : en), FRAME_SEQUENCE[0]);
  }

  // Dışarıdan gelen her sahne bu biçime girer: içe aktarma, yazdırma, eski taslak, mini dizi
  function filmSahneKur(ham, sira) {
    const s = ham && typeof ham === 'object' ? ham : {};
    const istenen = String(s.baglanti || '').toLowerCase();
    const baglanti = sira === 0 ? 'metin' : (FILM_BAGLANTILAR.includes(istenen) && istenen !== 'metin' ? istenen : (istenen === 'metin' ? 'kesme' : 'zincir'));
    const ad = String(s.name || s.ad || '').trim();
    const sahne = {
      id: `sahne_${Date.now().toString(36)}_${sira}_${Math.random().toString(36).slice(2, 7)}`,
      name: ad.slice(0, 80) || `Sahne ${sira + 1}`,
      frames: filmKareyeYuvarla(s.frames || s.kare, filmVarsayilanKare(baglanti)),
      baglanti,
      prompt: String(s.prompt || s.istem || '').trim(),
    };
    if (s.anlatim_tr) sahne.anlatim_tr = s.anlatim_tr;
    if (s.sesler) sahne.sesler = String(s.sesler);
    return sahne;
  }

  function filmTohumOku(ham) {
    const n = Number(String(ham === undefined || ham === null ? '' : ham).trim() || NaN);
    return Number.isInteger(n) && n >= 0 && n <= 2147483647 ? n : null;
  }

  function filmSenaryoAyristir(ham) {
    const metin = String(ham || '').trim();
    const bos = { baslik: '', aciklama: '', tohum: null, en: null, boy: null, sahneler: [] };
    if (metin.length < 15) return bos;
    return filmJsonAyristir(metin) || filmMetinAyristir(metin) || bos;
  }

  // =========================================================================
  // 23a.1 JSON
  // =========================================================================
  function filmJsonBul(metin) {
    const adaylar = [metin];
    const kod = metin.match(/```(?:json)?\s*\n([\s\S]*?)```/i);
    if (kod) adaylar.push(kod[1]);
    const bas = metin.search(/[{[]/);
    const son = Math.max(metin.lastIndexOf('}'), metin.lastIndexOf(']'));
    if (bas !== -1 && son > bas) adaylar.push(metin.slice(bas, son + 1));
    for (const a of adaylar) {
      try {
        const veri = JSON.parse(a.trim());
        const liste = Array.isArray(veri) ? veri : (veri && (veri.sahneler || veri.scenes));
        if (Array.isArray(liste) && liste.length) return { veri: Array.isArray(veri) ? {} : veri, liste };
      } catch (e) { /* sıradaki aday denenir */ }
    }
    return null;
  }

  function filmJsonAyristir(metin) {
    const b = filmJsonBul(metin);
    if (!b) return null;
    const { veri, liste } = b;
    const sahneler = liste.filter(s => s && typeof s === 'object').map(filmSahneKur);
    if (!sahneler.some(s => s.prompt)) return null;
    const ilk = liste[0] || {};
    return {
      baslik: String(veri.baslik || veri.title || '').trim(),
      aciklama: String(veri.aciklama || veri.description || '').trim(),
      tohum: filmTohumOku(veri.tohum !== undefined ? veri.tohum : veri.seed),
      en: parseInt(veri.genislik || veri.width || ilk.genislik || ilk.width, 10) || null,
      boy: parseInt(veri.yukseklik || veri.height || ilk.yukseklik || ilk.height, 10) || null,
      sahneler,
    };
  }

  // =========================================================================
  // 23a.2 DÜZ METİN
  // =========================================================================
  // Sahne başlığı satır başındadır: "SAHNE 2", "[Sahne 2 (8 sn)]", "### Scene 2: Fener", "**Sahne 2 - Fener**"
  const FILM_SAHNE_BASI = /^[^\S\r\n]*[^\p{L}\p{N}\r\n]*(?:SAHNE|SCENE)[^\S\r\n]*(\d{1,2})(?!\d)([^\r\n]*)$/gimu;
  const FILM_ISTEM_ISARETI = /\[DIRECT GENERATION PROMPT\]/i;
  const FILM_AYAR_BASI = /\n[^\S\r\n]*(?:\[(?:VIDEOTURKO|STUDIO|AYAR|SETTINGS)|[-*•]?[^\S\r\n]*\**(?:Hedef Kare|Kare Sayısı|Geçiş(?: Türü)?|Bağlantı|Süre|Sahne Adı|Ses & Akustik|Sesler|Türkçe Anlatım|Transition|Duration|Frames)(?!\p{L})[^:\r\n]{0,40}:)/iu;

  function filmMetinAyristir(metin) {
    const satir = (kalip) => { const m = metin.match(kalip); return m ? filmTemizSatir(m[1]) : ''; };
    const bloklar = filmBloklaraBol(metin);
    const sahneler = [];
    bloklar.forEach(b => {
      const ham = filmBlokOku(b, sahneler.length);
      if (ham.prompt.length >= 15) sahneler.push(filmSahneKur(ham, sahneler.length));
    });
    if (!sahneler.length) return null;
    const boyut = metin.match(/\b(\d{3,4})\s*[x×]\s*(\d{3,4})\b/);
    return {
      baslik: satir(/(?:^|\n)[^\p{L}\r\n]*(?:Film(?:in)? (?:Başlığı|Adı)|Başlık|Title)[^\S\r\n]*\**[^\S\r\n]*[:=][^\S\r\n]*([^\r\n]+)/iu),
      aciklama: satir(/(?:^|\n)[^\p{L}\r\n]*(?:Özet|Açıklama|Description|Logline)[^\S\r\n]*\**[^\S\r\n]*[:=][^\S\r\n]*([^\r\n]+)/iu),
      tohum: filmTohumOku((metin.match(/(?:Tohum|Seed)[^\d\r\n]{0,20}[:=]\s*"?(\d+)/i) || [])[1]),
      en: boyut ? parseInt(boyut[1], 10) : null,
      boy: boyut ? parseInt(boyut[2], 10) : null,
      sahneler,
    };
  }

  function filmTemizSatir(s) {
    return String(s || '').replace(/[*_`#"“”]+/g, '').replace(/^[\s:–—-]+|[\s:–—-]+$/g, '').trim();
  }

  function filmBloklaraBol(metin) {
    const baslar = [...metin.matchAll(FILM_SAHNE_BASI)];
    const isaretli = metin.split(new RegExp(FILM_ISTEM_ISARETI.source, 'gi'));
    if (baslar.length && baslar.length >= isaretli.length - 1) {
      return baslar.map((m, i) => ({
        ad: filmTemizSatir(m[2].replace(/\([^)]*\)|\[[^\]]*\]|[\])]/g, '')),
        baslik: m[0],
        metin: metin.slice(m.index + m[0].length, i + 1 < baslar.length ? baslar[i + 1].index : undefined),
      }));
    }
    if (isaretli.length > 1) return isaretli.slice(1).map(x => ({ ad: '', baslik: '', metin: x }));
    const ayrik = metin.split(/\n\s*(?:-{3,}|={3,}|\*{3,})\s*\n/);
    return ayrik.map(x => ({ ad: '', baslik: '', metin: x }));
  }

  function filmBlokOku(b, sira) {
    const hepsi = `${b.baslik}\n${b.metin}`;
    const alan = (kalip) => { const m = hepsi.match(kalip); return m ? filmTemizSatir(m[1]) : ''; };
    const ad = alan(/(?:Sahne Adı|Scene Name)[^:\r\n]{0,10}[:=]\s*([^\r\n]+)/i) || b.ad;

    let kare = null;
    const kareMetni = hepsi.match(/Hedef Kare[^:\r\n]*:\D{0,6}(\d{2,3})/i) || hepsi.match(/\b(\d{2,3})\s*(?:kare|frames?)\b/i) || hepsi.match(/\b(\d{2,3})f\b/i);
    const saniye = hepsi.match(/(?:Süre|Duration)[^:\r\n]*:\D{0,6}(\d{1,2}(?:[.,]\d+)?)\s*(?:sn|s\b|sec|saniye)/i) || b.baslik.match(/(\d{1,2}(?:[.,]\d+)?)\s*(?:sn|sec|saniye|s\b)/i);
    if (kareMetni) kare = parseInt(kareMetni[1], 10);
    else if (saniye) kare = Math.round(parseFloat(saniye[1].replace(',', '.')) * 24);

    let baglanti = sira === 0 ? 'metin' : 'zincir';
    if (sira > 0) {
      const gecis = (hepsi.match(/(?:Geçiş(?: Türü)?|Bağlantı(?: Türü)?|Transition)[^:\r\n]*:([^\r\n]+)/i) || [])[1];
      const yer = gecis || filmIstemAyikla(b.metin, true);
      if (/\[CUT\]|kesme|camera cut|\bcut\b(?!s)/i.test(yer)) baglanti = 'kesme';
      else if (/\[FADE\]|erime|cross-?fade|dissolve/i.test(yer)) baglanti = 'erime';
    }
    const dilimler = [...b.metin.matchAll(/[-*•]\s*\**`?\[?([\d.,]+\s*(?:to|-|–)\s*[\d.,]+\s*s?n?)\]?`?\**\s*:\s*([^\r\n]+)/gi)]
      .map(m => ({ zaman: m[1].trim(), eylem: filmTemizSatir(m[2]) }));
    const sahne = { ad, kare, baglanti, prompt: filmIstemAyikla(b.metin) };
    const sesler = alan(/(?:Ses & Akustik|Sesler|Ses)[^\S\r\n]*\**[^\S\r\n]*[:=]\s*([^\r\n]+)/i);
    if (dilimler.length || sesler) sahne.anlatim_tr = { dilimler, sesler };
    return sahne;
  }

  // Bloktaki istem: kod bloğu, işaretli bölüm ya da ayar satırlarından önceki metin
  function filmIstemAyikla(metin, disi = false) {
    let govde = metin;
    const isaret = metin.match(FILM_ISTEM_ISARETI);
    if (isaret) govde = metin.slice(isaret.index + isaret[0].length);
    const kod = govde.match(/```[a-z]*\s*\n?([\s\S]*?)```/i);
    const tek = govde.match(/One continuous shot[\s\S]*/i);
    let istem = kod ? kod[1] : (tek ? tek[0] : govde);
    if (!kod) {
      const bitis = `\n${istem}`.search(FILM_AYAR_BASI);
      if (bitis > 15) istem = istem.slice(0, bitis);
      istem = istem.split(/\n\s*(?:-{3,}|={3,}|\*{3,})\s*(?:\n|$)/)[0];
    }
    if (disi) return metin.replace(istem, '');
    return istem.replace(/^[^\S\r\n]*[-*•]?[^\S\r\n]*\**(?:İstem|Prompt|Video İstemi)\**[^\S\r\n]*[:=]\**[^\S\r\n]*/iu, '')
      .replace(/^[\s*_#>-]+(?=\p{L})/u, '').replace(/[\s*_#-]+$/, '').trim();
  }

  // İstemin ses bölümü: "audio: ...; no music"
  function filmSesTarifi(sahne) {
    const a = sahne.anlatim_tr;
    if (a && typeof a === 'object' && a.sesler) return String(a.sesler);
    if (sahne.sesler) return String(sahne.sesler);
    const m = String(sahne.prompt || '').match(/\baudio:\s*([\s\S]+)$/i);
    return m ? m[1].replace(/[;,.\s]*\bno music\b[;,.\s]*$/i, '').trim() : '';
  }

  // =========================================================================
  // 23a.3 ÖRNEK SENARYO
  // =========================================================================
  const FILM_ORNEK = {
    baslik: 'Sisli Liman',
    sahneler: [
      {
        ad: 'Rıhtım', baglanti: 'metin', kare: 209,
        istem: 'One continuous shot with no cuts, slow tracking shot from behind at shoulder height: [0 to 2.2 s] An old lighthouse keeper in a dark wool coat walks along a wet wooden pier in morning fog, a brass lantern swinging in his right hand. [2.2 to 4.4 s] His boots press into the planks, gulls lift from a post on the left. [4.4 to 6.6 s] He slows down and raises the lantern, its warm light spreads through the grey mist. [6.6 to 8.7 s] He stops at the end of the pier and looks toward a faint tower across the water; cold blue morning light, soft fog, 35mm film, natural skin texture, realistic physics; audio: foreground slow boot steps on wet wood, mid creaking ropes and a distant gull, background calm harbour water; no music',
        anlatim_tr: { ozet: 'Fener bekçisi sisli sabahta iskelenin ucuna yürür, uzaktaki kuleye bakar.', sesler: 'Ağır adımlar, halat gıcırtısı, uzakta martı' },
      },
      {
        ad: 'Fener', baglanti: 'zincir', kare: 192,
        istem: 'One continuous shot with no cuts, the camera slowly rises and moves forward over the water: [0 to 2 s] The keeper lowers his lantern and steps into a small wooden boat tied to the pier. [2 to 4 s] He pushes off with one oar, ripples widen around the hull. [4 to 6 s] The fog opens and the white lighthouse becomes visible above dark rocks. [6 to 8 s] The boat glides toward it as the first sunlight touches the tower; same old man in a dark wool coat, cold blue light turning warm, soft fog, 35mm film; audio: foreground oar moving through water, mid wood knocking on wood, background light wind and small waves; no music',
        anlatim_tr: { ozet: 'Bekçi kayığa biner, sis açılırken deniz fenerine doğru kürek çeker.', sesler: 'Kürek sesi, tahta tıkırtısı, hafif rüzgâr' },
      },
      {
        ad: 'Işık odası', baglanti: 'kesme', kare: 175,
        istem: 'One continuous shot with no cuts, static camera at eye level inside the lantern room: [0 to 1.8 s] The same old keeper stands before a large glass lens, his face half lit. [1.8 to 3.6 s] He turns a brass handle and the lens begins to rotate. [3.6 to 5.4 s] Bands of warm light sweep over his coat and the curved windows. [5.4 to 7.3 s] He exhales and smiles faintly while the beam reaches out over the sea; warm amber light against blue dawn, dust in the air, 35mm film, natural skin texture; audio: foreground metal handle and slow gear turning, mid soft breath, background muffled wind outside the glass; no music',
        anlatim_tr: { ozet: 'Bekçi ışık odasında merceği çalıştırır, ışık denize uzanır.', sesler: 'Dişli sesi, nefes, camın dışında rüzgâr' },
      },
    ],
  };
