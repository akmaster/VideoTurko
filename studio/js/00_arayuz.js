// VideoTurko Studio: 0. Arayüz çekirdeği (simge, biçim, plaka, bildirim, pencere)
// Bütün ekranlar bunları kullanır; ne zaman hangisi: studio/MODULLER.md

  // =========================================================================
  // 0.1 BİÇİMLER
  // =========================================================================
  function vtKacis(metin) {
    return String(metin === undefined || metin === null ? '' : metin)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#039;');
  }

  // partials/ikonlar.html içindeki <symbol id="ik-AD">
  function ikon(ad, sinif = '') {
    return `<svg class="ikon${sinif ? ` ${sinif}` : ''}" aria-hidden="true" focusable="false"><use href="#ik-${ad}"></use></svg>`;
  }

  // 8.7 -> "8,7"
  function vtSayi(n, basamak = 1) {
    return Number(n || 0).toLocaleString('tr-TR', { maximumFractionDigits: basamak });
  }

  // 8.7 sn, 24 fps -> "00:00:08:17"
  function vtZaman(sn, fps = 24) {
    const hiz = Math.max(1, Math.round(fps) || 24);
    const kare = Math.max(0, Math.round((Number(sn) || 0) * hiz));
    const iki = (n) => String(n).padStart(2, '0');
    const s = Math.floor(kare / hiz);
    return `${iki(Math.floor(s / 3600))}:${iki(Math.floor(s / 60) % 60)}:${iki(s % 60)}:${iki(kare % hiz)}`;
  }

  // 209 -> "8,7 sn (209 kare)"
  function vtSureKare(kare, fps = 24) {
    return `${vtSayi(kare / fps)} sn (${kare} kare)`;
  }

  // Tahmin: "yaklaşık 5 dk", "yaklaşık 20 sn", "yaklaşık 1 sa 10 dk". Bilinmiyorsa boş metin.
  function vtSureMetni(sn) {
    const s = Number(sn);
    if (!isFinite(s) || s <= 0) return '';
    return `yaklaşık ${s < 55 ? `${Math.max(5, Math.round(s / 5) * 5)} sn` : vtKisaSure(Math.max(60, s))}`;
  }

  // Kalan: "14 dk", "1 sa 10 dk", "1 dakikadan az". Ardına " kaldı" gelir.
  function vtKisaSure(sn) {
    const s = Number(sn);
    if (!isFinite(s) || s <= 0) return '';
    if (s < 60) return '1 dakikadan az';
    const dk = Math.round(s / 60);
    return dk < 60 ? `${dk} dk` : `${Math.floor(dk / 60)} sa${dk % 60 ? ` ${dk % 60} dk` : ''}`;
  }

  // Geçen, süren, toplam: "4 dk 12 sn", "48 sn", "1 sa 5 dk"
  function vtSayac(sn) {
    const s = Math.max(0, Math.round(Number(sn) || 0));
    if (s < 60) return `${s} sn`;
    if (s < 3600) return `${Math.floor(s / 60)} dk${s % 60 ? ` ${s % 60} sn` : ''}`;
    const dk = Math.floor(s / 60) % 60;
    return `${Math.floor(s / 3600)} sa${dk ? ` ${dk} dk` : ''}`;
  }

  // "Bugün 14:05", "Dün 18:20", "23 Ara 14:05", "23 Ara 2025". kisa (dar yer): "14:05", "Dün 18:20", "23 Ara", "Ara 2025"
  function vtTarih(deger, kisa = false) {
    if (!deger) return '';
    const t = new Date(typeof deger === 'number' ? deger * 1000 : String(deger).replace(' ', 'T'));
    if (isNaN(t)) return '';
    const gun = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const fark = Math.round((gun(new Date()) - gun(t)) / 86400000);
    const saat = t.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
    if (fark === 0) return kisa ? saat : `Bugün ${saat}`;
    if (fark === 1) return `Dün ${saat}`;
    const gunAy = t.toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' });
    if (t.getFullYear() === new Date().getFullYear()) return kisa ? gunAy : `${gunAy} ${saat}`;
    return `${kisa ? t.toLocaleDateString('tr-TR', { month: 'short' }) : gunAy} ${t.getFullYear()}`;
  }

  // =========================================================================
  // 0.2 SAHNE PLAKASI (TALLY)
  // =========================================================================
  const VT_DURUMLAR = {
    sirada: 'Sırada',
    cekiliyor: 'Çekiliyor',
    onay_bekliyor: 'Onay bekliyor',
    hazir: 'Hazır',
    hata: 'Çekilemedi',
    durduruldu: 'Durduruldu',
  };

  // vtPlaka(3, 'cekiliyor') -> kırmızı "03". sinif: "plaka-buyuk"
  function vtPlaka(no, durum = 'sirada', sinif = '') {
    const ad = VT_DURUMLAR[durum] || VT_DURUMLAR.sirada;
    const yazi = typeof no === 'number' ? String(no).padStart(2, '0') : vtKacis(no);
    return `<span class="plaka${sinif ? ` ${sinif}` : ''}" data-durum="${vtKacis(durum)}" title="${ad}">${yazi}<span class="gizli-yazi"> ${ad}</span></span>`;
  }

  // =========================================================================
  // 0.3 BİLDİRİM
  // =========================================================================
  // tur: "bilgi" | "hazir" | "dikkat". secenek: { baslik, sure, eylem: { metin, calistir } }
  function vtBildir(metin, tur = 'bilgi', secenek = {}) {
    const kap = document.getElementById('toastContainer');
    if (!kap) return null;
    const esle = { success: 'hazir', warn: 'dikkat', error: 'dikkat', info: 'bilgi' };
    const t = esle[tur] || tur;
    const kutu = document.createElement('div');
    kutu.className = 'bildirim';
    kutu.dataset.tur = t;
    if (typeof kutu.setAttribute === 'function') kutu.setAttribute('role', t === 'dikkat' ? 'alert' : 'status');
    kutu.innerHTML = `
      <span class="lamba" data-durum="${t === 'hazir' ? 'hazir' : (t === 'dikkat' ? 'hata' : 'bos')}"></span>
      <div class="bildirim-metin">${secenek.baslik ? `<strong>${vtKacis(secenek.baslik)}</strong>` : ''}<span>${vtKacis(metin)}</span></div>
      ${secenek.eylem ? `<button type="button" class="dugme dugme-dar" data-eylem>${vtKacis(secenek.eylem.metin)}</button>` : ''}
      <button type="button" class="dugme dugme-sessiz dugme-simge dugme-dar" data-kapat aria-label="Bildirimi kapat">${ikon('kapat')}</button>`;

    let zamanlayici = null;
    const kapat = () => {
      clearTimeout(zamanlayici);
      if (kutu.parentNode) kutu.parentNode.removeChild(kutu);
    };
    const say = () => { zamanlayici = setTimeout(kapat, secenek.sure || (t === 'dikkat' ? 10000 : 5000)); };
    kutu.querySelector('[data-kapat]').addEventListener('click', kapat);
    if (secenek.eylem) {
      kutu.querySelector('[data-eylem]').addEventListener('click', () => { kapat(); secenek.eylem.calistir(); });
    }
    kutu.addEventListener('mouseenter', () => clearTimeout(zamanlayici));
    kutu.addEventListener('mouseleave', say);
    kap.appendChild(kutu);
    say();
    return { kapat };
  }

  // Sunucunun günlük ve hata satırlarındaki simgeler ekranda görünmez
  function vtEmojisiz(metin) {
    return String(metin || '').replace(/[\u{1F000}-\u{1FAFF}\u2190-\u21FF\u2300-\u27BF\u2B00-\u2BFF\uFE0F]/gu, '').replace(/\s{2,}/g, ' ').trim();
  }

  // =========================================================================
  // 0.4 ALAN HATASI VE KOPYALA
  // =========================================================================
  // Eksik ya da yanlış alan: uyarı alanın altında yazar, odak oraya gider, yazmaya başlayınca silinir.
  // vtAlanHatasi(girdi, 'Ad boş. Bir ad yazın.')   vtAlanHatasi(girdi, '') uyarıyı kaldırır.
  function vtAlanHatasi(girdi, metin) {
    if (!girdi) return;
    const kimlik = `${girdi.id || 'alan'}Hata`;
    const eski = document.getElementById(kimlik);
    if (!metin) {
      if (eski) eski.remove();
      girdi.removeAttribute('aria-invalid');
      girdi.removeAttribute('aria-describedby');
      return;
    }
    if (typeof girdi.insertAdjacentElement !== 'function') return;
    const p = eski || document.createElement('p');
    p.id = kimlik;
    p.className = 'alan-hata';
    p.setAttribute('role', 'alert');
    p.textContent = metin;
    if (!eski) girdi.insertAdjacentElement('afterend', p);
    girdi.setAttribute('aria-invalid', 'true');
    girdi.setAttribute('aria-describedby', kimlik);
    girdi.focus();
    girdi.addEventListener('input', () => vtAlanHatasi(girdi, ''), { once: true });
  }

  // <div class="komut"><code>...</code><button data-kopyala>Kopyala</button></div>
  // data-kopyala="#secici" verilirse o öğenin metni kopyalanır.
  function initKopyala() {
    document.addEventListener('click', (e) => {
      const d = e.target.closest && e.target.closest('[data-kopyala]');
      if (!d) return;
      const kaynak = d.dataset.kopyala ? document.querySelector(d.dataset.kopyala) : d.previousElementSibling;
      const metin = kaynak ? (kaynak.value !== undefined ? kaynak.value : kaynak.textContent) : '';
      navigator.clipboard.writeText(metin).then(() => {
        const eski = d.textContent;
        d.textContent = 'Kopyalandı';
        setTimeout(() => { d.textContent = eski; }, 1600);
      }).catch(() => vtBildir('Kopyalanamadı. Metni seçip Ctrl+C ile kopyalayın.', 'dikkat'));
    });
  }

  // Dosyası silinmiş küçük resmin yerinde tarayıcının kırık resim simgesi değil, boş kutu durur.
  // Alt metni olan görsel (üretilen fotoğraf gibi) olduğu gibi kalır: orada metni okunur.
  const VT_BOS_GORSEL = 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
  function initGorseller() {
    document.addEventListener('error', (e) => {
      const g = e.target;
      if (g && g.tagName === 'IMG' && !g.alt && g.getAttribute('src') && g.src !== VT_BOS_GORSEL) g.src = VT_BOS_GORSEL;
    }, true);
  }

  // Videonun kapağı. Açılmazsa kaldırılır: tarayıcı, açılmayan kapağın yerinde videonun ilk karesini göstermez
  function vtKapak(video, adres) {
    video.poster = adres || '';
    if (!adres) return;
    const g = new Image();
    g.onerror = () => { if (video.getAttribute('poster') === adres) video.removeAttribute('poster'); };
    g.src = adres;
  }

  // =========================================================================
  // 0.5 PENCERE: ONAY VE METİN SORMA (<dialog>: odak tuzağı, Esc ve odağı geri verme tarayıcıdan)
  // =========================================================================
  function vtPencere({ baslik, govde, dugmeler, sinif = '' }) {
    const d = document.createElement('dialog');
    d.className = `pencere ${sinif}`.trim();
    if (typeof d.showModal !== 'function') return null;
    d.innerHTML = `
      <form method="dialog">
        <h2 class="pencere-baslik">${vtKacis(baslik)}</h2>
        <div class="pencere-govde">${govde}</div>
        <div class="pencere-ayak">${dugmeler}</div>
      </form>`;
    d.setAttribute('aria-label', baslik);
    const onceki = document.activeElement;
    document.body.appendChild(d);
    const sonuc = new Promise((coz) => {
      d.addEventListener('close', () => {
        const deger = d.returnValue;
        const girdi = d.querySelector('input, textarea');
        d.remove();
        if (onceki && typeof onceki.focus === 'function' && onceki.isConnected) onceki.focus();
        coz({ deger, metin: girdi ? girdi.value : '' });
      });
    });
    d.addEventListener('click', (e) => { if (e.target === d) d.close(''); });
    d.showModal();
    return { d, sonuc };
  }

  // await vtOnay({ baslik: 'Sahne 3 silinsin mi?', metin: '...', onayMetni: 'Sil', yikici: true })
  // cekim: true -> onay düğmesi kırmızıdır; yalnız ekran kartında üretim başlatan onaylarda.
  function vtOnay({ baslik, metin = '', onayMetni = 'Onayla', vazgecMetni = 'Vazgeç', yikici = false, cekim = false }) {
    const satirlar = String(metin).split('\n').filter(Boolean).map(s => `<p>${vtKacis(s)}</p>`).join('');
    const tur = cekim ? 'dugme-ana' : (yikici ? 'dugme dugme-karar' : 'dugme dugme-acik');
    const p = vtPencere({
      baslik,
      govde: satirlar,
      dugmeler: `<button class="dugme" value=""${yikici ? ' autofocus' : ''}>${vtKacis(vazgecMetni)}</button>
        <button class="${tur}" value="evet"${yikici ? '' : ' autofocus'}>${vtKacis(onayMetni)}</button>`,
    });
    if (!p) return Promise.resolve(typeof confirm === 'function' ? confirm(metin ? `${baslik}\n${metin}` : baslik) : true);
    return p.sonuc.then(s => s.deger === 'evet');
  }

  // await vtMetinSor({ baslik: 'Bölümün adı', etiket: 'Ad', deger: 'Bölüm 2' }) -> metin ya da null
  function vtMetinSor({ baslik, etiket, deger = '', ipucu = '', onayMetni = 'Kaydet', cokSatir = false, enCok = 200 }) {
    const kimlik = `vtMetin${Date.now()}`;
    const alan = cokSatir
      ? `<textarea class="girdi" id="${kimlik}" rows="4" maxlength="${enCok}">${vtKacis(deger)}</textarea>`
      : `<input type="text" class="girdi" id="${kimlik}" maxlength="${enCok}" value="${vtKacis(deger)}" autocomplete="off">`;
    const p = vtPencere({
      baslik,
      govde: `<div class="alan"><label class="alan-etiket" for="${kimlik}">${vtKacis(etiket)}</label>${alan}${ipucu ? `<p class="alan-ipucu">${vtKacis(ipucu)}</p>` : ''}</div>`,
      dugmeler: `<button class="dugme" value="" type="button" data-vazgec>Vazgeç</button><button class="dugme dugme-acik" value="evet">${vtKacis(onayMetni)}</button>`,
    });
    if (!p) return Promise.resolve(typeof prompt === 'function' ? prompt(etiket || baslik, deger) : null);
    p.d.querySelector('[data-vazgec]').addEventListener('click', () => p.d.close(''));
    const girdi = p.d.querySelector('.girdi');
    girdi.focus();
    if (typeof girdi.select === 'function') girdi.select();
    return p.sonuc.then(s => (s.deger === 'evet' && s.metin.trim() ? s.metin.trim() : null));
  }

  // =========================================================================
  // 0.6 BÜYÜK PENCERELER (partials/modal_*.html: .modal-overlay, style.display ile açılır)
  // Odak tuzağı, Esc ve odağı geri verme buradan gelir; açan kod yalnız display değiştirir.
  // =========================================================================
  const vtAcikPencereler = [];
  const VT_ODAKLANIR = 'button:not(:disabled), a[href], input:not(:disabled):not([type="hidden"]), select:not(:disabled), textarea:not(:disabled), summary, [tabindex]:not([tabindex="-1"])';

  function vtPencereKapat(p) {
    if (!p) return;
    const dugme = p.querySelector('[data-pencere-kapat]');
    if (dugme) dugme.click();
    if (p.style.display !== 'none') p.style.display = 'none';
  }

  function vtPencereDegisti(p) {
    const acik = getComputedStyle(p).display !== 'none';
    const sira = vtAcikPencereler.findIndex(x => x.p === p);
    const kabuk = document.getElementById('uygulama');
    if (acik && sira === -1) {
      vtAcikPencereler.push({ p, onceki: document.activeElement });
      p.setAttribute('role', 'dialog');
      p.setAttribute('aria-modal', 'true');
      const baslik = p.querySelector('h2, h3');
      if (baslik && !p.getAttribute('aria-label')) p.setAttribute('aria-label', baslik.textContent.trim());
      const govde = p.querySelector('.modal-body') || p;
      const ilk = govde.querySelector(VT_ODAKLANIR) || p.querySelector(VT_ODAKLANIR);
      if (!p.contains(document.activeElement) && ilk) ilk.focus({ preventScroll: true });
    } else if (!acik && sira !== -1) {
      const [kayit] = vtAcikPencereler.splice(sira, 1);
      if (kayit.onceki && kayit.onceki.isConnected) {
        if (kabuk) kabuk.inert = false;
        kayit.onceki.focus({ preventScroll: true });
      }
    }
    if (kabuk) kabuk.inert = vtAcikPencereler.length > 0;
    vtAcikPencereler.forEach((x, i) => { x.p.inert = i < vtAcikPencereler.length - 1; });
  }

  function initPencereler() {
    if (typeof MutationObserver === 'undefined' || typeof document.querySelectorAll !== 'function') return;
    const izle = new MutationObserver(ks => new Set(ks.map(k => k.target)).forEach(vtPencereDegisti));
    document.querySelectorAll('.modal-overlay').forEach(p => {
      izle.observe(p, { attributes: true, attributeFilter: ['style', 'class', 'hidden'] });
      const kapat = p.querySelector('[data-pencere-kapat]');
      if (kapat && !kapat.getAttribute('aria-label')) kapat.setAttribute('aria-label', 'Pencereyi kapat');
    });
    document.addEventListener('keydown', (e) => {
      const ust = vtAcikPencereler[vtAcikPencereler.length - 1];
      if (!ust || document.querySelector('dialog[open]')) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        vtPencereKapat(ust.p);
      } else if (e.key === 'Tab') {
        const liste = [...ust.p.querySelectorAll(VT_ODAKLANIR)].filter(x => x.offsetParent !== null);
        if (!liste.length) return;
        const ilk = liste[0];
        const son = liste[liste.length - 1];
        if (e.shiftKey && document.activeElement === ilk) { e.preventDefault(); son.focus(); }
        else if (!e.shiftKey && document.activeElement === son) { e.preventDefault(); ilk.focus(); }
      }
    });
  }
