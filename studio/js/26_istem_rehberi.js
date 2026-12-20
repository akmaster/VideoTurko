// VideoTurko Studio — 15.6. İstem rehberi ve ajan modalı
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 15.6. PROMPT GUIDE & AI AGENT MODAL
  // =========================================================================
  function initPromptGuideModal() {
    if (el.btnOpenPromptGuideModal) {
      el.btnOpenPromptGuideModal.addEventListener('click', () => {
        if (el.promptGuideModal) el.promptGuideModal.style.display = 'flex';
      });
    }

    if (el.btnClosePromptGuideModal) {
      el.btnClosePromptGuideModal.addEventListener('click', () => {
        if (el.promptGuideModal) el.promptGuideModal.style.display = 'none';
      });
    }

    if (el.btnCancelPromptGuideModal) {
      el.btnCancelPromptGuideModal.addEventListener('click', () => {
        if (el.promptGuideModal) el.promptGuideModal.style.display = 'none';
      });
    }

    // Modal background click close
    if (el.promptGuideModal) {
      el.promptGuideModal.addEventListener('click', (e) => {
        if (e.target === el.promptGuideModal) {
          el.promptGuideModal.style.display = 'none';
        }
      });
    }

    // Copy Agent Prompt button
    if (el.btnCopyAgentPrompt && el.agentPromptCode) {
      el.btnCopyAgentPrompt.addEventListener('click', async () => {
        const textToCopy = el.agentPromptCode.textContent;
        try {
          await navigator.clipboard.writeText(textToCopy);
          const orig = el.btnCopyAgentPrompt.textContent;
          el.btnCopyAgentPrompt.textContent = '✅ Kopyalandı!';
          el.btnCopyAgentPrompt.style.background = '#10b981';
          el.btnCopyAgentPrompt.style.color = '#fff';
          showFloatingToast('📋 Agent İstemi Kopyalandı', 'ChatGPT, Claude veya Cursor sistem istemine yapıştırabilirsiniz.', 'success');
          setTimeout(() => {
            el.btnCopyAgentPrompt.textContent = orig;
            el.btnCopyAgentPrompt.style.background = '';
            el.btnCopyAgentPrompt.style.color = '';
          }, 2500);
        } catch (err) {
          showFloatingToast('Hata', 'Panoya kopyalanamadı: ' + err.message, 'error');
        }
      });
    }

    // Use Example Prompt buttons
    document.querySelectorAll('.btn-use-example').forEach(btn => {
      btn.addEventListener('click', () => {
        const card = btn.closest('.example-prompt-card');
        if (!card) return;
        const ta = card.querySelector('.example-textarea');
        if (!ta || !el.promptInput) return;

        el.promptInput.value = ta.value;
        const exType = btn.dataset.example;
        if (exType === 'plane') {
          setFrameIndex(9); // 209
        } else if (exType === 'mascot') {
          setFrameIndex(8); // 192
        } else if (exType === 'speech_celebration') {
          setFrameIndex(3); // 107
        }

        updatePromptCounters();
        updateTimeSliceLabels();
        savePersistedInputs();

        if (el.promptGuideModal) el.promptGuideModal.style.display = 'none';
        showFloatingToast('✨ İstem Aktarıldı', 'Örnek istem düzenleyiciye aktarıldı ve kare sayısı ayarlandı.', 'success');
        el.promptInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
    });
  }

