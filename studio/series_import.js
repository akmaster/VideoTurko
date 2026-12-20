/* VideoTurko Mini Dizi Stüdyosu — JSON'dan Toplu Klip İçe Aktarma Modülü */
(() => {
  'use strict';

  const VALID_FRAMES = [56, 73, 90, 107, 124, 141, 158, 175, 192, 209];
  const VALID_LINKS = new Set(['metin', 'zincir', 'kesme', 'erime']);
  const VALID_CAMS = new Set(['auto', 'dolly_in', 'tracking', 'pan', 'static', 'handheld', 'orbit']);
  const VALID_STYLES = new Set(['cinema_35mm', 'zero_fx', 'cyberpunk', 'animation_3d', 'documentary', 'auto']);
  const VALID_ASPECTS = new Set(['landscape', 'portrait']);
  const VALID_CAST_KINDS = new Set(['character', 'location', 'prop']);
  const MAX_SCENES = 12;

  const getBridge = () => window.vtSeriesBridge || null;

  function stripCodeFences(raw) {
    let s = String(raw || '').trim();
    const fence = s.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (fence && fence[1]) s = fence[1].trim();
    return s;
  }

  function snapFrames(rawVal, baglanti, hasStartOrEnd) {
    const isI2V = baglanti === 'zincir' || hasStartOrEnd;
    const cap = isI2V ? 192 : 209;
    const fallback = isI2V ? 192 : 209;
    let n = Number(rawVal);
    if (!Number.isFinite(n) || n <= 0) return fallback;
    if (n <= 15) n = Math.round(n * 24);
    let best = VALID_FRAMES[0];
    let bestDiff = Math.abs(n - best);
    for (const v of VALID_FRAMES) {
      if (v > cap) break;
      const d = Math.abs(n - v);
      if (d < bestDiff) { best = v; bestDiff = d; }
    }
    return best;
  }

  function normalizeLink(rawVal, idx) {
    const s = String(rawVal || '').trim().toLowerCase();
    if (VALID_LINKS.has(s)) return s;
    if (s === 'chain' || s === 'continue' || s === 'devam') return 'zincir';
    if (s === 'cut' || s === 'hero') return 'kesme';
    if (s === 'text' || s === 't2v') return 'metin';
    if (s === 'fade' || s === 'dissolve') return 'erime';
    return idx === 0 ? 'kesme' : 'zincir';
  }

  function normalizeCam(rawVal) {
    const s = String(rawVal || '').trim().toLowerCase();
    return VALID_CAMS.has(s) ? s : 'auto';
  }

  function parseBulkClipsJson(rawText) {
    const cleaned = stripCodeFences(rawText);
    if (!cleaned) return { ok: false, error: 'JSON metni boş.' };
    let data;
    try {
      data = JSON.parse(cleaned);
    } catch (err) {
      return { ok: false, error: `Geçersiz JSON sözdizimi: ${err.message}` };
    }

    let rawList = null;
    let metaTitle = '';
    let metaLogline = '';
    let metaAspect = '';
    let metaStyle = '';
    let metaTitleCard = null;
    let castList = [];
    let epTitle = '';
    let epPremise = '';

    if (Array.isArray(data)) {
      rawList = data;
    } else if (data && typeof data === 'object') {
      metaTitle = String(data.title || data.baslik || '').trim();
      metaLogline = String(data.logline || data.ozet || '').trim();
      const rawAsp = String(data.aspect || '').trim().toLowerCase();
      if (VALID_ASPECTS.has(rawAsp)) metaAspect = rawAsp;
      const rawStyle = String(data.visual_style || data.stil || '').trim().toLowerCase();
      if (VALID_STYLES.has(rawStyle)) metaStyle = rawStyle;
      if (typeof data.include_title_card === 'boolean') metaTitleCard = data.include_title_card;
      if (Array.isArray(data.cast)) {
        castList = data.cast.filter((c) => c && typeof c === 'object' && String(c.name || '').trim()).map((c) => ({
          id: String(c.id || c.asset_id || '').trim().toLowerCase().replace(/[^a-z0-9_]/g, '').slice(0, 48),
          kind: VALID_CAST_KINDS.has(String(c.kind || '').toLowerCase()) ? String(c.kind).toLowerCase() : 'character',
          name: String(c.name || '').trim().slice(0, 80),
          description_tr: String(c.description_tr || '').trim().slice(0, 400),
          identity_en: String(c.identity_en || c.description_tr || c.name || '').trim().slice(0, 800),
        })).slice(0, 12);
      }
      epTitle = String(data.episode_title || data.bolum_baslik || metaTitle || '').trim();
      epPremise = String(data.premise_tr || data.hikaye || metaLogline || '').trim();
      rawList = data.scenes || data.sahneler || data.clips || data.klipler || null;
      if (!Array.isArray(rawList) && Array.isArray(data.episodes) && data.episodes[0]) {
        const ep0 = data.episodes[0];
        epTitle = epTitle || String(ep0.title || '').trim();
        epPremise = epPremise || String(ep0.premise_tr || '').trim();
        rawList = ep0.scenes || ep0.sahneler || ep0.clips || null;
      }
    }

    if (!Array.isArray(rawList) || rawList.length === 0) {
      return { ok: false, error: 'JSON içinde "scenes" / "sahneler" / "clips" dizisi bulunamadı veya boş.' };
    }

    const warnings = [];
    if (rawList.length > MAX_SCENES) {
      warnings.push(`${rawList.length} klip bulundu; bölüm sınırı gereği ilk ${MAX_SCENES} klip alınacak.`);
    }

    const scenes = [];
    for (let i = 0; i < Math.min(rawList.length, MAX_SCENES); i++) {
      const item = rawList[i];
      if (!item || typeof item !== 'object') {
        return { ok: false, error: `${i + 1}. klip geçerli bir nesne değil.` };
      }
      const prompt = String(item.prompt || item.istem || item.video_prompt || '').trim();
      if (!prompt) {
        return { ok: false, error: `${i + 1}. klipte "prompt" / "istem" alanı boş.` };
      }
      const heroPrompt = String(item.hero_prompt || item.ilk_kare_istem || item.start_frame_prompt || '').trim();
      const endPrompt = String(item.end_prompt || item.son_kare_istem || item.last_frame_prompt || '').trim();
      const useFlf = Boolean(item.use_flf || endPrompt);
      const transitionNoteTr = String(item.transition_note_tr || item.gecis_notu || '').trim().slice(0, 400);
      const baglanti = normalizeLink(item.baglanti || item.link || item.transition, i);
      const rawFrames = item.frames ?? item.kare ?? item.duration ?? item.sure ?? null;
      const frames = snapFrames(rawFrames, baglanti, Boolean(heroPrompt || useFlf));
      const name = String(item.name || item.ad || item.title || `Klip ${i + 1}`).trim().slice(0, 80);
      const cameraMove = normalizeCam(item.camera_move || item.kamera || item.camera);
      let anlatim = item.anlatim_tr;
      if (typeof anlatim === 'string') {
        anlatim = { ozet: anlatim.trim(), dilimler: [], sesler: '' };
      } else if (!anlatim || typeof anlatim !== 'object') {
        const oz = String(item.ozet || item.summary_tr || item.description_tr || name).trim();
        const ses = String(item.sesler || item.audio || '').trim();
        anlatim = { ozet: oz, dilimler: [], sesler: ses };
      }
      scenes.push({
        scene_no: i + 1,
        name,
        baglanti,
        transition_note_tr: transitionNoteTr,
        frames,
        camera_move: cameraMove,
        use_flf: useFlf,
        cast_ids: Array.isArray(item.cast_ids) ? item.cast_ids.map(String).filter(Boolean).slice(0, 8) : [],
        hero_prompt: heroPrompt.slice(0, 4000),
        hero_image: '',
        end_prompt: endPrompt.slice(0, 4000),
        end_image: '',
        prompt: prompt.slice(0, 10000),
        anlatim_tr: anlatim,
      });
    }

    const totalSec = scenes.reduce((acc, s) => acc + (s.frames / 24), 0);
    return {
      ok: true,
      metaTitle,
      metaLogline,
      metaAspect,
      metaStyle,
      metaTitleCard,
      castList,
      epTitle,
      epPremise,
      scenes,
      totalSec,
      warnings,
    };
  }

  function renderPreview(parsed, mode) {
    const box = document.getElementById('seriesJsonPreview');
    if (!box) return;
    box.style.display = 'block';
    box.textContent = '';

    const line = (txt, color = '') => {
      const div = document.createElement('div');
      if (color) div.style.color = color;
      div.textContent = txt;
      box.appendChild(div);
    };

    if (!parsed.ok) {
      line(`❌ ${parsed.error}`, '#f87171');
      return;
    }

    const modeTxt = mode === 'append' ? 'Mevcut sahnelerin sonuna eklenecek' : 'Bölüm sahnelerini değiştirecek';
    line(`✅ ${parsed.scenes.length} klip hazır • Toplam ~${parsed.totalSec.toFixed(1)} saniye (24 fps) • ${modeTxt}`, '#34d399');
    if (parsed.epTitle) line(`Başlık: ${parsed.epTitle}`, '#cbd5e1');
    if (parsed.castList.length) line(`Cast/Mekân: ${parsed.castList.length} varlık kasaya aktarılacak`, '#a5b4fc');
    parsed.warnings.forEach((w) => line(`⚠️ ${w}`, '#fbbf24'));

    const list = document.createElement('div');
    list.style.marginTop = '0.35rem';
    list.style.color = '#94a3b8';
    parsed.scenes.forEach((s) => {
      const row = document.createElement('div');
      const tags = `${s.hero_prompt ? ' + Hero' : ''}${s.use_flf ? ' + FLF' : ''}`;
      row.textContent = `• ${s.scene_no}. ${s.name} — ${s.frames}f (${(s.frames / 24).toFixed(1)}s, ${s.baglanti})${tags}`;
      list.appendChild(row);
    });
    box.appendChild(list);
  }

  function wireJsonImportModal() {
    const b = getBridge();
    if (!b) return;
    const { getEl, activeSeries, activeEpisode, postJson, withBusy, upsertSeriesLocal, renderSeriesSelector, renderActiveSeries, toast, setActiveEpisodeNo } = b;
    const modal = getEl('seriesJsonImportModal');
    const ta = getEl('seriesJsonPasteInput');
    const fileInput = getEl('seriesJsonFileInput');
    const modeSel = getEl('seriesJsonImportMode');
    const previewBox = getEl('seriesJsonPreview');

    const toggle = (show) => {
      if (!modal) return;
      modal.style.display = show ? 'flex' : 'none';
      if (show && ta && ta.value.trim()) {
        renderPreview(parseBulkClipsJson(ta.value), modeSel?.value || 'replace');
      }
    };

    const refreshPreview = () => {
      if (!ta || !ta.value.trim()) {
        if (previewBox) previewBox.style.display = 'none';
        return;
      }
      renderPreview(parseBulkClipsJson(ta.value), modeSel?.value || 'replace');
    };

    getEl('btnSeriesImportJson')?.addEventListener('click', () => toggle(true));
    getEl('btnSeriesImportJsonEmpty')?.addEventListener('click', () => toggle(true));
    getEl('btnCloseSeriesJsonModal')?.addEventListener('click', () => toggle(false));
    getEl('btnCancelSeriesJsonModal')?.addEventListener('click', () => toggle(false));
    ta?.addEventListener('input', refreshPreview);
    modeSel?.addEventListener('change', refreshPreview);

    fileInput?.addEventListener('change', (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        if (ta) ta.value = String(reader.result || '');
        refreshPreview();
      };
      reader.onerror = () => toast('Dosya Hatası', 'JSON dosyası okunamadı.', 'error');
      reader.readAsText(file, 'utf-8');
      fileInput.value = '';
    });

    getEl('btnConfirmSeriesJsonImport')?.addEventListener('click', () => {
      const parsed = parseBulkClipsJson(ta?.value || '');
      if (!parsed.ok) {
        renderPreview(parsed, modeSel?.value || 'replace');
        return toast('JSON Hatası', parsed.error, 'error');
      }

      const mode = modeSel?.value || 'replace';
      withBusy(getEl('btnConfirmSeriesJsonImport'), '⏳ Klipler Aktarılıyor...', 'İçe Aktarma Hatası', async () => {
        let ser = activeSeries();
        let ep = activeEpisode();
        let createdNew = false;

        if (!ser) {
          const createRes = await postJson('/api/series/create', {
            title: parsed.metaTitle || 'JSON İthal Film',
            logline: parsed.metaLogline || '',
            visual_style: parsed.metaStyle || 'zero_fx',
            aspect: parsed.metaAspect || 'landscape',
            storyboard_engine: 'z_image_turbo',
            include_title_card: parsed.metaTitleCard !== null ? parsed.metaTitleCard : true,
          });
          ser = createRes.series;
          upsertSeriesLocal(ser);
          setActiveEpisodeNo(1);
          ep = ser.episodes?.[0] || { episode_no: 1, title: 'Bölüm 1', premise_tr: '', scenes: [] };
          createdNew = true;
        }

        const castIdMap = new Map();
        if (parsed.castList.length > 0) {
          for (const c of parsed.castList) {
            try {
              const payload = {
                series_id: ser.series_id,
                kind: c.kind,
                name: c.name,
                description_tr: c.description_tr,
                identity_en: c.identity_en,
              };
              if (c.id && /^(?:char|loc|prop)_[a-z0-9_]+$/.test(c.id)) payload.asset_id = c.id;
              const prevIds = new Set((ser.cast || []).map((x) => x.id));
              const cRes = await postJson('/api/series/cast', payload);
              if (cRes.series) {
                ser = cRes.series;
                upsertSeriesLocal(ser);
                const saved = (ser.cast || []).find((x) => (c.id && x.id === c.id) || (!prevIds.has(x.id) && x.name === c.name))
                  || (ser.cast || []).find((x) => x.name === c.name);
                if (saved && saved.id) {
                  if (c.id) castIdMap.set(c.id, saved.id);
                  castIdMap.set(c.name.toLowerCase(), saved.id);
                }
              }
            } catch (_) { /* cast uyarısı tüm içe aktarmayı kesmesin */ }
          }
        }

        const existing = (mode === 'append' && !createdNew && Array.isArray(ep?.scenes)) ? ep.scenes : [];
        const remappedScenes = parsed.scenes.map((sc) => ({
          ...sc,
          cast_ids: (sc.cast_ids || [])
            .map((cid) => castIdMap.get(cid) || castIdMap.get(String(cid).toLowerCase()) || cid)
            .filter(Boolean)
            .slice(0, 8),
        }));
        const merged = [...existing, ...remappedScenes].slice(0, MAX_SCENES).map((sc, i) => ({
          ...sc,
          scene_no: i + 1,
        }));

        const updatePayload = {
          series_id: ser.series_id,
          episode_no: ep.episode_no || 1,
          episode_title: parsed.epTitle && (mode === 'replace' || createdNew) ? parsed.epTitle : (ep.title || `Bölüm ${ep.episode_no || 1}`),
          premise_tr: parsed.epPremise && (mode === 'replace' || createdNew) ? parsed.epPremise : (ep.premise_tr || ''),
          scenes: merged,
        };
        if (parsed.metaAspect) updatePayload.aspect = parsed.metaAspect;
        if (parsed.metaStyle) updatePayload.visual_style = parsed.metaStyle;
        if (parsed.metaTitleCard !== null) updatePayload.include_title_card = parsed.metaTitleCard;

        const res = await postJson('/api/series/update', updatePayload);

        upsertSeriesLocal(res.series);
        if (createdNew) renderSeriesSelector();
        else renderActiveSeries();
        if (ta) ta.value = '';
        if (previewBox) previewBox.style.display = 'none';
        toggle(false);
        const totalSec = merged.reduce((acc, s) => acc + ((Number(s.frames) || 192) / 24), 0);
        toast('📥 Klipler Aktarıldı', `${merged.length} klip (~${totalSec.toFixed(1)}s) bölüme yüklendi. İsterseniz önce Storyboard çizip ardından canlandırabilirsiniz.`, 'success', 6000);
      });
    });
  }

  function registerFlfSceneHook() {
    const b = getBridge();
    if (!b) return;
    const { mk, postJson, withBusy, saveDraftQuiet, upsertSeriesLocal, renderActiveSeries, toast, getEl } = b;
    const prevHook = window.vtSeriesAutoHook;
    window.vtSeriesAutoHook = {
      onRenderSceneCard(ctx) {
        if (prevHook && typeof prevHook.onRenderSceneCard === 'function') prevHook.onRenderSceneCard(ctx);
        const { card, footer, ser, ep, idx, sc } = ctx;
        if (sc.transition_note_tr) {
          mk('div', 'sb-tr-ozet', `🔀 Geçiş Notu: ${sc.transition_note_tr}`, card);
        }
        const wrap = mk('div', '', '', card);
        wrap.style.cssText = 'display:flex; flex-direction:column; gap:0.3rem; margin-top:0.2rem;';
        const lbl = mk('div', '', `🏁 Son Kare (FLF / -EndImg)${sc.end_url ? ' — Hazır' : ''}`, wrap);
        lbl.style.cssText = 'font-size:0.72rem; color:#94a3b8;';
        if (sc.end_url) {
          const thumb = mk('img', '', '', wrap);
          thumb.src = `${sc.end_url}?t=${Date.now()}`;
          thumb.alt = `Sahne ${idx + 1} Son Kare`;
          thumb.style.cssText = 'width:100%; max-height:90px; object-fit:cover; border-radius:6px; border:1px solid rgba(148,163,184,0.25);';
        }
        const endTa = mk('textarea', 'studio-textarea sb-textarea', '', wrap);
        endTa.rows = 2;
        endTa.placeholder = 'İsteğe bağlı Son Kare (-EndImg / FLF) istemi...';
        endTa.value = sc.end_prompt || '';
        endTa.addEventListener('input', () => { sc.end_prompt = endTa.value; sc.use_flf = Boolean(endTa.value.trim() || sc.end_image); });
        const btnEnd = mk('button', 'btn-tool', sc.end_url ? '🔄 Son Kareyi Yenile' : '🏁 Son Kareyi Çiz (FLF)', footer);
        btnEnd.type = 'button';
        if (sc.end_url && typeof window.vtSeriesDeleteImage === 'function') {
          const btnEndDel = mk('button', 'btn-tool', '🗑️ Son Kareyi Sil', footer);
          btnEndDel.type = 'button';
          btnEndDel.addEventListener('click', () => window.vtSeriesDeleteImage(ser, ep, idx + 1, 'end', btnEndDel));
        }
        btnEnd.addEventListener('click', () => {
          if (!endTa.value.trim()) return toast('İstem Gerekli', 'Son kare çizmek için FLF istemini doldurun.', 'error');
          withBusy(btnEnd, '⏳ Son Kare...', 'FLF Hatası', async () => {
            sc.end_prompt = endTa.value.trim();
            await saveDraftQuiet(ser, ep);
            const res = await postJson('/api/series/episode/storyboard', {
              series_id: ser.series_id,
              episode_no: ep.episode_no,
              scene_no: idx + 1,
              target: 'end',
              end_prompt: sc.end_prompt,
              engine: getEl('seriesMetaEngine')?.value || ser.storyboard_engine || 'z_image_turbo',
              ref_images: (window.vtSeriesQwenRefs || []).filter(Boolean),
            });
            upsertSeriesLocal(res.series);
            renderActiveSeries();
            toast('Son Kare Hazır', `Sahne ${idx + 1} son karesi (-EndImg) çizildi.`, 'success');
          });
        });
      },
    };
  }

  document.addEventListener('DOMContentLoaded', () => {
    wireJsonImportModal();
    registerFlfSceneHook();
  });
})();
