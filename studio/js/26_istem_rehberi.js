// VideoTurko Studio: 15.6. İstem rehberi penceresi
  // =========================================================================
  // 15.6. İSTEM REHBERİ
  // =========================================================================
  // Örneklerin süresi: istemdeki zaman dilimleri bu kare sayısına göre yazıldı
  const ORNEK_KARELERI = { plane: 209, mascot: 192, speech_celebration: 107 };

  function initPromptGuideModal() {
    const pencere = el.promptGuideModal;
    if (!pencere) return;
    pencereyiBagla(pencere, el.btnClosePromptGuideModal, el.btnCancelPromptGuideModal);
    if (el.btnOpenPromptGuideModal) el.btnOpenPromptGuideModal.addEventListener('click', () => { menuyuKapat('istemMenusu'); pencere.style.display = 'flex'; });

    if (el.btnCopyAgentPrompt && el.agentPromptCode) {
      el.btnCopyAgentPrompt.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(el.agentPromptCode.textContent);
          vtBildir('Yönerge kopyalandı.', 'hazir');
        } catch (e) {
          // Pano kapalıysa metin seçilir, Ctrl+C yeter
          const secim = window.getSelection && window.getSelection();
          if (secim) secim.selectAllChildren(el.agentPromptCode);
          vtBildir('Kopyalanamadı. Metin seçildi, Ctrl+C ile kopyalayın.', 'dikkat');
        }
      });
    }

    document.querySelectorAll('.btn-use-example').forEach(btn => btn.addEventListener('click', () => {
      const kart = btn.closest('.example-prompt-card');
      const metin = kart && kart.querySelector('.example-textarea');
      if (!metin) return;
      const sira = FRAME_SEQUENCE.indexOf(ORNEK_KARELERI[btn.dataset.example]);
      if (sira !== -1 && state.mode !== 'photo') setFrameIndex(sira);
      istemiDegistir(metin.value, 'Örnek istem yazıldı.');
      savePersistedInputs();
      pencere.style.display = 'none';
      if (el.promptInput.scrollIntoView) el.promptInput.scrollIntoView({ block: 'nearest' });
      setTimeout(() => el.promptInput.focus(), 0);        // pencere kapanmadan arkadaki alan odak almaz
    }));
  }
