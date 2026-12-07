/* VideoTurko Mini Dizi Stüdyosu İstemci Modülü */
(() => {
  'use strict';

  const sState = { seriesList: [], activeSeriesId: null, activeEpisodeNo: 1, uploadedCastRef: '' };
  const getEl = (id) => document.getElementById(id);

  function toast(title, msg, kind = 'info', ms = 4200) {
    if (typeof window.vtShowToast === 'function') window.vtShowToast(title, msg, kind, ms);
  }

  function mk(tag, cls = '', txt = '', parent = null) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (txt) node.textContent = txt;
    if (parent) parent.appendChild(node);
    return node;
  }

  function fillSelect(sel, pairs, activeVal, onChange) {
    pairs.forEach(([v, l]) => { const o = mk('option', '', l, sel); o.value = v; });
    sel.value = activeVal;
    sel.addEventListener('change', () => onChange(sel.value));
    return sel;
  }

  const activeSeries = () => sState.seriesList.find((s) => s.series_id === sState.activeSeriesId) || null;
  function activeEpisode() {
    const ser = activeSeries();
    if (!ser || !Array.isArray(ser.episodes)) return null;
    return ser.episodes.find((e) => Number(e.episode_no) === Number(sState.activeEpisodeNo)) || ser.episodes[0] || null;
  }

  async function apiJson(url, opts = {}) {
    const resp = await fetch(url, opts);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok || data.success === false) { const e = new Error(data.error || `Sunucu hatası (${resp.status})`); e.status = resp.status; throw e; }
    return data;
  }
  const postJson = (url, body) => apiJson(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

  function upsertSeriesLocal(seriesObj) {
    if (!seriesObj?.series_id) return;
    const idx = sState.seriesList.findIndex((s) => s.series_id === seriesObj.series_id);
    if (idx >= 0) sState.seriesList[idx] = seriesObj; else sState.seriesList.unshift(seriesObj);
    sState.activeSeriesId = seriesObj.series_id;
  }

  function openLightbox(url, caption) {
    if (getEl('seriesLightboxImg')) getEl('seriesLightboxImg').src = url;
    if (getEl('seriesLightboxTitle')) getEl('seriesLightboxTitle').textContent = caption || 'Storyboard Önizleme';
    if (getEl('seriesLightboxModal')) getEl('seriesLightboxModal').style.display = 'flex';
  }

  function renderSeriesSelector() {
    const sel = getEl('seriesSelect'), emptyHint = getEl('seriesEmptyHint'), workspace = getEl('seriesWorkspaceBody');
    if (!sel) return;
    sel.innerHTML = '';
    if (sState.seriesList.length === 0) {
      mk('option', '', '-- Henüz Mini Dizi Yok --', sel).value = '';
      if (emptyHint) emptyHint.style.display = 'block';
      if (workspace) workspace.style.display = 'none';
      return;
    }
    if (emptyHint) emptyHint.style.display = 'none';
    if (workspace) workspace.style.display = 'flex';
    sState.seriesList.forEach((s) => { mk('option', '', `${s.title} (${(s.episodes || []).length} Bölüm)`, sel).value = s.series_id; });
    if (!activeSeries()) sState.activeSeriesId = sState.seriesList[0].series_id;
    sel.value = sState.activeSeriesId || '';
    renderActiveSeries();
  }

  function renderActiveSeries() {
    const ser = activeSeries();
    if (!ser) return;
    const setVal = (id, v) => { if (getEl(id)) getEl(id).value = v; };
    setVal('seriesMetaTitle', ser.title || ''); setVal('seriesMetaLogline', ser.logline || '');
    setVal('seriesMetaStyle', ser.visual_style || 'cinema_35mm'); setVal('seriesMetaAspect', ser.aspect || 'landscape');
    setVal('seriesMetaVariant', ser.model_variant || 'censored'); setVal('seriesMetaEngine', ser.storyboard_engine || 'z_image_turbo');
    if (getEl('chkSeriesTitleCard')) getEl('chkSeriesTitleCard').checked = ser.include_title_card !== false;
    renderCastGrid(ser); renderEpisodeTabs(ser); renderActiveEpisode(ser);
  }

  function renderCastGrid(ser) {
    const grid = getEl('seriesCastGrid');
    if (!grid) return;
    const cast = ser.cast || [];
    if (getEl('seriesCastCountBadge')) getEl('seriesCastCountBadge').textContent = `${cast.length} Varlık`;
    grid.innerHTML = '';
    if (cast.length === 0) {
      mk('div', 'sb-frame-empty', 'Henüz karakter veya mekân eklenmedi. Aşağıdan ekleyin; tüm bölümlerde tutarlı kullanılır.', grid);
      return;
    }

    cast.forEach((c) => {
      const card = mk('div', 'series-cast-card', '', grid);
      if (c.ref_url) {
        const img = mk('img', 'series-cast-thumb', '', card);
        img.src = c.ref_url;
        img.alt = c.name || 'Cast';
        img.addEventListener('click', () => openLightbox(c.ref_url, `${c.name} — Referans`));
      } else {
        mk('div', 'series-cast-placeholder', c.kind === 'location' ? '🏛️' : (c.kind === 'prop' ? '🗝️' : '👤'), card);
      }

      const info = mk('div', 'series-cast-info', '', card);
      mk('div', 'series-cast-kind', c.kind === 'location' ? 'Mekân' : (c.kind === 'prop' ? 'Nesne' : 'Karakter'), info);
      mk('div', 'series-cast-name', c.name || '', info);
      if (c.description_tr) mk('div', 'series-cast-desc-tr', `🇹🇷 ${c.description_tr}`, info);
      mk('div', 'series-cast-desc', c.identity_en || '', info);

      const act = mk('div', 'series-cast-actions', '', info);
      const btnEdit = mk('button', 'btn-tool', 'Düzenle', act);
      btnEdit.type = 'button';
      btnEdit.addEventListener('click', () => {
        const set = (id, v) => { if (getEl(id)) getEl(id).value = v; };
        set('seriesCastEditId', c.id); set('seriesCastKind', c.kind || 'character');
        set('seriesCastName', c.name || ''); set('seriesCastDescTr', c.description_tr || ''); set('seriesCastIdentity', c.identity_en || '');
        sState.uploadedCastRef = c.ref_image || '';
        if (getEl('seriesCastRefStatus')) getEl('seriesCastRefStatus').textContent = c.ref_image ? 'Mevcut görsel seçili' : 'Görsel yok';
        const pv = getEl('seriesCastPreviewImg');
        if (pv) { pv.src = c.ref_url || ''; pv.style.display = c.ref_url ? 'inline-block' : 'none'; }
      });
      const btnDel = mk('button', 'btn-tool btn-tool-danger', 'Sil', act);
      btnDel.type = 'button';
      btnDel.addEventListener('click', () => withBusy(btnDel, '', 'Cast Hatası', async () => {
        const res = await postJson('/api/series/cast', { series_id: ser.series_id, action: 'delete', asset_id: c.id });
        upsertSeriesLocal(res.series); renderActiveSeries();
      }));
    });
  }

  function renderEpisodeTabs(ser) {
    const bar = getEl('seriesEpisodeTabs');
    if (!bar) return;
    bar.innerHTML = '';
    const eps = ser.episodes || [];
    if (!eps.some((e) => Number(e.episode_no) === Number(sState.activeEpisodeNo)) && eps[0]) sState.activeEpisodeNo = Number(eps[0].episode_no);
    eps.forEach((ep) => {
      const btn = mk('button', 'btn-ep-tab', `Bölüm ${ep.episode_no}: ${ep.title || 'Taslak'}`, bar);
      btn.type = 'button';
      if (Number(ep.episode_no) === Number(sState.activeEpisodeNo)) btn.classList.add('active');
      if (ep.status === 'completed' || ep.final_video_url) btn.classList.add('completed');
      btn.addEventListener('click', () => { sState.activeEpisodeNo = Number(ep.episode_no); renderEpisodeTabs(ser); renderActiveEpisode(ser); });
    });
    const addBtn = mk('button', 'btn-tool', '+ Yeni Bölüm', bar);
    addBtn.type = 'button'; addBtn.id = 'btnSeriesAddEpisode';
    addBtn.addEventListener('click', () => withBusy(addBtn, '', 'Bölüm Hatası', async () => {
      const res = await postJson('/api/series/update', { series_id: ser.series_id, add_episode: true });
      upsertSeriesLocal(res.series);
      const lastEp = res.series.episodes[res.series.episodes.length - 1];
      if (lastEp) sState.activeEpisodeNo = Number(lastEp.episode_no);
      renderActiveSeries();
    }));
  }

  function renderActiveEpisode(ser) {
    const ep = activeEpisode();
    if (!ep) return;
    if (getEl('seriesEpisodeTitle')) getEl('seriesEpisodeTitle').value = ep.title || `Bölüm ${ep.episode_no}`;
    if (getEl('seriesEpisodePremise')) getEl('seriesEpisodePremise').value = ep.premise_tr || '';

    const contBanner = getEl('seriesContinuityBanner');
    if (contBanner) {
      if (ep.continuity_in || ep.carryover_frame) {
        contBanner.style.display = 'flex';
        contBanner.innerHTML = '';
        if (ep.carryover_frame) {
          const thumb = mk('img', '', '', contBanner);
          thumb.src = `/media/${ep.carryover_frame.replace(/^\/+/, '')}`;
          thumb.alt = 'Önceki Bölüm Son Kare';
        }
        const txt = mk('div', '', '', contBanner);
        mk('strong', '', `Bölüm ${Math.max(1, ep.episode_no - 1)} Devamlılık Hafızası: `, txt);
        txt.appendChild(document.createTextNode(ep.continuity_in || 'Önceki bölümün son karesi referans hazır.'));
      } else {
        contBanner.style.display = 'none';
      }
    }

    const vidBox = getEl('seriesEpisodeVideoBox');
    const vidPlayer = getEl('seriesEpisodeVideoPlayer');
    if (vidBox && vidPlayer) {
      if (ep.final_video_url) {
        vidBox.style.display = 'block';
        vidPlayer.src = ep.final_video_url;
        if (getEl('btnDownloadEpisodeMp4')) getEl('btnDownloadEpisodeMp4').href = ep.final_video_url;
      } else {
        vidBox.style.display = 'none';
        vidPlayer.removeAttribute('src');
      }
    }
    renderStoryboardGrid(ser, ep);
  }

  function renderStoryboardGrid(ser, ep) {
    const board = getEl('seriesScenesBoard');
    if (!board) return;
    const scenes = ep.scenes || [];
    const totalSec = scenes.reduce((acc, s) => acc + (Number(s.frames || 192) / 24), 0);
    const drawnCount = scenes.filter((s) => Boolean(s.hero_url)).length;
    if (getEl('seriesEpisodeStatsBadge')) {
      getEl('seriesEpisodeStatsBadge').textContent = `${scenes.length} Sahne • ${drawnCount}/${scenes.length} Storyboard • ~${totalSec.toFixed(1)}s`;
    }
    board.innerHTML = '';
    if (scenes.length === 0) {
      mk('div', 'sb-frame-empty', 'Hikâyeyi yazıp "✨ AI Bölüm Senaryosu Yaz" butonuna basın; Storyboard sahneleri burada dizilecek.', board);
      return;
    }

    scenes.forEach((sc, idx) => {
      const card = mk('div', 'sb-scene-card', '', board);
      const head = mk('div', 'sb-scene-head', '', card);
      mk('span', 'sb-scene-num', `Sahne ${idx + 1}: ${sc.name || ''}`, head);
      const fCount = sc.frames || (sc.hero_image || sc.baglanti === 'zincir' ? 192 : 209);
      const frameTag = mk('span', 'series-badge', `${fCount}f • ${(fCount / 24).toFixed(1)}s`, head);

      const stage = mk('div', `sb-frame-stage ${ser.aspect === 'portrait' ? 'portrait' : ''}`, '', card);
      if (sc.hero_url) {
        const img = mk('img', '', '', stage);
        img.src = `${sc.hero_url}?t=${Date.now()}`;
        img.alt = `Sahne ${idx + 1} Storyboard`;
        stage.addEventListener('click', () => openLightbox(sc.hero_url, `Sahne ${idx + 1} Storyboard`));
      } else {
        mk('div', 'sb-frame-empty', '🖼️ Kare henüz çizilmedi', stage);
      }

      const rowSel = mk('div', 'sb-row-selects', '', card);
      fillSelect(mk('select', 'studio-select', '', rowSel), [
        ['kesme', '🎬 Hero Kesme (192f)'], ['zincir', '🔗 Zincir Devam (192f)'], ['metin', '📝 Metinden (209f)'],
      ], sc.baglanti || 'kesme', (v) => {
        sc.baglanti = v;
        sc.frames = (sc.hero_image || v === 'zincir' || v === 'kesme') ? (sc.hero_image || v === 'zincir' ? 192 : 209) : 209;
        frameTag.textContent = `${sc.frames}f • ${(sc.frames / 24).toFixed(1)}s`;
      });
      fillSelect(mk('select', 'studio-select', '', rowSel), [
        ['auto', '🎥 Oto Kamera'], ['dolly_in', 'Dolly In'], ['tracking', 'Tracking'],
        ['pan', 'Pan'], ['static', 'Sabit'], ['handheld', 'El Kamerası'], ['orbit', 'Orbit'],
      ], sc.camera_move || 'auto', (v) => { sc.camera_move = v; });

      if (sc.anlatim_tr?.ozet) mk('div', 'sb-tr-ozet', `🇹🇷 ${sc.anlatim_tr.ozet}`, card);
      const heroTa = mk('textarea', 'studio-textarea sb-textarea', '', card);
      heroTa.placeholder = 'Storyboard Karesi İstemi (İngilizce veya Türkçe - otomatik çevrilir)...';
      heroTa.value = sc.hero_prompt || '';
      heroTa.addEventListener('input', () => { sc.hero_prompt = heroTa.value; });

      const vidTa = mk('textarea', 'studio-textarea sb-textarea', '', card);
      vidTa.placeholder = 'MiniMax H3 Video İstemi (İngilizce veya Türkçe - otomatik çevrilir)...';
      vidTa.value = sc.prompt || '';
      vidTa.addEventListener('input', () => { sc.prompt = vidTa.value; });

      const footer = mk('div', 'sb-card-footer', '', card);
      window.vtSeriesAutoHook?.onRenderSceneCard?.({ card, footer, ser, ep, idx, sc, heroTa, vidTa });
      const btnDraw = mk('button', 'btn-tool btn-tool-ai-film', sc.hero_url ? '🔄 Kareyi Yenile' : '🖼️ Kareyi Çiz', footer);
      btnDraw.type = 'button';
      btnDraw.addEventListener('click', () => drawSingleStoryboard(ser, ep, idx + 1, btnDraw));
    });
  }

  async function saveDraftQuiet(ser, ep) {
    if (!ser || !ep) return;
    const val = (id, fb) => getEl(id)?.value ?? fb;
    const res = await postJson('/api/series/update', {
      series_id: ser.series_id, title: val('seriesMetaTitle', ser.title), logline: val('seriesMetaLogline', ser.logline),
      visual_style: val('seriesMetaStyle', ser.visual_style), aspect: val('seriesMetaAspect', ser.aspect),
      model_variant: val('seriesMetaVariant', ser.model_variant), storyboard_engine: val('seriesMetaEngine', ser.storyboard_engine),
      include_title_card: getEl('chkSeriesTitleCard')?.checked ?? true, episode_no: ep.episode_no,
      episode_title: val('seriesEpisodeTitle', ep.title), premise_tr: val('seriesEpisodePremise', ep.premise_tr), scenes: ep.scenes || [],
    });
    upsertSeriesLocal(res.series);
  }

  async function withBusy(btn, busyText, errTitle, fn) {
    const orig = btn ? btn.textContent : '';
    try {
      if (btn) { btn.disabled = true; if (busyText) btn.textContent = busyText; }
      await fn();
    } catch (err) {
      toast(errTitle, err.message, err.status === 409 ? 'warning' : 'error');
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = orig; }
    }
  }

  async function drawSingleStoryboard(ser, ep, sceneNo, btn) {
    await withBusy(btn, '⏳ Çiziliyor...', 'Storyboard Hatası', async () => {
      await saveDraftQuiet(ser, ep);
      const res = await postJson('/api/series/episode/storyboard', {
        series_id: ser.series_id,
        episode_no: ep.episode_no,
        scene_no: sceneNo,
        hero_prompt: ep.scenes[sceneNo - 1]?.hero_prompt || '',
        engine: getEl('seriesMetaEngine')?.value || ser.storyboard_engine || 'z_image_turbo',
      });
      upsertSeriesLocal(res.series);
      renderActiveSeries();
      toast('Storyboard Hazır', `Sahne ${sceneNo} karesi (${res.image.duration}s) çizildi.`, 'success');
    });
  }

  async function loadSeriesList() {
    try {
      const data = await apiJson('/api/series');
      sState.seriesList = data.series || [];
      renderSeriesSelector();
    } catch (err) { console.debug('Series fetch error:', err); }
  }

  function wireEvents() {
    getEl('seriesSelect')?.addEventListener('change', (e) => {
      sState.activeSeriesId = e.target.value;
      sState.activeEpisodeNo = 1;
      renderActiveSeries();
    });

    const toggleNewModal = (show) => { if (getEl('seriesNewModal')) getEl('seriesNewModal').style.display = show ? 'flex' : 'none'; };
    getEl('btnSeriesNew')?.addEventListener('click', () => toggleNewModal(true));
    getEl('btnSeriesNewEmpty')?.addEventListener('click', () => toggleNewModal(true));
    getEl('btnCloseSeriesNewModal')?.addEventListener('click', () => toggleNewModal(false));
    getEl('btnCancelSeriesNewModal')?.addEventListener('click', () => toggleNewModal(false));
    getEl('btnCloseSeriesLightbox')?.addEventListener('click', () => {
      if (getEl('seriesLightboxModal')) getEl('seriesLightboxModal').style.display = 'none';
    });

    getEl('btnConfirmSeriesCreate')?.addEventListener('click', () => {
      const btn = getEl('btnConfirmSeriesCreate');
      const title = getEl('newSeriesTitleInput')?.value.trim() || '';
      if (!title) return toast('Başlık Gerekli', 'Lütfen dizi başlığı girin.', 'error');
      withBusy(btn, '⏳ Oluşturuluyor...', 'Oluşturma Hatası', async () => {
        const res = await postJson('/api/series/create', {
          title,
          logline: getEl('newSeriesLoglineInput')?.value.trim() || '',
          visual_style: getEl('newSeriesStyleSelect')?.value || 'cinema_35mm',
          aspect: getEl('newSeriesAspectSelect')?.value || 'landscape',
          storyboard_engine: getEl('newSeriesEngineSelect')?.value || 'z_image_turbo',
        });
        upsertSeriesLocal(res.series);
        sState.activeEpisodeNo = 1;
        toggleNewModal(false);
        ['newSeriesTitleInput', 'newSeriesLoglineInput'].forEach((id) => { if (getEl(id)) getEl(id).value = ''; });
        renderSeriesSelector();
        toast('Dizi Oluşturuldu', `'${res.series.title}' Stüdyoya açıldı.`, 'success');
      });
    });

    getEl('btnSeriesDelete')?.addEventListener('click', async () => {
      const ser = activeSeries();
      if (!ser || !confirm(`'${ser.title}' mini dizisini ve tüm bölümlerini silmek istiyor musunuz?`)) return;
      await withBusy(getEl('btnSeriesDelete'), '', 'Silme Hatası', async () => {
        await postJson('/api/series/delete', { series_id: ser.series_id });
        sState.seriesList = sState.seriesList.filter((s) => s.series_id !== ser.series_id);
        sState.activeSeriesId = sState.seriesList[0]?.series_id || null;
        renderSeriesSelector();
      });
    });

    async function uploadCastRefFile(file) {
      if (!file) return;
      const reader = new FileReader();
      reader.onload = async () => {
        try {
          const res = await postJson('/api/upload', { filename: file.name, data: reader.result });
          sState.uploadedCastRef = res.path || res.filepath || '';
          if (getEl('seriesCastRefStatus')) getEl('seriesCastRefStatus').textContent = `Yüklendi: ${file.name}`;
          const pv = getEl('seriesCastPreviewImg');
          if (pv) { pv.src = res.preview_url || reader.result; pv.style.display = 'inline-block'; }
        } catch (err) { toast('Yükleme Hatası', err.message, 'error'); }
      };
      reader.readAsDataURL(file);
    }

    getEl('seriesCastUploadInput')?.addEventListener('change', (e) => {
      const file = e.target.files?.[0];
      if (file) uploadCastRefFile(file);
    });

    window.vtImageClipboard?.registerZone({
      id: 'series_cast', label: 'Mini Dizi Cast Görseli', container: getEl('seriesCastDropzone'),
      scopeContainer: getEl('miniSeriesContainer'), pasteButton: getEl('btnSeriesCastPaste'),
      priority: 50, enableDragDrop: true, isEmpty: () => !sState.uploadedCastRef,
      onFile: (file) => uploadCastRefFile(file),
    });

    const saveCast = (genPortrait) => {
      const ser = activeSeries();
      if (!ser) return;
      const name = getEl('seriesCastName')?.value.trim() || '', descTr = getEl('seriesCastDescTr')?.value.trim() || '', identity = getEl('seriesCastIdentity')?.value.trim() || '';
      if (!name || (!identity && !descTr)) return toast('Eksik Bilgi', 'Varlık adı ve Türkçe ya da İngilizce görünüm tarifi zorunludur.', 'error');
      const btn = getEl(genPortrait ? 'btnSeriesCastGenPortrait' : 'btnSeriesCastSave');
      withBusy(btn, genPortrait ? '⏳ Portre Çiziliyor...' : '⏳ Kaydediliyor...', 'Cast Hatası', async () => {
        const res = await postJson('/api/series/cast', {
          series_id: ser.series_id, asset_id: getEl('seriesCastEditId')?.value || '', kind: getEl('seriesCastKind')?.value || 'character',
          name, description_tr: descTr, identity_en: identity, ref_image: sState.uploadedCastRef, generate_portrait: genPortrait,
          engine: getEl('seriesMetaEngine')?.value || ser.storyboard_engine || 'z_image_turbo',
        });
        upsertSeriesLocal(res.series);
        ['seriesCastEditId', 'seriesCastName', 'seriesCastDescTr', 'seriesCastIdentity'].forEach((id) => { if (getEl(id)) getEl(id).value = ''; });
        sState.uploadedCastRef = '';
        if (getEl('seriesCastRefStatus')) getEl('seriesCastRefStatus').textContent = 'Görsel seçilmedi';
        if (getEl('seriesCastPreviewImg')) getEl('seriesCastPreviewImg').style.display = 'none';
        renderActiveSeries();
        toast('Cast Güncellendi', `${name} dizi kasasına kaydedildi.`, 'success');
      });
    };
    getEl('btnSeriesCastSave')?.addEventListener('click', () => saveCast(false));
    getEl('btnSeriesCastGenPortrait')?.addEventListener('click', () => saveCast(true));

    getEl('btnSeriesWriteScript')?.addEventListener('click', () => {
      const ser = activeSeries(), ep = activeEpisode();
      if (!ser || !ep) return;
      const premise = getEl('seriesEpisodePremise')?.value.trim() || '';
      if (!premise) return toast('Özet Gerekli', 'Bölüm için kısa Türkçe hikâye özeti yazın.', 'error');
      withBusy(getEl('btnSeriesWriteScript'), '⏳ Qwen 2.5 Bölüm Yazıyor...', 'Senaryo Hatası', async () => {
        await saveDraftQuiet(ser, ep);
        const res = await postJson('/api/series/episode/script', {
          series_id: ser.series_id,
          episode_no: ep.episode_no,
          premise_tr: premise,
          scene_count: parseInt(getEl('seriesEpSceneCount')?.value || '4', 10) || 4,
          connection_mode: getEl('seriesEpConnMode')?.value || 'storyboard',
          model_variant: getEl('seriesMetaVariant')?.value || ser.model_variant || 'censored',
          include_audio: getEl('chkSeriesIncludeAudio')?.checked ?? true,
        });
        upsertSeriesLocal(res.series);
        renderActiveSeries();
        toast('Senaryo Hazır', `${res.episode.scenes.length} sahneli bölüm senaryosu üretildi.`, 'success');
      });
    });

    getEl('btnSeriesDrawAllStoryboards')?.addEventListener('click', () => {
      const ser = activeSeries(), ep = activeEpisode();
      if (!ser || !ep || !(ep.scenes || []).length) return toast('Sahne Yok', 'Önce bölüm sahnelerini yazın.', 'error');
      const btn = getEl('btnSeriesDrawAllStoryboards');
      const missing = ep.scenes.filter((s) => !s.hero_image);
      const list = missing.length > 0 ? missing : ep.scenes;
      withBusy(btn, '⏳ Başlıyor...', 'Storyboard Durdu', async () => {
        await saveDraftQuiet(ser, ep);
        for (let i = 0; i < list.length; i++) {
          btn.textContent = `⏳ Kare ${list[i].scene_no} (${i + 1}/${list.length})...`;
          const res = await postJson('/api/series/episode/storyboard', {
            series_id: ser.series_id,
            episode_no: ep.episode_no,
            scene_no: list[i].scene_no,
            hero_prompt: list[i].hero_prompt || '',
            engine: getEl('seriesMetaEngine')?.value || ser.storyboard_engine || 'z_image_turbo',
          });
          upsertSeriesLocal(res.series);
          renderActiveSeries();
        }
        toast('Storyboard Tamamlandı', `${list.length} sahne karesi sırayla çizildi.`, 'success');
      });
    });

    getEl('btnSeriesSaveDraft')?.addEventListener('click', () => {
      const ser = activeSeries(), ep = activeEpisode();
      if (!ser || !ep) return;
      withBusy(getEl('btnSeriesSaveDraft'), '', 'Kayıt Hatası', async () => {
        await saveDraftQuiet(ser, ep);
        renderEpisodeTabs(activeSeries());
        toast('Kaydedildi', 'Dizi ve bölüm taslağı güncellendi.', 'success');
      });
    });

    getEl('btnSeriesRenderEpisode')?.addEventListener('click', () => {
      const ser = activeSeries(), ep = activeEpisode();
      if (!ser || !ep || !(ep.scenes || []).length) return toast('Sahne Yok', 'Canlandırılacak sahne yok.', 'error');
      withBusy(getEl('btnSeriesRenderEpisode'), '⏳ Başlatılıyor...', 'Üretim Hatası', async () => {
        await saveDraftQuiet(ser, ep);
        const res = await postJson('/api/series/episode/render', {
          series_id: ser.series_id,
          episode_no: ep.episode_no,
          single_process: getEl('chkSeriesSingleProcess')?.checked ?? true,
          approval_mode: getEl('chkSeriesApprovalMode')?.checked ?? true,
        });
        upsertSeriesLocal(res.series);
        if (typeof window.vtOpenSeriesFilmMonitor === 'function') {
          window.vtOpenSeriesFilmMonitor(res.film_id, ep.scenes, `${ser.title} — B${ep.episode_no}`);
        }
        toast('Canlandırma Başladı', res.message || 'Bölüm sahneleri üretiliyor.', 'success');
      });
    });
  }

  window.vtSeriesBridge = {
    getState: () => sState, activeSeries, activeEpisode, upsertSeriesLocal, renderSeriesSelector,
    renderActiveSeries, renderEpisodeTabs, renderActiveEpisode, saveDraftQuiet, postJson, withBusy, toast, mk, getEl,
    setActiveEpisodeNo: (n) => { sState.activeEpisodeNo = Number(n) || 1; },
  };

  document.addEventListener('DOMContentLoaded', () => {
    wireEvents();
    loadSeriesList();
    window.vtRefreshSeriesList = loadSeriesList;
  });
})();
