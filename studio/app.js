// Açılış (boot): asıl kod studio/js/ dosyalarındadır ve index.html'de bu dosyadan önce yüklenir.
// Bu dinleyici yalnız ilk kurulumu yapar; sıra ve kurallar için bkz. studio/MODULLER.md.
document.addEventListener('DOMContentLoaded', () => {
  // getPhotoCaps is a hoisted function declaration (section 12.5)
  window.vtPhotoEngineCaps = (engine) => getPhotoCaps(engine);

  // =========================================================================
  // 4. INITIALIZATION & SETUP
  // =========================================================================
  initCalismaAlanlari();
  initDurum();
  initMenuler();
  initPencereler();
  initKopyala();
  initGorseller();
  initOynaticilar();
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
  initGoruntuAlani();
  initTerminalTools();
  initModal();
  initCharacterMenu();
  initQueue();
  initStoryboard();
  initAutoFilm();
  initEnhanceModal();
  initCollageStudio();
  initKutuphane();
  initNotifications();
  initTurboMode();
  initMemoryCleaner();
  initPromptGuideModal();
  initAdvancedPanel();
  initVideoProfiles();
  initGalleryTools();
  initBolutluler();

  // Load saved state or default (saves are ignored until this has run, so the
  // init calls above cannot overwrite the stored inputs with empty defaults)
  loadPersistedInputs();
  state.persistReady = true;
  savePersistedInputs();
  updateTimeSliceLabels();
  initKaydiricilar();
  uretAyarDegisti();

  initNabiz();
  fetchCharacters();
  fetchRuns();
});
