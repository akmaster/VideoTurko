/* VideoTurko Mini Dizi: reference images and the storyboard engine field.
 * - Cast reference photo (file input, drag & drop, clipboard paste) -> /api/upload
 * - Four Qwen-Image-Edit storyboard reference slots (-r 1..4), shown only for the Qwen engines
 * Split out of series.js; talks to it through window.vtSeriesBridge and shares window.vtSeriesQwenRefs.
 */
(() => {
  'use strict';

  const REF_SLOTS = 4;
  const getEl = (id) => document.getElementById(id);
  const bridge = () => window.vtSeriesBridge || null;
  const toast = (title, msg, kind = 'info') => bridge()?.toast(title, msg, kind);
  const refs = () => window.vtSeriesQwenRefs || (window.vtSeriesQwenRefs = new Array(REF_SLOTS).fill(''));

  // The Qwen reference box is only useful for the Qwen-Image-Edit storyboard engines.
  function syncRefsUI() {
    const box = getEl('seriesQwenRefsBox');
    if (!box) return;
    const engine = getEl('seriesMetaEngine')?.value || bridge()?.activeSeries()?.storyboard_engine || 'z_image_turbo';
    box.style.display = String(engine).startsWith('qwen_edit') ? 'block' : 'none';
  }

  function wireRefSlot(idx) {
    const slot = document.querySelector(`.qwen-ref-slot[data-series-ref-idx="${idx}"]`);
    const inp = getEl(`seriesQwenRefInput${idx}`);
    const img = getEl(`seriesQwenRefPreview${idx}`);
    const emp = getEl(`seriesQwenRefEmpty${idx}`);
    const clr = getEl(`seriesQwenRefClear${idx}`);
    if (!slot || !inp) return;
    slot.addEventListener('click', (ev) => {
      if (ev.target === clr) return;
      inp.click();
    });
    clr?.addEventListener('click', (ev) => {
      ev.stopPropagation();
      refs()[idx] = '';
      inp.value = '';
      if (img) { img.src = ''; img.style.display = 'none'; }
      if (emp) emp.style.display = 'flex';
      clr.style.display = 'none';
    });
    inp.addEventListener('change', async () => {
      const file = inp.files && inp.files[0];
      if (!file) return;
      const fd = new FormData();
      fd.append('file', file);
      try {
        const res = await fetch('/api/upload', { method: 'POST', body: fd });
        const d = await res.json();
        if (d.success && d.path) {
          refs()[idx] = d.path;
          if (img) { img.src = d.url || `/media/${d.path}`; img.style.display = 'block'; }
          if (emp) emp.style.display = 'none';
          if (clr) clr.style.display = 'block';
        } else {
          toast('Referans Hatası', d.error || `Referans ${idx + 1} yüklenemedi`, 'error');
        }
      } catch (err) {
        toast('Referans Hatası', err.message, 'error');
      }
    });
  }

  // Cast reference photo: the file input, drag & drop and clipboard paste share one upload.
  function uploadCastRefFile(file) {
    const b = bridge();
    if (!file || !b) return;
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const res = await b.postJson('/api/upload', { filename: file.name, data: reader.result });
        b.getState().uploadedCastRef = res.path || res.filepath || '';
        if (getEl('seriesCastRefStatus')) getEl('seriesCastRefStatus').textContent = `Yüklendi: ${file.name}`;
        const pv = getEl('seriesCastPreviewImg');
        if (pv) { pv.src = res.preview_url || reader.result; pv.style.display = 'inline-block'; }
      } catch (err) { toast('Yükleme Hatası', err.message, 'error'); }
    };
    reader.readAsDataURL(file);
  }

  function wireCastRef() {
    getEl('seriesCastUploadInput')?.addEventListener('change', (e) => {
      const file = e.target.files?.[0];
      if (file) uploadCastRefFile(file);
    });
    window.vtImageClipboard?.registerZone({
      id: 'series_cast', label: 'Mini Dizi Cast Görseli', container: getEl('seriesCastDropzone'),
      scopeContainer: getEl('miniSeriesContainer'), pasteButton: getEl('btnSeriesCastPaste'),
      priority: 50, enableDragDrop: true, isEmpty: () => !bridge()?.getState().uploadedCastRef,
      onFile: (file) => uploadCastRefFile(file),
    });
  }

  window.vtSeriesRefs = { syncRefsUI };

  document.addEventListener('DOMContentLoaded', () => {
    getEl('seriesMetaEngine')?.addEventListener('change', syncRefsUI);
    for (let i = 0; i < REF_SLOTS; i++) wireRefSlot(i);
    wireCastRef();
    syncRefsUI();
  });
})();
