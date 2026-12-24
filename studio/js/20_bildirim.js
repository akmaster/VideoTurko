// VideoTurko Studio: 15.5. Masaüstü bildirimi, ses ve bellek boşaltma
// Uygulama içi bildirim vtBildir'dir (00_arayuz.js).

  function playNotificationSound(type = 'success') {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc1 = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      const gainNode = ctx.createGain();

      osc1.type = 'sine';
      osc2.type = 'sine';

      if (type === 'success') {
        // Bright two-tone chime (F5 698.46 Hz -> A5 880.00 Hz)
        osc1.frequency.setValueAtTime(698.46, ctx.currentTime);
        osc1.frequency.exponentialRampToValueAtTime(880.00, ctx.currentTime + 0.15);
        osc2.frequency.setValueAtTime(1046.50, ctx.currentTime + 0.15);
      } else if (type === 'warn') {
        osc1.frequency.setValueAtTime(587.33, ctx.currentTime);
        osc1.frequency.setValueAtTime(587.33, ctx.currentTime + 0.15);
      } else {
        osc1.frequency.setValueAtTime(440.00, ctx.currentTime);
        osc1.frequency.exponentialRampToValueAtTime(349.23, ctx.currentTime + 0.20);
      }

      gainNode.gain.setValueAtTime(0.15, ctx.currentTime);
      gainNode.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5);

      osc1.connect(gainNode);
      osc2.connect(gainNode);
      gainNode.connect(ctx.destination);

      osc1.start(ctx.currentTime);
      osc1.stop(ctx.currentTime + 0.5);
      osc2.start(ctx.currentTime + 0.15);
      osc2.stop(ctx.currentTime + 0.5);
    } catch (e) {
      // AudioContext blocked or not supported
    }
  }

  // Uzun iş bitince: ses, masaüstü bildirimi, uygulama içi bildirim.
  // alan verilirse ve o çalışma alanı zaten açıksa uygulama içi bildirim çıkmaz; sonuç ekrandadır.
  function sendDesktopNotification(title, body, type = 'success', alan = '') {
    const baslik = vtEmojisiz(title);
    const metin = vtEmojisiz(body);
    const gorunuyor = alan && alan === vtAlan && !document.hidden;
    if (state.notificationsEnabled) playNotificationSound(type);
    if (!gorunuyor) {
      vtBildir(metin || baslik, type, {
        baslik: metin ? baslik : '',
        eylem: alan ? { metin: 'Göster', calistir: () => alanAc(alan) } : null,
      });
    }

    if (state.notificationsEnabled && 'Notification' in window && Notification.permission === 'granted') {
      try {
        const notif = new Notification(baslik, {
          body: metin,
          icon: '/favicon.ico',
          tag: 'videoturko-gen-' + Date.now(),
          requireInteraction: false
        });
        notif.onclick = () => {
          window.focus();
          if (alan) alanAc(alan);
          notif.close();
        };
      } catch (err) {
        console.warn('Desktop notification error:', err);
      }
    }
  }

  function updateNotifBadge() {
    if (!el.notifBadge) return;
    const acik = !!state.notificationsEnabled;
    el.notifBadge.textContent = acik ? 'Açık' : 'Kapalı';
    if (el.notifIcon) el.notifIcon.innerHTML = ikon(acik ? 'zil' : 'zil-kapali');
    if (el.btnToggleNotif && el.btnToggleNotif.setAttribute) el.btnToggleNotif.setAttribute('aria-checked', String(acik));
  }

  function initNotifications() {
    state.notificationsEnabled = (localStorage.getItem('vt_notif_enabled') !== 'false');
    updateNotifBadge();
    if (!el.btnToggleNotif) return;
    el.btnToggleNotif.addEventListener('click', async () => {
      state.notificationsEnabled = !state.notificationsEnabled;
      localStorage.setItem('vt_notif_enabled', state.notificationsEnabled ? 'true' : 'false');
      updateNotifBadge();
      if (!state.notificationsEnabled) return;
      playNotificationSound('success');
      if (!('Notification' in window)) return;
      const izin = Notification.permission === 'default' ? await Notification.requestPermission() : Notification.permission;
      if (izin === 'denied') vtBildir('Tarayıcı masaüstü bildirimine izin vermiyor, iş bitince yalnız ses çalar.', 'dikkat');
    });
  }

  function initMemoryCleaner() {
    if (!el.btnCleanMemory) return;
    el.btnCleanMemory.addEventListener('click', async () => {
      if (el.btnCleanMemory.disabled) return;
      el.btnCleanMemory.disabled = true;
      if (el.cleanMemBadge) el.cleanMemBadge.textContent = 'Boşaltılıyor';
      try {
        const res = await fetch('/api/clean_memory', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({})
        });
        const data = await res.json();
        if (!data.success) throw new Error(data.error || '');
        vtBildir('Bellek boşaltıldı.', 'hazir');
        fetchStatus();
      } catch (err) {
        appendLog(`Bellek boşaltılamadı: ${err.message}`, 'error');
        vtBildir('Bellek boşaltılamadı. Ayrıntısı günlükte.', 'dikkat');
      } finally {
        el.btnCleanMemory.disabled = false;
        if (el.cleanMemBadge) el.cleanMemBadge.textContent = '';
      }
    });
  }
