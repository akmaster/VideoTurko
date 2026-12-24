// VideoTurko Studio: 29. Kart hız ayarı penceresi (partials/modal_hiz.html, /api/speed/*, studio/sunucu/hiz_olcumu.py)

  // izlenen: karşılaştırma videosu açık olan aday. sira: geç gelen eski durum yanıtı yenisinin üstüne yazmasın.
  const hiz = { veri: null, hata: '', baglanti: '', zamanlayici: 0, sira: 0, istekte: false, izlenen: '' };

  async function hizIstegi(ad, govde) {
    let res;
    try {
      res = await fetch(`/api/speed/${ad}`, govde
        ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) }
        : { cache: 'no-store' });
    } catch (err) {
      throw new Error('Sunucuya ulaşılamıyor. Siyah pencere kapandıysa studio.cmd ile yeniden açın.');
    }
    const veri = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(veri.error || 'İstek işlenemedi. Sayfayı yenileyip yeniden deneyin.');
    return veri;
  }

  function hizAcikMi() {
    return document.getElementById('hizModal').style.display !== 'none';
  }

  // Ölçüm sürerken kendini yineler; boştayken yalnız sayfa ve pencere açılınca sorar
  async function hizYenile() {
    clearTimeout(hiz.zamanlayici);
    const sira = ++hiz.sira;
    const once = hiz.veri;
    try {
      const veri = await hizIstegi('status');
      if (sira !== hiz.sira) return;
      if (!veri.kart || !veri.etkin) throw new Error('Kart bilgisi okunamadı. Sayfayı yenileyip yeniden deneyin.');
      hiz.veri = veri;
      hiz.baglanti = '';
    } catch (err) {
      if (sira !== hiz.sira) return;
      hiz.baglanti = err.message;
    }
    if (once && once.olcum_suruyor && !hiz.veri.olcum_suruyor) hizBitti();
    hizCiz();
    if (hiz.veri && hiz.veri.olcum_suruyor) hiz.zamanlayici = setTimeout(hizYenile, hizAcikMi() ? 2000 : 8000);
  }

  function hizBitti() {
    const { son_olcum: son, son_sonuc: sonuc } = hiz.veri;
    fetchStatus();    // üst çubukta "Başka bir üretim sürüyor" kalmasın
    if (sonuc && sonuc.durum === 'durduruldu') vtBildir(sonuc.mesaj);
    else if (hizAcikMi() && !document.hidden) return;    // sonuç zaten ekranda
    else if (sonuc) sendDesktopNotification('Kart ölçülemedi', sonuc.mesaj, 'dikkat');
    else if (son) {
      sendDesktopNotification('Kart ölçüldü', hizSonucMetni(son).karar
        + (hizOneri() ? ' Kullanmak için Ayarlar menüsünden Kart hız ayarını açın.' : ''), 'hazir');
    }
  }

  // ---- Durumdan okunanlar ----
  // Bu kart ve motorla yapılmış son ölçüm
  function hizSonuc() {
    const v = hiz.veri;
    return v && !v.olcum_suruyor && v.son_olcum && v.son_olcum.gecerli ? v.son_olcum : null;
  }

  function hizAday(ad) {
    const son = hizSonuc();
    return (ad && son && son.adaylar.find(a => a.aday === ad)) || null;
  }

  // Önerilip henüz kullanılmayan ayar
  function hizOneri() {
    const son = hizSonuc();
    return son && son.onerilen !== hiz.veri.etkin.aday ? hizAday(son.onerilen) : null;
  }

  function hizKullanilir(a) {
    return !!a && (a.durum === 'uygun' || a.durum === 'farkli');
  }

  // Alttaki düğmenin uygulayacağı ayar: karşılaştırması izlenen aday, yoksa önerilen
  function hizSecilen() {
    const a = hizAday(hiz.izlenen) || hizOneri();
    return hizKullanilir(a) && a.aday !== hiz.veri.etkin.aday ? a : null;
  }

  // ---- Metinler ----
  // "2 dk 26 sn" cümle içinde satır sonunda bölünmesin
  function hizBitisik(metin) {
    return metin.replace(/ /g, '\u00A0');
  }

  function hizYuzde(oran) {
    return `%${Math.round(oran)} daha hızlı`;
  }

  function hizGun(iso) {
    const t = new Date(iso);
    return isNaN(t) ? '' : t.toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' });
  }

  // Ölçümün sonucu: { karar, alt }
  function hizSonucMetni(son) {
    const { etkin } = hiz.veri;
    const onerilen = son.adaylar.find(a => a.aday === son.onerilen);
    const kullanilan = son.adaylar.find(a => a.aday === etkin.aday && a.durum === 'farkli');
    if (onerilen) return { karar: `${onerilen.ad}: ${hizYuzde(onerilen.kazanc_yuzde)}, görüntü aynı.`, alt: hizKazancYeri(onerilen, son.varsayilan) };
    if (kullanilan) return { karar: `Kullanılan ayar ${hizYuzde(kullanilan.kazanc_yuzde)}, görüntüsü farklı.`, alt: hizKazancYeri(kullanilan, son.varsayilan) };
    if (etkin.kaynak === 'olcum') return { karar: 'Son ölçümde varsayılan ayar en hızlısı çıktı.', alt: 'Varsayılana dönmeniz önerilir.' };
    if (son.adaylar.some(a => a.durum === 'farkli')) {
      return { karar: 'Görüntüyü değiştirmeden hızlanan bir ayar bulunamadı.', alt: 'Daha hızlı ayarlarda görüntü farklı çıktı. Karşılaştırıp yine de kullanabilirsiniz.' };
    }
    return { karar: 'Şimdiki ayar bu kart için en hızlısı.', alt: 'Hiçbir şey değişmedi.' };
  }

  // Kazanç nereden geliyor: "İstemin okunması 1 dk 16 sn yerine 21 sn sürdü."
  function hizKazancYeri(a, taban) {
    const parcalar = [['istemin okunması', 'metin_sn'], ['görüntü hesabı', 'ornekleme_sn']]
      .filter(([, alan]) => a[alan] && taban[alan] - a[alan] >= Math.max(1, 0.03 * taban[alan]))
      .map(([ad, alan]) => `${ad} ${hizBitisik(vtSayac(taban[alan]))} yerine ${hizBitisik(vtSayac(a[alan]))}`);
    if (!parcalar.length) return '';
    const metin = parcalar.join(', ');
    return `${metin[0].toLocaleUpperCase('tr')}${metin.slice(1)} sürdü.`;
  }

  function hizUyarisi() {
    const v = hiz.veri;
    if (hiz.hata || hiz.baglanti) return { metin: hiz.hata || hiz.baglanti };
    if (!v || v.olcum_suruyor) return null;
    if (v.son_sonuc && v.son_sonuc.durum === 'hata') {
      const tarih = vtTarih(v.son_sonuc.tarih);
      return { baslik: `Kart ölçülemedi${tarih ? `, ${tarih}` : ''}`, metin: v.son_sonuc.mesaj };
    }
    const metin = v.etkin.uyari || v.neden
      || (v.son_olcum && !v.son_olcum.gecerli ? 'Son ölçümden sonra kart, sürücü ya da video motoru değişti. Yeniden ölçebilirsiniz.' : '');
    return metin ? { metin } : null;
  }

  function hizTanitim(v) {
    return 'Kısa bir deneme videosu şimdiki ayarla ve birkaç farklı ayarla üretilir. Görüntüsü aynı kalan en hızlı ayar önerilir. '
      + `Kalite ayarlarına dokunulmaz. Yaklaşık ${hizBitisik(vtKisaSure(v.tahmini_sn))} sürer; bu sırada başka üretim başlamaz.`;
  }

  // ---- Çizim ----
  function hizYaz(ad, metin) {
    const d = document.getElementById(ad);
    if (d.textContent !== metin) d.textContent = metin;
  }

  function hizGoster(ad, kosul) {
    document.getElementById(ad).hidden = !kosul;
  }

  function hizCiz() {
    const v = hiz.veri;
    const suruyor = !!v && v.olcum_suruyor;
    const i = (suruyor && v.ilerleme) || {};
    const son = hizSonuc();

    const uyari = hizUyarisi();
    hizGoster('hizUyari', uyari);
    if (uyari) {
      const icerik = `${uyari.baslik ? `<strong>${vtKacis(uyari.baslik)}</strong>` : ''}${vtKacis(uyari.metin)}`;
      const yer = document.getElementById('hizUyariMetni');
      if (yer.dataset.icerik !== icerik) { yer.innerHTML = icerik; yer.dataset.icerik = icerik; }
    }

    hizGoster('hizKunye', v);
    let karar = v || uyari ? '' : 'Kart bilgisi okunuyor';
    let alt = '';
    if (v) {
      const { kart, etkin } = v;
      const olculen = etkin.kaynak === 'olcum';
      hizYaz('hizKart', kart.ad ? `${kart.ad.replace(/^NVIDIA /, '')}, ${vtSayi(Math.round(kart.vram_mb / 1024))} GB` : 'Okunamadı');
      hizYaz('hizEtkin', olculen ? `${etkin.ad}, ${hizGun(etkin.tarih)} ölçümü` : etkin.ad);
      if (i.durduruluyor) {
        karar = 'Ölçüm durduruluyor';
        alt = 'Video motoru kapanınca biter. Ayar değişmez.';
      } else if (suruyor) {
        const kalan = vtKisaSure(i.tahmini_kalan_sn);
        karar = `Kart ölçülüyor, ${i.no || 1}/${i.toplam}${kalan ? `, ${kalan} kaldı` : ''}`;
        alt = `${i.aday ? `Denenen ayar: ${i.ad}` : i.ad}. Pencereyi kapatabilirsiniz, ölçüm sürer. Bu sırada oyun ya da video açmayın; süreler sapar.`;
      } else if (son) {
        ({ karar, alt } = hizSonucMetni(son));
      } else {
        karar = olculen || v.son_olcum || etkin.uyari ? '' : 'Kart henüz ölçülmedi, varsayılan ayar kullanılıyor.';
        alt = hizTanitim(v);
      }
    }
    hizYaz('hizKarar', karar);
    hizYaz('hizAlt', alt);
    hizGoster('hizKarar', karar);
    hizGoster('hizAlt', alt);
    hizGoster('hizIlerleme', suruyor);
    if (suruyor) document.getElementById('hizCizgi').style.setProperty('--dolu', `${(100 * i.oran).toFixed(1)}%`);

    hizGoster('hizSonuc', son);
    if (son) hizTabloCiz(son);
    hizKarsilastir(hizAday(hiz.izlenen));
    hizDugmeler(suruyor, i, son);
    if (v) hizDisari(v, i, son);
    hizOdak();
  }

  function hizTabloCiz(son) {
    const { etkin, tahmini_sn: tahmin } = hiz.veri;
    const satir = (ad, simdiki, sure, fark, goruntu) => `<tr${simdiki ? ' aria-current="true"' : ''}>
      <th scope="row">${vtKacis(ad)}</th><td>${sure}</td><td>${vtKacis(fark)}</td><td>${goruntu}</td></tr>`;
    const satirlar = satir('Varsayılan', etkin.kaynak !== 'olcum', vtSayac(son.varsayilan.toplam_sn), '', '') + son.adaylar.map((a) => {
      const calisti = a.durum !== 'basarisiz';
      const izle = hizKullanilir(a) && a.karsilastirma_url
        ? `<button type="button" class="dugme dugme-dar" data-hiz-izle="${vtKacis(a.aday)}" aria-pressed="${hiz.izlenen === a.aday}">Karşılaştır</button>` : '';
      return satir(a.ad, etkin.aday === a.aday, calisti ? vtSayac(a.toplam_sn) : '',
        hizKullanilir(a) ? hizBitisik(hizYuzde(a.kazanc_yuzde)) : String(a.neden || '').replace(/\.$/, ''),
        `${calisti ? `<span>${a.goruntu_ayni ? 'Aynı' : 'Farklı'}</span>` : ''}${izle}`);
    }).join('');
    const govde = document.getElementById('hizSatirlar');
    if (govde.dataset.icerik !== satirlar) {
      const odakta = govde.contains(document.activeElement) && document.activeElement.dataset.hizIzle;
      govde.innerHTML = satirlar;
      govde.dataset.icerik = satirlar;
      if (odakta) govde.querySelector(`[data-hiz-izle="${odakta}"]`)?.focus();
    }
    hizYaz('hizNot', `${vtTarih(son.tarih)} ölçümü, ${vtSureKare(son.kare)} deneme videosuyla. Yeniden ölçmek yaklaşık ${hizBitisik(vtKisaSure(tahmin))} sürer.`);
  }

  function hizKarsilastir(a) {
    const video = document.getElementById('hizVideo');
    const adres = a ? a.karsilastirma_url : '';
    if (!a) hiz.izlenen = '';
    hizGoster('hizKarsilastirma', a);
    if ((video.getAttribute('src') || '') === adres) return;
    if (adres) {
      hizYaz('hizSagdaki', a.ad);
      video.src = adres;
      video.play().catch(() => {});
    } else {
      video.removeAttribute('src');
      video.load();
    }
  }

  function hizDugmeler(suruyor, i, son) {
    const id = (ad) => document.getElementById(ad);
    const v = hiz.veri;
    const secilen = hizSecilen();
    hizGoster('btnHizDurdur', suruyor);
    id('btnHizDurdur').disabled = hiz.istekte || !!i.durduruluyor;
    hizGoster('btnHizOlc', !suruyor);
    id('btnHizOlc').disabled = hiz.istekte || !v || !v.olculebilir;
    id('btnHizOlc').className = son ? 'dugme' : 'dugme-ana';
    hizYaz('btnHizOlc', son ? 'Yeniden ölç' : 'Kartı ölç');
    hizGoster('btnHizVarsayilan', v && v.etkin.kaynak === 'olcum' && !suruyor);
    id('btnHizVarsayilan').disabled = hiz.istekte;
    hizGoster('btnHizUygula', secilen);
    id('btnHizUygula').disabled = hiz.istekte;
    hizYaz('btnHizUygula', secilen && secilen.durum === 'farkli' ? 'Yine de kullan' : 'Bu ayarı kullan');
    hizYaz('btnHizVazgec', secilen ? 'Vazgeç' : 'Kapat');
  }

  // Pencerenin dışında görünenler: menü satırının özeti ve üst çubuktaki durum cümlesi
  function hizDisari(v, i, son) {
    const suruyor = v.olcum_suruyor;
    const sayac = `${i.no || 1}/${i.toplam}`;
    let ozet = 'Ölçülmedi';
    if (suruyor) ozet = `Ölçülüyor, ${sayac}`;
    else if (!v.olculebilir) ozet = 'Ölçülemiyor';
    else if (v.etkin.uyari) ozet = 'Yeniden ölçün';
    else if (hizOneri()) ozet = 'Öneri hazır';
    else if (v.etkin.kaynak === 'olcum') ozet = v.etkin.kazanc_yuzde ? `%${Math.round(v.etkin.kazanc_yuzde)} hızlı` : 'Ölçüldü';
    else if (son) ozet = 'Varsayılan';
    hizYaz('hizAyariOzet', ozet);
    vtDurum('hiz', suruyor ? {
      metin: i.durduruluyor ? 'Ölçüm durduruluyor' : `Kart ölçülüyor, ${sayac}`,
      kalan_sn: i.durduruluyor ? 0 : i.tahmini_kalan_sn,
      oran: i.oran,
    } : null);
  }

  // Odaktaki düğme gizlenince ya da kapanınca klavye pencerenin dışına düşmesin
  function hizOdak() {
    const odak = document.activeElement;
    if (!hizAcikMi() || hiz.istekte || document.querySelector('dialog[open]')) return;
    if (odak && odak !== document.body && odak.offsetParent !== null && !odak.disabled) return;
    const sirayla = ['btnHizDurdur', 'btnHizUygula', 'btnHizOlc', 'btnHizVazgec'].map(ad => document.getElementById(ad));
    sirayla.find(d => !d.hidden && !d.disabled).focus();
  }

  // ---- Eylemler ----
  async function hizCalistir(is) {
    if (hiz.istekte) return;
    hiz.istekte = true;
    hiz.hata = '';
    hizCiz();
    try {
      await is();
    } catch (err) {
      hiz.hata = err.message;
    }
    hiz.istekte = false;
    await hizYenile();
  }

  function hizOlc() {
    hiz.izlenen = '';
    return hizCalistir(() => hizIstegi('benchmark', {}));
  }

  async function hizUygula(aday) {
    const farkli = (hizAday(aday) || {}).durum === 'farkli';
    if (farkli && !await vtOnay({
      baslik: 'Görüntüsü farklı çıkan ayar kullanılsın mı?',
      metin: 'Deneme videosu görüntü denetiminden geçti ama varsayılan ayardakiyle aynı değil. Bu ayarla aynı istem ve aynı tohum eski videolarınızın aynısını vermez.\n'
        + 'Hazır videolar değişmez. İstediğiniz zaman varsayılana dönebilirsiniz.',
      onayMetni: 'Yine de kullan',
    })) return;
    await hizCalistir(async () => {
      await hizIstegi('apply', { aday, onay: farkli });
      hiz.izlenen = '';
      vtBildir(aday === 'varsayilan' ? 'Varsayılan ayara dönüldü.' : 'Bundan sonraki videolar bu ayarla üretilir.', 'hazir');
    });
  }

  function hizAc() {
    hiz.hata = '';
    document.getElementById('btnAyarlar').focus();    // menü satırı kapanınca odak alamaz; pencere kapanınca odak buraya döner
    document.getElementById('hizModal').style.display = 'flex';
    hizCiz();
    hizYenile();
  }

  function hizKapat() {
    document.getElementById('hizModal').style.display = 'none';
    hizKarsilastir(null);
  }

  function initHizAyari() {
    const id = (ad) => document.getElementById(ad);
    const pencere = id('hizModal');
    if (!id('btnHizAyari') || !pencere) return;
    id('btnHizAyari').hidden = false;
    id('btnHizAyari').addEventListener('click', hizAc);
    id('ustDurum').addEventListener('click', () => {
      const d = vtEtkinDurum();
      if (d && d === vtDurumlar.hiz) hizAc();
    });
    let disaridaBasti = false;
    pencere.addEventListener('pointerdown', (e) => { disaridaBasti = e.target === pencere; });
    pencere.addEventListener('click', (e) => { if (disaridaBasti && e.target === pencere) hizKapat(); });
    [id('btnHizKapat'), id('btnHizVazgec')].forEach(b => b.addEventListener('click', hizKapat));
    id('btnHizOlc').addEventListener('click', hizOlc);
    id('btnHizDurdur').addEventListener('click', () => hizCalistir(() => hizIstegi('cancel', {})));
    id('btnHizVarsayilan').addEventListener('click', () => hizUygula('varsayilan'));
    id('btnHizUygula').addEventListener('click', () => { const a = hizSecilen(); if (a) hizUygula(a.aday); });
    id('hizSatirlar').addEventListener('click', (e) => {
      const b = e.target.closest('[data-hiz-izle]');
      if (!b) return;
      hiz.izlenen = hiz.izlenen === b.dataset.hizIzle ? '' : b.dataset.hizIzle;
      hizCiz();
      if (hiz.izlenen) id('hizKarsilastirma').scrollIntoView({ block: 'nearest' });
    });
    hizYenile();
  }

  document.addEventListener('DOMContentLoaded', initHizAyari);
