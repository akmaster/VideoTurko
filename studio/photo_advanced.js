/* VideoTurko Studio: fotoğraf modelinin kendi ayarları (Gelişmiş > Model ayarları)
   Adım, CFG, örnekleyici, zamanlayıcı, flow shift (yalnız Qwen-Image-Edit) ve istenmeyenler.
   Boş alan modelin varsayılanıdır; sunucu da aynı kuralı uygular (parse_photo_overrides). Modelin kendi
   istenmeyenler listesi ve çıplaklık engeli sunucuda her zaman eklenir.
   Hangi bölümün görüneceğine js/14 karar verir; bu dosya ipuçlarını ve istek gövdesini hazırlar. */
(() => {
  'use strict';

  const KEY = 'vt_photo_advanced';
  const DEFAULTS = {
    z_image_turbo: { steps: 8, cfg: 1, sampler: 'euler', scheduler: 'simple' },
    qwen_edit: { steps: 20, cfg: 2.5, sampler: 'euler', scheduler: '' },
    qwen_edit_2511: { steps: 20, cfg: 2.5, sampler: 'euler', scheduler: '' },
    realvis_xl: { steps: 30, cfg: 5, sampler: 'dpm++2m', scheduler: 'karras' },
  };
  // window.vtPhotoEngineCaps (app.js) henüz yoksa kullanılır
  const FALLBACK_CAPS = {
    z_image_turbo: { negative: false, flow_shift: false, advanced: true },
    qwen_edit: { negative: true, flow_shift: true, advanced: true },
    qwen_edit_2511: { negative: true, flow_shift: true, advanced: true },
    realvis_xl: { negative: true, flow_shift: false, advanced: true },
    minimax_h3: { negative: false, flow_shift: false, advanced: false },
  };
  const ids = {
    steps: 'photoAdvSteps', cfg: 'photoAdvCfg', sampler: 'photoAdvSampler', scheduler: 'photoAdvScheduler',
    flow: 'photoAdvFlowShift', neg: 'photoAdvNegative'
  };
  const getEl = (id) => document.getElementById(id);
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
    try { localStorage.setItem(KEY, JSON.stringify(read())); } catch (_) { /* depolama kapalı */ }
    if (typeof uretOzetYaz === 'function') uretOzetYaz();
  }

  function restore() {
    let d = null;
    try { d = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (_) { d = null; }
    if (!d) return;
    Object.entries(ids).forEach(([k, id]) => { if (getEl(id) && d[k] !== undefined) getEl(id).value = d[k]; });
  }

  // Boş alanda modelin varsayılanı yazar
  function refresh() {
    const eng = engineNow();
    const def = DEFAULTS[eng];
    if (def) {
      const varsayilan = (id, deger) => { if (getEl(id)) getEl(id).placeholder = `Varsayılan ${String(deger).replace('.', ',')}`; };
      varsayilan(ids.steps, def.steps);
      varsayilan(ids.cfg, def.cfg);
      const secenek = (id, deger) => {
        const o = getEl(id)?.querySelector('option[value=""]');
        if (o) o.textContent = deger ? `Varsayılan (${deger})` : 'Varsayılan';
      };
      secenek(ids.sampler, def.sampler);
      secenek(ids.scheduler, def.scheduler);
    }
    // Qwen-Image-Edit flow shift kullanır; orada zamanlayıcının etkisi yoktur
    const zamanlayici = getEl('photoAdvSchedulerWrap');
    if (zamanlayici) zamanlayici.hidden = isQwen(eng);
    const flow = getEl('photoAdvFlowShiftWrap');
    if (flow) flow.hidden = !capsFor(eng).flow_shift;
  }

  // /api/generate ve /api/queue/add gövdesine eklenecek alanlar; boş olan gönderilmez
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
    if (typeof setStrengthValue === 'function') setStrengthValue(state.strength);
  }

  document.addEventListener('DOMContentLoaded', () => {
    restore();
    refresh();
    if (typeof uretOzetYaz === 'function') uretOzetYaz();
    getEl('photoEngineSelect')?.addEventListener('change', refresh);
    Object.values(ids).forEach((id) => {
      getEl(id)?.addEventListener('change', save);
      getEl(id)?.addEventListener('input', save);
    });
    getEl('btnPhotoAdvReset')?.addEventListener('click', reset);
  });

  window.vtPhotoAdvanced = { payload, refresh, reset };
})();
