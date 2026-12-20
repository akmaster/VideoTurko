// VideoTurko Studio — 3b. Otomatik film zinciri (tek büyük initAutoFilm işlevi)
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 3b. OTOMATIK FILM ZINCIRI & STORYBOARD (METHOD 3)
  // =========================================================================
  function initAutoFilm() {
    const defaultScenes = [
      {
        id: 'scene_1',
        name: 'Sahne 1',
        frames: 209,
        baglanti: 'metin',
        prompt: 'One continuous shot with no cuts, no edits and no transitions, static camera at eye level: [0 to 2.2 s] a cute fluffy mascot creature with large expressive dark eyes sits quietly on a grassy hill, gazing up at a starry night sky. [2.2 to 4.4 s] it points its tiny paw upward as a bright glowing shooting star slowly streaks across the atmosphere. [4.4 to 6.6 s] the creature tilts its head with wonder and curiosity, its soft fur gently rustling in the night breeze. [6.6 to 8.7 s] it stands up on two hind legs, holding a hopeful and determined gaze toward the luminous horizon; soft photorealistic style, sharp focus, volumetric moonlight, 35mm film grain, realistic physics; audio: foreground soft nighttime wind and gentle grass rustle, mid distant cricket chirps, background serene quiet ambient room tone; no narration, no speech, no music'
      },
      {
        id: 'scene_2',
        name: 'Sahne 2',
        frames: 192,
        baglanti: 'zincir',
        prompt: "One continuous shot with no cuts, no edits and no transitions, slow forward tracking camera: [0 to 2.0 s] the cute fluffy mascot creature begins hopping gently down the slope of the grassy hill under the starry sky. [2.0 to 4.0 s] it pauses beside a cluster of small softly glowing wildflowers, sniffing them with curious twitching whiskers. [4.0 to 6.0 s] a warm golden firefly floats into view, hovering in front of the creature's face as its eyes widen in delight. [6.0 to 8.0 s] it extends its small paw toward the light and smiles warmly while taking another step along the winding trail; soft photorealistic style, sharp focus, volumetric moonlight, realistic physics; audio: foreground soft padding footsteps on damp grass and gentle rustling foliage, mid quiet firefly hum, background soft night breeze; no narration, no speech, no music"
      },
      {
        id: 'scene_3',
        name: 'Sahne 3',
        frames: 192,
        baglanti: 'zincir',
        prompt: "One continuous shot with no cuts, no edits and no transitions, slow pan right following motion: [0 to 2.0 s] the fluffy mascot creature reaches the edge of a tranquil mirror-like pond that reflects the starry galaxy above. [2.0 to 4.0 s] it kneels gently at the water's edge, creating tiny concentric ripples with its paw that shimmer with blue luminescence. [4.0 to 6.0 s] the entire water surface softly glows with enchanting celestial light as the creature looks back up smiling with awe. [6.0 to 8.0 s] it sits peacefully at the pond bank, bathed in warm ethereal glow, content and at peace; soft photorealistic style, sharp focus, luminous water highlights, 35mm film grain, realistic physics; audio: foreground gentle water ripples and soft splashing, mid quiet nighttime breeze, background deep serene celestial atmosphere; no narration, no speech, no music"
      }
    ];

    const saved = localStorage.getItem('vt_auto_film_scenes');
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          state.autoFilmScenes = parsed;
        } else {
          state.autoFilmScenes = defaultScenes;
        }
      } catch (e) {
        state.autoFilmScenes = defaultScenes;
      }
    } else {
      state.autoFilmScenes = defaultScenes;
    }

    function switchMontajSubmode(submode) {
      if (el.btnSubmodeAutoFilm) el.btnSubmodeAutoFilm.classList.toggle('active', submode === 'auto_film');
      if (el.btnSubmodeManualStitch) el.btnSubmodeManualStitch.classList.toggle('active', submode === 'manual_stitch');
      if (el.btnSubmodeMiniSeries) el.btnSubmodeMiniSeries.classList.toggle('active', submode === 'mini_series');
      if (el.autoFilmContainer) el.autoFilmContainer.style.display = submode === 'auto_film' ? 'block' : 'none';
      if (el.manualStitchContainer) el.manualStitchContainer.style.display = submode === 'manual_stitch' ? 'block' : 'none';
      if (el.miniSeriesContainer) el.miniSeriesContainer.style.display = submode === 'mini_series' ? 'block' : 'none';
    }

    if (el.btnSubmodeAutoFilm && el.btnSubmodeManualStitch) {
      el.btnSubmodeAutoFilm.addEventListener('click', () => switchMontajSubmode('auto_film'));
      el.btnSubmodeManualStitch.addEventListener('click', () => switchMontajSubmode('manual_stitch'));
      if (el.btnSubmodeMiniSeries) {
        el.btnSubmodeMiniSeries.addEventListener('click', () => switchMontajSubmode('mini_series'));
      }
    }

    function saveScenes() {
      try {
        localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes));
      } catch (e) {}
    }

    function updateEstBadge() {
      if (!el.autoFilmEstBadge) return;
      const count = state.autoFilmScenes.length;
      if (count === 0) {
        el.autoFilmEstBadge.textContent = '0 Sahne • 0 sn';
        return;
      }
      let totalFrames = 0;
      let trimmedFrames = 0;
      state.autoFilmScenes.forEach((sc, i) => {
        const bag = sc.baglanti || (i === 0 ? 'metin' : 'zincir');
        const f = sc.frames || (i === 0 || bag !== 'zincir' ? 209 : 192);
        totalFrames += f;
        if (i > 0 && bag === 'zincir') {
          trimmedFrames += 1;
        }
      });
      const netFrames = Math.max(0, totalFrames - trimmedFrames);
      const netSec = (netFrames / 24).toFixed(1);

      const isTurbo = el.autoFilmSingleProcess ? el.autoFilmSingleProcess.checked : true;
      const estMinPerScene = isTurbo ? 3.0 : 13.0;
      const totalEstMin = (count * estMinPerScene).toFixed(1);

      el.autoFilmEstBadge.textContent = `${count} Sahne • ~${netSec} sn • ${isTurbo ? '⚡' : '🛡️'} ~${totalEstMin} Dk`;
    }

    function renderScenes() {
      if (!el.autoFilmScenesList) return;
      el.autoFilmScenesList.innerHTML = '';

      state.autoFilmScenes.forEach((scene, index) => {
        const isFirst = index === 0;
        const baglanti = scene.baglanti || (isFirst ? 'metin' : 'zincir');
        scene.baglanti = baglanti;
        const frames = scene.frames || (isFirst || baglanti !== 'zincir' ? 209 : 192);
        scene.frames = frames;
        const sec = (frames / 24).toFixed(1);

        const card = document.createElement('div');
        card.className = `film-scene-card af-scene-card ${scene.active ? 'active' : ''}`;
        card.dataset.index = index;

        const header = document.createElement('div');
        header.className = 'film-scene-card-header';

        const left = document.createElement('div');
        left.className = 'film-scene-header-left';

        const stepNum = document.createElement('span');
        stepNum.className = 'af-scene-step';
        stepNum.textContent = String(index + 1).padStart(2, '0');

        let badgeClass = 'badge-first-scene';
        let badgeText = 'Başlangıç';
        let tipText = 'İlk sahne — metinden sıfırdan üretilir';

        if (!isFirst) {
          if (baglanti === 'zincir') {
            badgeClass = 'badge-chain-scene';
            badgeText = '🔗 Zincir';
            tipText = `Sahne ${index}'in son karesinden kesintisiz devam eder`;
          } else if (baglanti === 'kesme') {
            badgeClass = 'badge-cut-scene';
            badgeText = '✂️ Kesme';
            tipText = 'Yeni kamera açısı / bağımsız çekim';
          } else if (baglanti === 'erime') {
            badgeClass = 'badge-fade-scene';
            badgeText = '✨ Erime';
            tipText = 'Önceki sahneden yumuşak çapraz geçiş';
          }
        }

        const badge = document.createElement('span');
        badge.className = `film-scene-badge ${badgeClass}`;
        badge.textContent = badgeText;
        badge.title = tipText;

        const info = document.createElement('span');
        info.className = 'film-scene-frames-info';
        info.textContent = `${frames}k · ${sec}s`;
        info.title = tipText;

        left.appendChild(stepNum);
        left.appendChild(badge);
        left.appendChild(info);

        const right = document.createElement('div');
        right.className = 'film-scene-header-right';

        if (!isFirst) {
          const selectWrap = document.createElement('div');
          selectWrap.className = 'film-scene-select-wrap';
          selectWrap.innerHTML = `
            <select class="film-scene-connection-select" aria-label="Sahne geçiş türü" title="Önceki sahneyle bağlantı türünü seçin">
              <option value="zincir" ${baglanti === 'zincir' ? 'selected' : ''}>🔗 Zincir (192k)</option>
              <option value="kesme" ${baglanti === 'kesme' ? 'selected' : ''}>✂️ Kesme (209k)</option>
              <option value="erime" ${baglanti === 'erime' ? 'selected' : ''}>✨ Erime (209k)</option>
            </select>
          `;

          const selectEl = selectWrap.querySelector('.film-scene-connection-select');
          selectEl.addEventListener('change', (e) => {
            const newBaglanti = e.target.value;
            scene.baglanti = newBaglanti;
            scene.frames = newBaglanti === 'zincir' ? 192 : 209;
            saveScenes();
            renderScenes();
            updateEstBadge();
          });

          right.appendChild(selectWrap);
        }

        const btnSceneAi = document.createElement('button');
        btnSceneAi.type = 'button';
        btnSceneAi.className = 'btn-tool btn-tool-ai-enhance btn-tool-scene-ai af-btn-translate';
        btnSceneAi.textContent = '✨ Çevir';
        btnSceneAi.title = isFirst || baglanti !== 'zincir'
          ? 'Qwen 2.5 ile İngilizceye çevir / zenginleştir'
          : 'Devam sahnesi (-InitImg uyumlu) olarak Qwen 2.5 ile çevir';
        btnSceneAi.addEventListener('click', () => {
          openAiPromptModal({
            type: 'scene',
            index: index,
            textarea: textarea,
            frames: frames,
            frameRef: (!isFirst && baglanti === 'zincir') ? 'init_only' : 'none',
            label: `Sahne ${index + 1}`,
          });
        });
        right.appendChild(btnSceneAi);

        if (!isFirst) {
          const btnDel = document.createElement('button');
          btnDel.type = 'button';
          btnDel.className = 'af-btn-del';
          btnDel.textContent = '✕';
          btnDel.title = 'Sahneyi kaldır';
          btnDel.addEventListener('click', () => {
            state.autoFilmScenes.splice(index, 1);
            saveScenes();
            renderScenes();
            updateEstBadge();
          });
          right.appendChild(btnDel);
        }

        header.appendChild(left);
        header.appendChild(right);

        const textarea = document.createElement('textarea');
        textarea.className = 'film-scene-textarea af-scene-textarea';
        textarea.rows = 3;
        textarea.placeholder = `Sahne ${index + 1} istemi (Türkçe yazıp '✨ Çevir'e basabilir veya doğrudan İngilizce girebilirsiniz)...`;
        textarea.value = scene.prompt || '';
        textarea.addEventListener('input', (e) => {
          scene.prompt = e.target.value;
          saveScenes();
        });

        card.appendChild(header);
        card.appendChild(textarea);
        el.autoFilmScenesList.appendChild(card);
      });

      if (state.autoFilmScenes.length < 10) {
        const addMoreBtn = document.createElement('button');
        addMoreBtn.type = 'button';
        addMoreBtn.className = 'af-add-scene-footer';
        addMoreBtn.innerHTML = '<span>+ Yeni Sahne Ekle</span>';
        addMoreBtn.addEventListener('click', () => {
          if (el.btnAutoFilmAddScene) el.btnAutoFilmAddScene.click();
        });
        el.autoFilmScenesList.appendChild(addMoreBtn);
      }

      updateEstBadge();
    }

    if (el.btnAutoFilmAddScene) {
      el.btnAutoFilmAddScene.addEventListener('click', () => {
        if (state.autoFilmScenes.length >= 10) {
          alert('Maksimum 10 sahne eklenebilir.');
          return;
        }
        const nextIdx = state.autoFilmScenes.length + 1;
        state.autoFilmScenes.push({
          id: `scene_${nextIdx}_${Date.now()}`,
          name: `Sahne ${nextIdx}`,
          frames: 192,
          baglanti: 'zincir',
          prompt: ''
        });
        saveScenes();
        renderScenes();
      });
    }

    // Sabit Karakter / Ortam Notu Kalıcılığı
    if (el.autoFilmCharacterNote) {
      try {
        const savedNote = localStorage.getItem('vt_auto_film_char_note');
        if (savedNote !== null) el.autoFilmCharacterNote.value = savedNote;
      } catch (_) {}
      el.autoFilmCharacterNote.addEventListener('input', () => {
        try {
          localStorage.setItem('vt_auto_film_char_note', el.autoFilmCharacterNote.value);
        } catch (_) {}
      });
    }

    // Toplu Sahne Çevirici Butonu
    if (el.btnAutoFilmBatchEnhance) {
      el.btnAutoFilmBatchEnhance.addEventListener('click', () => {
        const hasAny = (state.autoFilmScenes || []).some((sc) => (sc.prompt || '').trim().length > 0);
        if (!hasAny) {
          showFloatingToast('İstem Gerekli', 'Çevirmek için önce sahne kutularından en az birine Türkçe metin yazın.', 'error');
          return;
        }
        openAiPromptModal({ type: 'batch_scenes' });
      });
    }

    // Onay Kokpiti Revize AI Butonu
    if (el.btnApprovalAiEnhance) {
      el.btnApprovalAiEnhance.addEventListener('click', () => {
        const idx = Math.max(0, (state.approvalWaitingScene || 1) - 1);
        const sc = (state.autoFilmScenes || [])[idx] || {};
        const isChain = idx > 0 && sc.baglanti === 'zincir';
        openAiPromptModal({
          type: 'approval',
          frames: sc.frames || (isChain ? 192 : 209),
          frameRef: isChain ? 'init_only' : 'none',
          label: `Sahne ${idx + 1} Revizyon`,
        });
      });
    }

    // AI Çoklu Sahne Senaryo Yazarı Modalı
    function closeAutoFilmAiWriterModal() {
      if (el.autoFilmAiWriterModal) el.autoFilmAiWriterModal.style.display = 'none';
    }

    function syncAiFilmVariantPills() {
      document.querySelectorAll('#aiFilmVariantGrid .btn-ai-pill').forEach((btn) => {
        btn.classList.toggle('active', btn.dataset.aiFilmVariant === state.aiFilmModelVariant);
      });
    }

    document.querySelectorAll('#aiFilmVariantGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiFilmModelVariant = btn.dataset.aiFilmVariant === 'uncensored' ? 'uncensored' : 'censored';
        syncAiFilmVariantPills();
      });
    });

    if (el.btnAutoFilmAiWriter) {
      el.btnAutoFilmAiWriter.addEventListener('click', () => {
        state.aiFilmModelVariant = state.aiModelVariant || 'censored';
        syncAiFilmVariantPills();
        if (el.autoFilmAiWriterModal) {
          el.autoFilmAiWriterModal.style.display = 'flex';
          if (el.aiFilmStoryInput) el.aiFilmStoryInput.focus();
        }
      });
    }
    if (el.btnCloseAutoFilmAiWriterModal) {
      el.btnCloseAutoFilmAiWriterModal.addEventListener('click', closeAutoFilmAiWriterModal);
    }
    if (el.btnCancelAutoFilmAiWriterModal) {
      el.btnCancelAutoFilmAiWriterModal.addEventListener('click', closeAutoFilmAiWriterModal);
    }
    if (el.autoFilmAiWriterModal) {
      el.autoFilmAiWriterModal.addEventListener('click', (e) => {
        if (e.target === el.autoFilmAiWriterModal) closeAutoFilmAiWriterModal();
      });
    }
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && el.autoFilmAiWriterModal && el.autoFilmAiWriterModal.style.display !== 'none') {
        closeAutoFilmAiWriterModal();
      }
    });

    if (el.btnConfirmAutoFilmAiWriter) {
      el.btnConfirmAutoFilmAiWriter.addEventListener('click', async () => {
        const story = el.aiFilmStoryInput ? el.aiFilmStoryInput.value.trim() : '';
        if (!story) {
          showFloatingToast('Hikâye Gerekli', 'Lütfen çok sahneli senaryo üretmek için kısa bir Türkçe hikâye özeti yazın.', 'error');
          if (el.aiFilmStoryInput) el.aiFilmStoryInput.focus();
          return;
        }

        const btn = el.btnConfirmAutoFilmAiWriter;
        const btnText = el.btnConfirmAutoFilmAiWriterText;
        const origLabel = btnText ? btnText.textContent : '✨ Senaryoyu Üret ve Sahnelere Doldur';
        try {
          btn.disabled = true;
          if (btnText) btnText.textContent = '⏳ Qwen 2.5 Senaryo Yazıyor...';

          const resp = await fetch('/api/film/generate_script', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              story: story,
              scene_count: parseInt(el.aiFilmSceneCount ? el.aiFilmSceneCount.value : '3', 10) || 3,
              model_variant: state.aiFilmModelVariant || 'censored',
              connection_mode: el.aiFilmConnectionMode ? el.aiFilmConnectionMode.value : 'zincir',
              visual_style: el.aiFilmVisualStyle ? el.aiFilmVisualStyle.value : 'auto',
              include_audio: el.chkAiFilmIncludeAudio ? el.chkAiFilmIncludeAudio.checked : true,
            }),
          });
          const data = await resp.json();
          if (!resp.ok || !data.success) {
            showFloatingToast('Senaryo Hatası', data.error || 'Senaryo üretilemedi.', resp.status === 409 ? 'warning' : 'error', 6000);
            return;
          }

          if (data.title && el.autoFilmTitle) {
            el.autoFilmTitle.value = data.title;
          }
          if (el.autoFilmCharacterNote && data.character_note) {
            el.autoFilmCharacterNote.value = data.character_note;
            try {
              localStorage.setItem('vt_auto_film_char_note', data.character_note);
            } catch (_) {}
          }
          state.autoFilmScenes = data.scenes || [];
          saveScenes();
          renderScenes();
          updateEstBadge();
          closeAutoFilmAiWriterModal();

          showFloatingToast(
            '✨ Çok Sahneli Senaryo Hazır',
            `${state.autoFilmScenes.length} sahne ${data.duration || ''}s içinde oluşturuldu ve Storyboard'a dolduruldu. VRAM sıfırlandı.`,
            'success',
            6000
          );
        } catch (err) {
          showFloatingToast('Bağlantı Hatası', 'Sunucu ile iletişim kurulamadı: ' + err.message, 'error');
        } finally {
          btn.disabled = false;
          if (btnText) btnText.textContent = origLabel;
        }
      });
    }

    // Toplu Senaryo Yapıştır Modal ve Akıllı Ayrıştırıcı
    function parseImportedScript(rawText) {
      if (!rawText) return { title: '', description: '', seed: 42, scenes: [] };
      let text = rawText.trim();

      // Markdown kod bloklarını (```json ... ``` veya ```markdown ... ```) temizle
      if (text.startsWith('```')) {
        text = text.replace(/^```[a-zA-Z0-9_-]*\s*\n?/, '').replace(/\n?```\s*$/, '').trim();
      }

      let parsedTitle = '';
      let parsedDesc = '';
      let parsedSeed = 42;

      // Yardımcı: İstem metninden 4 zaman dilimini regex ile ayıkla
      function extractFallbackSlices(promptStr) {
        if (!promptStr) return [];
        const slices = [];
        const sliceRegex = /\[([\d.]+\s*(?:to|-)\s*[\d.]+\s*s)\]\s*([^;\[\]]+)/gi;
        let match;
        while ((match = sliceRegex.exec(promptStr)) !== null) {
          slices.push({
            zaman: match[1].replace(/\s+/g, ' ').trim(),
            eylem: match[2].trim()
          });
        }
        return slices;
      }

      // Yardımcı: İstem metninden ses katmanını ayıkla
      function extractAudioText(promptStr) {
        if (!promptStr) return '';
        const m = promptStr.match(/audio:\s*([^;]+(?:\s*;\s*[^;]+)*?)(?=(?:;\s*no music|\s*$))/i);
        if (m) return m[1].trim();
        return '';
      }

      // 1. JSON kontrolü
      if (text.startsWith('{')) {
        try {
          const data = JSON.parse(text);
          parsedTitle = data.baslik || data.title || '';
          parsedDesc = data.aciklama || data.description || '';
          if (data.tohum !== undefined) parsedSeed = parseInt(data.tohum, 10);
          else if (data.seed !== undefined) parsedSeed = parseInt(data.seed, 10);

          const list = data.sahneler || data.scenes || [];
          if (Array.isArray(list) && list.length > 0) {
            const scenes = list.map((item, idx) => {
              const promptText = item.istem || item.prompt || '';
              const frames = parseInt(item.kare || item.frames || (idx === 0 ? 209 : 192), 10);
              const baglanti = item.baglanti || (idx === 0 ? 'metin' : 'zincir');

              // anlatim_tr yapısını standardize et veya istemden türet
              let anlatim = item.anlatim_tr || null;
              if (!anlatim || !Array.isArray(anlatim.dilimler) || anlatim.dilimler.length === 0) {
                const slices = extractFallbackSlices(promptText);
                const audio = extractAudioText(promptText);
                anlatim = {
                  ozet: (anlatim && anlatim.ozet) ? anlatim.ozet : (item.aciklama || item.ad || `Sahne ${idx + 1}`),
                  dilimler: slices.length > 0 ? slices : [
                    { zaman: `0.0 - ${(frames / 24).toFixed(1)}s`, eylem: promptText.slice(0, 150) + (promptText.length > 150 ? '...' : '') }
                  ],
                  sesler: (anlatim && anlatim.sesler) ? anlatim.sesler : (audio || 'Doğal sinematik ses ve ortam akustiği')
                };
              }

              return {
                id: `scene_${idx + 1}_${Date.now() + idx}`,
                name: item.ad || item.name || `Sahne ${idx + 1}`,
                frames: FRAME_SEQUENCE.includes(frames) ? frames : (idx === 0 ? 209 : 192),
                baglanti: baglanti,
                prompt: promptText,
                anlatim_tr: anlatim
              };
            });

            return {
              title: parsedTitle,
              description: parsedDesc,
              seed: isNaN(parsedSeed) ? 42 : parsedSeed,
              scenes: scenes
            };
          }
        } catch (e) {
          // JSON değilse metin olarak devam et
        }
      }

      // 2. Başlık ve Açıklama Tespiti (Markdown / Düz Metin)
      const titleMatch = text.match(/(?:🎬\s*FİLM BAŞLIĞI|Film Başlığı|Title)\s*[:=]\s*([^\r\n]+)/i);
      if (titleMatch) parsedTitle = titleMatch[1].trim();

      const descMatch = text.match(/(?:Özet|Açıklama|Description)\s*[:=]\s*([^\r\n]+)/i);
      if (descMatch) parsedDesc = descMatch[1].trim();

      const seedMatch = text.match(/(?:Tohum|Seed)\s*[:=]\s*(\d+)/i);
      if (seedMatch) parsedSeed = parseInt(seedMatch[1], 10);

      // 3. Bloklara bölme
      let blocks = [];
      if (/\[DIRECT GENERATION PROMPT\]/i.test(text)) {
        blocks = text.split(/\[DIRECT GENERATION PROMPT\]/i).filter(b => b.trim().length > 15);
      } else if (/(?:\[SAHNE\s*\d+|###\s*SAHNE\s*\d+|###\s*🎬\s*SAHNE\s*\d+)/i.test(text)) {
        blocks = text.split(/(?:\[SAHNE\s*\d+[^\]]*\]|###\s*(?:🎬\s*)?SAHNE\s*\d+[^\r\n]*)/i).filter(b => b.trim().length > 15);
      } else if (/\n\s*(?:---|===)\s*\n/.test(text)) {
        blocks = text.split(/\n\s*(?:---|===)\s*\n/).filter(b => b.trim().length > 15);
      } else {
        blocks = [text];
      }

      const scenes = [];
      blocks.forEach((block, idx) => {
        const bText = block.trim();
        if (!bText) return;

        // Sahne adı
        let sceneName = `Sahne ${idx + 1}`;
        const nameMatch = bText.match(/(?:Sahne Adı|Adı|Name)\s*[:=]\s*([^\r\n]+)/i);
        if (nameMatch) sceneName = nameMatch[1].trim();

        // İstem metnini ayıkla (kod bloğu veya One continuous shot)
        let promptText = '';
        const codeBlockMatch = bText.match(/```(?:text|markdown)?\s*\n?(One continuous shot[\s\S]*?)```/i);
        if (codeBlockMatch) {
          promptText = codeBlockMatch[1].trim();
        } else {
          const promptMatch = bText.match(/(One continuous shot[\s\S]*?)(?=(?:\[VIDEOTURKO|\n\s*-\s*Hedef|\n\s*\[|$))/i);
          if (promptMatch) {
            promptText = promptMatch[1].trim();
          } else {
            const cleanPrompt = bText.split(/(?:\[VIDEOTURKO|Hedef Kare)/i)[0].trim();
            promptText = cleanPrompt || bText;
          }
        }

        // Kare sayısını ayıkla
        let frames = idx === 0 ? 209 : 192;
        const framesMatch = bText.match(/Hedef Kare[^:]*:\s*(\d+)/i) ||
                            bText.match(/(\d{2,3})\s*Kare/i) ||
                            bText.match(/(\d{2,3})f\b/i);
        if (framesMatch) {
          const parsedF = parseInt(framesMatch[1], 10);
          if (FRAME_SEQUENCE.includes(parsedF)) {
            frames = parsedF;
          }
        }

        // Bağlantı türünü belirle
        let baglanti = idx === 0 ? 'metin' : 'zincir';
        if (idx > 0) {
          if (/Geçiş Türü[^:]*:\s*(?:\[CUT\]|kesme)/i.test(bText) || /\b(kesme|camera cut)\b/i.test(bText)) {
            baglanti = 'kesme';
          } else if (/Geçiş Türü[^:]*:\s*(?:\[FADE\]|erime)/i.test(bText) || /\b(erime|crossfade)\b/i.test(bText)) {
            baglanti = 'erime';
          } else {
            baglanti = 'zincir';
          }
        }

        // Türkçe saniye saniye anlatımı ayıkla (Markdown içinde varsa)
        let anlatim = null;
        const slices = [];
        const mdSliceRegex = /[-*]\s*`?\[([\d.]+\s*(?:to|-)\s*[\d.]+\s*s)\]`?\s*:\s*([^\r\n]+)/gi;
        let sm;
        while ((sm = mdSliceRegex.exec(bText)) !== null) {
          slices.push({
            zaman: sm[1].replace(/\s+/g, ' ').trim(),
            eylem: sm[2].trim()
          });
        }

        // Ses & Akustik satırı
        let sesler = '';
        const audioMatch = bText.match(/(?:Ses & Akustik|Sesler|Audio)\s*[:=]\s*([^\r\n]+)/i);
        if (audioMatch) sesler = audioMatch[1].trim();

        if (slices.length > 0) {
          anlatim = {
            ozet: sceneName,
            dilimler: slices,
            sesler: sesler || extractAudioText(promptText) || 'Doğal sinematik ses ve ortam akustiği'
          };
        } else {
          const fallbackSlices = extractFallbackSlices(promptText);
          anlatim = {
            ozet: sceneName,
            dilimler: fallbackSlices.length > 0 ? fallbackSlices : [
              { zaman: `0.0 - ${(frames / 24).toFixed(1)}s`, eylem: promptText.slice(0, 150) + (promptText.length > 150 ? '...' : '') }
            ],
            sesler: sesler || extractAudioText(promptText) || 'Doğal sinematik ses ve ortam akustiği'
          };
        }

        scenes.push({
          id: `scene_${idx + 1}_${Date.now() + idx}`,
          name: sceneName,
          frames: frames,
          baglanti: baglanti,
          prompt: promptText,
          anlatim_tr: anlatim
        });
      });

      return {
        title: parsedTitle,
        description: parsedDesc,
        seed: isNaN(parsedSeed) ? 42 : parsedSeed,
        scenes: scenes
      };
    }

    // Modern Saniye Saniye Türkçe Senaryo Önizleme Modalı
    function openScriptPreviewModal(parsedResult) {
      if (!parsedResult || !parsedResult.scenes || parsedResult.scenes.length === 0) return;
      if (!el.autoFilmScriptPreviewModal) return;

      const scenes = parsedResult.scenes;
      const totalFrames = scenes.reduce((sum, s) => sum + (s.frames || 0), 0);
      const totalSec = (totalFrames / 24.0).toFixed(1);

      // Meta rozetleri güncelle & Mükerrer emoji temizliği
      if (el.scriptPreviewModalTitle) {
        let cleanTitle = parsedResult.title ? parsedResult.title.trim() : '';
        cleanTitle = cleanTitle.replace(/^🎬\s*/, '').trim();
        el.scriptPreviewModalTitle.textContent = cleanTitle
          ? cleanTitle
          : 'Film Senaryosu ve Sahne Zaman Çizelgesi';
      }
      if (el.scriptPreviewModalSubtitle) {
        el.scriptPreviewModalSubtitle.textContent = parsedResult.description
          ? parsedResult.description
          : 'İçe aktarılan senaryonun Türkçe hikaye dökümü ve sahne mimarisi';
      }
      if (el.spMetaScenes) el.spMetaScenes.textContent = `${scenes.length} Sahne`;
      if (el.spMetaDuration) el.spMetaDuration.textContent = `~${totalSec}s (${totalFrames} Kare)`;
      if (el.spMetaFps) el.spMetaFps.textContent = '24 FPS (MiniMax H3)';
      if (el.spMetaSeed) el.spMetaSeed.textContent = `Seed ${parsedResult.seed || 42}`;

      // FB-0067: Hızlı Film Ayarları Şeridini Başlat & Dinamik Süre Güncelleme
      if (el.spSettingResolution) {
        const curRes = `${state.width || 640}x${state.height || 384}`;
        if (Array.from(el.spSettingResolution.options).some(o => o.value === curRes)) {
          el.spSettingResolution.value = curRes;
        } else {
          el.spSettingResolution.value = '640x384';
        }
      }
      if (el.spSettingTurbo) {
        el.spSettingTurbo.value = (el.autoFilmSingleProcess && !el.autoFilmSingleProcess.checked) ? 'standart' : 'turbo';
      }
      if (el.spSettingFps) {
        el.spSettingFps.value = String(state.fps || 24);
      }

      function updatePreviewModalBadges() {
        const chosenFps = parseInt(el.spSettingFps ? el.spSettingFps.value : '24', 10) || 24;
        const durationSec = (totalFrames / chosenFps).toFixed(1);
        if (el.spMetaDuration) el.spMetaDuration.textContent = `~${durationSec}s (${totalFrames} Kare)`;
        if (el.spMetaFps) el.spMetaFps.textContent = `${chosenFps} FPS`;
      }
      updatePreviewModalBadges();
      if (el.spSettingFps) {
        el.spSettingFps.onchange = updatePreviewModalBadges;
      }

      // Kartları dinamik olarak render et
      if (el.scriptPreviewScenesContainer) {
        el.scriptPreviewScenesContainer.innerHTML = '';

        scenes.forEach((sc, idx) => {
          const scDuration = ((sc.frames || 209) / 24.0).toFixed(1);
          const card = document.createElement('div');
          card.className = 'sp-scene-card';

          let connectionBadgeClass = 'tag-start';
          let connectionBadgeText = '🎬 İlk Sahne';
          if (sc.baglanti === 'zincir') {
            connectionBadgeClass = 'tag-chain';
            connectionBadgeText = '🔗 FLF Kare Zinciri';
          } else if (sc.baglanti === 'kesme') {
            connectionBadgeClass = 'tag-cut';
            connectionBadgeText = '✂️ Kesme (Cut)';
          } else if (sc.baglanti === 'erime') {
            connectionBadgeClass = 'tag-cut';
            connectionBadgeText = '🌫️ Erime (Fade)';
          }

          const anlatim = sc.anlatim_tr || {};
          let storyText = (anlatim.ozet || '').trim();

          // Kısım kısım boş kutular yerine akıcı hikaye metni oluşturma
          const dilimler = Array.isArray(anlatim.dilimler) ? anlatim.dilimler : [];
          if (dilimler.length > 0) {
            const sliceTexts = dilimler
              .map(d => (d.aksiyon || d.eylem || d.metin || d.aciklama || '').trim())
              .filter(t => t.length > 0);
            if (sliceTexts.length > 0) {
              const joinedSlices = sliceTexts.join(' ');
              if (!storyText || storyText.length < 20 || storyText === sc.name) {
                storyText = joinedSlices;
              } else if (!storyText.includes(sliceTexts[0])) {
                storyText = `${storyText} — ${joinedSlices}`;
              }
            }
          }

          if (!storyText && sc.prompt) {
            storyText = sc.prompt.replace(/audio:[\s\S]*$/i, '').trim();
          }

          const sesMetni = (anlatim.sesler || extractAudioText(sc.prompt) || '').trim();
          let audioHtml = '';
          if (sesMetni) {
            audioHtml = `
              <div class="sp-audio-card">
                <span class="sp-audio-icon">🔊</span>
                <div class="sp-audio-text">
                  <strong>Ses, Diyalog & Akustik Atmosfer</strong>
                  <span>${escapeHtml(sesMetni)}</span>
                </div>
              </div>
            `;
          }

          let promptAccordionHtml = '';
          if (sc.prompt) {
            promptAccordionHtml = `
              <details class="sp-prompt-accordion">
                <summary class="sp-prompt-summary">
                  <span>⚡ Model İstemi (İngilizce Prompt)</span>
                  <span style="font-size: 10px; opacity: 0.7;">▼ Göster / Gizle</span>
                </summary>
                <pre class="sp-prompt-code">${escapeHtml(sc.prompt)}</pre>
              </details>
            `;
          }

          card.innerHTML = `
            <div class="sp-scene-header">
              <div class="sp-scene-title-wrap">
                <span class="sp-scene-num">SAHNE ${idx + 1}</span>
                <h4 class="sp-scene-name">${escapeHtml(sc.name || `Sahne ${idx + 1}`)}</h4>
              </div>
              <div class="sp-scene-tags">
                <span class="sp-tag-badge">${sc.frames} Kare (${scDuration}s)</span>
                <span class="sp-tag-badge ${connectionBadgeClass}">${connectionBadgeText}</span>
              </div>
            </div>
            ${storyText ? `
              <div class="sp-scene-story-box">
                <div class="sp-story-header">
                  <span>📖</span>
                  <span>Sahne Olay Örgüsü & Hikaye</span>
                </div>
                <p class="sp-story-text">${escapeHtml(storyText)}</p>
              </div>
            ` : ''}
            ${audioHtml}
            ${promptAccordionHtml}
          `;

          el.scriptPreviewScenesContainer.appendChild(card);
        });
      }

      el.autoFilmScriptPreviewModal.style.display = 'flex';
      if (el.scriptPreviewScenesContainer && el.scriptPreviewScenesContainer.parentElement) {
        el.scriptPreviewScenesContainer.parentElement.scrollTop = 0;
      }
    }

    if (el.btnAutoFilmImport) {
      el.btnAutoFilmImport.addEventListener('click', () => {
        if (el.autoFilmImportModal) {
          el.autoFilmImportModal.style.display = 'flex';
          if (el.autoFilmImportTextarea) {
            el.autoFilmImportTextarea.value = '';
            el.autoFilmImportTextarea.focus();
          }
        }
      });
    }

    if (el.btnCloseAutoFilmImportModal) {
      el.btnCloseAutoFilmImportModal.addEventListener('click', () => {
        if (el.autoFilmImportModal) el.autoFilmImportModal.style.display = 'none';
      });
    }

    if (el.btnCancelAutoFilmImportModal) {
      el.btnCancelAutoFilmImportModal.addEventListener('click', () => {
        if (el.autoFilmImportModal) el.autoFilmImportModal.style.display = 'none';
      });
    }

    if (el.autoFilmImportModal) {
      el.autoFilmImportModal.addEventListener('click', (e) => {
        if (e.target === el.autoFilmImportModal) {
          el.autoFilmImportModal.style.display = 'none';
        }
      });
    }

    if (el.btnCloseScriptPreviewModal) {
      el.btnCloseScriptPreviewModal.addEventListener('click', () => {
        if (el.autoFilmScriptPreviewModal) el.autoFilmScriptPreviewModal.style.display = 'none';
      });
    }

    if (el.btnDismissScriptPreview) {
      el.btnDismissScriptPreview.addEventListener('click', () => {
        if (el.autoFilmScriptPreviewModal) el.autoFilmScriptPreviewModal.style.display = 'none';
      });
    }

    if (el.autoFilmScriptPreviewModal) {
      el.autoFilmScriptPreviewModal.addEventListener('click', (e) => {
        if (e.target === el.autoFilmScriptPreviewModal) {
          el.autoFilmScriptPreviewModal.style.display = 'none';
        }
      });
    }

    if (el.btnStartFromScriptPreview) {
      el.btnStartFromScriptPreview.addEventListener('click', () => {
        // FB-0067: Seçilen hızlı ayarları state ve arayüz alanlarına aktar
        if (el.spSettingResolution && el.spSettingResolution.value) {
          const parts = el.spSettingResolution.value.split('x').map(Number);
          if (parts.length === 2 && !isNaN(parts[0]) && !isNaN(parts[1])) {
            state.width = parts[0];
            state.height = parts[1];
            state.autoFilmWidth = parts[0];
            state.autoFilmHeight = parts[1];
            if (el.inputW) el.inputW.value = parts[0];
            if (el.inputH) el.inputH.value = parts[1];
          }
        }
        if (el.spSettingTurbo) {
          const isTurbo = el.spSettingTurbo.value === 'turbo';
          if (el.autoFilmSingleProcess) el.autoFilmSingleProcess.checked = isTurbo;
        }
        if (el.spSettingFps) {
          const chosenFps = parseInt(el.spSettingFps.value, 10) || 24;
          state.fps = chosenFps;
          state.autoFilmFps = chosenFps;
          if (el.fpsSelect) el.fpsSelect.value = String(chosenFps);
        }

        if (el.autoFilmScriptPreviewModal) el.autoFilmScriptPreviewModal.style.display = 'none';
        if (el.btnAutoFilmStart) el.btnAutoFilmStart.click();
      });
    }

    if (el.btnConfirmAutoFilmImport) {
      el.btnConfirmAutoFilmImport.addEventListener('click', () => {
        const raw = el.autoFilmImportTextarea ? el.autoFilmImportTextarea.value.trim() : '';
        if (!raw) {
          showFloatingToast('Hata', 'Lütfen yapıştırılacak senaryo metnini girin.', 'error');
          return;
        }

        const parsed = parseImportedScript(raw);
        const parsedScenes = parsed.scenes || [];
        if (!parsedScenes || parsedScenes.length === 0) {
          showFloatingToast('Ayrıştırma Hatası', 'Metin içinde geçerli sahne bulunamadı. Lütfen istem metnini kontrol edin.', 'error');
          return;
        }

        if (parsed.title && el.autoFilmTitle) {
          el.autoFilmTitle.value = parsed.title;
        }

        state.autoFilmScenes = parsedScenes;
        saveScenes();
        renderScenes();
        updateEstBadge();

        if (el.autoFilmImportModal) el.autoFilmImportModal.style.display = 'none';
        showFloatingToast('✨ Senaryo İçe Aktarıldı', `${parsedScenes.length} sahne otomatik olarak Storyboard'a yerleştirildi.`, 'success');
        appendLog(`[Storyboard] ${parsedScenes.length} sahnelik senaryo içe aktarıldı: ${parsed.title || 'Başlıksız Film'}`, 'info');

        // Saniye saniye Türkçe senaryo önizleme modalını otomatik aç
        openScriptPreviewModal(parsed);
      });
    }

    if (el.btnAutoFilmSample) {
      el.btnAutoFilmSample.addEventListener('click', () => {
        state.autoFilmScenes = JSON.parse(JSON.stringify(defaultScenes));
        if (el.autoFilmTitle) el.autoFilmTitle.value = 'Yıldızların Yolculuğu';
        saveScenes();
        renderScenes();
        appendLog('[Storyboard] 3 sahneli örnek film senaryosu yüklendi.', 'info');
      });
    }

    if (el.btnAutoFilmClear) {
      el.btnAutoFilmClear.addEventListener('click', () => {
        if (!confirm('Tüm sahneleri temizlemek istiyor musunuz?')) return;
        state.autoFilmScenes = [
          { id: 'scene_1', name: 'Sahne 1', frames: 209, prompt: '' },
          { id: 'scene_2', name: 'Sahne 2', frames: 192, prompt: '' }
        ];
        saveScenes();
        renderScenes();
      });
    }

    if (el.autoFilmSingleProcess) {
      el.autoFilmSingleProcess.addEventListener('change', updateEstBadge);
    }

    function startFilmPolling(filmId) {
      if (!filmId) return;
      state.activeFilmId = filmId;
      state.isFilmGenerating = true;
      if (state.filmPollInterval) clearInterval(state.filmPollInterval);
      state.filmPollInterval = setInterval(() => pollFilmStatus(filmId), 2500);
      pollFilmStatus(filmId);
    }

    async function pollFilmStatus(filmId) {
      try {
        const res = await fetch(`/api/film/status?film_id=${encodeURIComponent(filmId)}`);
        if (!res.ok) return;
        const data = await res.json();
        if (!data.success || !data.film) return;

        const film = data.film;
        const durum = film.durum;
        const asama = film.asama || '';
        const aktifSahne = film.aktif_sahne || 1;
        const toplamSahne = film.toplam_sahne || (state.autoFilmScenes ? state.autoFilmScenes.length : 1);
        const adim = film.adim || 0;
        const segment = film.segment || 0;

        if (el.autoFilmProgressBox) el.autoFilmProgressBox.style.display = 'block';
        if (el.filmProgressText) {
          el.filmProgressText.textContent = `Sahne ${aktifSahne}/${toplamSahne} (${asama.replace(/_/g, ' ')})`;
        }

        // 2026 Çift İlerleme Hesaplaması (Overall vs Active Step)
        let overallPct = 0;
        let stepPct = 0;

        if (durum === 'tamamlandi') {
          overallPct = 100;
          stepPct = 100;
        } else if (asama === 'birlestiriliyor') {
          overallPct = 95;
          stepPct = 100;
        } else {
          const completedScenes = Math.max(0, aktifSahne - 1);
          const sceneFraction = adim > 0 ? (adim / 6) : (segment > 0 ? (segment / 51.0) * (1.0 / 6.0) : 0.05);
          const rawOverall = ((completedScenes + sceneFraction) / Math.max(1, toplamSahne)) * 92;
          overallPct = Math.min(94, Math.max(2, Math.round(rawOverall)));

          if (adim > 0) {
            const stepRatio = (adim - 1) / 6.0;
            const segRatio = segment > 0 ? (segment / 51.0) * (1.0 / 6.0) : 0;
            stepPct = Math.min(99, Math.max(10, Math.round((stepRatio + segRatio) * 100)));
          } else {
            // Adım 0: Qwen3-VL 32B metin analizi ve model tensör hazırlığı evresi
            stepPct = segment > 0 ? Math.min(12, Math.round((segment / 51.0) * 12)) : 6;
          }
        }

        // 1. Bar: Genel Film İlerlemesi
        if (el.filmOverallFill) el.filmOverallFill.style.width = overallPct + '%';
        if (el.filmOverallPct) el.filmOverallPct.textContent = overallPct + '%';
        if (el.filmOverallPctNum) el.filmOverallPctNum.textContent = overallPct;
        if (el.filmOverallEta) {
          el.filmOverallEta.textContent = film.eta ? `ETA: ~${film.eta}` : (durum === 'tamamlandi' ? 'Bitti' : 'ETA: --:--');
        }
        if (el.filmOverallInfo) {
          if (durum === 'tamamlandi') {
            el.filmOverallInfo.textContent = 'Tüm Sahneler Tamamlandı • 24 FPS Kesintisiz';
          } else if (asama === 'birlestiriliyor') {
            el.filmOverallInfo.textContent = 'Sahneler Birleştiriliyor (FFmpeg Montajı)...';
          } else {
            const stepInfo = adim > 0 ? `Adım ${adim}/6` : 'Ön Hazırlık (~15-20 sn)';
            el.filmOverallInfo.textContent = `Sahne ${aktifSahne}/${toplamSahne} • ${stepInfo}`;
          }
        }

        // 2. Bar: Aktif Sahne & DiT Katman İlerlemesi
        if (el.filmStepProgressFill) el.filmStepProgressFill.style.width = stepPct + '%';
        if (el.filmStepPct) el.filmStepPct.textContent = stepPct + '%';
        if (el.filmStepSpeed) el.filmStepSpeed.textContent = film.hiz || '-- s/adım';
        if (el.filmStepInfo) {
          if (durum === 'tamamlandi') {
            el.filmStepInfo.textContent = 'Tüm tensörler ve sahneler başarıyla işlendi';
          } else if (asama === 'birlestiriliyor') {
            el.filmStepInfo.textContent = 'FFmpeg ses ve görüntü akışları dikişsiz birleştiriliyor';
          } else if (adim > 0) {
            if (segment > 0) {
              const cleanBlok = film.blok_adi ? ` (${film.blok_adi.replace('minimax_h3.', '')})` : '';
              el.filmStepInfo.textContent = `Adım ${adim}/6: Katman Blok ${segment}/51${cleanBlok} • GPU Yükte`;
            } else {
              el.filmStepInfo.textContent = `Euler difüzyon tensörleri işleniyor (Adım ${adim}/6)...`;
            }
          } else {
            const hazirlikBlok = film.blok_adi || 'Qwen3-VL 32B Metin Kodlayıcı';
            el.filmStepInfo.textContent = `🧠 Ön Hazırlık: ${hazirlikBlok} istemi çözümlüyor (Bu evre ~15-20 sn sürer, işlem aktif)...`;
          }
        }

        // Canlı Adım & Blok İlerlemesi (Header Sub-info)
        if (el.filmLiveStepInfo) {
          if (durum === 'tamamlandi') {
            el.filmLiveStepInfo.textContent = 'Film Tamamlandı (24 FPS • Kesintisiz)';
          } else if (durum === 'hata') {
            el.filmLiveStepInfo.textContent = 'Üretim Hatası Oluştu';
          } else if (adim > 0) {
            const adimStr = `Adım: ${adim}/6`;
            const blokStr = segment ? ` • Katman: Blok ${segment}/51` : '';
            const blokAdStr = film.blok_adi ? ` (${film.blok_adi})` : '';
            const hizStr = film.hiz ? ` • ${film.hiz}` : '';
            el.filmLiveStepInfo.textContent = `${adimStr}${blokStr}${blokAdStr}${hizStr}`;
          } else {
            const blokStr = film.blok_adi ? ` • ${film.blok_adi}` : ' • Qwen3-VL 32B Metin Kodlama';
            const hizStr = film.hiz ? ` (${film.hiz})` : ' (~15-20 sn)';
            el.filmLiveStepInfo.textContent = `🧠 Ön Hazırlık${blokStr}${hizStr}`;
          }
        }

        if (el.filmEtaBadge) {
          el.filmEtaBadge.textContent = film.eta ? `⏳ ETA: ~${film.eta}` : (durum === 'tamamlandi' ? 'Bitti' : '⏳ ETA: Hesaplanıyor...');
        }

        // Canlı Terminal Log Çıktısı
        if (el.autoFilmTerminalOutput && film.log_tail && film.log_tail.length) {
          el.autoFilmTerminalOutput.textContent = film.log_tail.join('\n');
          if (el.autoFilmTerminalBox) {
            el.autoFilmTerminalBox.scrollTop = el.autoFilmTerminalBox.scrollHeight;
          }
        }

        if (el.filmPipelineTracker) {
          let trackerHtml = '';
          for (let s = 1; s <= toplamSahne; s++) {
            let cls = 'pending';
            let icon = '⏳';
            if (s < aktifSahne || durum === 'tamamlandi') {
              cls = 'done';
              icon = '✅';
            } else if (s === aktifSahne) {
              if (durum === 'onay_bekliyor') {
                cls = 'active';
                icon = '✋';
              } else if (durum === 'calisiyor') {
                cls = 'active';
                icon = '⚡';
              }
            }
            trackerHtml += `<span class="pipeline-step-item ${cls}">${icon} Sahne ${s}</span>`;
            if (s < toplamSahne) {
              trackerHtml += `<span style="opacity:0.4; font-size:10px;">➔</span>`;
            }
          }
          trackerHtml += `<span style="opacity:0.4; font-size:10px;">➔</span>`;
          const stitchCls = (durum === 'tamamlandi') ? 'done' : (asama === 'birlestiriliyor' ? 'active' : 'pending');
          const stitchIcon = (durum === 'tamamlandi') ? '🎉' : (asama === 'birlestiriliyor' ? '🔄' : '⏳');
          trackerHtml += `<span class="pipeline-step-item ${stitchCls}">${stitchIcon} Birleştirme</span>`;
          el.filmPipelineTracker.innerHTML = trackerHtml;
        }

        // 2026 Adım Adım Denetim: Onay Bekleme Durumu (Approval Mode Handling)
        if (durum === 'onay_bekliyor') {
          state.isFilmGenerating = true;
          if (el.filmLivePill) {
            el.filmLivePill.textContent = '✋ Onay Bekliyor';
            el.filmLivePill.style.background = '#f59e0b';
          }
          if (el.autoFilmApprovalCockpit) {
            el.autoFilmApprovalCockpit.style.display = 'block';
          }
          const bekleyenSahne = film.bekleyen_sahne || aktifSahne;
          state.approvalWaitingScene = bekleyenSahne;
          if (el.approvalSceneTitle) {
            el.approvalSceneTitle.textContent = `Sahne ${bekleyenSahne} / ${toplamSahne} Üretildi`;
          }
          if (el.approvalMetaInfo) {
            if (film.uyari) {
              el.approvalMetaInfo.textContent = `⚠️ ${film.uyari}`;
              el.approvalMetaInfo.style.color = '#f59e0b';
            } else {
              el.approvalMetaInfo.textContent = `${film.adim || 6}/6 Adım • Video Önizleme Hazır`;
              el.approvalMetaInfo.style.color = '';
            }
          }
          if (film.bekleyen_video_url && el.approvalVideoPlayer) {
            const currentSrc = el.approvalVideoPlayer.getAttribute('data-loaded-src') || '';
            if (currentSrc !== film.bekleyen_video_url) {
              el.approvalVideoPlayer.src = film.bekleyen_video_url;
              el.approvalVideoPlayer.setAttribute('data-loaded-src', film.bekleyen_video_url);
              el.approvalVideoPlayer.load();
              el.approvalVideoPlayer.play().catch(() => {});
            }
          }
          if (el.approvalPromptInput && !el.approvalPromptInput.getAttribute('data-scene-' + bekleyenSahne)) {
            const scData = state.autoFilmScenes && state.autoFilmScenes[bekleyenSahne - 1];
            el.approvalPromptInput.value = (scData && scData.prompt) ? scData.prompt : '';
            el.approvalPromptInput.setAttribute('data-scene-' + bekleyenSahne, 'true');
          }
          if (el.btnApproveSceneText) {
            if (bekleyenSahne >= toplamSahne) {
              el.btnApproveSceneText.textContent = '🎉 Onayla ve Filmi Birleştir';
            } else {
              el.btnApproveSceneText.textContent = `✅ Onayla ve Sahne ${bekleyenSahne + 1}'e Geç`;
            }
          }
          if (el.filmOverallInfo) {
            el.filmOverallInfo.textContent = `Sahne ${bekleyenSahne} hazır • Kullanıcı onayı bekleniyor`;
          }
        } else {
          if (el.autoFilmApprovalCockpit && durum !== 'onay_bekliyor') {
            el.autoFilmApprovalCockpit.style.display = 'none';
          }
        }

        if (durum === 'tamamlandi') {
          clearInterval(state.filmPollInterval);
          state.filmPollInterval = null;
          state.isFilmGenerating = false;

          if (el.btnAutoFilmStart) {
            el.btnAutoFilmStart.disabled = false;
            el.autoFilmSpinner.style.display = 'none';
          }
          if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'none';
          if (el.filmLivePill) {
            el.filmLivePill.textContent = '🎉 Tamamlandı';
            el.filmLivePill.style.background = '#10b981';
          }
          if (el.autoFilmErrorCard) el.autoFilmErrorCard.style.display = 'none';

          if (el.filmOverallFill) el.filmOverallFill.style.width = '100%';
          if (el.filmOverallPct) el.filmOverallPct.textContent = '100%';
          if (el.filmOverallPctNum) el.filmOverallPctNum.textContent = '100';
          if (el.filmOverallInfo) el.filmOverallInfo.textContent = 'Tüm Sahneler Tamamlandı • 24 FPS Kesintisiz';
          if (el.filmStepProgressFill) el.filmStepProgressFill.style.width = '100%';
          if (el.filmStepPct) el.filmStepPct.textContent = '100%';
          if (el.filmStepInfo) el.filmStepInfo.textContent = 'Tüm katmanlar ve sahneler başarıyla işlendi';

          appendLog(`[Film Tamamlandı] ${toplamSahne} sahneli kesintisiz film hazır!`, 'success');

          if (film.video_url && el.stitchedResultBox && el.stitchedVideoPlayer) {
            el.stitchedResultBox.style.display = 'block';
            el.stitchedVideoPlayer.src = film.video_url;
            el.stitchedVideoPlayer.dataset.videoPath = film.video_url;
            el.stitchedVideoPlayer.dataset.sourceType = 'film';
            el.stitchedVideoPlayer.load();
            if (el.downloadStitchedBtn) el.downloadStitchedBtn.href = film.video_url;
            if (el.stitchedResultTitle) {
              el.stitchedResultTitle.textContent = `🎉 Film Hazır: ${film.baslik || 'Tek Parça Film'} (~${film.net_sure_sn || 0} sn)`;
            }
            el.stitchedResultBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          }
          if (typeof window.vtRefreshSeriesList === 'function') window.vtRefreshSeriesList();
        } else if (durum === 'hata' || durum === 'durduruldu') {
          if (typeof window.vtRefreshSeriesList === 'function') window.vtRefreshSeriesList();
          clearInterval(state.filmPollInterval);
          state.filmPollInterval = null;
          state.isFilmGenerating = false;

          if (el.btnAutoFilmStart) {
            el.btnAutoFilmStart.disabled = false;
            el.autoFilmSpinner.style.display = 'none';
          }
          if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'none';
          if (el.filmLivePill) {
            el.filmLivePill.textContent = durum === 'hata' ? '❌ Hata' : '⛔ Durduruldu';
            el.filmLivePill.style.background = '#ef4444';
          }
          if (el.filmOverallInfo) {
            el.filmOverallInfo.textContent = durum === 'hata' ? 'Üretim Hatası Oluştu' : 'Üretim Durduruldu';
          }

          // Detaylı Hata Teşhis Kartını Göster
          if (durum === 'hata' && el.autoFilmErrorCard) {
            el.autoFilmErrorCard.style.display = 'block';
            if (el.autoFilmErrorTitle) {
              el.autoFilmErrorTitle.textContent = film.hata_turu === 'VRAM_YETSIZLIGI' 
                ? '⚠️ Ekran Kartı Belleği (VRAM) Yetersizliği' 
                : '❌ Sahne Üretim Hatası';
            }
            if (el.autoFilmErrorDesc) {
              el.autoFilmErrorDesc.textContent = film.hata_aciklama || film.hata || 'Bilinmeyen bir hata oluştu.';
            }
            if (el.autoFilmErrorFix) {
              el.autoFilmErrorFix.textContent = film.hata_cozum || 'Log dosyasını inceleyin ve tekrar deneyin.';
            }
          }

          appendLog(`[Film Durumu] ${film.hata || durum}`, 'error');
        }
      } catch (e) {
        console.error('Film polling error:', e);
      }
    }

    if (el.btnToggleFilmLogs && el.autoFilmTerminalBox) {
      el.btnToggleFilmLogs.addEventListener('click', () => {
        const isHidden = el.autoFilmTerminalBox.style.display === 'none';
        el.autoFilmTerminalBox.style.display = isHidden ? 'block' : 'none';
      });
    }

    if (el.btnAutoFilmStart) {
      el.btnAutoFilmStart.addEventListener('click', async () => {
        const emptyScene = state.autoFilmScenes.findIndex(s => !s.prompt.trim());
        if (emptyScene !== -1) {
          alert(`Sahne ${emptyScene + 1} için istem metni boş. Lütfen sahne istemini yazın veya örnek senaryoyu yükleyin.`);
          return;
        }

        const title = (el.autoFilmTitle && el.autoFilmTitle.value.trim()) || 'Yıldızların Yolculuğu';
        const singleProcess = el.autoFilmSingleProcess ? el.autoFilmSingleProcess.checked : true;
        const approvalMode = el.autoFilmApprovalMode ? el.autoFilmApprovalMode.checked : false;
        const filmWidth = state.autoFilmWidth || parseInt(el.inputW?.value || '640', 10);
        const filmHeight = state.autoFilmHeight || parseInt(el.inputH?.value || '384', 10);
        const filmFps = state.autoFilmFps || parseInt(el.fpsSelect?.value || '24', 10);

        el.btnAutoFilmStart.disabled = true;
        el.autoFilmSpinner.style.display = 'inline-block';
        if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'inline-flex';
        if (el.autoFilmProgressBox) el.autoFilmProgressBox.style.display = 'block';
        if (el.autoFilmErrorCard) el.autoFilmErrorCard.style.display = 'none';
        if (el.filmLivePill) {
          el.filmLivePill.textContent = '🎬 Üretiliyor';
          el.filmLivePill.style.background = '#00f2fe';
        }

        if (el.filmOverallFill) el.filmOverallFill.style.width = '3%';
        if (el.filmOverallPct) el.filmOverallPct.textContent = '3%';
        if (el.filmOverallPctNum) el.filmOverallPctNum.textContent = '3';
        if (el.filmOverallInfo) el.filmOverallInfo.textContent = `Sahne 1/${state.autoFilmScenes.length} • Ön Hazırlık (~15-20 sn)`;
        if (el.filmStepProgressFill) el.filmStepProgressFill.style.width = '6%';
        if (el.filmStepPct) el.filmStepPct.textContent = '6%';
        if (el.filmStepInfo) el.filmStepInfo.textContent = '🧠 Ön Hazırlık: Qwen3-VL 32B istemi analiz ediyor ve tensör grafiğini belleğe eşliyor (~15-20 sn sürebilir)...';
        if (el.filmLiveStepInfo) el.filmLiveStepInfo.textContent = '🧠 Ön Hazırlık • Qwen3-VL 32B Metin Kodlama (~15-20 sn)';

        appendLog(`[Otomatik Film] '${title}' (${state.autoFilmScenes.length} Sahne | ${filmWidth}x${filmHeight} | ${filmFps} FPS) başlatılıyor...`, 'info');
        appendLog(`[Ön Hazırlık] İlk 15-20 saniye Qwen3-VL 32B metin kodlayıcı modeli istemi analiz eder ve tensörleri hazırlar; ardından GPU difüzyon adımları başlar.`, 'info');

        try {
          const payload = {
            title: title,
            single_process: singleProcess,
            approval_mode: approvalMode,
            width: filmWidth,
            height: filmHeight,
            fps: filmFps,
            scenes: state.autoFilmScenes.map((s, i) => {
              const bag = s.baglanti || (i === 0 ? 'metin' : 'zincir');
              const defaultK = (i === 0 || bag !== 'zincir') ? 209 : 192;
              return {
                name: s.name || `Sahne ${i + 1}`,
                prompt: s.prompt.trim(),
                frames: s.frames || defaultK,
                baglanti: bag
              };
            })
          };

          const res = await fetch('/api/film/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });

          const data = await res.json();
          if (!data.success) {
            throw new Error(data.error || 'Film başlatılamadı');
          }

          state.activeFilmId = data.film_id;
          state.isFilmGenerating = true;
          appendLog(`[Otomatik Film Başladı] Görev ID: ${data.film_id}. Sahneler sırayla üretilip bağlanacak.`, 'success');

          startFilmPolling(data.film_id);

        } catch (err) {
          alert(`Hata: ${err.message}`);
          el.btnAutoFilmStart.disabled = false;
          el.autoFilmSpinner.style.display = 'none';
          if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'none';
        }
      });
    }

    if (el.btnAutoFilmCancel) {
      el.btnAutoFilmCancel.addEventListener('click', async () => {
        if (!confirm('Çalışan otomatik film üretimini durdurmak istiyor musunuz?')) return;
        try {
          await fetch('/api/film/cancel', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ film_id: state.activeFilmId })
          });
          appendLog('[Otomatik Film] Durdurma sinyali iletildi.', 'warning');
        } catch (e) {
          alert(`Durdurma hatası: ${e.message}`);
        }
      });
    }

    // 2026 Adım Adım Denetim: Sahne Onay, Yeniden Çekim ve Erken Birleştirme Aksiyonları
    if (el.btnApproveScene) {
      el.btnApproveScene.addEventListener('click', async () => {
        if (!state.activeFilmId) return;
        try {
          el.btnApproveScene.disabled = true;
          const res = await fetch('/api/film/action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              film_id: state.activeFilmId,
              action: 'approve'
            })
          });
          const data = await res.json();
          if (!data.success) {
            throw new Error(data.error || 'Onay iletilemedi');
          }
          if (el.autoFilmApprovalCockpit) el.autoFilmApprovalCockpit.style.display = 'none';
          showFloatingToast('✅ Sahne Onaylandı', 'Sonraki sahnenin üretimine geçiliyor.', 'success');
          appendLog('[Onay] Sahne onaylandı; bir sonraki sahneye geçiliyor.', 'info');
        } catch (err) {
          alert('Onay hatası: ' + err.message);
        } finally {
          el.btnApproveScene.disabled = false;
        }
      });
    }

    if (el.btnRetryScene) {
      el.btnRetryScene.addEventListener('click', async () => {
        if (!state.activeFilmId) return;
        if (!confirm('Bu sahnenin eski videosu silinecek ve aynı sahne sıfırdan yeniden üretilecek. Onaylıyor musunuz?')) return;

        try {
          el.btnRetryScene.disabled = true;
          const promptRevize = el.approvalPromptInput ? el.approvalPromptInput.value.trim() : '';

          const res = await fetch('/api/film/action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              film_id: state.activeFilmId,
              action: 'retry',
              prompt: promptRevize
            })
          });
          const data = await res.json();
          if (!data.success) {
            throw new Error(data.error || 'Yeniden üretim isteği iletilemedi');
          }

          if (el.autoFilmApprovalCockpit) el.autoFilmApprovalCockpit.style.display = 'none';
          if (el.filmLivePill) {
            el.filmLivePill.textContent = '🔄 Yeniden Çekiliyor';
            el.filmLivePill.style.background = '#00f2fe';
          }
          showFloatingToast('🔄 Yeniden Çekiliyor', 'Önceki video silindi, sahne sıfırdan baştan üretiliyor.', 'warning');
          appendLog('[Yeniden Çekim] Sahne reddedildi, eski video silinip tekrar üretiliyor...', 'warning');
        } catch (err) {
          alert('Hata: ' + err.message);
        } finally {
          el.btnRetryScene.disabled = false;
        }
      });
    }

    if (el.btnStitchEarly) {
      el.btnStitchEarly.addEventListener('click', async () => {
        if (!state.activeFilmId) return;
        if (!confirm('Kalan sahneleri üretmeden, şu ana kadar onaylanan sahneleri birleştirip filmi bitirmek istiyor musunuz?')) return;

        try {
          el.btnStitchEarly.disabled = true;
          const res = await fetch('/api/film/action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              film_id: state.activeFilmId,
              action: 'stitch'
            })
          });
          const data = await res.json();
          if (!data.success) {
            throw new Error(data.error || 'Birleştirme isteği iletilemedi');
          }
          if (el.autoFilmApprovalCockpit) el.autoFilmApprovalCockpit.style.display = 'none';
          showFloatingToast('✂️ Montaj Başlatıldı', 'Mevcut onaylı sahneler birleştiriliyor...', 'info');
        } catch (err) {
          alert('Hata: ' + err.message);
        } finally {
          el.btnStitchEarly.disabled = false;
        }
      });
    }

    // F5 Yenileme Koruması: Sayfa açıldığında son tamamlanan veya devam eden filmi sunucudan geri getir
    async function checkExistingFilmStatus() {
      try {
        const res = await fetch('/api/film/status');
        if (!res.ok) return;
        const data = await res.json();
        if (!data || !data.film) return;
        const film = data.film;

        state.activeFilmId = film.film_id;

        // Devam eden üretim varsa polling ve canlı HUD'ı ayağa kaldır (Yalnızca sunucu işlemi aktifse)
        if (data.is_active) {
          if (el.autoFilmProgressBox) el.autoFilmProgressBox.style.display = 'block';
          if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'inline-flex';
          if (el.btnAutoFilmStart) {
            el.btnAutoFilmStart.disabled = true;
            if (el.autoFilmSpinner) el.autoFilmSpinner.style.display = 'inline-block';
          }
          if (el.filmLivePill) {
            el.filmLivePill.textContent = '🎬 Üretiliyor';
            el.filmLivePill.style.background = '#00f2fe';
          }
          startFilmPolling(film.film_id);
          return;
        }

        // Eğer film durdurulmuş veya kesintiye uğramışsa butonları hazır tut
        if (film.durum === 'durduruldu' || film.durum === 'hata') {
          if (el.btnAutoFilmStart) {
            el.btnAutoFilmStart.disabled = false;
            if (el.autoFilmSpinner) el.autoFilmSpinner.style.display = 'none';
          }
          if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'none';
          if (el.filmLivePill) {
            el.filmLivePill.textContent = film.durum === 'hata' ? '❌ Hata' : '⛔ Durduruldu';
            el.filmLivePill.style.background = '#ef4444';
          }
          if (el.autoFilmProgressBox) el.autoFilmProgressBox.style.display = 'block';
          if (el.filmOverallInfo) {
            const tamamlananSayisi = (film.tamamlanan_klipler || []).length;
            el.filmOverallInfo.textContent = tamamlananSayisi > 0
              ? `Önceki oturum kesintiye uğradı (${tamamlananSayisi}/${film.toplam_sahne || '?'} sahne hazır). 'Filmi Başlat'a basarak devam edebilirsiniz.`
              : (film.hata || 'Önceki oturum kesintiye uğradı. Yeniden başlatabilirsiniz.');
          }
        }

        // Tamamlanmış film varsa montaj sonucunu ekranda açık tut
        if (film.durum === 'tamamlandi' && film.video_url && el.stitchedResultBox && el.stitchedVideoPlayer) {
          el.stitchedResultBox.style.display = 'block';
          el.stitchedVideoPlayer.src = film.video_url;
          el.stitchedVideoPlayer.dataset.videoPath = film.video_url;
          el.stitchedVideoPlayer.dataset.sourceType = 'film';
          if (el.downloadStitchedBtn) el.downloadStitchedBtn.href = film.video_url;
          if (el.stitchedResultTitle) {
            const netSure = Math.round(film.net_sure_sn || 0);
            el.stitchedResultTitle.textContent = `🎉 Film Hazır: ${film.baslik || 'Tek Parça Film'} (~${netSure} sn)`;
          }
        }
      } catch (err) {
        console.debug('Film durumu sorgusu:', err);
      }
    }

    window.vtShowToast = showFloatingToast;
    window.vtOpenSeriesFilmMonitor = (filmId, scenes, title) => {
      if (Array.isArray(scenes) && scenes.length > 0) {
        state.autoFilmScenes = scenes.map((s, idx) => ({
          id: s.id || `series_sc_${idx + 1}`,
          name: s.name || `Sahne ${idx + 1}`,
          frames: s.frames || 192,
          baglanti: s.baglanti || 'kesme',
          prompt: s.prompt || '',
          anlatim_tr: s.anlatim_tr || {},
        }));
      }
      switchMontajSubmode('auto_film');
      if (el.autoFilmTitle && title) el.autoFilmTitle.value = title;
      if (el.autoFilmProgressBox) el.autoFilmProgressBox.style.display = 'block';
      if (el.autoFilmErrorCard) el.autoFilmErrorCard.style.display = 'none';
      if (el.btnAutoFilmCancel) el.btnAutoFilmCancel.style.display = 'inline-flex';
      if (el.btnAutoFilmStart) {
        el.btnAutoFilmStart.disabled = true;
        if (el.autoFilmSpinner) el.autoFilmSpinner.style.display = 'inline-block';
      }
      appendLog(`[Mini Dizi] '${title || 'Bölüm'}' canlandırması başlatıldı (Görev: ${filmId}).`, 'success');
      startFilmPolling(filmId);
    };

    renderScenes();
    checkExistingFilmStatus();
  }
