/**
 * VideoTurko Studio UI — Application Logic
 * Pure ES6+ vanilla JavaScript (Zero CDN dependencies)
 */

// Açılış (boot): asıl kod studio/js/ dosyalarındadır ve index.html'de bu dosyadan önce yüklenir.
// Bu dinleyici yalnız ilk kurulumu yapar; sıra ve kurallar için bkz. studio/MODULLER.md.
document.addEventListener('DOMContentLoaded', () => {
  // getPhotoCaps is a hoisted function declaration (section 12.5)
  window.vtPhotoEngineCaps = (engine) => getPhotoCaps(engine);

  // =========================================================================
  // 4. INITIALIZATION & SETUP
  // =========================================================================
  initFrameSelector();
  initFpsSelector();
  initPresetButtons();
  initPromptEvents();
  initFlfDropzones();
  initAudioControls();
  initResolutionControls();
  initSeedControls();
  initActionButtons();
  initModeControls();
  initStrengthControls();
  initChainingAndSnapshot();
  initFpsBoostEvents();
  initTabs();
  initTerminalTools();
  initModal();
  initCharacterModal();
  initQueue();
  initStoryboard();
  initAutoFilm();
  initEnhanceModal();
  initCollageStudio();
  initNotifications();
  initTurboMode();
  initMemoryCleaner();
  initPromptGuideModal();
  initAdvancedPanel();
  initAudioHubCollapse();
  initVideoProfiles();
  initGalleryTools();

  // Load saved state or default (saves are ignored until this has run, so the
  // init calls above cannot overwrite the stored inputs with empty defaults)
  loadPersistedInputs();
  state.persistReady = true;
  savePersistedInputs();
  updateTimeSliceLabels();
  
  // Status check & initial data fetch
  fetchStatus();
  fetchCharacters();
  fetchQueue();
  setInterval(fetchStatus, 8000);
  setInterval(fetchQueue, 4000);
  fetchRuns();

});
