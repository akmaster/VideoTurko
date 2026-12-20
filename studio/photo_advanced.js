/* VideoTurko Studio — Fotoğraf Modu "Gelişmiş" motor ayarları (CHG-126)
   Adım, CFG, örnekleyici, zamanlayıcı, flow shift (yalnız Qwen-Image-Edit) ve ek negatif istem
   (Qwen-Image-Edit ve RealVisXL). Boş alan = motorun varsayılanı; sunucu da aynı kuralı uygular
   (server.py parse_photo_overrides). Yerleşik negatif liste / çıplaklık engeli sunucuda her zaman eklenir.
   Hangi alanın görüneceğine app.js karar verir (window.vtPhotoEngineCaps); bu dosya yalnız
   alanların varsayılan ipuçlarını ve istek gövdesini hazırlar. */
(() => {
  'use strict';

  const KEY = 'vt_photo_advanced';
  const DEFAULTS = {
    z_image_turbo: { steps: 8, cfg: '1.0', sampler: 'euler', scheduler: 'simple' },
    qwen_edit: { steps: 20, cfg: '2.5', sampler: 'euler', scheduler: '' },
    qwen_edit_2511: { steps: 20, cfg: '2.5', sampler: 'euler', scheduler: '' },
    realvis_xl: { steps: 30, cfg: '5.0', sampler: 'dpm++2m', scheduler: 'karras' },
  };
  // Used only when app.js has not published window.vtPhotoEngineCaps
  const FALLBACK_CAPS = {
    z_image_turbo: { negative: false, flow_shift: false, advanced: true },
    qwen_edit: { negative: true, flow_shift: true, advanced: true },
    qwen_edit_2511: { negative: true, flow_shift: true, advanced: true },
    realvis_xl: { negative: true, flow_shift: false, advanced: true },
    minimax_h3: { negative: false, flow_shift: false, advanced: false },
  };
  const getEl = (id) => document.getElementById(id);
  const ids = {
    steps: 'photoAdvSteps', cfg: 'photoAdvCfg', sampler: 'photoAdvSampler', scheduler: 'photoAdvScheduler',
    flow: 'photoAdvFlowShift', neg: 'photoAdvNegative'
  };

  const engineNow = () => getEl('photoEngineSelect')?.value || 'z_image_turbo';
  const isQwen = (eng) => eng === 'qwen_edit' || eng === 'qwen_edit_2511';
  const capsFor = (eng) => {
    const fromApp = typeof window.vtPhotoEngineCaps === 'function' ? window.vtPhotoEngineCaps(eng) : null;
    return fromApp || FALLBACK_CAPS[eng] || FALLBACK_CAPS.z_image_turbo;
  };

  function read() {
    const v = (k) => (getEl(ids[k])?.value || '').trim();
    return { steps: v('steps'), cfg: v('cfg'), sampler: v('sampler'), scheduler: v('scheduler'), flow: v('flow'), neg: v('neg') };
  }

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(read())); } catch (_) { /* yok say */ }
  }

  function restore() {
    let d = null;
    try { d = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (_) { d = null; }
    if (!d) return;
    Object.entries(ids).forEach(([k, id]) => { if (getEl(id) && d[k] !== undefined) getEl(id).value = d[k]; });
  }

  // Placeholders and per-engine fields (visibility of the whole block is decided by app.js).
  function refresh() {
    const eng = engineNow();
    const def = DEFAULTS[eng];
    const caps = capsFor(eng);
    if (def) {
      if (getEl(ids.steps)) getEl(ids.steps).placeholder = `Varsayılan: ${def.steps}`;
      if (getEl(ids.cfg)) getEl(ids.cfg).placeholder = `Varsayılan: ${def.cfg}`;
      const smDef = getEl(ids.sampler)?.querySelector('option[value=""]');
      if (smDef) smDef.textContent = `Varsayılan (${def.sampler})`;
      const scDef = getEl(ids.scheduler)?.querySelector('option[value=""]');
      if (scDef) scDef.textContent = def.scheduler ? `Varsayılan (${def.scheduler})` : 'Varsayılan';
    }
    // Qwen-Image-Edit uses flow shift; a scheduler override has no effect there, so it is hidden.
    const schedWrap = getEl('photoAdvSchedulerWrap');
    if (schedWrap) schedWrap.style.display = isQwen(eng) ? 'none' : '';
    const flowWrap = getEl('photoAdvFlowShiftWrap');
    if (flowWrap) flowWrap.style.display = caps.flow_shift ? '' : 'none';
  }

  // Fields added to /api/generate and /api/queue/add (empty ones are not sent).
  function payload(engine) {
    const eng = engine || engineNow();
    const caps = capsFor(eng);
    const d = read();
    const out = {};
    if (DEFAULTS[eng] && caps.advanced !== false) {
      if (d.steps) out.steps = Number(d.steps);
      if (d.cfg) out.cfg_scale = Number(d.cfg);
      if (d.sampler) out.sampling_method = d.sampler;
      if (d.scheduler && !isQwen(eng)) out.scheduler = d.scheduler;
    }
    if (caps.flow_shift && d.flow) {
      const fs = Number(d.flow);
      if (Number.isFinite(fs)) out.flow_shift = Math.max(0.5, Math.min(12, fs));
    }
    if (caps.negative && d.neg) out.negative_prompt = d.neg.slice(0, 2000);
    return out;
  }

  function reset() {
    ['steps', 'cfg', 'sampler', 'scheduler', 'flow'].forEach((k) => { if (getEl(ids[k])) getEl(ids[k]).value = ''; });
    save();
  }

  document.addEventListener('DOMContentLoaded', () => {
    restore();
    refresh();
    getEl('photoEngineSelect')?.addEventListener('change', refresh);
    Object.values(ids).forEach((id) => {
      getEl(id)?.addEventListener('change', save);
      getEl(id)?.addEventListener('input', save);
    });
    getEl('btnPhotoAdvReset')?.addEventListener('click', reset);
  });

  window.vtPhotoAdvanced = { payload, refresh, reset };
})();
