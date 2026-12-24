// VideoTurko Studio: 31a. Karakter alanı: tür ağacı, özellik alanları, kilitler, otomatik doldurma, İngilizce tarif

  // =========================================================================
  // 31a.1 KOŞULLAR (studio/sunucu/kutuphane_alan.py ile aynı kural)
  // =========================================================================
  function kutupKosulUyar(kosul, agac) {
    return String(kosul || '').split('&').filter(p => p.trim()).every(p => {
      const [, ad, islem, degerler] = p.match(/^\s*(\w+)(!?=)(.+)$/);
      return degerler.split(',').map(d => d.trim()).includes(agac[ad]) === (islem === '=');
    });
  }

  // Ağacın bu seçimlere uyan basamakları, ilk seçilmemiş olan dahil
  function kutupBasamaklar(kol, agac) {
    const sonuc = [];
    for (const b of kutup.tanim[kol].agac) {
      if (sonuc.some(x => x.id === b.id) || !kutupKosulUyar(b.kosul, agac)) continue;
      sonuc.push(b);
      if (!agac[b.id]) break;
    }
    return sonuc;
  }

  // Listedeki bir seçenek ya da elle yazılmış, başka dala ait olmayan bir ad (köpek, kuşların altında kalmaz)
  function kutupBasamagaUyar(kol, b, deger) {
    return b.secenekler.some(o => o.ad === deger) || (b.elle && !kutup.tanim[kol].agac.some(x => x.id === b.id && x.secenekler.some(o => o.ad === deger)));
  }

  function kutupAgacTamamMi(kol, agac) {
    return kutupBasamaklar(kol, agac).every(b => agac[b.id]);
  }

  function kutupBolumleri() {
    const { agac } = kutupTaslak();
    return kutupTanim().bolumler.filter(b => kutupKosulUyar(b.kosul, agac))
      .map(b => ({ ...b, alanlar: b.alanlar.filter(a => kutupKosulUyar(a.kosul, agac) && (b.id !== 'giyim' || kutupGiyimAlanlariAcik())) })).filter(b => b.alanlar.length || b.id === 'giyim');
  }

  // =========================================================================
  // 31a.2 TÜR AĞACI
  // =========================================================================
  const kutupBuyukBas = (s) => s.charAt(0).toLocaleUpperCase('tr') + s.slice(1);

  // Kayıtların eklediği türler: aynı yolun altında, hazır listede olmayan adlar. Çevirisi o kayıttan gelir
  function kutupEklenenler(b, agac) {
    const ust = [];
    for (const x of kutupBasamaklar(kutup.kol, agac)) { if (x.id === b.id) break; ust.push(x.id); }
    const sonuc = new Map();
    (kutup.kayitlar[kutup.kol] || []).forEach(k => {
      const ad = (k.agac || {})[b.id];
      if (ad && !sonuc.has(ad) && ust.every(id => k.agac[id] === agac[id]) && !b.secenekler.some(o => o.ad === ad)) sonuc.set(ad, (k.ceviri || {})[`agac.${b.id}`]);
    });
    return sonuc;
  }

  function kutupAgaciYaz() {
    const t = kutupTaslak();
    const sutunlar = kutupBasamaklar(kutup.kol, t.agac);
    const kap = kutupEl('kutupAgac');
    filmGoster(kap, t.agacAcik);
    filmYaz(kap, sutunlar.map((b, i) => {
      const adlar = new Set(kutupEklenenler(b, t.agac).keys());
      if (t.agac[b.id] && !b.secenekler.some(o => o.ad === t.agac[b.id])) adlar.add(t.agac[b.id]);
      const elle = [...adlar].map(ad => ({ ad }));
      return `<div class="agac-sutun" role="listbox" aria-label="${vtKacis(b.ad)}" data-basamak="${b.id}"><p class="agac-baslik">${vtKacis(b.ad)}</p>${[...b.secenekler, ...elle].map(o => {
        const secili = t.agac[b.id] === o.ad;
        return `<button type="button" class="satir" role="option" aria-selected="${secili}" data-deger="${vtKacis(o.ad)}">${vtKacis(o.ad)}${secili && i < sutunlar.length - 1 ? ikon('ok-sag') : ''}</button>`;
      }).join('')}${b.elle ? '<button type="button" class="satir agac-elle" data-elle>Başka</button>' : ''}</div>`;
    }).join(''));
    const secili = sutunlar.filter(b => t.agac[b.id]);
    filmYaz(kutupEl('kutupYolu'), secili.length ? secili.map(b => `<span>${vtKacis(t.agac[b.id])}</span>`).join('') : '<span>Tür seçilmedi</span>');
    const d = kutupEl('btnKutupAgac');
    filmMetin(d, t.agacAcik ? 'Kapat' : (secili.length ? 'Değiştir' : 'Tür seç'));
    d.setAttribute('aria-expanded', String(t.agacAcik));
  }

  // Üstteki seçim değişince alttakilerden uymayanlar düşer
  function kutupAgactanSec(basamak, deger) {
    const t = kutupTaslak();
    const istenen = { ...t.agac, [basamak]: deger };
    const ceviri = kutupEklenenler({ id: basamak, secenekler: [] }, t.agac).get(deger);
    if (ceviri) t.ceviri[`agac.${basamak}`] = ceviri;
    const agac = {};
    for (;;) {
      const b = kutupBasamaklar(kutup.kol, agac).slice(-1)[0];
      const d = istenen[b.id];
      if (agac[b.id] || !d || !kutupBasamagaUyar(kutup.kol, b, d)) break;
      agac[b.id] = d;
    }
    t.agac = agac;
    if (!t.el.includes('agac')) t.el.push('agac');
    // Yeni türde olmayan seçenek (insandan kalan "atletik" gibi) boşalır
    kutupBolumleri().forEach(b => b.alanlar.forEach(a => {
      if (a.secenekler && t.alanlar[a.id] !== undefined && !a.secenekler.some(o => o.ad === t.alanlar[a.id])) kutupDegerYaz(a.id, undefined);
    }));
    if (kutupAgacTamamMi(kutup.kol, agac)) t.agacAcik = false;
    kutupAgaciYaz();
    kutupAlanlariYaz();
    kutupDegisti();
    const kap = kutupEl('kutupAgac');
    if (kap.scrollTo) kap.scrollTo({ left: kap.scrollWidth });
  }

  // =========================================================================
  // 31a.3 ALANLAR
  // =========================================================================
  // undefined: alan boşalır ve kilidi kalkar. el: elle girildi, kilitlenir
  function kutupDegerYaz(id, deger, el = true) {
    const t = kutupTaslak();
    const bos = deger === undefined || deger === '';
    if (bos) delete t.alanlar[id]; else t.alanlar[id] = deger;
    t.el = t.el.filter(x => x !== id);
    if (el && !bos) t.el.push(id);
  }

  function kutupAlaniCiz(a, t) {
    const id = `kutupAlan_${a.id}`;
    const deger = t.alanlar[a.id];
    const dolu = deger !== undefined;
    const kilitli = t.el.includes(a.id);
    const ad = vtKacis(a.ad);
    let govde;
    if (a.tur === 'renk') {
      govde = `<div class="renkler" role="radiogroup" id="${id}" aria-label="${ad}">${a.secenekler.map((o, i) => `<button type="button" class="renk" role="radio" aria-checked="${o.ad === deger}" tabindex="${o.ad === deger || (!dolu && !i) ? 0 : -1}" data-deger="${vtKacis(o.ad)}"${o.renk ? ` style="--renk: ${o.renk}"` : ''}><i></i><span>${vtKacis(kutupBuyukBas(o.ad))}</span></button>`).join('')}</div>`;
    } else if (a.tur === 'secim') {
      govde = `<select class="secim" id="${id}"><option value="">Seçilmedi</option>${a.secenekler.map(o => `<option value="${vtKacis(o.ad)}"${o.ad === deger ? ' selected' : ''}>${vtKacis(kutupBuyukBas(o.ad))}</option>`).join('')}</select>`;
    } else if (a.tur === 'sayi') {
      const orta = Math.round((a.en_az + a.en_cok) / 2);
      govde = `<div class="olculu"><input type="range" min="${a.en_az}" max="${a.en_cok}" value="${dolu ? deger : orta}" aria-label="${ad}" tabindex="-1" style="--dolu: ${dolu ? (100 * (deger - a.en_az)) / (a.en_cok - a.en_az) : 0}%"><span class="olculu-kutu"><input type="number" class="girdi" id="${id}" min="${a.en_az}" max="${a.en_cok}" value="${dolu ? deger : ''}"><span>${vtKacis(a.birim)}</span></span></div>`;
    } else {
      govde = `<input type="text" class="girdi" id="${id}" value="${vtKacis(dolu ? deger : '')}" placeholder="${vtKacis(a.ornek ? `Örnek: ${a.ornek}` : '')}" maxlength="${a.id === 'ad' ? 60 : 120}" autocomplete="off">`;
    }
    return `<div class="ozellik${a.tur === 'renk' ? ' alan-genis' : ''}" data-alan-id="${a.id}" data-kaynak="${dolu ? (kilitli ? 'el' : 'oto') : ''}"><div class="ozellik-ust">${a.tur === 'renk' ? `<span class="alan-etiket">${ad}</span>` : `<label class="alan-etiket" for="${id}">${ad}</label>`}<button type="button" class="kilit" aria-pressed="${kilitli}" aria-label="${ad} alanını kilitle" title="${kilitli ? 'Kilitli, otomatik doldurma bu alanı değiştirmez' : 'Kilitle'}"${dolu ? '' : ' hidden'}>${ikon('kilit')}</button></div>${govde}</div>`;
  }

  function kutupAlanlariYaz() {
    const t = kutupTaslak();
    const bolumler = kutupBolumleri();
    filmYaz(kutupEl('kutupAlanlar'), bolumler.length
      ? bolumler.map(b => `<section class="alan-bolum" id="kutupBolum_${b.id}"><h3>${vtKacis(b.ad)}</h3>${b.id === 'giyim' ? '<div class="giyim-secimi" id="kutupGiyimSecimi"></div>' : ''}<div class="alan-izgara">${b.alanlar.map(a => kutupAlaniCiz(a, t)).join('')}</div></section>`).join('')
      : '<p class="bos">Önce türü seçin ya da kısa bir açıklama yazıp Alanları doldur düğmesine basın.</p>');
    kutupGiyimiYaz();
    kutupSayilariYaz();
  }

  function kutupSayilariYaz() {
    const t = kutupTaslak();
    const bolumler = kutupBolumleri();
    const say = (b) => b.alanlar.filter(a => t.alanlar[a.id] !== undefined).length;
    const kap = kutupEl('kutupBolumler');
    filmYaz(kap, bolumler.map(b => `<button type="button" class="satir" data-bolum="${b.id}"><span class="satir-ad">${vtKacis(b.ad)}</span><small>${b.alanlar.length ? `${say(b)}/${b.alanlar.length}` : ''}</small></button>`).join(''));
    const toplam = bolumler.reduce((n, b) => n + b.alanlar.length, 0);
    filmMetin(kutupEl('kutupDoluluk'), toplam ? `${bolumler.reduce((n, b) => n + say(b), 0)}/${toplam} alan dolu` : '');
    const kilitli = bolumler.reduce((n, b) => n + b.alanlar.filter(a => t.el.includes(a.id)).length, 0);
    filmMetin(kutupEl('kutupKilitOzeti'), kilitli ? `${kilitli} alan kilitli, doldurunca değişmez` : '');
    kutupBolumuIsaretle();
  }

  // Ekranda hangi bölüm varsa listede o işaretlidir
  function kutupBolumuIsaretle() {
    const govde = kutupEl('kutupGovde');
    const ust = govde.getBoundingClientRect().top + 60;
    const bolumler = [...kutupEl('kutupAlanlar').querySelectorAll('.alan-bolum')];
    const sonda = govde.scrollTop + govde.clientHeight >= govde.scrollHeight - 4 && govde.scrollTop > 0;
    const acik = sonda ? bolumler[bolumler.length - 1] : bolumler.filter(b => b.getBoundingClientRect().top <= ust).pop() || bolumler[0];
    kutupEl('kutupBolumler').querySelectorAll('[data-bolum]').forEach(b => {
      if (acik && acik.id === `kutupBolum_${b.dataset.bolum}`) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
  }

  // Tek alan yerinde tazelenir; yazılan kutunun odağı ve imleci kalır
  function kutupAlaniTazele(kutu, id) {
    const t = kutupTaslak();
    const dolu = t.alanlar[id] !== undefined;
    const kilitli = t.el.includes(id);
    kutu.dataset.kaynak = dolu ? (kilitli ? 'el' : 'oto') : '';
    const kilit = kutu.querySelector('.kilit');
    kilit.hidden = !dolu;
    kilit.setAttribute('aria-pressed', String(kilitli));
    kilit.title = kilitli ? 'Kilitli, otomatik doldurma bu alanı değiştirmez' : 'Kilitle';
    kutu.querySelectorAll('.renk').forEach(r => { const s = r.dataset.deger === t.alanlar[id]; r.setAttribute('aria-checked', String(s)); r.tabIndex = s ? 0 : -1; });
    if (!dolu) { const ilk = kutu.querySelector('.renk'); if (ilk) ilk.tabIndex = 0; }
    kutupEl('kutupAlanlar').filmHtml = null;         // çizilen metin artık eski; bir sonraki tam çizim atlanmasın
    kutupSayilariYaz();
    kutupDegisti();
  }

  function kutupAlanGirildi(e) {
    const kutu = e.target.closest('[data-alan-id]');
    if (!kutu) return;
    const id = kutu.dataset.alanId;
    const g = e.target;
    if (g.type === 'range' || g.type === 'number') {
      const [cubuk, sayi] = [kutu.querySelector('[type="range"]'), kutu.querySelector('[type="number"]')];
      const bos = g.value === '';
      const n = Math.round(Number(g.value));
      const gecerli = !bos && n >= Number(sayi.min) && n <= Number(sayi.max);
      if (!bos && !gecerli) {
        if (e.type === 'change') vtAlanHatasi(sayi, `${sayi.min} ile ${sayi.max} arasında bir sayı yazın.`);
        return;
      }
      if (g !== sayi) sayi.value = n;
      if (g !== cubuk && !bos) cubuk.value = n;
      cubuk.style.setProperty('--dolu', `${bos ? 0 : (100 * (n - cubuk.min)) / (cubuk.max - cubuk.min)}%`);
      kutupDegerYaz(id, bos ? undefined : n);
    } else {
      kutupDegerYaz(id, g.value.trim());
    }
    kutupAlaniTazele(kutu, id);
  }

  function kutupAlanTiklandi(e) {
    const kutu = e.target.closest('[data-alan-id]');
    const renk = e.target.closest('.renk');
    const kilit = e.target.closest('.kilit');
    if (!kutu || (!renk && !kilit)) return;
    const id = kutu.dataset.alanId;
    const t = kutupTaslak();
    if (kilit) t.el = t.el.includes(id) ? t.el.filter(x => x !== id) : [...t.el, id];
    else kutupDegerYaz(id, t.alanlar[id] === renk.dataset.deger ? undefined : renk.dataset.deger);
    kutupAlaniTazele(kutu, id);
  }

  // =========================================================================
  // 31a.4 İNGİLİZCE TARİF
  // =========================================================================
  function kutupTarifiYaz() {
    const t = kutupTaslak();
    const g = kutupEl('kutupTarif');
    if (g !== document.activeElement && g.value !== t.tarif) g.value = t.tarif;
    filmGoster(kutupEl('btnKutupTarifAlanlar'), !!t.tarif_el && Object.keys(t.agac).length > 0);
    filmGoster(kutupEl('btnKutupCevir'), !t.tarif_el && t.cevrilmemis > 0);
    filmMetin(kutupEl('kutupTarifNotu'), t.tarif_el ? 'Elle yazdığınız tarif kullanılıyor, alanları değiştirmek onu değiştirmez.'
      : (t.cevrilmemis ? `${t.cevrilmemis} yazı alanı henüz Türkçe. Fotoğraf çekerken kendiliğinden çevrilir.` : `Alanlardan kendiliğinden yazılır. Üret ve ${t.koleksiyon === 'stil' ? 'Film' : 'Mini dizi'} bu metni kullanır.`));
  }

  function kutupTarifiIste() {
    const t = kutupTaslak();
    clearTimeout(kutup.tarifZamani);
    if (t.tarif_el) kutupTarifiYaz();
    if (t.tarif_el && !kutupInsanMi(t)) return;
    const sira = ++kutup.tarifSirasi;
    kutup.tarifZamani = setTimeout(async () => {
      try {
        const d = await filmIste('/api/library/describe', kutupGovdesi(t));
        if (sira !== kutup.tarifSirasi) return;
        Object.assign(t, { cevrilmemis: d.cevrilmemis, not_giysisi: d.not_giysisi }, t.tarif_el ? {} : { tarif: d.tarif });
        if (t === kutupTaslak()) { kutupTarifiYaz(); kutupGiyimiYaz(); }
      } catch (e) {
        console.warn('Tarif yazılamadı:', e);
      }
    }, 350);
  }

  // =========================================================================
  // 31a.5 OTOMATİK DOLDURMA
  // =========================================================================
  async function kutupDoldur() {
    const t = kutupTaslak();
    if (!t.anlat.trim() && !Object.keys(t.agac).length && !(await vtOnay({ baslik: 'Açıklama yazmadan doldurulsun mu?', metin: 'Dil modeli türünden adına kadar her şeyi kendisi seçer.', onayMetni: 'Doldur' }))) { kutupEl('kutupAnlat').focus(); return; }
    kutupIsBaslat('/api/library/fill', kutupGovdesi(t), t);
  }

  function kutupDolduruldu(t, sonuc) {
    // Doldurma sürerken elle girilenler de korunur
    const kilitli = t.el.filter(a => a !== 'agac' && t.alanlar[a] !== undefined);
    const eldeki = Object.fromEntries(kilitli.map(a => [a, t.alanlar[a]]));
    const eskiTarif = !Object.keys(t.agac).length;       // alanları hiç olmamış eski karakter: tarif artık alanlardan yazılır
    t.agac = sonuc.agac;
    t.alanlar = { ...sonuc.alanlar, ...eldeki };
    t.ceviri = { ...t.ceviri, ...sonuc.ceviri };
    if (eskiTarif) t.tarif_el = '';
    t.agacAcik = false;
    t.kirli = true;
    if (t === kutupTaslak()) { kutupCiz(); kutupTarifiIste(); }
    vtBildir(`${t.alanlar.ad || 'Taslak'} için ${Object.keys(sonuc.alanlar).length} alan dolduruldu. Beğenmediğinizi değiştirin, sonra kaydedin.`, 'hazir');
  }

  function initKutupAlanlari() {
    const agac = kutupEl('kutupAgac');
    agac.addEventListener('click', async (e) => {
      const b = e.target.closest('.satir');
      if (!b) return;
      const basamak = b.closest('[data-basamak]').dataset.basamak;
      if (b.dataset.elle === undefined) { kutupAgactanSec(basamak, b.dataset.deger); return; }
      const ad = await vtMetinSor({ baslik: 'Listede olmayanı yazın', etiket: 'Ad', onayMetni: 'Ekle', enCok: 40 });
      if (ad) kutupAgactanSec(basamak, kutupBuyukBas(ad));
    });
    agac.addEventListener('keydown', (e) => {
      const b = e.target.closest('.satir');
      if (!b || !['ArrowDown', 'ArrowUp', 'ArrowRight', 'ArrowLeft'].includes(e.key)) return;
      const sutun = b.closest('.agac-sutun');
      const yan = { ArrowRight: sutun.nextElementSibling, ArrowLeft: sutun.previousElementSibling }[e.key];
      const hedef = e.key === 'ArrowDown' ? b.nextElementSibling : (e.key === 'ArrowUp' ? b.previousElementSibling : yan && (yan.querySelector('[aria-selected="true"]') || yan.querySelector('.satir')));
      e.preventDefault();
      if (hedef && hedef.focus) hedef.focus();
    });
    kutupEl('btnKutupAgac').addEventListener('click', () => { const t = kutupTaslak(); t.agacAcik = !t.agacAcik; kutupAgaciYaz(); });
    const alanlar = kutupEl('kutupAlanlar');
    alanlar.addEventListener('input', kutupAlanGirildi);
    alanlar.addEventListener('change', (e) => { if (e.target.type === 'number') kutupAlanGirildi(e); });
    alanlar.addEventListener('click', kutupAlanTiklandi);
    alanlar.addEventListener('keydown', (e) => {
      const r = e.target.closest('.renk');
      const adim = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!r || !adim) return;
      const liste = [...r.parentNode.querySelectorAll('.renk')];
      const b = liste[(liste.indexOf(r) + adim + liste.length) % liste.length];
      e.preventDefault();
      b.focus();
      if (b.getAttribute('aria-checked') !== 'true') b.click();
    });
    kutupEl('kutupBolumler').addEventListener('click', (e) => {
      const b = e.target.closest('[data-bolum]');
      const hedef = b && kutupEl(`kutupBolum_${b.dataset.bolum}`);
      if (hedef) kutupEl('kutupGovde').scrollTo({ top: hedef.offsetTop - kutupEl('kutupAlanlar').offsetTop, behavior: 'auto' });
    });
    kutupEl('kutupGovde').addEventListener('scroll', kutupBolumuIsaretle, { passive: true });
    kutupEl('kutupAnlat').addEventListener('input', (e) => { const t = kutupTaslak(); t.anlat = e.target.value; t.kirli = true; kutupListeyiYaz(); kutupDugmeleriYaz(); if (kutupInsanMi(t)) kutupTarifiIste(); });
    kutupEl('kutupAnlat').addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !kutupEl('btnKutupDoldur').disabled) { e.preventDefault(); kutupDoldur(); } });
    kutupEl('btnKutupDoldur').addEventListener('click', kutupDoldur);
    kutupEl('kutupTarif').addEventListener('input', (e) => { const t = kutupTaslak(); t.tarif = e.target.value; t.tarif_el = e.target.value.trim(); t.kirli = true; kutupTarifiYaz(); kutupListeyiYaz(); if (!t.tarif_el) kutupTarifiIste(); });
    kutupEl('btnKutupTarifAlanlar').addEventListener('click', () => { kutupTaslak().tarif_el = ''; kutupDegisti(); });
  }
