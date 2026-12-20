// VideoTurko Studio — 15.5. Bildirimler ve bellek temizleme
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).

  // --- 1.5 Notification & Toast System ---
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

  function showFloatingToast(title, body, type = 'success', durationMs = 5000) {
    if (!el.toastContainer) return;
    const toast = document.createElement('div');
    toast.className = `toast-item toast-${type}`;
    
    const icons = {
      success: '🎉',
      warn: '⚠️',
      error: '❌',
      info: 'ℹ️'
    };
    const icon = icons[type] || '🔔';

    toast.innerHTML = `
      <div class="toast-icon">${icon}</div>
      <div class="toast-content">
        <div class="toast-title">${escapeHtml(title)}</div>
        <div class="toast-body">${escapeHtml(body)}</div>
      </div>
      <button class="toast-close" type="button" title="Kapat">×</button>
    `;

    const closeBtn = toast.querySelector('.toast-close');
    const dismiss = () => {
      toast.classList.add('toast-fade-out');
      setTimeout(() => {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      }, 300);
    };
    if (closeBtn) closeBtn.addEventListener('click', dismiss);
    setTimeout(dismiss, durationMs);

    el.toastContainer.appendChild(toast);
  }

  function sendDesktopNotification(title, body, type = 'success') {
    if (state.notificationsEnabled) {
      playNotificationSound(type);
    }
    
    showFloatingToast(title, body, type);

    if (state.notificationsEnabled && 'Notification' in window && Notification.permission === 'granted') {
      try {
        const notif = new Notification(title, {
          body: body,
          icon: '/favicon.ico',
          tag: 'videoturko-gen-' + Date.now(),
          requireInteraction: false
        });
        notif.onclick = () => {
          window.focus();
          notif.close();
        };
      } catch (err) {
        console.warn('Desktop notification error:', err);
      }
    }
  }

  function updateNotifBadge() {
    if (!el.notifBadge) return;
    if (state.notificationsEnabled) {
      el.notifBadge.textContent = 'Bildirim Açık';
      el.notifBadge.className = 'badge badge-success';
      if (el.notifIcon) el.notifIcon.textContent = '🔔';
    } else {
      el.notifBadge.textContent = 'Sessiz';
      el.notifBadge.className = 'badge badge-outline';
      if (el.notifIcon) el.notifIcon.textContent = '🔕';
    }
  }

  function initNotifications() {
    state.notificationsEnabled = (localStorage.getItem('vt_notif_enabled') !== 'false');
    updateNotifBadge();

    if (el.btnToggleNotif) {
      el.btnToggleNotif.addEventListener('click', async () => {
        if ('Notification' in window && Notification.permission === 'default') {
          const perm = await Notification.requestPermission();
          if (perm === 'granted') {
            state.notificationsEnabled = true;
            localStorage.setItem('vt_notif_enabled', 'true');
            showFloatingToast('Masaüstü Bildirimleri Açık', 'Üretim tamamlandığında masaüstü bildirimi ve ses çalınacak.', 'success');
            playNotificationSound('success');
          }
        } else {
          state.notificationsEnabled = !state.notificationsEnabled;
          localStorage.setItem('vt_notif_enabled', state.notificationsEnabled ? 'true' : 'false');
          if (state.notificationsEnabled) {
            showFloatingToast('Bildirimler Açıldı', 'Sesli ve masaüstü bildirimleri aktif.', 'success');
            playNotificationSound('success');
          } else {
            showFloatingToast('Bildirimler Kapatıldı', 'Bildirimler sessize alındı.', 'info');
          }
        }
        updateNotifBadge();
      });
    }
  }

  function initMemoryCleaner() {
    if (!el.btnCleanMemory) return;
    el.btnCleanMemory.addEventListener('click', async () => {
      if (el.cleanMemBadge) {
        el.cleanMemBadge.textContent = 'Temizleniyor...';
        el.cleanMemBadge.className = 'badge badge-warning';
      }
      try {
        const res = await fetch('/api/clean_memory', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({})
        });
        const data = await res.json();
        if (data.success) {
          if (el.cleanMemBadge) {
            el.cleanMemBadge.textContent = '✅ Temizlendi';
            el.cleanMemBadge.className = 'badge badge-success';
          }
          showFloatingToast('🧹 Bellek Temizlendi', 'RAM çalışma kümesi ve GPU önbelleği başarıyla işletim sistemine iade edildi.', 'success');
          fetchStatus();
        } else {
          showFloatingToast('Bellek Temizlenemedi', data.error || 'Bilinmeyen hata', 'error');
        }
      } catch (err) {
        showFloatingToast('Hata', 'Sunucu ile bağlantı kurulamadı: ' + err.message, 'error');
      } finally {
        setTimeout(() => {
          if (el.cleanMemBadge) {
            el.cleanMemBadge.textContent = 'RAM Boşalt';
            el.cleanMemBadge.className = 'badge badge-subtle';
          }
        }, 2500);
      }
    });
  }
