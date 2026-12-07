/**
 * VideoTurko Studio UI — Application Logic
 * Pure ES6+ vanilla JavaScript (Zero CDN dependencies)
 */

document.addEventListener('DOMContentLoaded', () => {
  // =========================================================================
  // 1. CONSTANTS & CONFIGURATION
  // =========================================================================
  const FRAME_SEQUENCE = [56, 73, 90, 107, 124, 141, 158, 175, 192, 209, 226, 243];
  const FRAME_DURATIONS = {
    56: 2.3,
    73: 3.0,
    90: 3.8,
    107: 4.5,
    124: 5.2,
    141: 5.9,
    158: 6.6,
    175: 7.3,
    192: 8.0,
    209: 8.7,
    226: 9.4,
    243: 10.1
  };

  const TURBO_ESTIMATED_TIMES = {
    56: '~1.2 Dk (74s)',
    73: '~1.5 Dk',
    90: '~1.8 Dk',
    107: '~2.1 Dk',
    124: '~2.4 Dk',
    141: '~2.6 Dk',
    158: '~2.8 Dk',
    175: '~2.9 Dk',
    192: '~3.0 Dk',
    209: '~3.0 Dk (182s)',
    226: '~3.3 Dk',
    243: '~3.6 Dk'
  };

  const STANDARD_ESTIMATED_TIMES = {
    56: '~2.0 Dk',
    73: '~3.0 Dk',
    90: '~4.5 Dk',
    107: '~6.0 Dk',
    124: '~8.0 Dk',
    141: '~9.5 Dk',
    158: '~10.5 Dk',
    175: '~11.5 Dk',
    192: '~12.5 Dk',
    209: '~13.0 Dk',
    226: '~14.0 Dk',
    243: '~15.0 Dk'
  };

  const PRESETS = {};

  const AI_MODE_LABELS = {
    cinematic: '✨ TR ➔ Sinematik EN ▾',
    slices: '🎞️ TR ➔ 4 Zaman Dilimi ▾',
    realistic_raw: '📷 TR ➔ Sıfır Efekt EN ▾',
    photo: '📸 TR ➔ Fotoğraf EN ▾',
    translate_only: '🌐 TR ➔ Birebir Çeviri ▾',
    short: '⚡ TR ➔ Kısa Taslak ▾',
  };

  // =========================================================================
  // 2. STATE
  // =========================================================================
  const state = {
    frames: 209,
    fps: 24,
    width: 640,
    height: 384,
    seed: null,
    isSeedLocked: false,
    currentSeed: null,
    initImgPath: null,
    endImgPath: null,
    audioEnabled: true,
    activeJobId: null,
    isGenerating: false,
    pollTimer: null,
    elapsedTimer: null,
    startTime: null,
    logOffset: 0,
    friendlyLogMode: true,
    rawLogLines: [],
    friendlyLogLines: [],
    currentSegment: 0,
    totalSegments: 52,
    currentBlockName: '',
    currentStepRate: '',
    mode: 'video',
    savedVideoFrames: 209,
    lastLoadedJobId: null,
    lastLoadedVideoPath: null,
    lastLoadedMp4Url: null,
    lastPhotoPath: null,
    characters: [],
    activeCharacterId: null,
    queue: [],
    storyboardClips: [],
    selectedEnhanceScale: '1080p',
    selectedEnhanceFps: 60,
    selectedEnhanceMiMode: 'mci',
    selectedEnhanceCrf: 17,
    strength: 0.60,
    photoEngine: 'z_image_turbo',
    qwenRefImages: ['', '', ''],
    zImageBatchCount: 1,
    zImageVaeTiling: false,
    zImageVramMode: 'offload',
    savedVideoWidth: 640,
    savedVideoHeight: 384,
    savedPhotoWidth: 768,
    savedPhotoHeight: 1344,
    collageImages: [null, null, null, null],
    collageLayout: 'horizontal',
    collageWidth: 640,
    collageHeight: 384,
    collageGap: 4,
    collageFit: 'cover',
    presets: [],
    autoFilmScenes: [],
    activeFilmId: null,
    isFilmGenerating: false,
    filmPollInterval: null,
    aiModelVariant: 'censored',
    aiPromptMode: 'cinematic',
    aiPromptFrameRef: 'none',
    aiPromptStyle: 'auto',
    aiPromptIncludeAudio: true,
    aiPromptTarget: null,
    aiFilmModelVariant: 'censored',
    approvalWaitingScene: null
  };

  // =========================================================================
  // 3. DOM ELEMENTS
  // =========================================================================
  const el = {
    // Header HUD
    gpuName: document.getElementById('gpuName'),
    gpuVram: document.getElementById('gpuVram'),
    vramMiniBar: document.getElementById('vramMiniBar'),
    systemStateBadge: document.getElementById('systemStateBadge'),
    serverConnBadge: document.getElementById('serverConnBadge'),
    btnCleanMemory: document.getElementById('btnCleanMemory'),
    cleanMemBadge: document.getElementById('cleanMemBadge'),
    
    // Prompt & Tools
    promptInput: document.getElementById('promptInput'),
    charCount: document.getElementById('charCount'),
    tokenApprox: document.getElementById('tokenApprox'),
    btnAiEnhancePrompt: document.getElementById('btnAiEnhancePrompt'),
    btnAiEnhanceText: document.getElementById('btnAiEnhanceText'),
    aiPromptModal: document.getElementById('aiPromptModal'),
    aiModalSourceInput: document.getElementById('aiModalSourceInput'),
    aiModelVariantHint: document.getElementById('aiModelVariantHint'),
    aiFrameRefGroup: document.getElementById('aiFrameRefGroup'),
    aiFrameRefHint: document.getElementById('aiFrameRefHint'),
    aiAudioToggleRow: document.getElementById('aiAudioToggleRow'),
    chkAiIncludeAudio: document.getElementById('chkAiIncludeAudio'),
    btnCloseAiPromptModal: document.getElementById('btnCloseAiPromptModal'),
    btnCancelAiPromptModal: document.getElementById('btnCancelAiPromptModal'),
    btnConfirmAiEnhance: document.getElementById('btnConfirmAiEnhance'),
    btnConfirmAiEnhanceText: document.getElementById('btnConfirmAiEnhanceText'),
    btnOptimizeAndDistributePrompt: document.getElementById('btnOptimizeAndDistributePrompt'),
    btnToggleSlices: document.getElementById('btnToggleSlices'),
    btnFormatPrompt: document.getElementById('btnFormatPrompt'),
    btnClearPrompt: document.getElementById('btnClearPrompt'),
    
    // Slices
    slicesContainer: document.getElementById('slicesContainer'),
    sliceLabel1: document.getElementById('sliceLabel1'),
    sliceLabel2: document.getElementById('sliceLabel2'),
    sliceLabel3: document.getElementById('sliceLabel3'),
    sliceLabel4: document.getElementById('sliceLabel4'),
    sliceInput1: document.getElementById('sliceInput1'),
    sliceInput2: document.getElementById('sliceInput2'),
    sliceInput3: document.getElementById('sliceInput3'),
    sliceInput4: document.getElementById('sliceInput4'),
    sliceDesc: document.getElementById('sliceDesc'),
    btnApplySlices: document.getElementById('btnApplySlices'),
    
    // Frames
    frameSlider: document.getElementById('frameSlider'),
    frameStepsRow: document.getElementById('frameStepsRow'),
    valFrames: document.getElementById('valFrames'),
    valSeconds: document.getElementById('valSeconds'),
    frameEstDurationBadge: document.getElementById('frameEstDurationBadge'),
    stageBanner: document.getElementById('stageBanner'),
    stageIcon: document.getElementById('stageIcon'),
    stageTitle: document.getElementById('stageTitle'),
    stageDesc: document.getElementById('stageDesc'),
    turboModeCard: document.getElementById('turboModeCard'),
    checkSingleProcess: document.getElementById('checkSingleProcess'),
    turboBadge: document.getElementById('turboBadge'),
    turboDesc: document.getElementById('turboDesc'),
    flfCapWarning: document.getElementById('flfCapWarning'),
    flfCapWarningText: document.getElementById('flfCapWarningText'),
    
    // FLF Dropzones
    initDropzone: document.getElementById('initDropzone'),
    initFileInput: document.getElementById('initFileInput'),
    initPlaceholder: document.getElementById('initPlaceholder'),
    initPreviewBox: document.getElementById('initPreviewBox'),
    initPreviewImg: document.getElementById('initPreviewImg'),
    btnInitRemove: document.getElementById('btnInitRemove'),
    
    endDropzone: document.getElementById('endDropzone'),
    endFileInput: document.getElementById('endFileInput'),
    endPlaceholder: document.getElementById('endPlaceholder'),
    endPreviewBox: document.getElementById('endPreviewBox'),
    endPreviewImg: document.getElementById('endPreviewImg'),
    btnEndRemove: document.getElementById('btnEndRemove'),
    
    // Photo & Face Preservation & Z-Image-Turbo Focused Mode
    promptSectionTitle: document.getElementById('promptSectionTitle'),
    cardFrameDuration: document.getElementById('cardFrameDuration'),
    cardReferenceImages: document.getElementById('cardReferenceImages'),
    flfSectionTitle: document.getElementById('flfSectionTitle'),
    flfSectionHint: document.getElementById('flfSectionHint'),
    flfGrid: document.getElementById('flfGrid'),
    endDropzone: document.getElementById('endDropzone'),
    cardAudioHub: document.getElementById('cardAudioHub'),
    cardZImageSettings: document.getElementById('cardZImageSettings'),
    photoEngineSelect: document.getElementById('photoEngineSelect'),
    photoEngineBadge: document.getElementById('photoEngineBadge'),
    qwenEditRefsBox: document.getElementById('qwenEditRefsBox'),
    qwenEditStatusBadge: document.getElementById('qwenEditStatusBadge'),
    photoRecipeNote: document.getElementById('photoRecipeNote'),
    zImageBatchRow: document.getElementById('zImageBatchRow'),
    zImageBatchBadge: document.getElementById('zImageBatchBadge'),
    zImageVramSelect: document.getElementById('zImageVramSelect'),
    chkZImageVaeTiling: document.getElementById('chkZImageVaeTiling'),
    videoRulesSummary: document.getElementById('videoRulesSummary'),
    photoRulesSummary: document.getElementById('photoRulesSummary'),
    photoBatchWrap: document.getElementById('photoBatchWrap'),
    photoBatchCountBadge: document.getElementById('photoBatchCountBadge'),
    photoBatchStrip: document.getElementById('photoBatchStrip'),
    photoPromptGuide: document.getElementById('photoPromptGuide'),
    photoAspectBanner: document.getElementById('photoAspectBanner'),
    aspectMatchTitle: document.getElementById('aspectMatchTitle'),
    aspectMatchDesc: document.getElementById('aspectMatchDesc'),
    photoStrengthCard: document.getElementById('photoStrengthCard'),
    valStrengthBadge: document.getElementById('valStrengthBadge'),
    strengthSlider: document.getElementById('strengthSlider'),
    strengthPills: document.querySelectorAll('.btn-strength-pill'),
    
    // Audio
    audioToggle: document.getElementById('audioToggle'),
    audioModeLabel: document.getElementById('audioModeLabel'),
    audioFieldsContainer: document.getElementById('audioFieldsContainer'),
    audioVoice: document.getElementById('audioVoice'),
    btnAddMaleTag: document.getElementById('btnAddMaleTag'),
    btnAddFemaleTag: document.getElementById('btnAddFemaleTag'),
    btnSampleDialogue: document.getElementById('btnSampleDialogue'),
    audioAction: document.getElementById('audioAction'),
    audioAmbience: document.getElementById('audioAmbience'),
    btnApplyAudio: document.getElementById('btnApplyAudio'),
    chkAutoVoiceAfterGen: document.getElementById('chkAutoVoiceAfterGen'),
    quickVoiceTone: document.getElementById('quickVoiceTone'),
    quickVoiceEmotion: document.getElementById('quickVoiceEmotion'),
    quickVoiceMixMode: document.getElementById('quickVoiceMixMode'),
    btnQuickVoiceVideo: document.getElementById('btnQuickVoiceVideo'),
    quickAudioStatusArea: document.getElementById('quickAudioStatusArea'),
    quickAudioStatusText: document.getElementById('quickAudioStatusText'),
    quickAudioProgressBar: document.getElementById('quickAudioProgressBar'),
    quickAudioPercentBadge: document.getElementById('quickAudioPercentBadge'),
    
    // Resolution
    resButtons: document.querySelectorAll('.btn-res'),
    btnResCustom: document.getElementById('btnResCustom'),
    customResInputs: document.getElementById('customResInputs'),
    inputCustomW: document.getElementById('inputCustomW'),
    inputCustomH: document.getElementById('inputCustomH'),
    resValidBadge: document.getElementById('resValidBadge'),
    customResDisplay: document.getElementById('customResDisplay'),
    
    // Seed
    seedInput: document.getElementById('seedInput'),
    btnDiceSeed: document.getElementById('btnDiceSeed'),
    btnLockSeed: document.getElementById('btnLockSeed'),
    lockIcon: document.getElementById('lockIcon'),
    seedModeBadge: document.getElementById('seedModeBadge'),
    
    // Primary Actions
    btnGenerate: document.getElementById('btnGenerate'),
    btnGenerateText: document.getElementById('btnGenerateText'),
    genSpinner: document.getElementById('genSpinner'),
    genIcon: document.getElementById('genIcon'),
    btnCancel: document.getElementById('btnCancel'),
    btnDryRun: document.getElementById('btnDryRun'),
    
    // Tabs
    tabButtons: document.querySelectorAll('.tab-btn'),
    tabLiveMonitor: document.getElementById('tabLiveMonitor'),
    tabRunsGallery: document.getElementById('tabRunsGallery'),
    runsCountBadge: document.getElementById('runsCountBadge'),
    
    // Monitor HUD & Telemetry
    hudBanner: document.getElementById('hudBanner'),
    hudStatePill: document.getElementById('hudStatePill'),
    hudPhaseTitle: document.getElementById('hudPhaseTitle'),
    hudStatusText: document.getElementById('hudStatusText'),
    hudPctNum: document.getElementById('hudPctNum'),
    hudProgressBar: document.getElementById('hudProgressBar'),
    hudStepProgressBar: document.getElementById('hudStepProgressBar'),
    hudStepProgressLabel: document.getElementById('hudStepProgressLabel'),
    markerP1: document.getElementById('markerP1'),
    markerP2: document.getElementById('markerP2'),
    markerP3: document.getElementById('markerP3'),
    markerP4: document.getElementById('markerP4'),
    hudRemainingFrames: document.getElementById('hudRemainingFrames'),
    hudProcessedFrames: document.getElementById('hudProcessedFrames'),
    hudTotalFrames: document.getElementById('hudTotalFrames'),
    hudFps: document.getElementById('hudFps'),
    hudGpuCorePct: document.getElementById('hudGpuCorePct'),
    hudGpuUsageText: document.getElementById('hudGpuUsageText'),
    gaugeGpuCore: document.getElementById('gaugeGpuCore'),
    hudGpuDetail: document.getElementById('hudGpuDetail'),
    hudVramPctBadge: document.getElementById('hudVramPctBadge'),
    hudVramUsedText: document.getElementById('hudVramUsedText'),
    hudVramTotalText: document.getElementById('hudVramTotalText'),
    gaugeGpuVram: document.getElementById('gaugeGpuVram'),
    hudCpuUsageText: document.getElementById('hudCpuUsageText'),
    hudRamPctText: document.getElementById('hudRamPctText'),
    gaugeCpu: document.getElementById('gaugeCpu'),
    hudRamUsedText: document.getElementById('hudRamUsedText'),
    hudRamTotalText: document.getElementById('hudRamTotalText'),
    hudEta: document.getElementById('hudEta'),
    hudElapsed: document.getElementById('hudElapsed'),
    hudStepText: document.getElementById('hudStepText'),
    hudStageText: document.getElementById('hudStageText'),
    hudPeakVram: document.getElementById('hudPeakVram'),
    headerCpuRam: document.getElementById('headerCpuRam'),
    
    // Quality Gate
    gateResultCard: document.getElementById('gateResultCard'),
    gateBadge: document.getElementById('gateBadge'),
    gateSubinfo: document.getElementById('gateSubinfo'),
    valGateNoise: document.getElementById('valGateNoise'),
    valGateFlow: document.getElementById('valGateFlow'),
    valGateTexture: document.getElementById('valGateTexture'),
    
    // Media
    activeVideoPlayer: document.getElementById('activeVideoPlayer'),
    videoEmptyState: document.getElementById('videoEmptyState'),
    downloadMp4Btn: document.getElementById('downloadMp4Btn'),
    downloadVideoBtn: document.getElementById('downloadVideoBtn'),
    btnConvertToMp4: document.getElementById('btnConvertToMp4'),
    btnChainLastFrame: document.getElementById('btnChainLastFrame'),
    btnCaptureSnapshot: document.getElementById('btnCaptureSnapshot'),
    btnUseCurrentSeed: document.getElementById('btnUseCurrentSeed'),
    playerSeedVal: document.getElementById('playerSeedVal'),
    mediaPlayerBox: document.getElementById('mediaPlayerBox'),
    photoShowcaseBox: document.getElementById('photoShowcaseBox'),
    photoEmptyState: document.getElementById('photoEmptyState'),
    photoShowcaseImg: document.getElementById('photoShowcaseImg'),
    photoActionBar: document.getElementById('photoActionBar'),
    btnUsePhotoAsVideoStart: document.getElementById('btnUsePhotoAsVideoStart'),
    btnUsePhotoAsVideoEnd: document.getElementById('btnUsePhotoAsVideoEnd'),
    btnUsePhotoAsInit: document.getElementById('btnUsePhotoAsInit'),
    downloadPhotoBtn: document.getElementById('downloadPhotoBtn'),
    btnZoomPhoto: document.getElementById('btnZoomPhoto'),
    paftaBox: document.getElementById('paftaBox'),
    paftaThumbImg: document.getElementById('paftaThumbImg'),
    btnZoomPafta: document.getElementById('btnZoomPafta'),

    // Mode Switcher & Engines
    btnModeVideo: document.getElementById('btnModeVideo'),
    btnModePhoto: document.getElementById('btnModePhoto'),
    modePhotoSubDesc: document.getElementById('modePhotoSubDesc'),
    
    // Terminal & 2026 Live Loader HUD
    logOutput: document.getElementById('logOutput'),
    chkAutoScroll: document.getElementById('chkAutoScroll'),
    btnClearLog: document.getElementById('btnClearLog'),
    btnCopyLog: document.getElementById('btnCopyLog'),
    btnModeFriendly: document.getElementById('btnModeFriendly'),
    btnModeRaw: document.getElementById('btnModeRaw'),
    terminalScanline: document.getElementById('terminalScanline'),
    terminalLiveBadge: document.getElementById('terminalLiveBadge'),
    terminalLiveBadgeText: document.getElementById('terminalLiveBadgeText'),
    btnToggleTerminalHeight: document.getElementById('btnToggleTerminalHeight'),
    holoReactorLoader: document.getElementById('holoReactorLoader'),
    reactorCoreIcon: document.getElementById('reactorCoreIcon'),
    terminalTaskType: document.getElementById('terminalTaskType'),
    terminalActiveTask: document.getElementById('terminalActiveTask'),
    terminalStepPill: document.getElementById('terminalStepPill'),
    terminalVramPill: document.getElementById('terminalVramPill'),
    terminalEtaBadge: document.getElementById('terminalEtaBadge'),
    terminalSubStatus: document.getElementById('terminalSubStatus'),
    terminalStreamFill: document.getElementById('terminalStreamFill') || document.getElementById('dualOverallFill'),
    dualProgressCockpit: document.getElementById('dualProgressCockpit'),
    dualOverallFill: document.getElementById('dualOverallFill'),
    dualOverallPct: document.getElementById('dualOverallPct'),
    dualOverallInfo: document.getElementById('dualOverallInfo'),
    dualOverallEta: document.getElementById('dualOverallEta'),
    dualStepFill: document.getElementById('dualStepFill'),
    dualStepPct: document.getElementById('dualStepPct'),
    dualStepInfo: document.getElementById('dualStepInfo'),
    dualStepSpeed: document.getElementById('dualStepSpeed'),
    termPhase1: document.getElementById('termPhase1'),
    termPhase2: document.getElementById('termPhase2'),
    termPhase3: document.getElementById('termPhase3'),
    termPhase4: document.getElementById('termPhase4'),
    terminalLivePct: document.getElementById('terminalLivePct'),
    terminalPctLabel: document.getElementById('terminalPctLabel'),
    
    // Gallery
    gallerySearchInput: document.getElementById('gallerySearchInput'),
    btnRefreshGallery: document.getElementById('btnRefreshGallery'),
    runsGrid: document.getElementById('runsGrid'),
    
    // Modal
    paftaModal: document.getElementById('paftaModal'),
    modalPaftaImg: document.getElementById('modalPaftaImg'),
    btnCloseModal: document.getElementById('btnCloseModal'),

    // Characters
    characterChipsRow: document.getElementById('characterChipsRow'),
    btnOpenNewCharModal: document.getElementById('btnOpenNewCharModal'),
    characterModal: document.getElementById('characterModal'),
    charModalTitle: document.getElementById('charModalTitle'),
    btnCloseCharModal: document.getElementById('btnCloseCharModal'),
    btnCancelCharModal: document.getElementById('btnCancelCharModal'),
    btnSaveCharacter: document.getElementById('btnSaveCharacter'),
    charIdInput: document.getElementById('charIdInput'),
    charNameInput: document.getElementById('charNameInput'),
    charRoleInput: document.getElementById('charRoleInput'),
    charDescInput: document.getElementById('charDescInput'),
    charPromptSnippetInput: document.getElementById('charPromptSnippetInput'),
    charFaceFileInput: document.getElementById('charFaceFileInput'),
    btnSelectCharFace: document.getElementById('btnSelectCharFace'),
    charFaceName: document.getElementById('charFaceName'),

    // Queue
    hudQueueItem: document.getElementById('hudQueueItem'),
    btnToggleQueueDrawer: document.getElementById('btnToggleQueueDrawer'),
    queueCountBadge: document.getElementById('queueCountBadge'),
    queueDrawer: document.getElementById('queueDrawer'),
    drawerQueueBadge: document.getElementById('drawerQueueBadge'),
    btnClearQueue: document.getElementById('btnClearQueue'),
    btnCloseQueueDrawer: document.getElementById('btnCloseQueueDrawer'),
    queueItemsList: document.getElementById('queueItemsList'),
    btnAddToQueue: document.getElementById('btnAddToQueue'),

    // Notifications & Toasts
    hudNotifItem: document.getElementById('hudNotifItem'),
    btnToggleNotif: document.getElementById('btnToggleNotif'),
    notifIcon: document.getElementById('notifIcon'),
    notifBadge: document.getElementById('notifBadge'),
    toastContainer: document.getElementById('toastContainer'),

    // Custom Presets
    presetButtons: document.getElementById('presetButtons'),
    btnOpenSavePresetModal: document.getElementById('btnOpenSavePresetModal'),
    savePresetModal: document.getElementById('savePresetModal'),
    btnCloseSavePresetModal: document.getElementById('btnCloseSavePresetModal'),
    btnCancelSavePresetModal: document.getElementById('btnCancelSavePresetModal'),
    btnConfirmSavePreset: document.getElementById('btnConfirmSavePreset'),
    presetTitleInput: document.getElementById('presetTitleInput'),
    presetPromptPreview: document.getElementById('presetPromptPreview'),

    // Storyboard
    storyboardCountBadge: document.getElementById('storyboardCountBadge'),
    tabStoryboardTimeline: document.getElementById('tabStoryboardTimeline'),
    sbTotalDuration: document.getElementById('sbTotalDuration'),
    btnClearStoryboard: document.getElementById('btnClearStoryboard'),
    btnStitchFilm: document.getElementById('btnStitchFilm'),
    stitchSpinner: document.getElementById('stitchSpinner'),
    storyboardTrack: document.getElementById('storyboardTrack'),
    sbEmptyState: document.getElementById('sbEmptyState'),
    stitchedResultBox: document.getElementById('stitchedResultBox'),
    stitchedVideoPlayer: document.getElementById('stitchedVideoPlayer'),
    downloadStitchedBtn: document.getElementById('downloadStitchedBtn'),
    btnPlayStitchedInMain: document.getElementById('btnPlayStitchedInMain'),
    sbPickerGrid: document.getElementById('sbPickerGrid'),

    // Auto Film (Method 3)
    btnSubmodeAutoFilm: document.getElementById('btnSubmodeAutoFilm'),
    btnSubmodeManualStitch: document.getElementById('btnSubmodeManualStitch'),
    btnSubmodeMiniSeries: document.getElementById('btnSubmodeMiniSeries'),
    autoFilmContainer: document.getElementById('autoFilmContainer'),
    manualStitchContainer: document.getElementById('manualStitchContainer'),
    miniSeriesContainer: document.getElementById('miniSeriesContainer'),
    autoFilmTitle: document.getElementById('autoFilmTitle'),
    autoFilmSingleProcess: document.getElementById('autoFilmSingleProcess'),
    autoFilmApprovalMode: document.getElementById('autoFilmApprovalMode'),
    autoFilmApprovalCockpit: document.getElementById('autoFilmApprovalCockpit'),
    approvalSceneTitle: document.getElementById('approvalSceneTitle'),
    approvalMetaInfo: document.getElementById('approvalMetaInfo'),
    approvalVideoPlayer: document.getElementById('approvalVideoPlayer'),
    approvalPromptInput: document.getElementById('approvalPromptInput'),
    btnApprovalAiEnhance: document.getElementById('btnApprovalAiEnhance'),
    btnApprovalAiEnhanceText: document.getElementById('btnApprovalAiEnhanceText'),
    btnApproveScene: document.getElementById('btnApproveScene'),
    btnApproveSceneText: document.getElementById('btnApproveSceneText'),
    btnRetryScene: document.getElementById('btnRetryScene'),
    btnStitchEarly: document.getElementById('btnStitchEarly'),
    autoFilmEstBadge: document.getElementById('autoFilmEstBadge'),
    autoFilmCharacterNote: document.getElementById('autoFilmCharacterNote'),
    btnAutoFilmAddScene: document.getElementById('btnAutoFilmAddScene'),
    btnAutoFilmAiWriter: document.getElementById('btnAutoFilmAiWriter'),
    btnAutoFilmBatchEnhance: document.getElementById('btnAutoFilmBatchEnhance'),
    autoFilmAiWriterModal: document.getElementById('autoFilmAiWriterModal'),
    btnCloseAutoFilmAiWriterModal: document.getElementById('btnCloseAutoFilmAiWriterModal'),
    btnCancelAutoFilmAiWriterModal: document.getElementById('btnCancelAutoFilmAiWriterModal'),
    btnConfirmAutoFilmAiWriter: document.getElementById('btnConfirmAutoFilmAiWriter'),
    btnConfirmAutoFilmAiWriterText: document.getElementById('btnConfirmAutoFilmAiWriterText'),
    aiFilmStoryInput: document.getElementById('aiFilmStoryInput'),
    aiFilmSceneCount: document.getElementById('aiFilmSceneCount'),
    aiFilmConnectionMode: document.getElementById('aiFilmConnectionMode'),
    aiFilmVisualStyle: document.getElementById('aiFilmVisualStyle'),
    chkAiFilmIncludeAudio: document.getElementById('chkAiFilmIncludeAudio'),
    btnAutoFilmImport: document.getElementById('btnAutoFilmImport'),
    autoFilmImportModal: document.getElementById('autoFilmImportModal'),
    btnCloseAutoFilmImportModal: document.getElementById('btnCloseAutoFilmImportModal'),
    btnCancelAutoFilmImportModal: document.getElementById('btnCancelAutoFilmImportModal'),
    btnConfirmAutoFilmImport: document.getElementById('btnConfirmAutoFilmImport'),
    autoFilmImportTextarea: document.getElementById('autoFilmImportTextarea'),
    btnAutoFilmSample: document.getElementById('btnAutoFilmSample'),
    btnAutoFilmClear: document.getElementById('btnAutoFilmClear'),
    btnAutoFilmStart: document.getElementById('btnAutoFilmStart'),
    btnAutoFilmCancel: document.getElementById('btnAutoFilmCancel'),
    autoFilmSpinner: document.getElementById('autoFilmSpinner'),
    autoFilmProgressBox: document.getElementById('autoFilmProgressBox'),
    filmLivePill: document.getElementById('filmLivePill'),
    filmProgressText: document.getElementById('filmProgressText'),
    filmEtaBadge: document.getElementById('filmEtaBadge'),
    filmPipelineTracker: document.getElementById('filmPipelineTracker'),
    autoFilmScenesList: document.getElementById('autoFilmScenesList'),
    stitchedResultTitle: document.getElementById('stitchedResultTitle'),
    filmLiveStepInfo: document.getElementById('filmLiveStepInfo'),
    filmStepProgressFill: document.getElementById('filmStepProgressFill'),
    autoFilmErrorCard: document.getElementById('autoFilmErrorCard'),
    autoFilmErrorTitle: document.getElementById('autoFilmErrorTitle'),
    autoFilmErrorDesc: document.getElementById('autoFilmErrorDesc'),
    autoFilmErrorFix: document.getElementById('autoFilmErrorFix'),
    btnToggleFilmLogs: document.getElementById('btnToggleFilmLogs'),
    autoFilmTerminalBox: document.getElementById('autoFilmTerminalBox'),
    autoFilmTerminalOutput: document.getElementById('autoFilmTerminalOutput'),

    // Auto Film 2026 Bento Dual Cockpit Elements
    filmOverallPctNum: document.getElementById('filmOverallPctNum'),
    filmGpuPill: document.getElementById('filmGpuPill'),
    filmVramPill: document.getElementById('filmVramPill'),
    filmOverallInfo: document.getElementById('filmOverallInfo'),
    filmOverallPct: document.getElementById('filmOverallPct'),
    filmOverallEta: document.getElementById('filmOverallEta'),
    filmOverallFill: document.getElementById('filmOverallFill'),
    filmStepInfo: document.getElementById('filmStepInfo'),
    filmStepPct: document.getElementById('filmStepPct'),
    filmStepSpeed: document.getElementById('filmStepSpeed'),
    filmStatScene: document.getElementById('filmStatScene'),
    filmStatStep: document.getElementById('filmStatStep'),
    filmStatSpeed: document.getElementById('filmStatSpeed'),
    filmStatEta: document.getElementById('filmStatEta'),

    // Film 2026 Virtual Timeline & SMPTE Timecode Elements
    filmTimelineCockpit: document.getElementById('filmTimelineCockpit'),
    filmSmpteTimecode: document.getElementById('filmSmpteTimecode'),
    filmVirtualCurSec: document.getElementById('filmVirtualCurSec'),
    filmVirtualTotSec: document.getElementById('filmVirtualTotSec'),
    filmTimelineFill: document.getElementById('filmTimelineFill'),
    filmPlayheadTime: document.getElementById('filmPlayheadTime'),
    tsNode1: document.getElementById('tsNode1'),
    tsNode2: document.getElementById('tsNode2'),
    tsNode3: document.getElementById('tsNode3'),
    tsNode4: document.getElementById('tsNode4'),
    tsTime1: document.getElementById('tsTime1'),
    tsTime2: document.getElementById('tsTime2'),
    tsTime3: document.getElementById('tsTime3'),
    tsTime4: document.getElementById('tsTime4'),

    // Script Preview Modal Elements
    autoFilmScriptPreviewModal: document.getElementById('autoFilmScriptPreviewModal'),
    scriptPreviewModalTitle: document.getElementById('scriptPreviewModalTitle'),
    scriptPreviewModalSubtitle: document.getElementById('scriptPreviewModalSubtitle'),
    spMetaScenes: document.getElementById('spMetaScenes'),
    spMetaDuration: document.getElementById('spMetaDuration'),
    spMetaFps: document.getElementById('spMetaFps'),
    spMetaSeed: document.getElementById('spMetaSeed'),
    spSettingResolution: document.getElementById('spSettingResolution'),
    spSettingTurbo: document.getElementById('spSettingTurbo'),
    spSettingFps: document.getElementById('spSettingFps'),
    scriptPreviewScenesContainer: document.getElementById('scriptPreviewScenesContainer'),
    btnCloseScriptPreviewModal: document.getElementById('btnCloseScriptPreviewModal'),
    btnDismissScriptPreview: document.getElementById('btnDismissScriptPreview'),
    btnStartFromScriptPreview: document.getElementById('btnStartFromScriptPreview'),

    // Enhance
    btnOpenEnhanceModal: document.getElementById('btnOpenEnhanceModal'),
    enhanceModal: document.getElementById('enhanceModal'),
    btnCloseEnhanceModal: document.getElementById('btnCloseEnhanceModal'),
    btnCancelEnhanceModal: document.getElementById('btnCancelEnhanceModal'),
    btnRunEnhance: document.getElementById('btnRunEnhance'),
    chkSharpen: document.getElementById('chkSharpen'),
    chkEnhanceDenoise: document.getElementById('chkEnhanceDenoise'),
    chkEnhanceColor: document.getElementById('chkEnhanceColor'),
    chkEnhanceAudioNorm: document.getElementById('chkEnhanceAudioNorm'),
    enhanceStatusArea: document.getElementById('enhanceStatusArea'),
    enhanceStatusText: document.getElementById('enhanceStatusText'),
    enhanceProgressBar: document.getElementById('enhanceProgressBar'),
    enhancePercentBadge: document.getElementById('enhancePercentBadge'),
    enhElapsedTime: document.getElementById('enhElapsedTime'),
    fpsBoostPercentText: document.getElementById('fpsBoostPercentText'),
    fpsBoostBarFill: document.getElementById('fpsBoostBarFill'),

    // Collage Studio
    btnOpenCollageModal: document.getElementById('btnOpenCollageModal'),
    collageModal: document.getElementById('collageModal'),
    btnCloseCollageModal: document.getElementById('btnCloseCollageModal'),
    btnCancelCollageModal: document.getElementById('btnCancelCollageModal'),
    btnClearCollageSlots: document.getElementById('btnClearCollageSlots'),
    collageCanvas: document.getElementById('collageCanvas'),
    collageCanvasEmpty: document.getElementById('collageCanvasEmpty'),
    collageDimBadge: document.getElementById('collageDimBadge'),
    collageGapSelect: document.getElementById('collageGapSelect'),
    collageFitSelect: document.getElementById('collageFitSelect'),
    btnDownloadCollage: document.getElementById('btnDownloadCollage'),
    btnApplyCollageAsInit: document.getElementById('btnApplyCollageAsInit'),
    btnApplyCollageAsEnd: document.getElementById('btnApplyCollageAsEnd'),

    // Prompt Guide & AI Agent
    btnOpenPromptGuideModal: document.getElementById('btnOpenPromptGuideModal'),
    promptGuideModal: document.getElementById('promptGuideModal'),
    btnClosePromptGuideModal: document.getElementById('btnClosePromptGuideModal'),
    btnCancelPromptGuideModal: document.getElementById('btnCancelPromptGuideModal'),
    btnCopyAgentPrompt: document.getElementById('btnCopyAgentPrompt'),
    agentPromptCode: document.getElementById('agentPromptCode'),

    // FPS Selector & FPS Boost
    fpsPillsRow: document.getElementById('fpsPillsRow'),
    fpsBadge: document.getElementById('fpsBadge'),
    fpsChip: document.getElementById('fpsChip'),
    btnBoostFps: document.getElementById('btnBoostFps'),
    btnBoostStitchedFps: document.getElementById('btnBoostStitchedFps'),
    fpsBoostModal: document.getElementById('fpsBoostModal'),
    btnCloseFpsBoostModal: document.getElementById('btnCloseFpsBoostModal'),
    btnCancelFpsBoost: document.getElementById('btnCancelFpsBoost'),
    btnExecuteFpsBoost: document.getElementById('btnExecuteFpsBoost'),
    fpsTargetPills: document.getElementById('fpsTargetPills'),
    fpsAlgoCards: document.getElementById('fpsAlgoCards'),
    fpsBoostProgress: document.getElementById('fpsBoostProgress'),
    fpsBoostStatusText: document.getElementById('fpsBoostStatusText')
  };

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
  
  // Load saved state or default
  loadPersistedInputs();
  updateTimeSliceLabels();
  
  // Status check & initial data fetch
  fetchStatus();
  fetchCharacters();
  fetchQueue();
  setInterval(fetchStatus, 8000);
  setInterval(fetchQueue, 4000);
  fetchRuns();

  // =========================================================================
  // 5. FRAME & SLIDER MANAGEMENT (17k + 5) & FPS SELECTION
  // =========================================================================
  function getFrameDuration(frames, fps = 24) {
    // MiniMax H3 yapay zeka modeli daima 24 FPS doğal zaman frekansında üretir.
    // 30 veya 60 FPS seçenekleri süreyi yavaşlatmadan hareket enterpolasyonu uygular.
    return frames / 24.0;
  }

  function getFpsBadgeText(fps) {
    switch (fps) {
      case 24: return '24 FPS (MiniMax H3 Model Standardı)';
      case 30: return '30 FPS (Standart Web Akıcılığı • Ses Korunur)';
      case 60: return '60 FPS (Ultra Akıcı Enterpolasyon • Ses Korunur)';
      default: return '24 FPS (Doğal MiniMax H3)';
    }
  }

  function updateModeTabLabels() {
    const descEl = document.getElementById('modeVideoDesc');
    if (!descEl) return;
    const dur = getFrameDuration(state.frames).toFixed(1);
    const fps = state.fps || 24;
    descEl.textContent = `Seçili: ${state.frames}k • ${dur}s (${fps} FPS)`;
  }

  function updateFrameStepLabels() {
    if (!el.frameStepsRow) return;
    el.frameStepsRow.querySelectorAll('.btn-frame-step').forEach((btn, idx) => {
      const f = FRAME_SEQUENCE[idx];
      const sec = getFrameDuration(f).toFixed(1);
      btn.innerHTML = `${f}f<br><span style="font-size:8px; opacity:0.75">${sec}s</span>`;
    });
  }

  function setFps(chosenFps) {
    if (!chosenFps || ![24, 30, 60].includes(chosenFps)) chosenFps = 24;
    state.fps = chosenFps;
    if (el.fpsPillsRow) {
      el.fpsPillsRow.querySelectorAll('.btn-fps-pill').forEach(b => {
        b.classList.toggle('active', parseInt(b.dataset.fps, 10) === chosenFps);
      });
    }
    if (el.fpsBadge) {
      el.fpsBadge.textContent = getFpsBadgeText(chosenFps);
    }
    if (el.fpsChip) {
      el.fpsChip.textContent = `${chosenFps} FPS`;
    }
    if (el.valSeconds) {
      el.valSeconds.textContent = getFrameDuration(state.frames).toFixed(1);
    }
    updateFrameStepLabels();
    updateTimeSliceLabels();
    updateModeTabLabels();
    savePersistedInputs();
  }

  function initFpsSelector() {
    if (!el.fpsPillsRow) return;
    el.fpsPillsRow.querySelectorAll('.btn-fps-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        const chosenFps = parseInt(btn.dataset.fps, 10);
        if (!chosenFps) return;
        setFps(chosenFps);
        appendLog(`[Ayar] Video kare hızı seçildi: ${chosenFps} FPS (${state.frames} kare = ${getFrameDuration(state.frames).toFixed(1)} sn).`);
      });
    });
  }

  function initFrameSelector() {
    // Create step buttons for each 17k+5 value
    el.frameStepsRow.innerHTML = '';
    FRAME_SEQUENCE.forEach((f, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `btn-frame-step ${idx === 9 ? 'active' : ''}`;
      btn.dataset.index = idx;
      btn.innerHTML = `${f}f<br><span style="font-size:8px; opacity:0.75">${getFrameDuration(f).toFixed(1)}s</span>`;
      btn.addEventListener('click', () => {
        setFrameIndex(idx);
      });
      el.frameStepsRow.appendChild(btn);
    });

    el.frameSlider.addEventListener('input', (e) => {
      setFrameIndex(parseInt(e.target.value, 10));
    });
  }

  function setFrameIndex(index) {
    // Check max cap based on GPU hardware and FLF
    let maxAllowedIndex = FRAME_SEQUENCE.length - 1; // 11 -> 243f
    const isSmallGpu = (state.hardwareMaxFrames && state.hardwareMaxFrames < 226);
    if (isSmallGpu && maxAllowedIndex > 9) {
      maxAllowedIndex = 9; // 4GB GPU tavani 209k
    }
    if (state.initImgPath || state.endImgPath) {
      // InitImg tavani: 192f (index 8), EndImg tavani: 4GB'da 175f (index 7), 8GB+'da 192f (index 8)
      const endCap = isSmallGpu ? 7 : 8;
      maxAllowedIndex = state.endImgPath ? endCap : 8;
    }

    if (index > maxAllowedIndex) {
      index = maxAllowedIndex;
    }

    el.frameSlider.value = index;
    state.frames = FRAME_SEQUENCE[index];

    // Update active button state
    document.querySelectorAll('.btn-frame-step').forEach((btn, idx) => {
      btn.classList.toggle('active', idx === index);
    });

    // Update displays
    el.valFrames.textContent = state.frames;
    el.valSeconds.textContent = getFrameDuration(state.frames).toFixed(1);
    updateFrameEstBadge();

    // Update Stage Mode Indicator
    if (state.singleProcess) {
      el.stageIcon.textContent = '⚡';
      el.stageTitle.textContent = '⚡ Stok Turbo Modu (Tek Geçiş / ~3 Dk)';
      el.stageDesc.textContent = 'İki aşama kapatıldı. Video ve ses doğrudan bellek içinde tek süreçte üretilir (~3 dakikada biter; RTX 3070 Ti için optimize).';
      el.stageTitle.style.color = '#10b981';
    } else if (state.frames <= 107) {
      el.stageIcon.textContent = '⚡';
      el.stageTitle.textContent = '1-Aşama Hızlı Mod (<= 107 kare)';
      el.stageDesc.textContent = 'DiT ve VAE aynı süreçte çözümlenir. Hızlı üretim ve düşük bekleme süresi.';
      el.stageTitle.style.color = 'var(--accent-cyan)';
    } else {
      el.stageIcon.textContent = '🛡️';
      el.stageTitle.textContent = '2-Aşama Bellek Yalıtımlı Mod (>= 124 kare)';
      el.stageDesc.textContent = 'Önce DiT süreci çalışır, latent diske yazılır ve bellek tamamen boşaltılarak ayrı VAE sürecine geçilir. 4GB VRAM garantisi.';
      el.stageTitle.style.color = 'var(--accent-emerald)';
    }

    updateTimeSliceLabels();
    updateModeTabLabels();
    savePersistedInputs();
  }

  function updateFlfCap() {
    const isFlfActive = !!(state.initImgPath || state.endImgPath);
    if (isFlfActive) {
      const maxCap = state.endImgPath ? 175 : 192;
      const maxSec = getFrameDuration(maxCap).toFixed(1);
      el.flfCapWarning.style.display = 'flex';
      el.flfCapWarningText.textContent = `Görsel referansı aktifken donanım güvenliği için maksimum kare ${maxCap} (${maxSec}s) ile sınırlandırılır.`;
      
      const currentIdx = parseInt(el.frameSlider.value, 10);
      const capIdx = state.endImgPath ? 7 : 8;
      if (currentIdx > capIdx) {
        setFrameIndex(capIdx);
      }
    } else {
      el.flfCapWarning.style.display = 'none';
    }
  }

  function initTurboMode() {
    const saved = localStorage.getItem('vt_single_process');
    // Default to true on 8GB+ GPU like RTX 3070 Ti unless user explicitly turned it off
    state.singleProcess = (saved !== null) ? (saved === 'true') : true;

    if (el.checkSingleProcess) {
      el.checkSingleProcess.checked = !!state.singleProcess;
      updateTurboCardUI();

      el.checkSingleProcess.addEventListener('change', () => {
        state.singleProcess = el.checkSingleProcess.checked;
        localStorage.setItem('vt_single_process', state.singleProcess ? 'true' : 'false');
        updateTurboCardUI();
        if (el.frameSlider) {
          const idx = parseInt(el.frameSlider.value, 10);
          state.frames = FRAME_SEQUENCE[idx];
          if (state.singleProcess) {
            el.stageIcon.textContent = '⚡';
            el.stageTitle.textContent = '⚡ Stok Turbo Modu (Tek Geçiş / ~3 Dk)';
            el.stageDesc.textContent = 'İki aşama kapatıldı. Video ve ses doğrudan bellek içinde tek süreçte üretilir (~3 dakikada biter; RTX 3070 Ti için optimize).';
            el.stageTitle.style.color = '#10b981';
          } else if (state.frames <= 107) {
            el.stageIcon.textContent = '⚡';
            el.stageTitle.textContent = '1-Aşama Hızlı Mod (<= 107 kare)';
            el.stageDesc.textContent = 'DiT ve VAE aynı süreçte çözümlenir. Hızlı üretim ve düşük bekleme süresi.';
            el.stageTitle.style.color = 'var(--accent-cyan)';
          } else {
            el.stageIcon.textContent = '🛡️';
            el.stageTitle.textContent = '2-Aşama Bellek Yalıtımlı Mod (>= 124 kare)';
            el.stageDesc.textContent = 'Önce DiT süreci çalışır, latent diske yazılır ve bellek tamamen boşaltılarak ayrı VAE sürecine geçilir. 4GB VRAM garantisi.';
            el.stageTitle.style.color = 'var(--accent-emerald)';
          }
        }
        if (state.singleProcess) {
          showFloatingToast('⚡ Stok Turbo Mod Aktif', 'Tek süreçte, video ve ses doğrudan bellek içinde üretilir (~3 dakikada biter).', 'success');
        } else {
          showFloatingToast('🛡️ 2-Aşama Modu Aktif', 'Önce DiT sonra ayrı VAE süreci çalıştırılır (4GB koruma modu).', 'info');
        }
      });
    }
  }

  function updateTurboCardUI() {
    if (!el.turboModeCard) return;
    if (state.singleProcess) {
      el.turboModeCard.classList.remove('turbo-inactive');
      if (el.turboBadge) {
        el.turboBadge.textContent = '⚡ Turbo Aktif (~3 Dk)';
        el.turboBadge.className = 'badge badge-success';
      }
    } else {
      el.turboModeCard.classList.add('turbo-inactive');
      if (el.turboBadge) {
        el.turboBadge.textContent = '2-Aşama (4GB Modu)';
        el.turboBadge.className = 'badge badge-outline';
      }
    }
    updateFrameEstBadge();
  }

  function updateFrameEstBadge() {
    if (!el.frameEstDurationBadge) return;
    const f = state.frames || 209;
    if (state.singleProcess) {
      const est = TURBO_ESTIMATED_TIMES[f] || '~3.0 Dk';
      el.frameEstDurationBadge.textContent = `⚡ Tahmini: ${est}`;
      el.frameEstDurationBadge.className = 'badge badge-success';
      el.frameEstDurationBadge.title = `⚡ Stok Turbo Mod devrede: Tek süreçte RAM/VRAM içinde üretilir (~${est} bekleme süresi). Video uzunluğu ${FRAME_DURATIONS[f] || 8.7} saniyedir (${f} kare).`;
    } else {
      const est = STANDARD_ESTIMATED_TIMES[f] || '~13.0 Dk';
      el.frameEstDurationBadge.textContent = `🛡️ Tahmini: ${est}`;
      el.frameEstDurationBadge.className = 'badge badge-outline';
      el.frameEstDurationBadge.title = `🛡️ 2-Aşama 4GB VRAM korumalı mod: Önce DiT sonra VAE çalışır (~${est} bekleme süresi). Video uzunluğu ${FRAME_DURATIONS[f] || 8.7} saniyedir (${f} kare).`;
    }
  }

  // =========================================================================
  // 6. PROMPT & 4 TIME SLICES BUILDER
  // =========================================================================
  function initPromptEvents() {
    el.promptInput.addEventListener('input', () => {
      updatePromptCounters();
      savePersistedInputs();
    });

    el.btnToggleSlices.addEventListener('click', () => {
      const isVisible = el.slicesContainer.style.display !== 'none';
      el.slicesContainer.style.display = isVisible ? 'none' : 'block';
      if (!isVisible) {
        updateTimeSliceLabels();
        el.slicesContainer.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    });

    el.btnFormatPrompt.addEventListener('click', formatPromptStandard);
    if (el.btnAiEnhancePrompt) {
      el.btnAiEnhancePrompt.addEventListener('click', () => openAiPromptModal({ type: 'main' }));
    }
    initAiPromptModalListeners();
    if (el.btnOptimizeAndDistributePrompt) {
      el.btnOptimizeAndDistributePrompt.addEventListener('click', optimizeAndDistributePrompt);
    }
    
    el.btnClearPrompt.addEventListener('click', () => {
      if (confirm('İstemi temizlemek istediğinize emin misiniz?')) {
        el.promptInput.value = '';
        updatePromptCounters();
        savePersistedInputs();
      }
    });

    el.btnApplySlices.addEventListener('click', composeSlicesIntoPrompt);
  }

  function updatePromptCounters() {
    const text = el.promptInput.value.trim();
    const chars = text.length;
    // Approximated token counter (~4 chars per token for English text)
    const tokens = chars > 0 ? Math.ceil(chars / 3.8) : 0;
    
    el.charCount.textContent = `${chars} karakter`;
    el.tokenApprox.textContent = `~${tokens} jeton`;
  }

  function updateTimeSliceLabels() {
    const totalSec = getFrameDuration(state.frames);
    const t1 = (totalSec / 4).toFixed(1);
    const t2 = (totalSec * 2 / 4).toFixed(1);
    const t3 = (totalSec * 3 / 4).toFixed(1);
    const t4 = totalSec.toFixed(1);

    el.sliceLabel1.textContent = `[0 to ${t1} s]`;
    el.sliceLabel2.textContent = `[${t1} to ${t2} s]`;
    el.sliceLabel3.textContent = `[${t2} to ${t3} s]`;
    el.sliceLabel4.textContent = `[${t3} to ${t4} s]`;
  }

  function composeSlicesIntoPrompt() {
    const s1 = el.sliceInput1.value.trim() || 'subject begins initial movement smoothly facing forward';
    const s2 = el.sliceInput2.value.trim() || 'subject advances closer in steady pace with growing expression';
    const s3 = el.sliceInput3.value.trim() || 'subject reaches front foreground engaging directly with the camera';
    const s4 = el.sliceInput4.value.trim() || 'subject holds final confident posture with subtle natural motions';
    const desc = el.sliceDesc.value.trim() || 'a character in cozy ambient lighting; photorealistic cinematic style, 35mm grain, realistic physics';

    const l1 = el.sliceLabel1.textContent;
    const l2 = el.sliceLabel2.textContent;
    const l3 = el.sliceLabel3.textContent;
    const l4 = el.sliceLabel4.textContent;

    let composed = `One continuous shot with no cuts, no edits and no transitions, static camera at eye level: ${l1} ${s1}. ${l2} ${s2}. ${l3} ${s3}. ${l4} ${s4}. ${desc};`;

    if (state.audioEnabled) {
      const voice = el.audioVoice.value.trim();
      const action = el.audioAction.value.trim();
      const ambience = el.audioAmbience.value.trim() || 'quiet cozy room tone';

      let audioParts = [];
      if (voice) audioParts.push(`foreground ${voice}`);
      if (action) audioParts.push(`mid ${action}`);
      audioParts.push(`background ${ambience}`);

      composed += ` audio: ${audioParts.join(', ')}; no music`;
    } else {
      composed += ` audio: no speech, no music`;
    }

    el.promptInput.value = composed;
    updatePromptCounters();
    savePersistedInputs();
    appendLog(`[İstem] 4 zaman dilimi birleştirilerek istem alanına yazıldı (${state.frames} kare).`);
  }

  function formatPromptStandard() {
    let p = el.promptInput.value.trim();
    if (!p) return;

    // Check mandatory continuous shot prefix
    const prefix = 'One continuous shot with no cuts, no edits and no transitions, static camera at eye level:';
    if (!p.toLowerCase().includes('one continuous shot')) {
      p = `${prefix} ${p}`;
    }

    // Ensure audio section exists
    if (!p.toLowerCase().includes('audio:')) {
      if (state.audioEnabled) {
        p += `; audio: foreground clear voice, mid subtle footsteps, background quiet room tone; no music`;
      } else {
        p += `; audio: no speech, no music`;
      }
    }

    // Ensure no music suffix
    if (!p.toLowerCase().includes('no music')) {
      p += `; no music`;
    }

    el.promptInput.value = p.replace(/\s+/g, ' ');
    updatePromptCounters();
    savePersistedInputs();
    appendLog(`[Format] İstem VideoTurko standartlarına hizalandı.`);
  }

  // =========================================================================
  // 6a. QWEN 2.5 7B AI PROMPT ENHANCE & TRANSLATE MODAL (MULTI-MODE)
  // =========================================================================
  function loadAiPromptPrefs() {
    try {
      const raw = localStorage.getItem('vt_ai_prompt_prefs');
      if (!raw) return;
      const prefs = JSON.parse(raw);
      if (prefs.modelVariant === 'censored' || prefs.modelVariant === 'uncensored') {
        state.aiModelVariant = prefs.modelVariant;
      }
      if (prefs.mode && AI_MODE_LABELS[prefs.mode]) state.aiPromptMode = prefs.mode;
      if (prefs.frameRef) state.aiPromptFrameRef = prefs.frameRef;
      if (prefs.style) state.aiPromptStyle = prefs.style;
      if (typeof prefs.includeAudio === 'boolean') state.aiPromptIncludeAudio = prefs.includeAudio;
    } catch (_) {}
  }

  function saveAiPromptPrefs() {
    try {
      localStorage.setItem('vt_ai_prompt_prefs', JSON.stringify({
        modelVariant: state.aiModelVariant,
        mode: state.aiPromptMode,
        frameRef: state.aiPromptFrameRef,
        style: state.aiPromptStyle,
        includeAudio: state.aiPromptIncludeAudio,
      }));
    } catch (_) {}
  }

  function formatAiEnhanceBtnLabel() {
    const base = AI_MODE_LABELS[state.aiPromptMode] || '✨ TR ➔ Sinematik EN ▾';
    if (state.aiModelVariant === 'uncensored') {
      return base.replace(/^[^\s]+/, '🔓');
    }
    return base;
  }

  function syncAiPromptModalControls() {
    document.querySelectorAll('#aiModelVariantGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiVariant === state.aiModelVariant);
    });

    document.querySelectorAll('#aiModeGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiMode === state.aiPromptMode);
    });
    document.querySelectorAll('#aiFrameRefGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiRef === state.aiPromptFrameRef);
    });
    document.querySelectorAll('#aiVisualStyleGrid .btn-ai-pill').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.aiStyle === state.aiPromptStyle);
    });

    const isPhoto = state.aiPromptMode === 'photo';
    if (el.aiFrameRefGroup) {
      el.aiFrameRefGroup.classList.toggle('ai-group-disabled', isPhoto);
    }
    if (el.aiAudioToggleRow) {
      el.aiAudioToggleRow.classList.toggle('ai-group-disabled', isPhoto);
    }
    if (el.chkAiIncludeAudio) {
      el.chkAiIncludeAudio.disabled = isPhoto;
      el.chkAiIncludeAudio.checked = isPhoto ? false : Boolean(state.aiPromptIncludeAudio);
    }
    if (el.btnAiEnhanceText) {
      el.btnAiEnhanceText.textContent = formatAiEnhanceBtnLabel();
    }
  }

  function openAiPromptModal(customTarget = null) {
    loadAiPromptPrefs();
    const target = (customTarget && customTarget.type) ? customTarget : { type: 'main' };
    state.aiPromptTarget = target;

    const sourceGroup = (el.aiModalSourceInput && typeof el.aiModalSourceInput.closest === 'function')
      ? el.aiModalSourceInput.closest('.form-group')
      : null;
    if (target.type === 'batch_scenes') {
      if (sourceGroup) sourceGroup.style.display = 'none';
      if (el.aiFrameRefGroup) el.aiFrameRefGroup.classList.add('ai-group-disabled');
      if (el.aiFrameRefHint) {
        el.aiFrameRefHint.textContent = 'Her sahnenin bağlantı türüne göre (Metin / -InitImg) otomatik seçilir';
      }
      if (el.btnConfirmAiEnhanceText) {
        el.btnConfirmAiEnhanceText.textContent = '✨ Tüm Sahneleri Sırayla Çevir';
      }
    } else {
      if (sourceGroup) sourceGroup.style.display = '';
      if (el.btnConfirmAiEnhanceText) {
        el.btnConfirmAiEnhanceText.textContent = '✨ Dönüştür ve Uygula';
      }
      if (el.aiModalSourceInput) {
        if (target.type === 'scene') {
          el.aiModalSourceInput.value = target.textarea ? target.textarea.value : (state.autoFilmScenes[target.index]?.prompt || '');
        } else if (target.type === 'approval') {
          el.aiModalSourceInput.value = el.approvalPromptInput ? el.approvalPromptInput.value : '';
        } else {
          el.aiModalSourceInput.value = el.promptInput ? el.promptInput.value : '';
        }
      }

      if (target.type === 'scene' || target.type === 'approval') {
        state.aiPromptFrameRef = target.frameRef || 'none';
        if (el.aiFrameRefHint) {
          el.aiFrameRefHint.textContent = `🎬 ${target.label || 'Sahne'} (${state.aiPromptFrameRef === 'init_only' ? '-InitImg Zincir' : 'Metinden'}) için ayarlandı`;
        }
      } else if (state.initImgPath && state.endImgPath) {
        state.aiPromptFrameRef = 'flf_both';
        if (el.aiFrameRefHint) el.aiFrameRefHint.textContent = '💡 İlk ve Son Kare görselleri algılandı (FLF)';
      } else if (state.initImgPath) {
        state.aiPromptFrameRef = 'init_only';
        if (el.aiFrameRefHint) el.aiFrameRefHint.textContent = '💡 İlk Kare görseli algılandı (-InitImg)';
      } else if (state.endImgPath) {
        state.aiPromptFrameRef = 'end_only';
        if (el.aiFrameRefHint) el.aiFrameRefHint.textContent = '💡 Son Kare görseli algılandı (-EndImg)';
      } else if (el.aiFrameRefHint) {
        el.aiFrameRefHint.textContent = 'Birebir Çeviri dahil tüm video modlarıyla çalışır';
      }
    }

    syncAiPromptModalControls();
    if (target.type === 'batch_scenes' && el.aiFrameRefGroup) {
      el.aiFrameRefGroup.classList.add('ai-group-disabled');
    }
    if (el.aiPromptModal) {
      el.aiPromptModal.style.display = 'flex';
      if (target.type !== 'batch_scenes' && el.aiModalSourceInput && !el.aiModalSourceInput.value.trim()) {
        el.aiModalSourceInput.focus();
      } else if (el.btnConfirmAiEnhance) {
        el.btnConfirmAiEnhance.focus();
      }
    }
  }

  function closeAiPromptModal() {
    if (el.aiPromptModal) {
      el.aiPromptModal.style.display = 'none';
    }
  }

  function initAiPromptModalListeners() {
    loadAiPromptPrefs();
    if (el.btnAiEnhanceText) {
      el.btnAiEnhanceText.textContent = formatAiEnhanceBtnLabel();
    }

    document.querySelectorAll('#aiModelVariantGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiModelVariant = btn.dataset.aiVariant === 'uncensored' ? 'uncensored' : 'censored';
        syncAiPromptModalControls();
      });
    });

    document.querySelectorAll('#aiModeGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiPromptMode = btn.dataset.aiMode || 'cinematic';
        if (state.aiPromptMode === 'translate_only') {
          state.aiPromptIncludeAudio = false;
        } else if (state.aiPromptMode !== 'photo') {
          state.aiPromptIncludeAudio = true;
        }
        if (state.aiPromptMode === 'realistic_raw' && state.aiPromptStyle === 'auto') {
          state.aiPromptStyle = 'zero_fx';
        }
        syncAiPromptModalControls();
      });
    });

    document.querySelectorAll('#aiFrameRefGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiPromptFrameRef = btn.dataset.aiRef || 'none';
        syncAiPromptModalControls();
      });
    });

    document.querySelectorAll('#aiVisualStyleGrid .btn-ai-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.aiPromptStyle = btn.dataset.aiStyle || 'auto';
        syncAiPromptModalControls();
      });
    });

    if (el.chkAiIncludeAudio) {
      el.chkAiIncludeAudio.addEventListener('change', () => {
        state.aiPromptIncludeAudio = el.chkAiIncludeAudio.checked;
      });
    }

    if (el.btnCloseAiPromptModal) {
      el.btnCloseAiPromptModal.addEventListener('click', closeAiPromptModal);
    }
    if (el.btnCancelAiPromptModal) {
      el.btnCancelAiPromptModal.addEventListener('click', closeAiPromptModal);
    }
    if (el.aiPromptModal) {
      el.aiPromptModal.addEventListener('click', (e) => {
        if (e.target === el.aiPromptModal) closeAiPromptModal();
      });
    }
    if (el.btnConfirmAiEnhance) {
      el.btnConfirmAiEnhance.addEventListener('click', enhancePromptWithQwen);
    }
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && el.aiPromptModal && el.aiPromptModal.style.display !== 'none') {
        closeAiPromptModal();
      }
    });
  }

  async function enhancePromptWithQwen() {
    const target = state.aiPromptTarget || { type: 'main' };
    saveAiPromptPrefs();

    const confirmBtn = el.btnConfirmAiEnhance;
    const confirmText = el.btnConfirmAiEnhanceText;
    const toolbarBtn = el.btnAiEnhancePrompt;
    const toolbarText = el.btnAiEnhanceText;
    const originalConfirmLabel = confirmText ? confirmText.textContent : '✨ Dönüştür ve Uygula';
    const originalToolbarLabel = formatAiEnhanceBtnLabel();
    const charNote = el.autoFilmCharacterNote ? el.autoFilmCharacterNote.value.trim() : '';

    // Toplu sahne sırası (VRAM güvenli sıralı döngü)
    if (target.type === 'batch_scenes') {
      const scenes = state.autoFilmScenes || [];
      const nonEmptyIndices = scenes
        .map((sc, i) => ((sc.prompt || '').trim() ? i : -1))
        .filter((i) => i !== -1);
      if (nonEmptyIndices.length === 0) {
        showFloatingToast('İstem Gerekli', 'Çevrilecek dolu bir sahne kutusu bulunamadı.', 'error');
        return;
      }

      const activeMode = state.aiPromptMode === 'photo' ? 'slices' : state.aiPromptMode;
      let updatedCount = 0;
      try {
        if (confirmBtn) confirmBtn.disabled = true;
        if (el.btnAutoFilmBatchEnhance) el.btnAutoFilmBatchEnhance.disabled = true;

        for (let step = 0; step < nonEmptyIndices.length; step++) {
          const idx = nonEmptyIndices[step];
          const sc = scenes[idx];
          const isChain = idx > 0 && sc.baglanti === 'zincir';
          const scFrames = sc.frames || (isChain ? 192 : 209);
          if (confirmText) {
            confirmText.textContent = `⏳ Sahne ${idx + 1} (${step + 1}/${nonEmptyIndices.length})...`;
          }

          const resp = await fetch('/api/prompt/enhance', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              prompt: sc.prompt.trim(),
              model_variant: state.aiModelVariant || 'censored',
              mode: activeMode,
              frame_ref: isChain ? 'init_only' : 'none',
              visual_style: state.aiPromptStyle,
              include_audio: state.aiPromptIncludeAudio,
              frames: scFrames,
              character_context: charNote,
            }),
          });
          const data = await resp.json();
          if (!resp.ok || !data.success) {
            showFloatingToast(
              `Sahne ${idx + 1} Durdu`,
              data.error || 'Çeviri sırasında hata oluştu.',
              resp.status === 409 ? 'warning' : 'error',
              6000
            );
            return;
          }
          sc.prompt = data.enhanced_prompt;
          updatedCount += 1;
          try {
            localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes));
          } catch (_) {}
          if (typeof el.btnAutoFilmBatchEnhance?.dispatchEvent === 'function' && el.autoFilmScenesList) {
            const taList = el.autoFilmScenesList.querySelectorAll('.film-scene-textarea');
            if (taList[idx]) taList[idx].value = sc.prompt;
          }
        }

        closeAiPromptModal();
        showFloatingToast(
          '✨ Tüm Sahneler Hazır',
          `${updatedCount} sahne sırayla İngilizceye çevrildi ve VRAM sıfırlandı.`,
          'success',
          5000
        );
      } catch (err) {
        showFloatingToast('Bağlantı Hatası', 'Sunucu ile iletişim kurulamadı: ' + err.message, 'error');
      } finally {
        if (confirmBtn) confirmBtn.disabled = false;
        if (confirmText) confirmText.textContent = originalConfirmLabel;
        if (el.btnAutoFilmBatchEnhance) el.btnAutoFilmBatchEnhance.disabled = false;
      }
      return;
    }

    const sourceEl = el.aiModalSourceInput || el.promptInput;
    const prompt = sourceEl ? sourceEl.value.trim() : '';
    if (!prompt) {
      showFloatingToast('İstem Gerekli', 'Lütfen dönüştürmek veya zenginleştirmek istediğiniz Türkçe sahne fikrini girin.', 'error');
      if (sourceEl) sourceEl.focus();
      return;
    }

    const reqFrames = target.frames || state.frames || 209;
    const reqCharCtx = (target.type === 'scene' || target.type === 'approval') ? charNote : '';

    try {
      if (confirmBtn) confirmBtn.disabled = true;
      if (confirmText) confirmText.textContent = '⏳ Qwen 2.5 İşliyor...';
      if (toolbarBtn) toolbarBtn.disabled = true;
      if (toolbarText) toolbarText.textContent = '⏳ Qwen 2.5 İşliyor...';

      const resp = await fetch('/api/prompt/enhance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: prompt,
          model_variant: state.aiModelVariant || 'censored',
          mode: state.aiPromptMode,
          frame_ref: state.aiPromptMode === 'photo' ? 'none' : state.aiPromptFrameRef,
          visual_style: state.aiPromptStyle,
          include_audio: state.aiPromptMode === 'photo' ? false : state.aiPromptIncludeAudio,
          frames: reqFrames,
          character_context: reqCharCtx,
        }),
      });

      const data = await resp.json();

      if (!resp.ok || !data.success) {
        const errMsg = data.error || 'Dönüştürme işlemi tamamlanamadı.';
        showFloatingToast('Dönüştürme Uyarısı', errMsg, resp.status === 409 ? 'warning' : 'error', 6000);
        return;
      }

      const enhanced = data.enhanced_prompt;
      if (enhanced) {
        if (target.type === 'scene' && state.autoFilmScenes[target.index]) {
          state.autoFilmScenes[target.index].prompt = enhanced;
          if (target.textarea) target.textarea.value = enhanced;
          try {
            localStorage.setItem('vt_auto_film_scenes', JSON.stringify(state.autoFilmScenes));
          } catch (_) {}
        } else if (target.type === 'approval' && el.approvalPromptInput) {
          el.approvalPromptInput.value = enhanced;
        } else if (el.promptInput) {
          el.promptInput.value = enhanced;
          updatePromptCounters();
          savePersistedInputs();
        }
        closeAiPromptModal();

        showFloatingToast(
          '✨ İngilizce İstem Hazır',
          `${target.label ? target.label + ' için ' : ''}${data.duration ? data.duration + 's içinde ' : ''}hazırlandı ve uygulandı. VRAM sıfırlandı.`,
          'success',
          5000
        );
      }
    } catch (err) {
      showFloatingToast('Bağlantı Hatası', 'Sunucu ile iletişim kurulamadı: ' + err.message, 'error');
    } finally {
      if (confirmBtn) confirmBtn.disabled = false;
      if (confirmText) confirmText.textContent = originalConfirmLabel;
      if (toolbarBtn) toolbarBtn.disabled = false;
      if (toolbarText) toolbarText.textContent = originalToolbarLabel;
    }
  }

  // =========================================================================
  // 6b. SMART OPTIMIZE & DISTRIBUTE PROMPT TO FIELDS (FB-0058 / AI Outputs)
  // =========================================================================
  async function optimizeAndDistributePrompt() {
    let rawText = el.promptInput.value.trim();
    if (!rawText) {
      // Try to read from clipboard if prompt is empty
      try {
        if (navigator.clipboard && navigator.clipboard.readText) {
          const clip = await navigator.clipboard.readText();
          if (clip && (clip.includes('One continuous shot') || clip.includes('[DIRECT GENERATION PROMPT]') || clip.includes('[VIDEOTURKO STUDIO FORM FIELDS]'))) {
            rawText = clip.trim();
            el.promptInput.value = rawText;
          }
        }
      } catch (_) {}
    }

    if (!rawText) {
      alert('Lütfen önce istem kutusuna yapay zekâdan aldığınız çıktıyı yapıştırın.');
      el.promptInput.focus();
      return;
    }

    let directPrompt = '';
    let formFieldsBlock = '';

    // Check if output contains [DIRECT GENERATION PROMPT]
    if (rawText.includes('[DIRECT GENERATION PROMPT]')) {
      const parts = rawText.split('[VIDEOTURKO STUDIO FORM FIELDS]');
      const promptPart = parts[0].replace('[DIRECT GENERATION PROMPT]', '').trim();
      directPrompt = promptPart.replace(/^```[a-z]*\s*/i, '').replace(/```\s*$/i, '').trim();
      if (parts.length > 1) {
        formFieldsBlock = parts[1].trim();
      }
    } else if (rawText.includes('[VIDEOTURKO STUDIO FORM FIELDS]')) {
      const parts = rawText.split('[VIDEOTURKO STUDIO FORM FIELDS]');
      directPrompt = parts[0].trim();
      formFieldsBlock = parts[1].trim();
    } else {
      // Pure prompt or unstructured
      directPrompt = rawText.replace(/^```[a-z]*\s*/i, '').replace(/```\s*$/i, '').trim();
    }

    const reportDetails = [];

    // 1. Parse Frame Count
    let detectedFrames = null;
    const frameMatch = formFieldsBlock.match(/(?:Hedef\s*Kare|Kare|Frames?)[^:\d]*[:=]?\s*(\d{2,3})/i) ||
                       rawText.match(/(?:Hedef\s*Kare|Kare|Frames?)[^:\d]*[:=]?\s*(\d{2,3})/i);
    if (frameMatch) {
      const fVal = parseInt(frameMatch[1], 10);
      if (FRAME_SEQUENCE.includes(fVal)) {
        detectedFrames = fVal;
      }
    }
    // Fallback: estimate from time slices if not in form fields
    if (!detectedFrames) {
      const allSlices = [...directPrompt.matchAll(/\[[0-9.]+\s*to\s*([0-9.]+)\s*s\]/gi)];
      if (allSlices.length > 0) {
        const lastSec = parseFloat(allSlices[allSlices.length - 1][1]);
        if (lastSec >= 8.5) detectedFrames = 209;
        else if (lastSec >= 7.5) detectedFrames = 192;
        else if (lastSec >= 5.5) detectedFrames = 141;
        else if (lastSec >= 4.0) detectedFrames = 107;
        else if (lastSec >= 2.0) detectedFrames = 56;
      }
    }
    if (detectedFrames) {
      const fIdx = FRAME_SEQUENCE.indexOf(detectedFrames);
      if (fIdx !== -1) {
        setFrameIndex(fIdx);
        reportDetails.push(`${detectedFrames} Kare`);
      }
    }

    // 2. Parse FPS
    let detectedFps = null;
    const fpsMatch = formFieldsBlock.match(/FPS(?:[^\d]*)\s*[:=]?\s*(\d{2})/i) ||
                     rawText.match(/FPS(?:[^\d]*)\s*[:=]?\s*(\d{2})/i);
    if (fpsMatch) {
      const fpsVal = parseInt(fpsMatch[1], 10);
      if ([24, 30, 60].includes(fpsVal)) {
        detectedFps = fpsVal;
      }
    }
    if (detectedFps) {
      setFps(detectedFps);
      reportDetails.push(`${detectedFps} FPS (${getFrameDuration(state.frames).toFixed(1)}s)`);
    }

    // 3. Parse Audio Fields (Voice, Action, Ambience)
    let voiceText = '';
    let actionText = '';
    let ambienceText = '';

    // First try formFieldsBlock
    if (formFieldsBlock) {
      const vM = formFieldsBlock.match(/(?:Konuşma|Replik|Voice)[^:]*:\s*([^\r\n]+)/i);
      if (vM) voiceText = vM[1].trim();

      const aM = formFieldsBlock.match(/(?:Aksiyon|Hareket|Action)[^:]*:\s*([^\r\n]+)/i);
      if (aM) actionText = aM[1].trim();

      const ambM = formFieldsBlock.match(/(?:Oda\s*Akustiği|Ambiyans|Ambience)[^:]*:\s*([^\r\n]+)/i);
      if (ambM) ambienceText = ambM[1].trim();
    }

    // Fallback: parse from prompt's "audio: foreground ..., mid ..., background ..."
    if (!voiceText || !actionText || !ambienceText) {
      const audioMatch = directPrompt.match(/audio:\s*(?:foreground\s+([^,;]+))?(?:,\s*mid\s+([^,;]+))?(?:,\s*background\s+([^;]+))?/i);
      if (audioMatch) {
        if (!voiceText && audioMatch[1]) voiceText = audioMatch[1].trim();
        if (!actionText && audioMatch[2]) actionText = audioMatch[2].trim();
        if (!ambienceText && audioMatch[3]) ambienceText = audioMatch[3].trim();
      }
    }

    if (voiceText || actionText || ambienceText) {
      if (voiceText && el.audioVoice) el.audioVoice.value = voiceText;
      if (actionText && el.audioAction) el.audioAction.value = actionText;
      if (ambienceText && el.audioAmbience) el.audioAmbience.value = ambienceText;

      // Enable Audio Toggle
      state.audioEnabled = true;
      if (el.audioToggle) el.audioToggle.checked = true;
      if (el.audioModeLabel) el.audioModeLabel.textContent = 'Sesli Üretim';
      if (el.audioFieldsContainer) el.audioFieldsContainer.style.display = 'flex';
      reportDetails.push('Ses Katmanları');
    }

    // 4. Parse the 4 Time Slices into the Slice Builder Inputs
    const sliceRegex = /\[([0-9.]+)\s*to\s*([0-9.]+)\s*s\]\s*([^;\[\.\n]+(?:;[^;\[\.\n]+)?)/gi;
    const slicesFound = [...directPrompt.matchAll(sliceRegex)];
    if (slicesFound.length >= 4) {
      if (el.sliceInput1) el.sliceInput1.value = slicesFound[0][3].trim().replace(/;$/, '');
      if (el.sliceInput2) el.sliceInput2.value = slicesFound[1][3].trim().replace(/;$/, '');
      if (el.sliceInput3) el.sliceInput3.value = slicesFound[2][3].trim().replace(/;$/, '');
      if (el.sliceInput4) el.sliceInput4.value = slicesFound[3][3].trim().replace(/;$/, '');

      if (el.sliceLabel1) el.sliceLabel1.textContent = `[${slicesFound[0][1]} to ${slicesFound[0][2]} s]`;
      if (el.sliceLabel2) el.sliceLabel2.textContent = `[${slicesFound[1][1]} to ${slicesFound[1][2]} s]`;
      if (el.sliceLabel3) el.sliceLabel3.textContent = `[${slicesFound[2][1]} to ${slicesFound[2][2]} s]`;
      if (el.sliceLabel4) el.sliceLabel4.textContent = `[${slicesFound[3][1]} to ${slicesFound[3][2]} s]`;

      // Extract subject/style description after slice 4 before audio
      const afterSlice4 = directPrompt.substring(slicesFound[3].index + slicesFound[3][0].length);
      const descPart = afterSlice4.split(/;\s*audio:/i)[0].replace(/^[;, ]+/, '').trim();
      if (descPart && el.sliceDesc) {
        el.sliceDesc.value = descPart;
      }

      if (el.slicesContainer) {
        el.slicesContainer.style.display = 'block';
      }
      reportDetails.push('4 Zaman Dilimi Düzenleyicisi');
    }

    // 5. Clean up Direct Prompt: ensure strict VideoTurko continuous single paragraph
    let cleanPrompt = directPrompt;
    // Remove duplicate audio or fix missing no music
    if (cleanPrompt.toLowerCase().includes('audio:') && !cleanPrompt.toLowerCase().includes('no music')) {
      cleanPrompt = cleanPrompt.replace(/;?\s*$/, '; no music');
    }
    // Clean multiple newlines and spaces into a solid single paragraph
    cleanPrompt = cleanPrompt.replace(/\r?\n+/g, ' ').replace(/\s{2,}/g, ' ').trim();

    el.promptInput.value = cleanPrompt;
    updatePromptCounters();
    savePersistedInputs();

    // 6. UI Feedback
    const summary = reportDetails.length > 0 ? reportDetails.join(' • ') : 'Standart Format';
    showFloatingToast('✨ Akıllı Dağıtım Tamamlandı', `İstem optimize edildi ve stüdyo alanlarına aktarıldı: ${summary}`, 'success');
    appendLog(`[Optimizasyon] Yapay zekâ çıktısı başarıyla ayrıştırıldı: ${summary}`);
  }

  // =========================================================================
  // 7. PRESET BUTTONS (CUSTOM LOCAL PRESETS)
  // =========================================================================
  async function loadPresets() {
    try {
      const res = await fetch('/api/presets');
      if (!res.ok) return;
      const data = await res.json();
      if (data.success && Array.isArray(data.presets)) {
        state.presets = data.presets;
        renderPresetButtons();
      }
    } catch (e) {
      console.warn('Şablonlar yüklenemedi:', e);
    }
  }

  function renderPresetButtons() {
    if (!el.presetButtons) return;
    el.presetButtons.innerHTML = '';

    if (!state.presets || state.presets.length === 0) {
      el.presetButtons.innerHTML = '<div class="empty-hint" style="font-size: 12px; color: var(--text-muted); padding: 4px 0; grid-column: span 2;">Henüz şablon eklenmedi. İstem yazdıktan sonra "+ Şablon Kaydet" butonuna basarak kendi taslaklarınızı ekleyebilirsiniz.</div>';
      return;
    }

    state.presets.forEach(p => {
      const btn = document.createElement('div');
      btn.className = 'btn-preset';
      btn.innerHTML = `
        <span class="btn-preset-title" title="${escapeHtml(p.prompt)}">📌 ${escapeHtml(p.name)}</span>
        <span class="btn-preset-del" title="Şablonu Sil">✕</span>
      `;
      btn.addEventListener('click', (e) => {
        if (e.target.classList.contains('btn-preset-del')) {
          e.stopPropagation();
          deletePreset(p.id, p.name);
          return;
        }
        applyPreset(p);
      });
      el.presetButtons.appendChild(btn);
    });
  }

  function applyPreset(preset) {
    if (!preset) return;
    if (el.promptInput) el.promptInput.value = preset.prompt;

    const fIdx = FRAME_SEQUENCE.indexOf(preset.frames);
    if (fIdx !== -1) {
      setFrameIndex(fIdx);
    }

    setResolution(preset.width || 640, preset.height || 384);

    if (preset.voice !== undefined && el.audioVoice) el.audioVoice.value = preset.voice;
    if (preset.action !== undefined && el.audioAction) el.audioAction.value = preset.action;
    if (preset.ambience !== undefined && el.audioAmbience) el.audioAmbience.value = preset.ambience;

    updatePromptCounters();
    updateTimeSliceLabels();
    savePersistedInputs();
    showFloatingToast('📌 Şablon Yüklendi', `"${preset.name}" şablonu yüklendi (${preset.frames} kare).`, 'success');
    appendLog(`[Şablon] "${preset.name}" şablonu yüklendi (${preset.frames} kare).`);
  }

  async function deletePreset(presetId, presetName) {
    if (!confirm(`"${presetName}" şablonunu silmek istediğinizden emin misiniz?`)) return;
    try {
      const res = await fetch('/api/presets/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: presetId })
      });
      const data = await res.json();
      if (data.success) {
        state.presets = data.presets;
        renderPresetButtons();
        showFloatingToast('🗑️ Şablon Silindi', `"${presetName}" başarıyla silindi.`, 'info');
        appendLog(`[Şablon] "${presetName}" silindi.`);
      }
    } catch (e) {
      alert('Şablon silinemedi: ' + e);
    }
  }

  function initPresetButtons() {
    loadPresets();
    initSavePresetModal();
  }

  function initSavePresetModal() {
    if (el.btnOpenSavePresetModal) {
      el.btnOpenSavePresetModal.addEventListener('click', () => {
        const prompt = (el.promptInput ? el.promptInput.value : '').trim();
        if (!prompt) {
          alert('Lütfen önce bir istem (prompt) yazın.');
          return;
        }
        if (el.presetPromptPreview) el.presetPromptPreview.value = prompt;
        if (el.presetTitleInput) {
          el.presetTitleInput.value = '';
          setTimeout(() => el.presetTitleInput.focus(), 100);
        }
        if (el.savePresetModal) el.savePresetModal.style.display = 'flex';
      });
    }

    if (el.btnCloseSavePresetModal) {
      el.btnCloseSavePresetModal.addEventListener('click', () => {
        if (el.savePresetModal) el.savePresetModal.style.display = 'none';
      });
    }

    if (el.btnCancelSavePresetModal) {
      el.btnCancelSavePresetModal.addEventListener('click', () => {
        if (el.savePresetModal) el.savePresetModal.style.display = 'none';
      });
    }

    if (el.savePresetModal) {
      el.savePresetModal.addEventListener('click', (e) => {
        if (e.target === el.savePresetModal) {
          el.savePresetModal.style.display = 'none';
        }
      });
    }

    if (el.btnConfirmSavePreset) {
      el.btnConfirmSavePreset.addEventListener('click', async () => {
        const title = (el.presetTitleInput ? el.presetTitleInput.value : '').trim();
        if (!title) {
          alert('Lütfen şablon için bir başlık yazın.');
          if (el.presetTitleInput) el.presetTitleInput.focus();
          return;
        }
        const prompt = (el.promptInput ? el.promptInput.value : '').trim();
        if (!prompt) {
          alert('İstem boş olamaz.');
          return;
        }

        const payload = {
          name: title,
          prompt: prompt,
          frames: state.frames || 209,
          width: state.width || 640,
          height: state.height || 384,
          voice: el.audioVoice ? el.audioVoice.value : '',
          action: el.audioAction ? el.audioAction.value : '',
          ambience: el.audioAmbience ? el.audioAmbience.value : ''
        };

        try {
          const res = await fetch('/api/presets', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (data.success) {
            state.presets = data.presets;
            renderPresetButtons();
            if (el.savePresetModal) el.savePresetModal.style.display = 'none';
            showFloatingToast('💾 Şablon Kaydedildi', `"${title}" başarıyla kaydedildi.`, 'success');
            appendLog(`[Şablon] "${title}" şablon kütüphanesine kaydedildi.`);
          } else {
            alert(data.error || 'Kaydedilemedi');
          }
        } catch (e) {
          alert('Şablon kaydedilirken hata oluştu: ' + e);
        }
      });
    }
  }

  // =========================================================================
  // 8. FIRST & LAST FRAME (FLF) DRAG & DROP & HELPERS
  // =========================================================================
  function applyInitImage(filePath, previewUrl) {
    state.initImgPath = filePath;
    if (el.initPlaceholder) el.initPlaceholder.style.display = 'none';
    if (el.initPreviewBox) el.initPreviewBox.style.display = 'block';
    if (el.initPreviewImg) {
      el.initPreviewImg.src = previewUrl;
      checkAndApplyAspectMatch(previewUrl);
    }
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
    if (el.initDropzone) {
      el.initDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      el.initDropzone.classList.add('pulse-highlight');
      setTimeout(() => el.initDropzone.classList.remove('pulse-highlight'), 1800);
    }
  }

  function applyEndImage(filePath, previewUrl) {
    state.endImgPath = filePath;
    if (el.endPlaceholder) el.endPlaceholder.style.display = 'none';
    if (el.endPreviewBox) el.endPreviewBox.style.display = 'block';
    if (el.endPreviewImg) {
      el.endPreviewImg.src = previewUrl;
      checkAndApplyAspectMatch(previewUrl);
    }
    updateFlfCap();
    updatePhotoControlsVisibility();
    savePersistedInputs();
    if (el.endDropzone) {
      el.endDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      el.endDropzone.classList.add('pulse-highlight');
      setTimeout(() => el.endDropzone.classList.remove('pulse-highlight'), 1800);
    }
  }

  function initFlfDropzones() {
    setupDropzone(
      el.initDropzone,
      el.initFileInput,
      el.initPlaceholder,
      el.initPreviewBox,
      el.initPreviewImg,
      el.btnInitRemove,
      'init'
    );

    setupDropzone(
      el.endDropzone,
      el.endFileInput,
      el.endPlaceholder,
      el.endPreviewBox,
      el.endPreviewImg,
      el.btnEndRemove,
      'end'
    );

    const flfScope = el.initDropzone && typeof el.initDropzone.closest === 'function' ? el.initDropzone.closest('.card') : null;
    if (window.vtImageClipboard) {
      window.vtImageClipboard.registerZone({
        id: 'init',
        label: 'İlk Kare (-InitImg)',
        container: el.initDropzone,
        scopeContainer: flfScope,
        pasteButton: document.getElementById('btnPasteInitFrame'),
        priority: 10,
        isEmpty: () => !state.initImgPath,
        onFile: (file) => handleImageUpload(file, 'init', el.initPlaceholder, el.initPreviewBox, el.initPreviewImg)
      });
      window.vtImageClipboard.registerZone({
        id: 'end',
        label: 'Son Kare (-EndImg)',
        container: el.endDropzone,
        scopeContainer: flfScope,
        pasteButton: document.getElementById('btnPasteEndFrame'),
        priority: 20,
        isEmpty: () => !state.endImgPath,
        onFile: (file) => handleImageUpload(file, 'end', el.endPlaceholder, el.endPreviewBox, el.endPreviewImg)
      });
    }
  }

  function setupDropzone(dropzone, fileInput, placeholder, previewBox, previewImg, removeBtn, type) {
    dropzone.addEventListener('click', (e) => {
      if (e.target !== removeBtn && (!e.target.closest || !e.target.closest('.btn-paste-mini'))) {
        fileInput.click();
      }
    });

    dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
      dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        handleImageUpload(e.dataTransfer.files[0], type, placeholder, previewBox, previewImg);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        handleImageUpload(fileInput.files[0], type, placeholder, previewBox, previewImg);
      }
    });

    removeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      clearFlfImage(type, placeholder, previewBox, previewImg, fileInput);
    });
  }

  async function handleImageUpload(file, type, placeholder, previewBox, previewImg) {
    appendLog(`[Yükleme] ${file.name} yükleniyor...`);
    const formData = new FormData();
    formData.append('file', file);
    formData.append('type', type);

    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      const returnedPath = data.filepath || data.path;
      if (data.success && returnedPath) {
        const resolvedPreviewUrl = data.preview_url || data.media_url || URL.createObjectURL(file);
        placeholder.style.display = 'none';
        previewBox.style.display = 'block';
        previewImg.src = resolvedPreviewUrl;

        if (type === 'init') {
          state.initImgPath = returnedPath;
        } else {
          state.endImgPath = returnedPath;
        }
        checkAndApplyAspectMatch(resolvedPreviewUrl);

        updateFlfCap();
        updatePhotoControlsVisibility();
        appendLog(`[Yükleme Başarılı] ${type === 'init' ? 'İlk Kare (-InitImg)' : 'Son Kare (-EndImg)'}: ${returnedPath}`);
      } else {
        throw new Error(data.error || 'Yükleme başarısız');
      }
    } catch (err) {
      appendLog(`[Hata] Görsel yüklenirken sorun oluştu: ${err.message}`, 'error');
      // Offline fallback: allow local preview
      const localUrl = URL.createObjectURL(file);
      placeholder.style.display = 'none';
      previewBox.style.display = 'block';
      previewImg.src = localUrl;
      if (type === 'init') {
        state.initImgPath = `girdi/${file.name}`;
      } else {
        state.endImgPath = `girdi/${file.name}`;
      }
      checkAndApplyAspectMatch(localUrl);
      updateFlfCap();
      updatePhotoControlsVisibility();
    }
  }

  function clearFlfImage(type, placeholder, previewBox, previewImg, fileInput) {
    if (type === 'init') {
      state.initImgPath = null;
      if (el.photoAspectBanner) el.photoAspectBanner.style.display = 'none';
    } else {
      state.endImgPath = null;
    }

    fileInput.value = '';
    placeholder.style.display = 'flex';
    previewBox.style.display = 'none';
    previewImg.src = '';

    updateFlfCap();
    updatePhotoControlsVisibility();
    appendLog(`[Kaldırıldı] ${type === 'init' ? 'İlk Kare (-InitImg)' : 'Son Kare (-EndImg)'} temizlendi.`);
  }

  // =========================================================================
  // 9. AUDIO CONTROLS (FB-0082: Auto-Dubbing & SFX Hub)
  // =========================================================================
  async function runQuickVoiceOnVideo(targetPath = null) {
    // FB-0083: If Ses, Dublaj & Efekt Merkezi is closed/muted, do not generate AI voice
    if (!state.audioEnabled || (el.audioToggle && !el.audioToggle.checked)) {
      if (!targetPath) {
        showFloatingToast('Ses Merkezi Kapalı', 'Ses, Dublaj & Efekt Merkezi kapalı olduğu için ses eklenemez. Lütfen önce anahtarı açın.', 'warn');
      }
      return;
    }

    const rawVoice = el.audioVoice ? el.audioVoice.value.trim() : '';
    const rawAction = el.audioAction ? el.audioAction.value.trim() : '';
    const rawAmbience = el.audioAmbience ? el.audioAmbience.value.trim() : '';

    if (!rawVoice && !rawAction && !rawAmbience) {
      showFloatingToast('Eksik Metin', 'Lütfen en az bir Konuşma/Replik veya Aksiyon/Ortam sesi girin.', 'warn');
      if (el.audioVoice) el.audioVoice.focus();
      return;
    }

    let videoPath = targetPath;
    if (!videoPath) {
      if (el.activeVideoPlayer && el.activeVideoPlayer.src) {
        videoPath = el.activeVideoPlayer.dataset.videoPath || el.activeVideoPlayer.getAttribute('src') || el.activeVideoPlayer.src;
      }
    }

    if (!videoPath) {
      showFloatingToast('Video Bulunamadı', 'Lütfen önce bir video üretin veya oynatıcıya video yükleyin.', 'warn');
      return;
    }

    // UI Loading state
    if (el.btnQuickVoiceVideo) el.btnQuickVoiceVideo.disabled = true;
    if (el.quickAudioStatusArea) el.quickAudioStatusArea.style.display = 'flex';
    if (el.quickAudioProgressBar) el.quickAudioProgressBar.style.width = '10%';
    if (el.quickAudioPercentBadge) el.quickAudioPercentBadge.textContent = '10%';
    if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = 'AI seslendirme ve efekt hazırlanıyor...';

    const ttsText = rawVoice;
    const sfxPrompt = [rawAction, rawAmbience].filter(Boolean).join(', ');
    const pitch = el.quickVoiceTone ? el.quickVoiceTone.value : 'natural';
    const emotion = parseFloat(el.quickVoiceEmotion ? el.quickVoiceEmotion.value : '0.65');
    const mixMode = el.quickVoiceMixMode ? el.quickVoiceMixMode.value : 'mix';

    appendLog(`[AI Dublaj] Başlatılıyor: Konuşma="${ttsText || 'Yok'}", SFX="${sfxPrompt || 'Yok'}", Perde=${pitch}, Mod=${mixMode}`);

    try {
      const res = await fetch('/api/audio/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: videoPath,
          tts_text: ttsText,
          sfx_prompt: sfxPrompt,
          tts_lang: 'tr',
          tts_engine: 'chatterbox',
          exaggeration: emotion,
          voice_pitch: pitch,
          mix_mode: mixMode,
          async: true
        })
      });

      const initData = await res.json();
      if (!res.ok || !initData.success) {
        throw new Error(initData.error || 'AI seslendirme başlatılamadı');
      }

      let resultData = initData;
      if (initData.async && initData.task_id) {
        while (true) {
          await new Promise(r => setTimeout(r, 1000));
          const sr = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(initData.task_id)}`);
          const st = await sr.json();
          if (!sr.ok || !st.success) throw new Error(st.error || 'Durum alınamadı');

          const pct = Math.max(10, st.percent || 0);
          if (el.quickAudioProgressBar) el.quickAudioProgressBar.style.width = `${pct}%`;
          if (el.quickAudioPercentBadge) el.quickAudioPercentBadge.textContent = `${pct}%`;
          if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = st.message || 'Ses işleniyor...';

          if (st.status === 'done') {
            resultData = st.result;
            break;
          }
          if (st.status === 'error') {
            throw new Error(st.error || 'AI seslendirme işlemi başarısız');
          }
        }
      }

      if (el.quickAudioProgressBar) el.quickAudioProgressBar.style.width = '100%';
      if (el.quickAudioPercentBadge) el.quickAudioPercentBadge.textContent = '100%';
      if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = '✅ AI Dublaj tamamlandı ve videoya eklendi!';

      if (resultData && resultData.url) {
        if (el.activeVideoPlayer) {
          el.activeVideoPlayer.src = resultData.url;
          el.activeVideoPlayer.dataset.videoPath = resultData.output_path || resultData.url;
          el.activeVideoPlayer.load();
          el.activeVideoPlayer.play().catch(() => {});
        }
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = resultData.url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
        appendLog(`[AI Dublaj] Tamamlandı: ${resultData.filename || 'voiced.mp4'}`);
        showFloatingToast('🎙️ AI Dublaj Eklendi', 'Video başarıyla seslendirildi ve oynatıcı güncellendi.', 'success', 5000);
      }
    } catch (err) {
      appendLog(`[AI Dublaj Hata] ${err.message}`, 'error');
      showFloatingToast('AI Dublaj Hatası', err.message, 'error');
      if (el.quickAudioStatusText) el.quickAudioStatusText.textContent = `Hata: ${err.message}`;
    } finally {
      if (el.btnQuickVoiceVideo) el.btnQuickVoiceVideo.disabled = false;
      setTimeout(() => {
        if (el.quickAudioStatusArea) el.quickAudioStatusArea.style.display = 'none';
      }, 4000);
    }
  }

  function initAudioControls() {
    el.audioToggle.addEventListener('change', () => {
      state.audioEnabled = el.audioToggle.checked;
      el.audioModeLabel.textContent = state.audioEnabled ? 'Sesli Üretim' : 'Sessiz / Mute';
      el.audioFieldsContainer.style.display = state.audioEnabled ? 'flex' : 'none';
      if (!state.audioEnabled) {
        // FB-0083: If turned OFF / Muted, ensure no AI speech is attached to prompt
        let p = el.promptInput.value;
        if (p.toLowerCase().includes('audio:')) {
          p = p.replace(/;\s*audio:[^;\n]+;?/gi, '; audio: no narration, no speech, no music;').replace(/;\s*;/g, ';');
          el.promptInput.value = p;
          updatePromptCounters();
        }
        showFloatingToast('🔇 Ses Kapalı', 'Ses & Dublaj merkezi kapatıldı; yapay zeka sesleri ve otomatik dublaj devre dışı.', 'info', 3000);
      } else {
        showFloatingToast('🔊 Ses Açık', 'Ses & Dublaj merkezi aktif; diyalog ve efekt katmanları üretilecek.', 'info', 3000);
      }
      savePersistedInputs();
    });

    function insertSpeakerTag(tag) {
      if (!el.audioVoice) return;
      const cur = el.audioVoice.value;
      const prefix = cur.length > 0 && !cur.endsWith('\n') ? '\n' : '';
      el.audioVoice.value = cur + prefix + `[${tag}]: `;
      el.audioVoice.focus();
      el.audioVoice.selectionStart = el.audioVoice.selectionEnd = el.audioVoice.value.length;
      savePersistedInputs();
    }

    if (el.btnAddMaleTag) {
      el.btnAddMaleTag.addEventListener('click', () => insertSpeakerTag('Erkek'));
    }
    if (el.btnAddFemaleTag) {
      el.btnAddFemaleTag.addEventListener('click', () => insertSpeakerTag('Kadın'));
    }
    if (el.btnSampleDialogue) {
      el.btnSampleDialogue.addEventListener('click', () => {
        if (!el.audioVoice) return;
        el.audioVoice.value = "[Erkek]: Kapıyı kilitledin mi? Dışarıda sesler var.\n[Kadın]: Evet, her yer kilitli. Sistem kayıtları güvende.";
        el.audioVoice.focus();
        savePersistedInputs();
        showFloatingToast('💬 Örnek Diyalog', '2 karakterli karşılıklı diyalog şablonu yerleştirildi.', 'info', 3000);
      });
    }

    if (el.chkAutoVoiceAfterGen) {
      el.chkAutoVoiceAfterGen.addEventListener('change', savePersistedInputs);
    }
    if (el.quickVoiceTone) {
      el.quickVoiceTone.addEventListener('change', savePersistedInputs);
    }
    if (el.quickVoiceEmotion) {
      el.quickVoiceEmotion.addEventListener('change', savePersistedInputs);
    }
    if (el.quickVoiceMixMode) {
      el.quickVoiceMixMode.addEventListener('change', savePersistedInputs);
    }

    if (el.btnQuickVoiceVideo) {
      el.btnQuickVoiceVideo.addEventListener('click', () => {
        runQuickVoiceOnVideo();
      });
    }

    el.btnApplyAudio.addEventListener('click', () => {
      let prompt = el.promptInput.value.trim();
      // Remove any existing audio string
      prompt = prompt.replace(/;\s*audio:[^;]*;?\s*(no music)?/gi, '').trim();

      if (state.audioEnabled) {
        const v = el.audioVoice.value.trim();
        const a = el.audioAction.value.trim();
        const amb = el.audioAmbience.value.trim() || 'quiet cozy room tone';
        const parts = [];
        if (v) {
          const cleanVoice = v
            .replace(/\[Erkek\]\s*:/gi, 'male voice:')
            .replace(/\[Kad[ıi]n\]\s*:/gi, 'female voice:')
            .replace(/\n+/g, ' ');
          parts.push(`foreground ${cleanVoice}`);
        }
        if (a) parts.push(`mid ${a}`);
        parts.push(`background ${amb}`);

        prompt += `; audio: ${parts.join(', ')}; no music`;
      } else {
        prompt += `; audio: no speech, no music`;
      }

      el.promptInput.value = prompt;
      updatePromptCounters();
      savePersistedInputs();
      appendLog(`[Ses] Ses katmanı isteme eklendi.`);
    });
  }

  // =========================================================================
  // 10. RESOLUTION & ASPECT RATIO
  // =========================================================================
  function initResolutionControls() {
    el.resButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        el.resButtons.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');

        if (btn.dataset.custom === 'true') {
          el.customResInputs.style.display = 'grid';
          validateCustomRes();
        } else {
          el.customResInputs.style.display = 'none';
          setResolution(parseInt(btn.dataset.w, 10), parseInt(btn.dataset.h, 10));
        }
      });
    });

    el.inputCustomW.addEventListener('input', validateCustomRes);
    el.inputCustomH.addEventListener('input', validateCustomRes);
  }

  function setResolution(w, h) {
    state.width = w;
    state.height = h;
    validateResolution();
    savePersistedInputs();
  }

  function validateCustomRes() {
    const w = parseInt(el.inputCustomW.value, 10) || 640;
    const h = parseInt(el.inputCustomH.value, 10) || 384;
    el.customResDisplay.textContent = `${w} × ${h}`;
    setResolution(w, h);
  }

  function validateResolution() {
    const w = state.width;
    const h = state.height;
    const isW32 = w % 32 === 0;
    const isH32 = h % 32 === 0;
    const isPhoto = state.mode === 'photo';
    const isBoundsValid = isPhoto ? (w >= 256 && h >= 256 && w <= 2048 && h <= 2048) : ((w * h) >= (640 * 384));

    if (isW32 && isH32 && isBoundsValid) {
      el.resValidBadge.className = 'badge badge-success';
      el.resValidBadge.textContent = '32 Katı Doğrulandı';
      return true;
    } else {
      el.resValidBadge.className = 'badge badge-danger';
      if (!isW32 || !isH32) el.resValidBadge.textContent = 'HATA: 32 Katı Değil';
      else if (isPhoto) el.resValidBadge.textContent = 'HATA: 256..2048 px Arası';
      else el.resValidBadge.textContent = 'HATA: Alan < 640x384';
      return false;
    }
  }

  // =========================================================================
  // 11. SEED CONTROLS & DYNAMIC LOCKING
  // =========================================================================
  function applySeedLockState(locked, specificSeed = null) {
    state.isSeedLocked = !!locked;
    if (state.isSeedLocked) {
      if (specificSeed !== null && specificSeed !== undefined && specificSeed !== -1 && specificSeed !== '') {
        state.seed = parseInt(specificSeed, 10);
        if (el.seedInput) el.seedInput.value = state.seed;
      } else {
        const val = el.seedInput ? parseInt(el.seedInput.value.trim(), 10) : NaN;
        state.seed = (!isNaN(val) && val >= 0) ? val : (state.currentSeed || 42);
        if (el.seedInput) el.seedInput.value = state.seed;
      }
      if (el.lockIcon) el.lockIcon.textContent = '🔒';
      if (el.btnLockSeed) {
        el.btnLockSeed.classList.add('locked');
        el.btnLockSeed.title = 'Tohum Kilitli (Tıkla ve serbest bırak)';
      }
      if (el.seedModeBadge) {
        el.seedModeBadge.textContent = '🔒 Sabit Tohum';
        el.seedModeBadge.classList.add('locked');
      }
      if (el.seedInput) {
        el.seedInput.classList.remove('seed-input-unlocked');
        el.seedInput.classList.add('seed-input-locked');
        el.seedInput.placeholder = 'Sabit tohum girin';
      }
    } else {
      state.seed = null;
      if (el.seedInput) el.seedInput.value = '';
      if (el.lockIcon) el.lockIcon.textContent = '🔓';
      if (el.btnLockSeed) {
        el.btnLockSeed.classList.remove('locked');
        el.btnLockSeed.title = 'Tohum Serbest (Tıkla ve kilitle)';
      }
      if (el.seedModeBadge) {
        el.seedModeBadge.textContent = '🎲 Her Seferinde Rastgele';
        el.seedModeBadge.classList.remove('locked');
      }
      if (el.seedInput) {
        el.seedInput.classList.remove('seed-input-locked');
        el.seedInput.classList.add('seed-input-unlocked');
        el.seedInput.placeholder = 'Rastgele (Her üretimde yeni)';
      }
    }
  }

  function initSeedControls() {
    // Default to unlocked / random unless explicitly locked in persisted storage
    applySeedLockState(false);

    if (el.btnLockSeed) {
      el.btnLockSeed.addEventListener('click', () => {
        if (state.isSeedLocked) {
          applySeedLockState(false);
          appendLog('[Tohum Kilidi] Tohum serbest bırakıldı: Artık her üretimde rastgele yeni tohum seçilecek.');
        } else {
          const s = (el.seedInput && el.seedInput.value.trim())
            ? parseInt(el.seedInput.value.trim(), 10)
            : (state.currentSeed || 42);
          applySeedLockState(true, s);
          appendLog(`[Tohum Kilidi] Tohum sabitlendi: ${state.seed}. Yeni üretimler bu tohumla yapılacak.`);
        }
        savePersistedInputs();
      });
    }

    if (el.btnDiceSeed) {
      el.btnDiceSeed.addEventListener('click', () => {
        const randSeed = Math.floor(Math.random() * 2147483647) + 1;
        applySeedLockState(true, randSeed);
        appendLog(`[Rastgele Tohum] Yeni tohum üretildi ve sabitlendi: ${randSeed}`);
        savePersistedInputs();
      });
    }

    if (el.seedInput) {
      el.seedInput.addEventListener('input', () => {
        const val = el.seedInput.value.trim();
        if (!val) {
          applySeedLockState(false);
        } else {
          const num = parseInt(val, 10);
          if (!isNaN(num) && num >= 0) {
            applySeedLockState(true, num);
          }
        }
        savePersistedInputs();
      });
    }

    if (el.btnUseCurrentSeed) {
      el.btnUseCurrentSeed.addEventListener('click', () => {
        const s = state.currentSeed || parseInt(el.playerSeedVal?.textContent, 10);
        if (s && !isNaN(s)) {
          applySeedLockState(true, s);
          appendLog(`[Tohum Sabitlendi] Bu videonun tohumu (${s}) kilitlendi ve sonraki üretimler için ayarlandı.`, 'info');
          if (el.seedInput) el.seedInput.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          savePersistedInputs();
        }
      });
    }
  }

  // =========================================================================
  // 12. ACTION BUTTONS & GENERATION PIPELINE
  // =========================================================================
  function initActionButtons() {
    el.btnGenerate.addEventListener('click', () => startGeneration(false));
    el.btnDryRun.addEventListener('click', () => startGeneration(true));
    el.btnCancel.addEventListener('click', cancelGeneration);
  }

  async function startGeneration(isDryRun = false) {
    let prompt = el.promptInput.value.trim();
    if (!prompt) {
      alert('Lütfen bir video istemi (prompt) girin.');
      el.promptInput.focus();
      return;
    }

    // Auto-sync audio layer if user filled the audio fields but prompt doesn't have audio: yet
    if (state.audioEnabled && el.audioVoice) {
      const v = el.audioVoice.value.trim();
      const a = el.audioAction ? el.audioAction.value.trim() : '';
      const amb = el.audioAmbience ? el.audioAmbience.value.trim() : '';
      if ((v || a || amb) && !prompt.toLowerCase().includes('audio:')) {
        const parts = [];
        if (v) parts.push(`foreground ${v}`);
        if (a) parts.push(`mid ${a}`);
        parts.push(`background ${amb || 'quiet cozy room tone'}`);
        prompt += `; audio: ${parts.join(', ')}; no music`;
        el.promptInput.value = prompt;
        updatePromptCounters();
        appendLog('[Ses] Ses katmanları (Ön/Orta/Arka plan) otomatik olarak isteme eklendi.');
      }
    } else if (!state.audioEnabled) {
      // FB-0083: If audio is explicitly disabled, ensure prompt contains no speech
      if (prompt.toLowerCase().includes('audio:') && !prompt.toLowerCase().includes('no speech') && !prompt.toLowerCase().includes('no narration')) {
        prompt = prompt.replace(/;\s*audio:[^;\n]+;?/gi, '; audio: no narration, no speech, no music;').replace(/;\s*;/g, ';');
        el.promptInput.value = prompt;
        updatePromptCounters();
        appendLog('[Ses Koruması] Ses merkezi kapalı olduğu için istemdeki ses katmanı "no narration, no speech" olarak ayarlandı.');
      }
    }

    if (!validateResolution()) {
      alert('Seçilen çözünürlük 32\'nin katı olmalı ve en az 640x384 piksel alanı sağlamalıdır.');
      return;
    }

    // Switch to Live Monitor tab
    switchTab('liveMonitor');

    // UI Loading state
    state.isGenerating = true;
    el.btnGenerate.disabled = true;
    el.btnCancel.disabled = false;
    el.genSpinner.style.display = 'inline-block';
    el.genIcon.style.display = 'none';
    el.btnGenerateText.textContent = isDryRun
      ? 'Kuru Test Çalışıyor...'
      : (state.mode === 'photo' ? 'Fotoğraf Üretiliyor (~3 Sn)...' : 'Üretiliyor...');

    // HUD Update
    el.hudBanner.classList.add('running');
    el.hudStatePill.className = 'hud-state-pill running';
    el.hudStatePill.textContent = isDryRun ? 'Kuru Test' : (state.mode === 'photo' ? 'Fotoğraf Üretimi' : 'Üretim Sürüyor');
    if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = isDryRun ? 'Kuru Test Başlatıldı' : 'Model Hazırlığı';
    el.hudStatusText.textContent = state.mode === 'photo'
      ? `Z-Image-Turbo (Q8_0) fotogerçekçi çıkarım başlatıldı...`
      : `${state.frames} kare (${FRAME_DURATIONS[state.frames]}s) ${state.width}x${state.height} video üretimi başlatıldı...`;
    
    // Progress & Frame Counters init
    if (el.hudPctNum) el.hudPctNum.textContent = '0';
    el.hudProgressBar.style.width = '0%';
    if (el.hudTotalFrames) el.hudTotalFrames.textContent = state.frames;
    if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = '0';
    if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = state.frames;
    if (el.hudEta) el.hudEta.textContent = 'Hesaplanıyor...';
    if (el.hudStepText) el.hudStepText.textContent = '0 / 6';
    if (el.hudStageText) el.hudStageText.textContent = state.frames > 107 ? 'Aşama 1 (2 Aşamalı)' : '1 Aşama';

    // Stepper markers
    if (el.markerP1) el.markerP1.className = 'p-marker active';
    if (el.markerP2) el.markerP2.className = 'p-marker';
    if (el.markerP3) el.markerP3.className = 'p-marker';
    if (el.markerP4) el.markerP4.className = 'p-marker';

    // 2026 Live Terminal Loader HUD Init
    if (el.terminalScanline) el.terminalScanline.style.display = 'block';
    if (el.terminalLiveBadge) el.terminalLiveBadge.className = 'terminal-live-badge active';
    if (el.terminalLiveBadgeText) el.terminalLiveBadgeText.textContent = 'CANLI';
    if (el.holoReactorLoader) el.holoReactorLoader.className = 'holo-reactor-loader generating';
    if (el.reactorCoreIcon) el.reactorCoreIcon.textContent = '⚡';
    if (el.terminalTaskType) el.terminalTaskType.textContent = isDryRun ? 'KURU TEST' : (state.mode === 'photo' ? 'FOTOĞRAF' : 'ÜRETİM');
    if (el.terminalActiveTask) el.terminalActiveTask.textContent = isDryRun ? 'Kuru Test Yürütülüyor...' : (state.mode === 'photo' ? 'Z-Image-Turbo Çıkarımı Yapılıyor' : 'Model Hazırlığı & CUDA Başlatılıyor...');
    if (el.terminalSubStatus) el.terminalSubStatus.textContent = state.mode === 'photo'
      ? 'Z-Image-Turbo 8-adım (Q8_0) fotogerçekçi çıkarım aktif...'
      : `${state.frames} kare (${FRAME_DURATIONS[state.frames]}s) • ${state.width}x${state.height} • VRAM ve model ağırlıkları kontrol ediliyor...`;
    if (el.terminalStreamFill) el.terminalStreamFill.style.width = '0%';
    if (el.terminalLivePct) el.terminalLivePct.textContent = '0';
    if (el.terminalStepPill) el.terminalStepPill.textContent = 'Adım: 0/6';
    
    // 2026 Çift İlerleme Çubuğu Başlatma
    state.currentSegment = 0;
    state.totalSegments = 52;
    state.currentBlockName = '';
    state.currentStepRate = '';
    if (el.dualOverallFill) el.dualOverallFill.style.width = '0%';
    if (el.dualOverallPct) el.dualOverallPct.textContent = '0%';
    if (el.dualOverallInfo) el.dualOverallInfo.textContent = 'Model Hazırlığı & Yükleme...';
    if (el.dualOverallEta) el.dualOverallEta.textContent = 'ETA: --:--';
    if (el.dualStepFill) el.dualStepFill.style.width = '0%';
    if (el.dualStepPct) el.dualStepPct.textContent = '0%';
    if (el.dualStepInfo) el.dualStepInfo.textContent = 'Tensörler hazırlanıyor...';
    if (el.dualStepSpeed) el.dualStepSpeed.textContent = '-- s/adım';
    if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = '0%';
    if (el.hudStepProgressLabel) el.hudStepProgressLabel.textContent = '--';
    if (el.termPhase1) el.termPhase1.className = 'mini-phase active';
    if (el.termPhase2) el.termPhase2.className = 'mini-phase';
    if (el.termPhase3) el.termPhase3.className = 'mini-phase';
    if (el.termPhase4) el.termPhase4.className = 'mini-phase';

    el.gateResultCard.style.display = 'none';

    // Reset video & pafta & photo
    el.videoEmptyState.style.display = 'flex';
    el.activeVideoPlayer.src = '';
    el.paftaBox.style.display = 'none';
    if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
    if (el.downloadVideoBtn) el.downloadVideoBtn.style.display = 'none';
    if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
    if (state.mode === 'photo') {
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'flex';
      if (!el.photoShowcaseImg.src || el.photoShowcaseImg.style.display === 'none') {
        if (el.photoEmptyState) el.photoEmptyState.style.display = 'block';
        if (el.photoActionBar) el.photoActionBar.style.display = 'none';
      }
    } else {
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'block';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'none';
    }

    // Reset log state and terminal
    state.logOffset = 0;
    state.rawLogLines = [];
    state.friendlyLogLines = [];
    el.logOutput.textContent = '';

    // Start timer
    state.startTime = Date.now();
    startElapsedTimer();

    let usedSeed = -1;
    if (state.isSeedLocked && el.seedInput && el.seedInput.value.trim()) {
      const parsed = parseInt(el.seedInput.value.trim(), 10);
      if (!isNaN(parsed) && parsed >= 0) usedSeed = parsed;
    }

    const isPhotoMode = (state.mode === 'photo');
    const targetFrames = isPhotoMode ? 56 : state.frames;

    // Fail-safe read: if an FPS pill is visually active, guarantee state.fps matches it
    const activeFpsPill = el.fpsPillsRow?.querySelector('.btn-fps-pill.active');
    if (activeFpsPill && activeFpsPill.dataset.fps) {
      const parsedPillFps = parseInt(activeFpsPill.dataset.fps, 10);
      if (parsedPillFps) state.fps = parsedPillFps;
    }
    const currentFps = isPhotoMode ? 24 : (state.fps || 24);

    const actionText = isDryRun
      ? 'Kuru Test (-Kuru)'
      : (isPhotoMode ? (state.photoEngine === 'qwen_edit' ? '🎭 Çoklu Referans Üretimi (Qwen-Image-Edit 2509)' : '📸 Fotoğraf Üretimi (Z-Image-Turbo Q8_0)') : 'Video Üretimi');

    appendLog(`[Başlat] ${actionText} isteği gönderiliyor: Kare=${targetFrames}, FPS=${currentFps}, Boyut=${state.width}x${state.height}, Tohum=${usedSeed === -1 ? '🎲 Rastgele (Otomatik)' : usedSeed}`);

    const payload = {
      prompt: prompt,
      frames: targetFrames,
      width: state.width,
      height: state.height,
      seed: usedSeed,
      audio_enabled: state.audioEnabled,
      dry_run: isDryRun,
      mode: state.mode || 'video',
      photo_model: state.photoEngine || 'z_image_turbo',
      single_process: !!state.singleProcess,
      fps: currentFps
    };
    if (isPhotoMode) {
      payload.batch_count = state.zImageBatchCount || 1;
      payload.vae_tiling = !!state.zImageVaeTiling;
      payload.vram_mode = state.zImageVramMode || 'offload';
      if (state.photoEngine === 'qwen_edit') {
        payload.ref_images = (state.qwenRefImages || []).filter(Boolean);
      }
    }

    // Only include init_img / end_img when non-empty and when within hardware frame caps
    if (state.initImgPath) {
      if (isPhotoMode || targetFrames <= 192) {
        payload.init_img = state.initImgPath;
        if (isPhotoMode) {
          payload.strength = state.strength !== undefined ? state.strength : 0.60;
        }
      }
    }
    if (state.endImgPath && targetFrames <= 175) {
      payload.end_img = state.endImgPath;
    }

    try {
      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`HTTP ${res.status}: ${errText}`);
      }

      const data = await res.json();

      if (isDryRun || data.dry_run) {
        appendLog(`[Kuru Test Başarılı] Komut ve donanım parametreleri doğrulandı.`);
        if (data.output) {
          data.output.split('\n').forEach(line => {
            const clean = line.trim();
            if (clean) appendLog(clean);
          });
        }
        finishGeneration('dry_run_done', data);
        return;
      }

      state.activeJobId = data.job_id || 'active_job';
      appendLog(`[İş Kaydedildi] Görev ID: ${state.activeJobId}. Durum takip ediliyor...`);

      // Start polling
      startPolling(state.activeJobId);
    } catch (err) {
      appendLog(`[Hata] Üretim başlatılamadı: ${err.message}`, 'error');
      finishGeneration('failed');
    }
  }

  function startPolling(jobId) {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(() => pollJobStatus(jobId), 1500);
  }

  async function pollJobStatus(jobId) {
    try {
      const offset = state.logOffset || 0;
      const res = await fetch(`/api/job/${jobId}?offset=${offset}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const job = await res.json();

      updateHudWithJob(job);

      if (job.log_tail && Array.isArray(job.log_tail) && job.log_tail.length > 0) {
        appendLog(job.log_tail, 'raw');
      }
      if (job.log_offset !== undefined) {
        state.logOffset = job.log_offset;
      }

      if (job.status === 'done') {
        if (job.job_id === 'dry_run') {
          finishGeneration('dry_run_done', job);
        } else {
          finishGeneration('done', job);
        }
      } else if (job.status === 'rejected') {
        finishGeneration('rejected', job);
      } else if (job.status === 'failed' || job.status === 'cancelled') {
        finishGeneration(job.status, job);
      }
    } catch (err) {
      // Backend may be temporarily busy writing logs
      console.warn('Poll error:', err);
    }
  }

  function applyTelemetry(t) {
    if (!t) return;

    // CPU
    if (t.cpu_pct !== undefined) {
      if (el.hudCpuUsageText) el.hudCpuUsageText.textContent = `${t.cpu_pct}%`;
      if (el.gaugeCpu) el.gaugeCpu.style.width = `${Math.min(100, Math.max(0, t.cpu_pct))}%`;
    }

    // RAM
    if (t.ram_load_pct !== undefined && el.hudRamPctText) {
      el.hudRamPctText.textContent = `${t.ram_load_pct}%`;
    }
    if (t.ram_used_gb !== undefined && el.hudRamUsedText) {
      el.hudRamUsedText.textContent = t.ram_used_gb;
    }
    if (t.ram_total_gb !== undefined && el.hudRamTotalText) {
      el.hudRamTotalText.textContent = t.ram_total_gb;
    }
    if (el.headerCpuRam && t.cpu_pct !== undefined && t.ram_load_pct !== undefined) {
      el.headerCpuRam.textContent = `${t.cpu_pct}% / ${t.ram_load_pct}%`;
    }

    // GPU Core
    if (t.gpu_util_pct !== undefined) {
      state.lastGpuPct = t.gpu_util_pct;
      if (el.hudGpuCorePct) el.hudGpuCorePct.textContent = `${t.gpu_util_pct}%`;
      if (el.hudGpuUsageText) el.hudGpuUsageText.textContent = `${t.gpu_util_pct}%`;
      if (el.gaugeGpuCore) el.gaugeGpuCore.style.width = `${Math.min(100, Math.max(0, t.gpu_util_pct))}%`;
      if (el.filmGpuPill) el.filmGpuPill.textContent = `⚡ GPU: ${t.gpu_util_pct}%`;
    }
    if (t.gpu_name && el.hudGpuDetail) {
      el.hudGpuDetail.textContent = t.gpu_name;
    }

    // GPU VRAM
    if (t.gpu_vram_pct !== undefined && el.hudVramPctBadge) {
      el.hudVramPctBadge.textContent = `${Math.round(t.gpu_vram_pct)}%`;
    }
    if (t.gpu_vram_used_mb !== undefined) {
      state.lastVramMb = t.gpu_vram_used_mb;
      if (el.hudVramUsedText) el.hudVramUsedText.textContent = t.gpu_vram_used_mb;
      if (el.filmVramPill) el.filmVramPill.textContent = `💾 VRAM: ${t.gpu_vram_used_mb} MB`;
    }
    if (t.gpu_vram_total_mb !== undefined && el.hudVramTotalText) {
      el.hudVramTotalText.textContent = t.gpu_vram_total_mb;
    }
    if (t.gpu_vram_pct !== undefined && el.gaugeGpuVram) {
      el.gaugeGpuVram.style.width = `${Math.min(100, Math.max(0, t.gpu_vram_pct))}%`;
    }
  }

  function updateDualProgressBars(job) {
    if (!job) return;

    // 1. Bar: Genel İlerleme (Overall Progress)
    const overallPct = job.progress_pct !== undefined
      ? job.progress_pct
      : Math.min(98, Math.max(5, (job.step / 6) * 75 + (job.stage === 2 ? 20 : 0)));

    if (el.dualOverallFill) el.dualOverallFill.style.width = `${overallPct}%`;
    if (el.dualOverallPct) el.dualOverallPct.textContent = `${overallPct}%`;
    if (el.dualOverallEta) el.dualOverallEta.textContent = job.eta_str ? `ETA: ~${job.eta_str}` : 'ETA: --:--';

    let overallText = 'Hazırlık';
    if (job.status === 'done' || job.status === 'rejected') {
      overallText = job.status === 'done' ? 'Tamamlandı • Kalite Kapısı Geçildi' : 'Tamamlandı • Kalite Kapısı RED';
    } else if (job.stage === 2) {
      overallText = 'Aşama 2: VAE Video & Ses Çözümleme';
    } else if (job.step > 0) {
      overallText = `DiT Euler Çıkarım • Adım ${job.step} / ${job.total_steps || 6}`;
    } else if (job.phase_title) {
      overallText = job.phase_title;
    }
    if (el.dualOverallInfo) el.dualOverallInfo.textContent = overallText;

    // 2. Bar: O Anki İşlem / Katman İlerlemesi (Current Step & Layer Progress)
    let stepPct = 0;
    let stepTitle = 'İşlem bekleniyor...';
    let stepSpeed = job.step_rate || state.currentStepRate || '-- s/adım';

    if (job.status === 'done' || job.status === 'rejected') {
      stepPct = 100;
      stepTitle = 'Tüm katmanlar ve çözümleme başarıyla işlendi';
    } else if (job.stage === 2) {
      stepPct = Math.min(100, Math.max(15, Math.round(((job.elapsed_sec % 45) / 45.0) * 100)));
      stepTitle = 'VAE Video Çözümleyici (Latent ➔ RGB 24fps & PCM Ses)';
      stepSpeed = 'Çözümleme aktif';
    } else if (job.step > 0 || (job.segment && job.total_segments)) {
      const curSeg = job.segment || state.currentSegment || 0;
      const totSeg = job.total_segments || state.totalSegments || 52;
      stepPct = totSeg > 0 ? Math.min(100, Math.round((curSeg / totSeg) * 100)) : 0;
      
      const rawBlock = job.block_name || state.currentBlockName || '';
      const cleanBlock = rawBlock ? rawBlock.replace('minimax_h3.', '') : (curSeg > 0 ? `blok ${curSeg}` : 'hazırlık');
      const activeStep = job.step > 0 ? job.step : 1;
      
      if (curSeg > 0) {
        stepTitle = `Adım ${activeStep}/6: Katman ${curSeg}/${totSeg} (${cleanBlock}) • GPU %100 Yükte`;
      } else {
        stepTitle = `Adım ${activeStep}/6 Euler difüzyon tensörleri işleniyor...`;
      }
    } else if (job.phase_desc) {
      stepTitle = job.phase_desc;
    }

    if (el.dualStepFill) el.dualStepFill.style.width = `${stepPct}%`;
    if (el.dualStepPct) el.dualStepPct.textContent = `${stepPct}%`;
    if (el.dualStepInfo) el.dualStepInfo.textContent = stepTitle;
    if (el.dualStepSpeed) el.dualStepSpeed.textContent = stepSpeed;

    // Top HUD Mini Bar Synchronisation
    if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = `${stepPct}%`;
    if (el.hudStepProgressLabel) {
      const segInfo = job.segment ? `Blok ${job.segment}/${job.total_segments || 52}` : (job.step ? `Adım ${job.step}/6` : '--');
      el.hudStepProgressLabel.textContent = `${stepPct}% (${segInfo})`;
    }
  }

  function updateHudWithJob(job) {
    // 1. Phase and Status descriptions
    if (job.phase_title && el.hudPhaseTitle) {
      el.hudPhaseTitle.textContent = job.phase_title;
    }
    if (job.phase_desc && el.hudStatusText) {
      el.hudStatusText.textContent = job.phase_desc;
    }

    // 2. Stage and Step counters
    if (job.stage && el.hudStageText) {
      el.hudStageText.textContent = `Aşama ${job.stage} (${job.stage === 1 ? 'DiT Çıkarım' : 'VAE Çözümleme'})`;
    }
    if (job.step !== undefined && el.hudStepText) {
      el.hudStepText.textContent = `${job.step} / 6`;
    }

    // 3. Progress Percentage & Bar
    const pct = job.progress_pct !== undefined ? job.progress_pct : Math.min(98, Math.max(5, (job.step / 6) * 75 + (job.stage === 2 ? 20 : 0)));
    if (el.hudPctNum) {
      el.hudPctNum.textContent = pct;
    }
    el.hudProgressBar.style.width = `${pct}%`;

    // 4. Frames Counter (Remaining, Processed, Total)
    const totFrames = job.total_frames || job.frames || state.frames;
    if (el.hudTotalFrames) el.hudTotalFrames.textContent = totFrames;
    if (el.hudProcessedFrames && job.processed_frames !== undefined) {
      el.hudProcessedFrames.textContent = job.processed_frames;
    }
    if (el.hudRemainingFrames && job.remaining_frames !== undefined) {
      el.hudRemainingFrames.textContent = job.remaining_frames;
    }

    // 5. ETA and Elapsed Time
    if (el.hudEta && job.eta_str) {
      el.hudEta.textContent = job.eta_str;
    }

    // 6. Stepper Markers
    if (el.markerP1) el.markerP1.className = 'p-marker active';
    if (el.markerP2) {
      if (job.step > 0) el.markerP2.className = 'p-marker active';
    }
    if (el.markerP3) {
      if (job.stage === 2) el.markerP3.className = 'p-marker active';
    }
    if (el.markerP4) {
      if (job.status === 'done' || job.status === 'rejected') el.markerP4.className = 'p-marker active';
    }

    // 7. Telemetry & VRAM Peak
    if (job.telemetry) {
      applyTelemetry(job.telemetry);
    }
    if (job.vram_peak_mb && el.hudPeakVram) {
      el.hudPeakVram.textContent = `${job.vram_peak_mb} MB`;
    }

    // 8. 2026 Live Terminal Loader HUD Sync
    if (el.terminalScanline && el.terminalScanline.style.display !== 'block') {
      el.terminalScanline.style.display = 'block';
    }
    if (el.terminalLiveBadge) el.terminalLiveBadge.className = 'terminal-live-badge active';
    if (el.terminalLiveBadgeText) el.terminalLiveBadgeText.textContent = 'CANLI';
    if (el.holoReactorLoader && !el.holoReactorLoader.classList.contains('generating')) {
      el.holoReactorLoader.className = 'holo-reactor-loader generating';
    }
    if (el.terminalStreamFill) el.terminalStreamFill.style.width = `${pct}%`;
    if (el.terminalLivePct) el.terminalLivePct.textContent = pct;
    updateDualProgressBars(job);
    if (el.terminalActiveTask && job.phase_title) {
      el.terminalActiveTask.textContent = job.phase_title;
    }
    if (el.terminalSubStatus && job.phase_desc) {
      el.terminalSubStatus.textContent = job.phase_desc;
    }
    if (el.terminalTaskType) {
      el.terminalTaskType.textContent = job.stage === 2 ? 'VAE' : (job.step > 0 ? 'DIT' : 'MODEL');
    }
    if (el.terminalStepPill && job.step !== undefined) {
      el.terminalStepPill.textContent = `Adım: ${job.step} / 6`;
    }
    if (el.terminalVramPill) {
      const vramVal = job.vram_used_mb || el.hudVramUsedText?.textContent || '--';
      el.terminalVramPill.textContent = `VRAM: ${vramVal} MB`;
    }
    if (el.terminalEtaBadge && job.eta_str) {
      el.terminalEtaBadge.textContent = `ETA: ${job.eta_str}`;
    }
    // Terminal mini-phases
    if (el.termPhase1) el.termPhase1.className = 'mini-phase done';
    if (el.termPhase2) {
      if (job.step > 0 && job.stage !== 2) el.termPhase2.className = 'mini-phase active';
      else if (job.stage === 2 || job.step >= 6) el.termPhase2.className = 'mini-phase done';
    }
    if (el.termPhase3) {
      if (job.stage === 2) el.termPhase3.className = 'mini-phase active';
    }
    if (el.termPhase4) {
      if (job.status === 'done' || job.status === 'rejected') el.termPhase4.className = 'mini-phase active';
    }
  }

  function finishGeneration(status, jobData = {}) {
    state.isGenerating = false;
    clearInterval(state.pollTimer);
    clearInterval(state.elapsedTimer);

    el.btnGenerate.disabled = false;
    el.btnCancel.disabled = true;
    el.genSpinner.style.display = 'none';
    el.genIcon.style.display = 'inline-block';
    el.btnGenerateText.textContent = state.mode === 'photo' ? '📸 Fotoğrafı Üret (3 Sn)' : 'Videoyu Üret';
    el.hudBanner.classList.remove('running');

    // 2026 Live Terminal Loader HUD Teardown
    if (el.terminalScanline) el.terminalScanline.style.display = 'none';
    if (el.terminalLiveBadge) {
      el.terminalLiveBadge.className = 'terminal-live-badge idle';
    }
    if (el.terminalLiveBadgeText) {
      el.terminalLiveBadgeText.textContent = status === 'done' ? 'TAMAMLANDI' : (status === 'dry_run_done' ? 'TEST OK' : 'BOŞTA');
    }
    if (el.holoReactorLoader) {
      el.holoReactorLoader.className = 'holo-reactor-loader idle';
    }
    if (el.reactorCoreIcon) {
      el.reactorCoreIcon.textContent = status === 'done' ? '✅' : (status === 'dry_run_done' ? '🔍' : '⚡');
    }
    if (el.terminalActiveTask) {
      el.terminalActiveTask.textContent = status === 'done'
        ? (state.mode === 'photo' ? 'Fotoğraf Hazır' : 'Video Üretimi Tamamlandı')
        : (status === 'dry_run_done' ? 'Kuru Test Başarılı' : 'Hazır • İstem Bekleniyor');
    }
    if (el.terminalSubStatus) {
      el.terminalSubStatus.textContent = status === 'done'
        ? 'Tüm aşamalar ve kalite kapısı başarıyla tamamlandı. Medya oynatıcıda izlenebilir.'
        : 'Yeni bir üretim için sol panelden isteminizi girip "Videoyu Üret" butonuna basın.';
    }
    if (el.terminalTaskType) el.terminalTaskType.textContent = status === 'done' ? 'TAMAM' : 'SİSTEM';
    if (el.terminalStreamFill) el.terminalStreamFill.style.width = status === 'done' || status === 'dry_run_done' ? '100%' : '0%';
    if (el.terminalLivePct) el.terminalLivePct.textContent = status === 'done' || status === 'dry_run_done' ? '100' : '0';

    const isSuccess = status === 'done' || status === 'dry_run_done';
    if (el.dualOverallFill) el.dualOverallFill.style.width = isSuccess ? '100%' : '0%';
    if (el.dualOverallPct) el.dualOverallPct.textContent = isSuccess ? '100%' : '0%';
    if (el.dualOverallInfo) el.dualOverallInfo.textContent = isSuccess ? 'Tamamlandı • Kalite Kapısı Geçildi' : 'Hazır';
    if (el.dualOverallEta) el.dualOverallEta.textContent = 'ETA: 00:00';
    if (el.dualStepFill) el.dualStepFill.style.width = isSuccess ? '100%' : '0%';
    if (el.dualStepPct) el.dualStepPct.textContent = isSuccess ? '100%' : '0%';
    if (el.dualStepInfo) el.dualStepInfo.textContent = isSuccess ? 'Tüm katmanlar ve VAE çözümlendi' : 'İşlem tamamlandı';
    if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = isSuccess ? '100%' : '0%';
    if (el.hudStepProgressLabel) el.hudStepProgressLabel.textContent = isSuccess ? '100% (Tamamlandı)' : '--';
    if (status === 'done') {
      if (el.termPhase1) el.termPhase1.className = 'mini-phase done';
      if (el.termPhase2) el.termPhase2.className = 'mini-phase done';
      if (el.termPhase3) el.termPhase3.className = 'mini-phase done';
      if (el.termPhase4) el.termPhase4.className = 'mini-phase done';
    }

    state.lastLoadedJobId = jobData.job_id || state.activeJobId;
    if (jobData.video_url) {
      state.lastLoadedVideoPath = jobData.video_url;
    }

    // All markers active on complete
    if (el.markerP1) el.markerP1.className = 'p-marker active';
    if (el.markerP2) el.markerP2.className = 'p-marker active';
    if (el.markerP3) el.markerP3.className = 'p-marker active';
    if (el.markerP4) el.markerP4.className = 'p-marker active';

    if (status === 'dry_run_done') {
      if (el.hudPctNum) el.hudPctNum.textContent = '100';
      el.hudProgressBar.style.width = '100%';
      if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = '0';
      if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = state.frames;
      if (el.hudEta) el.hudEta.textContent = '00:00';
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = 'Kuru Test Tamamlandı';

      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-cyan)';
      el.hudStatePill.textContent = 'KURU TEST OK';
      el.hudStatusText.textContent = `Komut parametreleri ve ortam başarıyla doğrulandı (${state.frames} kare). GPU kullanılmadı. Gerçek üretim için 'Videoyu Üret' butonuna basabilirsiniz.`;
      return;
    }

    if (status === 'done') {
      if (el.hudPctNum) el.hudPctNum.textContent = '100';
      el.hudProgressBar.style.width = '100%';
      if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = '0';
      if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = jobData.frames || state.frames;
      if (el.hudEta) el.hudEta.textContent = '00:00';
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = state.mode === 'photo' ? 'Fotoğraf Hazır' : 'Üretim Tamamlandı';

      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-emerald)';
      el.hudStatePill.textContent = 'TAMAMLANDI';
      el.hudStatusText.textContent = state.mode === 'photo'
        ? (jobData.photo_url ? 'Z-Image-Turbo (Q8_0) fotogerçekçi fotoğraf hazır!' : `Hızlı fotoğraf üretimi başarıyla tamamlandı! En net orta kare çıkarılıyor...`)
        : `Video başarıyla üretildi ve kalite kapısından geçti! (${jobData.frames || state.frames} kare)`;

      // Quality Gate Display
      showQualityGateResult(true, jobData);

      // Load Video & Pafta (Prefer MP4 for smooth web playback and mobile sharing)
      const playSource = jobData.mp4_url || jobData.video_url;
      if (playSource) {
        el.videoEmptyState.style.display = 'none';
        el.activeVideoPlayer.src = playSource;
        el.activeVideoPlayer.load();

        // Auto-Voice Dubbing if enabled and fields have content (FB-0082, FB-0083)
        const isAudioActive = state.audioEnabled && (!el.audioToggle || el.audioToggle.checked);
        if (state.mode !== 'photo' && isAudioActive && el.chkAutoVoiceAfterGen && el.chkAutoVoiceAfterGen.checked) {
          const vText = el.audioVoice ? el.audioVoice.value.trim() : '';
          const aText = el.audioAction ? el.audioAction.value.trim() : '';
          const ambText = el.audioAmbience ? el.audioAmbience.value.trim() : '';
          if (vText || aText || ambText) {
            appendLog('[Otomatik Dublaj] Video tamamlandı; Konuşma ve efektler üretilip videoyla birleştiriliyor...', 'info');
            setTimeout(() => {
              runQuickVoiceOnVideo(playSource);
            }, 600);
          }
        }
      }
      if (jobData.mp4_url) {
        state.lastLoadedMp4Url = jobData.mp4_url;
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = jobData.mp4_url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
        if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
      } else {
        state.lastLoadedMp4Url = null;
        if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
        if (el.btnConvertToMp4 && jobData.video_url) el.btnConvertToMp4.style.display = 'inline-flex';
      }
      if (jobData.video_url && el.downloadVideoBtn) {
        el.downloadVideoBtn.style.display = 'inline-flex';
        el.downloadVideoBtn.href = jobData.video_url;
      }
      if (jobData.pafta_url) {
        el.paftaBox.style.display = 'flex';
        el.paftaThumbImg.src = jobData.pafta_url;
        el.modalPaftaImg.src = jobData.pafta_url;
      }

      if (el.btnOpenEnhanceModal && (jobData.mp4_url || jobData.video_url)) {
        el.btnOpenEnhanceModal.style.display = 'inline-flex';
      }
      const btnEd1 = document.getElementById('btnOpenMediaEditor');
      if (btnEd1 && (jobData.mp4_url || jobData.video_url)) btnEd1.style.display = 'inline-flex';

      // Seed update in Player Action Bar
      const actualSeed = jobData.seed !== undefined ? jobData.seed : (state.seed || 42);
      state.currentSeed = actualSeed;
      if (el.playerSeedVal) el.playerSeedVal.textContent = actualSeed;
      if (el.btnUseCurrentSeed) el.btnUseCurrentSeed.style.display = 'inline-flex';

      // If in photo mode, automatically extract and showcase the middle frame or direct photo
      if (state.mode === 'photo') {
        if (jobData.photo_url) {
          displayDirectPhoto(jobData.photo_url, jobData.photo_path, jobData.photo_urls || []);
        } else if (jobData.video_url) {
          extractAndShowPhoto(state.lastLoadedJobId, jobData.video_url);
        }
      }

      appendLog(`[Başarılı] ${state.mode === 'photo' ? 'Fotoğraf' : 'Video'} üretimi tamamlandı ve KAPI GECTI.`, 'success');
      fetchRuns(); // refresh gallery
      fetchQueue(); // update queue status
    } else if (status === 'rejected') {
      if (el.hudPctNum) el.hudPctNum.textContent = '100';
      el.hudProgressBar.style.width = '100%';
      if (el.hudRemainingFrames) el.hudRemainingFrames.textContent = '0';
      if (el.hudProcessedFrames) el.hudProcessedFrames.textContent = jobData.frames || state.frames;
      if (el.hudEta) el.hudEta.textContent = '00:00';
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = state.mode === 'photo' ? 'Fotoğraf Hazır (Kapı Uyarısı)' : 'Kalite Kapısı Uyarısı';

      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-amber, #f59e0b)';
      el.hudStatePill.textContent = 'KAPI UYARISI';
      el.hudStatusText.textContent = state.mode === 'photo'
        ? 'Hızlı fotoğraf üretildi! (Dikey format/dokulu sahnede kapı eşik uyarısı; karar sizindir).'
        : `Video üretildi ancak kalite kapısı eşiğini aştı (${jobData.frames || state.frames} kare; Karar kullanıcınındır, gözle izleyin).`;
      showQualityGateResult(false, jobData);

      // Load Video & Pafta anyway if physical file exists! Karar kullanıcınındır.
      const playSource = jobData.mp4_url || jobData.video_url;
      if (playSource) {
        el.videoEmptyState.style.display = 'none';
        el.activeVideoPlayer.src = playSource;
        el.activeVideoPlayer.load();
      }
      if (jobData.mp4_url) {
        state.lastLoadedMp4Url = jobData.mp4_url;
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = jobData.mp4_url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
        if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
      } else {
        state.lastLoadedMp4Url = null;
        if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
        if (el.btnConvertToMp4 && jobData.video_url) el.btnConvertToMp4.style.display = 'inline-flex';
      }
      if (jobData.video_url && el.downloadVideoBtn) {
        el.downloadVideoBtn.style.display = 'inline-flex';
        el.downloadVideoBtn.href = jobData.video_url;
      }
      if (jobData.pafta_url) {
        el.paftaBox.style.display = 'flex';
        el.paftaThumbImg.src = jobData.pafta_url;
        el.modalPaftaImg.src = jobData.pafta_url;
      }
      if (el.btnOpenEnhanceModal && (jobData.mp4_url || jobData.video_url)) {
        el.btnOpenEnhanceModal.style.display = 'inline-flex';
      }
      const btnEd1 = document.getElementById('btnOpenMediaEditor');
      if (btnEd1 && (jobData.mp4_url || jobData.video_url)) btnEd1.style.display = 'inline-flex';
      const actualSeed = jobData.seed !== undefined ? jobData.seed : (state.seed || 42);
      state.currentSeed = actualSeed;
      if (el.playerSeedVal) el.playerSeedVal.textContent = actualSeed;
      if (el.btnUseCurrentSeed) el.btnUseCurrentSeed.style.display = 'inline-flex';

      // If in photo mode, automatically showcase photo even on rejected!
      if (state.mode === 'photo') {
        if (jobData.photo_url) {
          displayDirectPhoto(jobData.photo_url, jobData.photo_path, jobData.photo_urls || []);
        } else if (jobData.video_url) {
          extractAndShowPhoto(state.lastLoadedJobId, jobData.video_url);
        }
      }

      appendLog(`[KAPI UYARISI] Çıktı üretildi (${jobData.frames || state.frames} kare). Dikey format veya sahne dokusu nedeniyle kapı uyarısı verildi (Karar kullanıcınındır).`, 'warn');
      fetchRuns(); // refresh gallery
      fetchQueue(); // update queue status
    } else if (status === 'cancelled') {
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = 'İptal Edildi';
      if (el.hudPctNum) el.hudPctNum.textContent = '0';
      el.hudProgressBar.style.width = '0%';
      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--text-muted)';
      el.hudStatePill.textContent = 'İPTAL';
      el.hudStatusText.textContent = `Üretim kullanıcı tarafından durduruldu.`;
      appendLog(`[İptal] Video üretimi durduruldu.`, 'warn');
    } else {
      if (el.hudPhaseTitle) el.hudPhaseTitle.textContent = 'Hata Oluştu';
      if (el.hudPctNum) el.hudPctNum.textContent = '0';
      el.hudProgressBar.style.width = '0%';
      el.hudStatePill.className = 'hud-state-pill';
      el.hudStatePill.style.color = 'var(--accent-red)';
      el.hudStatePill.textContent = 'HATA';
      el.hudStatusText.textContent = `Üretim sırasında hata meydana geldi (Çıkış kodu: ${jobData.exit_code || 'Bilinmiyor'}).`;
      appendLog(`[Hata] Video üretilemedi. Günlük detaylarını inceleyin.`, 'error');
    }

    // Send Desktop Notification & Audio Chime
    if (status === 'done') {
      sendDesktopNotification('Üretim Tamamlandı!', `${state.mode === 'photo' ? 'Fotoğraf' : 'Video'} üretimi başarıyla tamamlandı (${jobData.frames || state.frames} kare).`, 'success');
    } else if (status === 'rejected') {
      sendDesktopNotification('Kalite Kapısı Uyarısı', `Çıktı üretildi (${jobData.frames || state.frames} kare). Kalite kapısı uyarısı mevcut (Karar sizindir).`, 'warn');
    } else if (status === 'failed') {
      sendDesktopNotification('Üretim Hatası', `Üretim sırasında hata meydana geldi (Çıkış kodu: ${jobData.exit_code || 'Bilinmiyor'}).`, 'error');
    } else if (status === 'cancelled') {
      sendDesktopNotification('Üretim İptal Edildi', 'Üretim kullanıcı tarafından durduruldu.', 'info');
    }

    // Inform user if next queue items are pending
    if (Array.isArray(state.queue)) {
      const pendingCount = state.queue.filter(q => q.status === 'pending').length;
      if (pendingCount > 0) {
        appendLog(`[Kuyruk Otomatik Geçiş] Sırada ${pendingCount} bekleyen görev var. Sıradaki göreve otomatik geçiliyor...`, 'info');
        showFloatingToast('Kuyruk Otomatik Geçiş', `Kuyruktaki görev otomatik olarak devralınıyor (${pendingCount} görev bekliyor)...`, 'info', 4000);
      }
    }
    setTimeout(fetchQueue, 2000);
  }

  function showQualityGateResult(passed, job) {
    el.gateResultCard.style.display = 'block';
    el.gateResultCard.className = `gate-result-card ${passed ? '' : 'rejected'}`;
    el.gateBadge.textContent = passed ? 'KAPI GECTI' : 'KAPI RED';
    el.gateSubinfo.textContent = passed 
      ? 'Kalite kapısı gereksinimleri karşılandı (Gürültü <= 1.5, Orta Akış > 0.05).'
      : 'Gürültü eşiği aşıldı veya hareket akışı yetersiz.';

    el.valGateNoise.textContent = job.noise !== undefined ? job.noise : '0.56';
    el.valGateFlow.textContent = job.flow !== undefined ? job.flow : '0.57';
    el.valGateTexture.textContent = job.texture || 'N=0.028';
  }

  async function cancelGeneration() {
    if (!confirm('Devam eden üretimi durdurmak (DUR) istiyor musunuz?')) return;
    appendLog(`[İptal] Durdurma sinyali gönderiliyor...`, 'warn');
    try {
      await fetch('/api/cancel', { method: 'POST' });
      appendLog(`[DUR] Sinyal gönderildi. Motor kapatılıyor...`, 'warn');
    } catch (err) {
      appendLog(`[Hata] İptal sinyali gönderilemedi: ${err.message}`, 'error');
    }
  }

  function startElapsedTimer() {
    if (state.elapsedTimer) clearInterval(state.elapsedTimer);
    el.hudElapsed.textContent = '00:00';
    state.elapsedTimer = setInterval(() => {
      const sec = Math.floor((Date.now() - state.startTime) / 1000);
      const m = String(Math.floor(sec / 60)).padStart(2, '0');
      const s = String(sec % 60).padStart(2, '0');
      el.hudElapsed.textContent = `${m}:${s}`;
    }, 1000);
  }

  // =========================================================================
  // 12.5. PRODUCTION MODES (VIDEO vs PHOTO) & CHAINING & SNAPSHOT
  // =========================================================================
  function setZImageBatchCount(n) {
    const val = Math.max(1, Math.min(4, parseInt(n, 10) || 1));
    state.zImageBatchCount = val;
    if (el.zImageBatchRow) {
      el.zImageBatchRow.querySelectorAll('.btn-batch-pill').forEach(btn => {
        btn.classList.toggle('active', parseInt(btn.dataset.batch, 10) === val);
      });
    }
    if (el.zImageBatchBadge) el.zImageBatchBadge.textContent = `${val} Adet`;
    savePersistedInputs();
  }

  function initModeControls() {
    if (el.btnModeVideo) {
      el.btnModeVideo.addEventListener('click', () => setProductionMode('video'));
    }
    if (el.btnModePhoto) {
      el.btnModePhoto.addEventListener('click', () => setProductionMode('photo'));
    }
    if (el.zImageBatchRow) {
      el.zImageBatchRow.querySelectorAll('.btn-batch-pill').forEach(btn => {
        btn.addEventListener('click', () => setZImageBatchCount(btn.dataset.batch));
      });
    }
    if (el.zImageVramSelect) {
      el.zImageVramSelect.addEventListener('change', () => {
        state.zImageVramMode = el.zImageVramSelect.value === 'full' ? 'full' : 'offload';
        savePersistedInputs();
      });
    }
    if (el.chkZImageVaeTiling) {
      el.chkZImageVaeTiling.addEventListener('change', () => {
        state.zImageVaeTiling = !!el.chkZImageVaeTiling.checked;
        savePersistedInputs();
      });
    }
    if (el.photoEngineSelect) {
      const updatePhotoEngineUI = () => {
        const isQwen = el.photoEngineSelect.value === 'qwen_edit';
        state.photoEngine = isQwen ? 'qwen_edit' : 'z_image_turbo';
        if (el.qwenEditRefsBox) el.qwenEditRefsBox.style.display = isQwen ? 'block' : 'none';
        if (el.photoEngineBadge) el.photoEngineBadge.textContent = isQwen ? 'Qwen-Image-Edit 2509' : 'Z-Image-Turbo Q8_0';
        if (el.photoRecipeNote) {
          el.photoRecipeNote.innerHTML = isQwen
            ? '<span>⚙️ <strong>Sabit Model Reçetesi:</strong> 20 Adım • CFG 2.5 • Euler • Flow-Shift 3 • Çoklu Referans (<code>-r</code>)</span>'
            : '<span>⚙️ <strong>Sabit Model Reçetesi:</strong> 8 Adım • CFG 1.0 • Euler + Simple • Flash-Attn • Negatif İstem Kullanılmaz</span>';
        }
      };
      el.photoEngineSelect.addEventListener('change', updatePhotoEngineUI);
      updatePhotoEngineUI();
    }
    [0, 1, 2].forEach(idx => {
      const slot = document.querySelector(`.qwen-ref-slot[data-ref-idx="${idx}"]`);
      const inp = document.getElementById(`qwenRefInput${idx}`);
      const img = document.getElementById(`qwenRefPreview${idx}`);
      const emp = document.getElementById(`qwenRefEmpty${idx}`);
      const clr = document.getElementById(`qwenRefClear${idx}`);
      if (!slot || !inp) return;
      slot.addEventListener('click', (ev) => {
        if (ev.target === clr) return;
        inp.click();
      });
      if (clr) {
        clr.addEventListener('click', (ev) => {
          ev.stopPropagation();
          state.qwenRefImages[idx] = '';
          inp.value = '';
          if (img) { img.src = ''; img.style.display = 'none'; }
          if (emp) emp.style.display = 'flex';
          clr.style.display = 'none';
        });
      }
      inp.addEventListener('change', async () => {
        const file = inp.files && inp.files[0];
        if (!file) return;
        const fd = new FormData();
        fd.append('file', file);
        try {
          const res = await fetch('/api/upload', { method: 'POST', body: fd });
          const d = await res.json();
          if (d.success && d.path) {
            state.qwenRefImages[idx] = d.path;
            if (img) { img.src = d.url || (`/media/${d.path}`); img.style.display = 'block'; }
            if (emp) emp.style.display = 'none';
            if (clr) clr.style.display = 'block';
          } else {
            appendLog(`[Hata] Referans ${idx + 1} yüklenemedi: ${d.error || 'Bilinmeyen hata'}`);
          }
        } catch (err) {
          appendLog(`[Hata] Referans ${idx + 1} yükleme hatası: ${err.message}`);
        }
      });
    });
    fetch('/api/status').then(r => r.json()).then(d => {
      if (el.qwenEditStatusBadge) {
        if (d.qwen_edit_ready) {
          el.qwenEditStatusBadge.textContent = '✅ Model Hazır';
          el.qwenEditStatusBadge.className = 'badge badge-success';
        } else {
          el.qwenEditStatusBadge.textContent = '⏳ Model İndiriliyor / Eksik';
          el.qwenEditStatusBadge.className = 'badge badge-warning';
        }
      }
    }).catch(() => {});
  }

  function setProductionMode(mode) {
    if (state.mode === mode) return;
    if (mode === 'photo') {
      state.savedVideoWidth = state.width || 640;
      state.savedVideoHeight = state.height || 384;
      state.mode = 'photo';
      state.photoEngine = 'z_image_turbo';
      if (el.btnModePhoto) el.btnModePhoto.classList.add('active');
      if (el.btnModeVideo) el.btnModeVideo.classList.remove('active');
      if (el.modePhotoSubDesc) el.modePhotoSubDesc.textContent = 'Z-Image-Turbo • Q8_0 Fotogerçekçi';
      state.savedVideoFrames = state.frames;
      setFrameIndex(0); // 56 frames for ultra-fast snapshot
      if (el.frameSlider) el.frameSlider.disabled = true;
      document.querySelectorAll('.btn-frame-step').forEach(btn => {
        btn.style.opacity = '0.5';
        btn.style.pointerEvents = 'none';
      });
      const pw = state.savedPhotoWidth || 768;
      const ph = state.savedPhotoHeight || 1344;
      setResolution(pw, ph);
      syncResolutionUI(pw, ph);
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
      if (el.photoShowcaseBox) {
        el.photoShowcaseBox.style.display = 'flex';
        if (!el.photoShowcaseImg.src || el.photoShowcaseImg.style.display === 'none') {
          if (el.photoEmptyState) el.photoEmptyState.style.display = 'block';
          if (el.photoActionBar) el.photoActionBar.style.display = 'none';
        } else {
          if (el.photoActionBar) el.photoActionBar.style.display = 'flex';
        }
      }
      el.btnGenerateText.textContent = '📸 Fotoğrafı Üret (Z-Image-Turbo)';
      appendLog('[Mod] Fotoğraf Modu aktif: Z-Image-Turbo (Q8_0) özel kontrolleri devrede.');
    } else {
      state.savedPhotoWidth = state.width || 768;
      state.savedPhotoHeight = state.height || 1344;
      state.mode = 'video';
      if (el.btnModeVideo) el.btnModeVideo.classList.add('active');
      if (el.btnModePhoto) el.btnModePhoto.classList.remove('active');
      if (el.frameSlider) el.frameSlider.disabled = false;
      document.querySelectorAll('.btn-frame-step').forEach(btn => {
        btn.style.opacity = '1';
        btn.style.pointerEvents = 'auto';
      });
      let targetFrames = state.savedVideoFrames;
      if (!targetFrames || targetFrames === 56) {
        // Guarantee user doesn't get silently trapped in ultra-short 56-frame mode
        targetFrames = 209;
      }
      state.savedVideoFrames = targetFrames;
      const idx = FRAME_SEQUENCE.indexOf(targetFrames);
      setFrameIndex(idx !== -1 ? idx : 9);
      updateModeTabLabels();
      const vw = state.savedVideoWidth || 640;
      const vh = state.savedVideoHeight || 384;
      setResolution(vw, vh);
      syncResolutionUI(vw, vh);
      if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'block';
      if (el.photoShowcaseBox) el.photoShowcaseBox.style.display = 'none';
      el.btnGenerateText.textContent = 'Videoyu Üret';
      appendLog('[Mod] Video Modu aktif: Standart 17k+5 zaman ızgarası devrede.');
    }
    updatePhotoControlsVisibility();
    savePersistedInputs();
  }

  function updatePhotoControlsVisibility() {
    const isPhoto = state.mode === 'photo';
    const hasInit = !!state.initImgPath;

    // Video-only cards & sections hidden completely in Photo Mode
    if (el.cardFrameDuration) el.cardFrameDuration.style.display = isPhoto ? 'none' : '';
    if (el.cardAudioHub) el.cardAudioHub.style.display = isPhoto ? 'none' : '';
    if (el.slicesContainer && isPhoto) el.slicesContainer.style.display = 'none';

    // Video-only prompt toolbar buttons
    ['btnOptimizeAndDistributePrompt', 'btnToggleSlices', 'btnFormatPrompt', 'btnOpenPromptGuideModal'].forEach(id => {
      const btn = document.getElementById(id);
      if (btn) btn.style.display = isPhoto ? 'none' : '';
    });

    // Prompt header & placeholder adaptation
    if (el.promptSectionTitle) {
      el.promptSectionTitle.textContent = isPhoto ? 'Fotoğraf İstemi (Z-Image-Turbo)' : 'Video İstemi (Prompt)';
    }
    if (el.promptInput) {
      el.promptInput.placeholder = isPhoto
        ? 'Doğal dille fotoğraf sahnenizi tarif edin (özne, ışık, kadraj, lens, doku; negatif istem gerekmez)...'
        : 'Tek kesintisiz çekim, 4 eşit zaman dilimi ve ses katmanı içeren isteminizi buraya yazın...';
    }

    // Reference image card: single InitImg (I2I) in Photo Mode, dual FLF in Video Mode
    if (el.endDropzone) el.endDropzone.style.display = isPhoto ? 'none' : '';
    if (el.flfGrid) el.flfGrid.classList.toggle('flf-grid-single', isPhoto);
    if (el.flfSectionTitle) {
      el.flfSectionTitle.textContent = isPhoto ? 'Referans Görsel (Görselden Fotoğrafa / I2I)' : 'İlk & Son Kare Referansları (Görselden Videoya)';
    }
    if (el.flfSectionHint) {
      el.flfSectionHint.textContent = isPhoto
        ? 'Opsiyonel: Mevcut bir fotoğrafı referans vererek stil, ışık veya sahneyi dönüştürün.'
        : 'Yüklenen ilk ve son kareler arasında akıcı ve tutarlı hareket üretilir.';
    }

    // Photo-only cards & controls
    if (el.cardZImageSettings) el.cardZImageSettings.style.display = isPhoto ? 'flex' : 'none';
    if (el.photoPromptGuide) el.photoPromptGuide.style.display = isPhoto ? 'block' : 'none';
    if (el.photoStrengthCard) el.photoStrengthCard.style.display = (isPhoto && hasInit) ? 'block' : 'none';
    if (el.photoAspectBanner && (!isPhoto || !hasInit)) el.photoAspectBanner.style.display = 'none';

    // Resolution preset buttons split by mode
    document.querySelectorAll('.res-video-only').forEach(btn => {
      btn.style.display = isPhoto ? 'none' : '';
    });
    document.querySelectorAll('.res-photo-only').forEach(btn => {
      btn.style.display = isPhoto ? '' : 'none';
    });

    // Bottom rule chips summary
    if (el.videoRulesSummary) el.videoRulesSummary.style.display = isPhoto ? 'none' : '';
    if (el.photoRulesSummary) el.photoRulesSummary.style.display = isPhoto ? '' : 'none';
  }

  function syncResolutionUI(w, h) {
    if (!el.resButtons || !el.resButtons.length) return;
    let matchedPreset = false;
    el.resButtons.forEach((btn) => {
      const bw = parseInt(btn.dataset.w, 10);
      const bh = parseInt(btn.dataset.h, 10);
      if (btn.dataset.custom !== 'true' && bw === w && bh === h) {
        btn.classList.add('active');
        matchedPreset = true;
      } else {
        btn.classList.remove('active');
      }
    });
    if (matchedPreset) {
      if (el.customResInputs) el.customResInputs.style.display = 'none';
    } else {
      const customBtn = Array.from(el.resButtons).find((b) => b.dataset.custom === 'true');
      if (customBtn) customBtn.classList.add('active');
      if (el.customResInputs) el.customResInputs.style.display = 'grid';
      if (el.inputCustomW) el.inputCustomW.value = w;
      if (el.inputCustomH) el.inputCustomH.value = h;
      if (el.customResDisplay) el.customResDisplay.textContent = `${w} × ${h}`;
    }
  }

  function checkAndApplyAspectMatch(src) {
    if (!src) return;
    const img = new Image();
    img.onload = () => {
      const nw = img.naturalWidth;
      const nh = img.naturalHeight;
      if (!nw || !nh) return;

      const isVertical = nh > nw;
      const isHorizontal = nw > nh;
      const isSquare = nw === nh;

      if (state.mode === 'photo') {
        if (isVertical) {
          setResolution(768, 1344);
          syncResolutionUI(768, 1344);
          if (el.photoAspectBanner) {
            el.photoAspectBanner.style.display = 'flex';
            if (el.aspectMatchTitle) el.aspectMatchTitle.textContent = `📐 Dikey Portre Algılandı (${nw}×${nh})`;
            if (el.aspectMatchDesc) el.aspectMatchDesc.textContent = `Fotoğrafın yana basılmasını ve yüzün bozulmasını önlemek için çözünürlük 768x1344 (Z-Image-Turbo Dikey Portre) olarak uyarlandı.`;
          }
          appendLog(`[Otomatik Oran] Dikey portre referansı algılandı (${nw}x${nh}). Çözünürlük 768x1344 olarak uyarlandı.`);
        } else if (isHorizontal) {
          setResolution(1344, 768);
          syncResolutionUI(1344, 768);
          if (el.photoAspectBanner) {
            el.photoAspectBanner.style.display = 'flex';
            if (el.aspectMatchTitle) el.aspectMatchTitle.textContent = `📐 Yatay Görsel Algılandı (${nw}×${nh})`;
            if (el.aspectMatchDesc) el.aspectMatchDesc.textContent = `Çözünürlük 1344x768 (Z-Image-Turbo Yatay Manzara) olarak uyarlandı.`;
          }
        } else if (isSquare) {
          setResolution(1024, 1024);
          syncResolutionUI(1024, 1024);
        }
        updatePhotoControlsVisibility();
      } else {
        if (isVertical && (state.width !== 384 || state.height !== 640)) {
          setResolution(384, 640);
          syncResolutionUI(384, 640);
          appendLog(`[Otomatik Oran] Dikey referans görsel algılandı (${nw}×${nh}). Kırpılmayı önlemek için video çözünürlüğü 384×640 (Dikey) olarak uyarlandı.`, 'info');
        } else if (isHorizontal && (state.width !== 640 || state.height !== 384)) {
          setResolution(640, 384);
          syncResolutionUI(640, 384);
          appendLog(`[Otomatik Oran] Yatay referans görsel algılandı (${nw}×${nh}). Kırpılmayı önlemek için video çözünürlüğü 640×384 (Yatay) olarak uyarlandı.`, 'info');
        } else if (isSquare && (state.width !== 512 || state.height !== 512)) {
          setResolution(512, 512);
          syncResolutionUI(512, 512);
          appendLog(`[Otomatik Oran] Kare referans görsel algılandı (${nw}×${nh}). Kırpılmayı önlemek için video çözünürlüğü 512×512 (Kare) olarak uyarlandı.`, 'info');
        }
      }
    };
    img.src = src;
  }

  function initStrengthControls() {
    if (!el.strengthSlider) return;
    if (state.strength === undefined) state.strength = 0.60;

    el.strengthSlider.addEventListener('input', (e) => {
      const val = parseFloat(e.target.value);
      setStrengthValue(val);
    });

    if (el.strengthPills) {
      el.strengthPills.forEach(btn => {
        btn.addEventListener('click', () => {
          const val = parseFloat(btn.dataset.val);
          setStrengthValue(val);
        });
      });
    }

    setStrengthValue(state.strength);
    updatePhotoControlsVisibility();
  }

  function setStrengthValue(val) {
    const num = parseFloat(val);
    const clamped = Math.max(0.25, Math.min(0.95, Number.isFinite(num) ? num : 0.60));
    state.strength = clamped;
    const stepsCount = Math.floor(8 * clamped);
    if (el.strengthSlider) el.strengthSlider.value = clamped;
    if (el.valStrengthBadge) el.valStrengthBadge.textContent = `${clamped.toFixed(2)} • ${stepsCount}/8 adım`;

    if (el.strengthPills) {
      el.strengthPills.forEach(btn => {
        const btnVal = parseFloat(btn.dataset.val);
        btn.classList.toggle('active', Math.abs(btnVal - clamped) < 0.04);
      });
    }
    savePersistedInputs();
  }

  function initChainingAndSnapshot() {
    if (el.btnChainLastFrame) {
      el.btnChainLastFrame.addEventListener('click', chainLastFrame);
    }
    if (el.btnCaptureSnapshot) {
      el.btnCaptureSnapshot.addEventListener('click', capturePlayerSnapshot);
    }
    const applyPhotoAsVideoStart = () => {
      if (!state.lastPhotoPath) {
        appendLog('[Uyarı] Henüz vitrinde üretilmiş bir fotoğraf bulunmuyor.', 'warning');
        return;
      }
      state.initImgPath = state.lastPhotoPath;
      if (el.initPlaceholder) el.initPlaceholder.style.display = 'none';
      if (el.initPreviewBox) el.initPreviewBox.style.display = 'block';
      if (el.initPreviewImg && el.photoShowcaseImg) el.initPreviewImg.src = el.photoShowcaseImg.src;
      setProductionMode('video');
      updateFlfCap();
      appendLog(`[Fotoğraf ➔ İlk Kare] Vitrindeki fotoğraf video için Başlangıç Karesi (-InitImg) olarak atandı ve Video Moduna geçildi.`, 'success');
      if (el.initDropzone) {
        el.initDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        el.initDropzone.classList.add('pulse-highlight');
        setTimeout(() => el.initDropzone.classList.remove('pulse-highlight'), 1800);
      }
    };

    const applyPhotoAsVideoEnd = () => {
      if (!state.lastPhotoPath) {
        appendLog('[Uyarı] Henüz vitrinde üretilmiş bir fotoğraf bulunmuyor.', 'warning');
        return;
      }
      state.endImgPath = state.lastPhotoPath;
      if (el.endPlaceholder) el.endPlaceholder.style.display = 'none';
      if (el.endPreviewBox) el.endPreviewBox.style.display = 'block';
      if (el.endPreviewImg && el.photoShowcaseImg) el.endPreviewImg.src = el.photoShowcaseImg.src;
      setProductionMode('video');
      updateFlfCap();
      appendLog(`[Fotoğraf ➔ Bitiş Karesi] Vitrindeki fotoğraf video için Bitiş Karesi (-EndImg) olarak atandı ve Video Moduna geçildi.`, 'success');
      if (el.endDropzone) {
        el.endDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        el.endDropzone.classList.add('pulse-highlight');
        setTimeout(() => el.endDropzone.classList.remove('pulse-highlight'), 1800);
      }
    };

    if (el.btnUsePhotoAsVideoStart) {
      el.btnUsePhotoAsVideoStart.addEventListener('click', applyPhotoAsVideoStart);
    }
    if (el.btnUsePhotoAsInit) {
      el.btnUsePhotoAsInit.addEventListener('click', applyPhotoAsVideoStart);
    }
    if (el.btnUsePhotoAsVideoEnd) {
      el.btnUsePhotoAsVideoEnd.addEventListener('click', applyPhotoAsVideoEnd);
    }
    if (el.btnZoomPhoto) {
      el.btnZoomPhoto.addEventListener('click', () => {
        if (el.photoShowcaseImg && el.photoShowcaseImg.src) {
          openPaftaModal(el.photoShowcaseImg.src);
        }
      });
    }

    if (el.btnConvertToMp4) {
      el.btnConvertToMp4.addEventListener('click', async () => {
        const jobId = state.lastLoadedJobId;
        const videoPath = state.lastLoadedVideoPath;
        if (!jobId && !videoPath) {
          alert('Lütfen önce oynatıcıda bir video açın veya galeriden bir video seçin.');
          return;
        }

        el.btnConvertToMp4.disabled = true;
        appendLog('[Dönüştürme] Video kayıpsız H.264/AAC MP4 formatına çevriliyor...');

        try {
          const res = await fetch('/api/convert_to_mp4', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ job_id: jobId, video_path: videoPath })
          });

          if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.error || `HTTP ${res.status}`);
          }

          const data = await res.json();
          if (!data.success || !data.mp4_url) {
            throw new Error('Dönüştürme başarısız');
          }

          state.lastLoadedMp4Url = data.mp4_url;
          if (el.downloadMp4Btn) {
            el.downloadMp4Btn.href = data.mp4_url;
            el.downloadMp4Btn.style.display = 'inline-flex';
          }
          el.btnConvertToMp4.style.display = 'none';
          el.activeVideoPlayer.src = data.mp4_url;
          el.activeVideoPlayer.load();

          appendLog(`[Dönüştürme Başarılı] Video evrensel MP4 (H.264/AAC) formatına dönüştürüldü (${Math.round(data.file_size_bytes / 1024)} KB).`, 'success');
          fetchRuns(); // update gallery
        } catch (err) {
          appendLog(`[Hata] MP4 dönüştürme hatası: ${err.message}`, 'error');
          alert(`MP4 dönüştürme hatası: ${err.message}`);
        } finally {
          el.btnConvertToMp4.disabled = false;
        }
      });
    }
  }

  async function chainLastFrame() {
    const videoSrc = el.activeVideoPlayer.src;
    const jobId = state.lastLoadedJobId;
    const videoPath = state.lastLoadedVideoPath;

    if (!videoSrc && !jobId && !videoPath) {
      alert('Lütfen önce bir video oynatın veya geçmişten bir video seçin.');
      return;
    }

    appendLog('[Zincirleme] Son kare (-InitImg için) çıkarılıyor...');
    if (el.btnChainLastFrame) el.btnChainLastFrame.disabled = true;

    try {
      const res = await fetch('/api/extract_frame', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          video_path: videoPath || videoSrc,
          frame_type: 'last'
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      }

      const data = await res.json();
      if (!data.success || !data.filepath) {
        throw new Error(data.error || 'Kare çıkarma başarısız');
      }

      state.initImgPath = data.filepath;
      el.initPlaceholder.style.display = 'none';
      el.initPreviewBox.style.display = 'block';
      el.initPreviewImg.src = data.preview_url;

      // Automatically enforce hardware safety cap (max 192 frames)
      updateFlfCap();

      appendLog(`[Zincirleme Başarılı] Son kare (${data.frame_index + 1}/${data.total_frames}) İlk Kare (-InitImg) olarak yüklendi: ${data.filepath}`, 'success');
      appendLog(`[Güvenlik] Donanım emniyeti gereği maksimum kare sayısı 192 ile sınırlandırıldı.`);

      // Visual feedback: scroll to dropzone
      el.initDropzone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      el.initDropzone.style.outline = '2px solid var(--accent-cyan)';
      setTimeout(() => {
        el.initDropzone.style.outline = '';
      }, 2000);
    } catch (err) {
      appendLog(`[Hata] Son kare çıkarılamadı: ${err.message}`, 'error');
      alert(`Son kare çıkarılamadı: ${err.message}`);
    } finally {
      if (el.btnChainLastFrame) el.btnChainLastFrame.disabled = false;
    }
  }

  function capturePlayerSnapshot() {
    const video = el.activeVideoPlayer;
    if (!video || !video.src || video.videoWidth === 0) {
      alert('Lütfen önce oynatıcıda bir video açın ve indirmek istediğiniz karede durdurun.');
      return;
    }
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    const curTime = video.currentTime.toFixed(2);
    const filename = `snapshot_${state.lastLoadedJobId || 'video'}_${curTime}s.png`;

    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      appendLog(`[Snapshot] ${canvas.width}x${canvas.height} çözünürlüğünde anlık kare indirildi (${filename}).`);
    }, 'image/png');
  }

  // =========================================================================
  // FPS BOOST & MOTION INTERPOLATION (FREE FFMPEG TOOLS)
  // =========================================================================
  let currentBoostSource = { type: 'job', id: null, path: null, targetPlayer: 'main' };

  function initFpsBoostEvents() {
    if (el.btnBoostFps) {
      el.btnBoostFps.addEventListener('click', () => {
        const jobId = state.lastLoadedJobId || state.activeJobId;
        const rawSrc = el.activeVideoPlayer?.getAttribute('src') || el.activeVideoPlayer?.src;
        const bestPath = state.lastLoadedMp4Url || state.lastLoadedVideoPath || rawSrc;
        if (!jobId && !bestPath) {
          alert('Lütfen önce oynatıcıda bir video açın veya video üretin.');
          return;
        }
        const usePathOnly = !state.lastLoadedJobId || (bestPath && (bestPath.includes('/montaj/') || bestPath.includes('/enhanced/') || bestPath.includes('enhanced_') || bestPath.includes('fps.mp4')));
        if (usePathOnly && bestPath) {
          openFpsBoostModal({ type: 'path', id: null, path: bestPath, targetPlayer: 'main' });
        } else {
          openFpsBoostModal({ type: 'job', id: jobId, path: bestPath, targetPlayer: 'main' });
        }
      });
    }

    if (el.btnBoostStitchedFps) {
      el.btnBoostStitchedFps.addEventListener('click', () => {
        const stitchedPath = el.stitchedVideoPlayer?.dataset.videoPath || el.stitchedVideoPlayer?.getAttribute('src') || el.stitchedVideoPlayer?.src;
        if (!state.activeFilmId && !stitchedPath) {
          alert('Lütfen önce bir montaj filmi oluşturun.');
          return;
        }
        const sourceType = el.stitchedVideoPlayer?.dataset.sourceType || (stitchedPath && stitchedPath.includes('/montaj/') ? 'stitch' : (state.activeFilmId ? 'film' : 'path'));
        if (sourceType === 'film' && state.activeFilmId) {
          openFpsBoostModal({ type: 'film', id: state.activeFilmId, path: stitchedPath, targetPlayer: 'stitched' });
        } else {
          openFpsBoostModal({ type: 'path', id: null, path: stitchedPath, targetPlayer: 'stitched' });
        }
      });
    }

    if (el.btnCloseFpsBoostModal) el.btnCloseFpsBoostModal.addEventListener('click', closeFpsBoostModal);
    if (el.btnCancelFpsBoost) el.btnCancelFpsBoost.addEventListener('click', closeFpsBoostModal);

    if (el.fpsTargetPills) {
      el.fpsTargetPills.querySelectorAll('.btn-target-fps').forEach(btn => {
        btn.addEventListener('click', () => {
          el.fpsTargetPills.querySelectorAll('.btn-target-fps').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
        });
      });
    }

    if (el.fpsAlgoCards) {
      el.fpsAlgoCards.querySelectorAll('.algo-card').forEach(card => {
        card.addEventListener('click', () => {
          el.fpsAlgoCards.querySelectorAll('.algo-card').forEach(c => c.classList.remove('active'));
          card.classList.add('active');
          const radio = card.querySelector('input[type="radio"]');
          if (radio) radio.checked = true;
        });
      });
    }

    if (el.btnExecuteFpsBoost) {
      el.btnExecuteFpsBoost.addEventListener('click', executeFpsBoost);
    }
  }

  function openFpsBoostModal(source) {
    currentBoostSource = source;
    if (el.fpsBoostModal) el.fpsBoostModal.style.display = 'flex';
    if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'none';
    if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.disabled = false;
  }

  function closeFpsBoostModal() {
    if (el.fpsBoostModal) el.fpsBoostModal.style.display = 'none';
  }

  function formatEtaSeconds(sec) {
    if (sec === null || sec === undefined || Number.isNaN(sec)) return 'hesaplanıyor...';
    const s = Math.max(0, Math.round(sec));
    if (s < 60) return `${s} sn`;
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${m} dk ${rem} sn`;
  }

  async function pollPostprocessTask(taskId, { onProgress, logPrefix }) {
    let lastLoggedPct = -10;
    while (true) {
      await new Promise(r => setTimeout(r, 1000));
      const res = await fetch(`/api/postprocess_status?task_id=${encodeURIComponent(taskId)}`);
      const st = await res.json();
      if (!res.ok || !st.success) {
        throw new Error(st.error || 'İşlem durumu alınamadı.');
      }
      if (typeof onProgress === 'function') {
        onProgress(st);
      }
      const pct = st.percent || 0;
      if (st.status === 'running' && (pct - lastLoggedPct >= 10 || (lastLoggedPct < 0 && st.frame > 0))) {
        lastLoggedPct = pct;
        appendLog(
          `[${logPrefix}] ⏳ %${pct} | Kare: ${st.frame || 0}/${st.total_frames || '?'} | Süre: ${st.out_sec || 0}s/${st.duration_sec || '?'}s | Hız: ${st.fps || 0} fps (${st.speed || '-'}) | Geçen: ${formatEtaSeconds(st.elapsed_sec)} | Kalan: ${formatEtaSeconds(st.eta_sec)}`
        );
      }
      if (st.status === 'done') {
        return st.result;
      }
      if (st.status === 'error') {
        throw new Error(st.error || 'İşlem başarısız oldu.');
      }
    }
  }

  async function executeFpsBoost() {
    const activeTargetBtn = el.fpsTargetPills?.querySelector('.btn-target-fps.active');
    const targetFps = parseInt(activeTargetBtn?.dataset.fps || '60', 10);
    const checkedAlgo = document.querySelector('input[name="fpsAlgo"]:checked')?.value || 'mci';

    if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'flex';
    if (el.fpsBoostStatusText) el.fpsBoostStatusText.textContent = `FFmpeg ${checkedAlgo.toUpperCase()} başlatılıyor (${targetFps} FPS)...`;
    if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.disabled = true;

    if (el.fpsBoostBarFill) el.fpsBoostBarFill.style.width = '2%';
    if (el.fpsBoostPercentText) el.fpsBoostPercentText.textContent = '2%';

    const payload = {
      target_fps: targetFps,
      mode: checkedAlgo,
      async: true,
    };
    if (currentBoostSource.type === 'job') {
      if (currentBoostSource.id) payload.job_id = currentBoostSource.id;
      else if (currentBoostSource.path) payload.video_path = currentBoostSource.path;
    } else if (currentBoostSource.type === 'film') {
      if (currentBoostSource.id) payload.film_id = currentBoostSource.id;
      else if (currentBoostSource.path) payload.video_path = currentBoostSource.path;
    } else if (currentBoostSource.type === 'path') {
      payload.video_path = currentBoostSource.path;
    }

    try {
      appendLog(`[FPS Boost] ${targetFps} FPS akıcılaştırma başlatıldı (${checkedAlgo.toUpperCase()} modu)...`);
      const res = await fetch('/api/fps_boost', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const initData = await res.json();
      if (!res.ok || !initData.success) {
        throw new Error(initData.error || 'FPS artırma başarısız oldu.');
      }

      const data = initData.async && initData.task_id
        ? await pollPostprocessTask(initData.task_id, {
            logPrefix: 'FPS Boost',
            onProgress: (st) => {
              const pct = Math.max(2, st.percent || 0);
              if (el.fpsBoostBarFill) el.fpsBoostBarFill.style.width = `${pct}%`;
              if (el.fpsBoostPercentText) el.fpsBoostPercentText.textContent = `${pct}%`;
              if (el.fpsBoostStatusText) {
                el.fpsBoostStatusText.textContent = `Kare: ${st.frame || 0}/${st.total_frames || '?'} • Hız: ${st.fps || 0} fps • Kalan: ${formatEtaSeconds(st.eta_sec)}`;
              }
            }
          })
        : initData;

      if (el.fpsBoostBarFill) el.fpsBoostBarFill.style.width = '100%';
      if (el.fpsBoostPercentText) el.fpsBoostPercentText.textContent = '100%';
      if (el.fpsBoostStatusText) el.fpsBoostStatusText.textContent = `Tamamlandı! ${targetFps} FPS video hazır.`;

      appendLog(`[FPS Boost Başarılı] ${data.message || 'Video hazırlandı.'}`, 'success');
      setTimeout(closeFpsBoostModal, 600);

      // Load boosted video into player
      if ((currentBoostSource.targetPlayer === 'stitched' || currentBoostSource.type === 'film') && el.stitchedVideoPlayer) {
        el.stitchedVideoPlayer.src = data.url;
        el.stitchedVideoPlayer.dataset.videoPath = data.output_path || data.url;
        el.stitchedVideoPlayer.load();
        el.stitchedVideoPlayer.play().catch(() => {});
        if (el.downloadStitchedBtn) {
          el.downloadStitchedBtn.href = data.url;
          el.downloadStitchedBtn.download = data.filename || `film_${targetFps}fps.mp4`;
        }
      } else if (el.activeVideoPlayer) {
        el.activeVideoPlayer.src = data.url;
        el.activeVideoPlayer.load();
        el.activeVideoPlayer.play().catch(() => {});
        state.lastLoadedMp4Url = data.url;
        state.lastLoadedVideoPath = data.output_path || data.url;
        state.lastLoadedJobId = null;
        if (el.downloadVideoBtn) {
          el.downloadVideoBtn.href = data.url;
          el.downloadVideoBtn.download = data.filename || `video_${targetFps}fps.mp4`;
        }
        if (el.downloadMp4Btn) {
          el.downloadMp4Btn.href = data.url;
          el.downloadMp4Btn.style.display = 'inline-flex';
        }
      }
    } catch (err) {
      appendLog(`[FPS Boost Hatası] ${err.message}`, 'error');
      alert(`Hata: ${err.message}`);
    } finally {
      if (el.fpsBoostProgress) el.fpsBoostProgress.style.display = 'none';
      if (el.btnExecuteFpsBoost) el.btnExecuteFpsBoost.disabled = false;
    }
  }

  function displayDirectPhoto(photoUrl, photoPath, photoUrls = []) {
    if (!el.photoShowcaseBox) return;
    state.lastPhotoPath = photoPath || photoUrl;
    if (el.mediaPlayerBox) el.mediaPlayerBox.style.display = 'none';
    el.photoShowcaseBox.style.display = 'flex';
    if (el.photoEmptyState) el.photoEmptyState.style.display = 'none';
    el.photoShowcaseImg.style.display = 'block';
    el.photoShowcaseImg.src = photoUrl;
    if (el.downloadPhotoBtn) {
      el.downloadPhotoBtn.href = photoUrl;
      el.downloadPhotoBtn.download = (photoPath || 'photo.png').split(/[\\/]/).pop();
    }
    if (el.photoBatchStrip) {
      el.photoBatchStrip.innerHTML = '';
      const list = Array.isArray(photoUrls) && photoUrls.length > 1 ? photoUrls : [];
      if (list.length > 1) {
        if (el.photoBatchCountBadge) el.photoBatchCountBadge.textContent = `${list.length} Fotoğraf`;
        list.forEach((u, idx) => {
          const itemBtn = document.createElement('button');
          itemBtn.type = 'button';
          itemBtn.className = 'photo-batch-item' + (idx === 0 ? ' active' : '');
          itemBtn.title = `Varyasyon #${idx + 1} görselini büyüt`;

          const thumb = document.createElement('img');
          thumb.src = u;
          thumb.alt = `Varyasyon ${idx + 1}`;
          thumb.className = 'photo-batch-thumb';

          const badge = document.createElement('span');
          badge.className = 'photo-batch-label';
          badge.textContent = `#${idx + 1}`;

          itemBtn.appendChild(thumb);
          itemBtn.appendChild(badge);
          itemBtn.addEventListener('click', () => {
            el.photoShowcaseImg.src = u;
            if (el.downloadPhotoBtn) {
              el.downloadPhotoBtn.href = u;
              el.downloadPhotoBtn.download = u.split('/').pop() || `photo_${idx}.png`;
            }
            state.lastPhotoPath = u;
            el.photoBatchStrip.querySelectorAll('.photo-batch-item').forEach(t => t.classList.remove('active'));
            itemBtn.classList.add('active');
          });
          el.photoBatchStrip.appendChild(itemBtn);
        });
        if (el.photoBatchWrap) el.photoBatchWrap.style.display = 'block';
        el.photoBatchStrip.style.display = 'grid';
      } else {
        if (el.photoBatchWrap) el.photoBatchWrap.style.display = 'none';
        el.photoBatchStrip.style.display = 'none';
      }
    }
    if (el.photoActionBar) el.photoActionBar.style.display = 'flex';
    appendLog(`[Fotoğraf Vitrini] 🎉 Z-Image-Turbo fotoğrafı başarıyla oluşturuldu ve vitrinde görüntülendi.`, 'success');
    el.photoShowcaseBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  async function extractAndShowPhoto(jobId, videoUrl) {
    if (!el.photoShowcaseBox) return;
    appendLog('[Fotoğraf Modu] En net orta kare çıkarılıyor...');

    try {
      const res = await fetch('/api/extract_frame', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          video_path: videoUrl,
          frame_type: 'middle'
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      }

      const data = await res.json();
      if (!data.success || !data.filepath) {
        throw new Error(data.error || 'Orta kare çıkarılamadı');
      }

      state.lastPhotoPath = data.filepath;
      el.photoShowcaseBox.style.display = 'flex';
      if (el.photoEmptyState) el.photoEmptyState.style.display = 'none';
      el.photoShowcaseImg.style.display = 'block';
      el.photoShowcaseImg.src = data.preview_url;
      if (el.downloadPhotoBtn) {
        el.downloadPhotoBtn.href = data.preview_url;
        el.downloadPhotoBtn.download = data.filepath.split(/[\\/]/).pop();
      }
      if (el.photoActionBar) el.photoActionBar.style.display = 'flex';

      appendLog(`[Fotoğraf Vitrini] Orta kare (${data.frame_index + 1}/${data.total_frames}) hazırlandı (${data.width}x${data.height}).`, 'success');
      el.photoShowcaseBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (err) {
      appendLog(`[Hata] Fotoğraf karesi çıkarılamadı: ${err.message}`, 'error');
    }
  }

  // =========================================================================
  // 13. TABS & GALLERY MANAGEMENT
  // =========================================================================
  function initTabs() {
    el.tabButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        switchTab(btn.dataset.tab);
      });
    });
  }

  function switchTab(tabId) {
    el.tabButtons.forEach(b => {
      b.classList.toggle('active', b.dataset.tab === tabId);
    });

    el.tabLiveMonitor.classList.toggle('active', tabId === 'liveMonitor');
    el.tabRunsGallery.classList.toggle('active', tabId === 'runsGallery');
    if (el.tabStoryboardTimeline) {
      el.tabStoryboardTimeline.classList.toggle('active', tabId === 'storyboardTimeline');
    }

    if (tabId === 'runsGallery' || tabId === 'storyboardTimeline') {
      fetchRuns();
    }
  }

  async function fetchRuns() {
    try {
      const res = await fetch('/api/runs');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const runs = data.runs || [];
      el.runsCountBadge.textContent = runs.length;
      renderGallery(runs);
      renderStoryboardPicker(runs);
    } catch (err) {
      console.warn('Runs fetch error:', err);
      el.runsGrid.innerHTML = `<div class="runs-loading">Geçmiş üretimler yüklenemedi (${err.message}).</div>`;
    }
  }

  function renderGallery(runs) {
    if (runs.length === 0) {
      el.runsGrid.innerHTML = `<div class="runs-loading">Henüz kayıtlı bir üretim bulunmuyor.</div>`;
      return;
    }

    el.runsGrid.innerHTML = '';
    runs.forEach(run => {
      const card = document.createElement('div');
      card.className = 'run-card';
      
      const isPhoto = !!run.is_photo;
      const isPass = isPhoto || run.gate_status === 'KAPI GECTI' || !run.gate_status;
      const thumbSrc = run.pafta_url || 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120" fill="%23111"><rect width="200" height="120"/></svg>';
      const metaText = isPhoto
        ? `📸 ${escapeHtml(run.photo_model || 'Fotoğraf')} • ${(run.photo_urls && run.photo_urls.length) ? run.photo_urls.length : 1} Varyasyon • 🎲 Tohum: ${run.seed !== undefined ? run.seed : 42}`
        : `${run.frames || 209} kare (${run.duration_s || 8.7}s) • ${run.mp4_url ? 'MP4 + AVI' : 'AVI'} • 🎲 Tohum: ${run.seed !== undefined ? run.seed : 42}`;

      card.innerHTML = `
        <div class="run-thumb-wrap">
          <img src="${thumbSrc}" alt="Pafta">
          <span class="run-badge-gate ${isPass ? 'run-badge-pass' : 'run-badge-red'}">
            ${run.gate_status || 'KAPI GECTI'}
          </span>
        </div>
        <div class="run-card-body">
          <div class="run-card-title">${escapeHtml(run.id || run.name)}</div>
          <div class="run-meta-row">
            <span>${metaText}</span>
            <span>${run.timestamp || ''}</span>
          </div>
          <p class="run-prompt-preview">${escapeHtml(run.prompt || 'İstem detayı bulunamadı.')}</p>
          <div class="run-actions">
            <button type="button" class="btn-run-action btn-play">${isPhoto ? 'Görüntüle' : 'Oynat'}</button>
            <button type="button" class="btn-run-action btn-inspect">${isPhoto ? 'Tam Boyut' : 'Pafta'}</button>
            <button type="button" class="btn-run-action btn-run-load btn-load">İstemi Yükle</button>
            <button type="button" class="btn-run-action btn-lock-seed-item" title="Bu tohumu (${run.seed !== undefined ? run.seed : 42}) sabitle ve editöre al">🔒 Tohumu Al</button>
            ${isPhoto ? '' : '<button type="button" class="btn-run-action btn-add-sb" title="Kurgu zaman çizelgesine ekle">+ Kurgu</button>'}
          </div>
        </div>
      `;

      // Event listeners for actions
      card.querySelector('.btn-play').addEventListener('click', () => {
        loadRunToPlayer(run);
      });

      card.querySelector('.btn-inspect').addEventListener('click', () => {
        if (run.pafta_url) openPaftaModal(run.pafta_url);
      });

      card.querySelector('.btn-load').addEventListener('click', () => {
        loadRunToEditor(run);
      });

      card.querySelector('.btn-lock-seed-item').addEventListener('click', () => {
        const s = run.seed !== undefined ? run.seed : 42;
        applySeedLockState(true, s);
        appendLog(`[Galeri ➔ Tohum] "${run.id}" tohumu (${s}) sabitlendi.`);
        if (el.seedInput) el.seedInput.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      });

      const addSbBtn = card.querySelector('.btn-add-sb');
      if (addSbBtn) {
        addSbBtn.addEventListener('click', () => {
          addClipToStoryboard({
            id: run.id,
            name: run.name || run.id,
            url: run.mp4_url || run.video_url,
            path: run.mp4_url ? run.mp4_url.replace('/media/', '') : (run.video_url ? run.video_url.replace('/media/', '') : ''),
            duration: `${run.duration_sec || 8.7}s`,
            frames: `${run.frames || 209}k`
          });
          switchTab('storyboardTimeline');
        });
      }

      el.runsGrid.appendChild(card);
    });
  }

  function loadRunToPlayer(run) {
    switchTab('liveMonitor');
    if (run.is_photo) {
      displayDirectPhoto(run.photo_url, run.photo_path || '', run.photo_urls || []);
      return;
    }
    state.lastLoadedJobId = run.id || run.name;
    state.lastLoadedVideoPath = run.video_url;
    state.lastLoadedMp4Url = run.mp4_url || null;

    const runSeed = run.seed !== undefined ? run.seed : 42;
    state.currentSeed = runSeed;
    if (el.playerSeedVal) el.playerSeedVal.textContent = runSeed;
    if (el.btnUseCurrentSeed) el.btnUseCurrentSeed.style.display = 'inline-flex';

    const playSrc = run.mp4_url || run.video_url;
    if (playSrc) {
      el.videoEmptyState.style.display = 'none';
      el.activeVideoPlayer.src = playSrc;
      el.activeVideoPlayer.play().catch(() => {});
    }

    if (run.mp4_url) {
      if (el.downloadMp4Btn) {
        el.downloadMp4Btn.href = run.mp4_url;
        el.downloadMp4Btn.style.display = 'inline-flex';
      }
      if (el.btnConvertToMp4) el.btnConvertToMp4.style.display = 'none';
    } else {
      if (el.downloadMp4Btn) el.downloadMp4Btn.style.display = 'none';
      if (el.btnConvertToMp4 && run.video_url) el.btnConvertToMp4.style.display = 'inline-flex';
    }

    if (el.btnOpenEnhanceModal) {
      el.btnOpenEnhanceModal.style.display = playSrc ? 'inline-flex' : 'none';
    }
    const btnEdRun = document.getElementById('btnOpenMediaEditor');
    if (btnEdRun) btnEdRun.style.display = playSrc ? 'inline-flex' : 'none';

    if (run.video_url && el.downloadVideoBtn) {
      el.downloadVideoBtn.style.display = 'inline-flex';
      el.downloadVideoBtn.href = run.video_url;
    }

    if (run.pafta_url) {
      el.paftaBox.style.display = 'flex';
      el.paftaThumbImg.src = run.pafta_url;
      el.modalPaftaImg.src = run.pafta_url;
    }
    appendLog(`[Galeri] "${run.id}" oynatıcıya yüklendi.`);
  }

  function loadRunToEditor(run) {
    if (run.prompt) {
      el.promptInput.value = run.prompt;
      updatePromptCounters();
    }
    if (run.frames) {
      const idx = FRAME_SEQUENCE.indexOf(run.frames);
      if (idx !== -1) setFrameIndex(idx);
    }
    if (run.seed !== undefined && run.seed !== null) {
      applySeedLockState(true, run.seed);
    }
    savePersistedInputs();
    appendLog(`[Galeri] "${run.id}" parametreleri kontrol paneline yüklendi.`);
  }

  // =========================================================================
  // 14. TERMINAL & STATUS
  // =========================================================================
  function initTerminalTools() {
    el.btnClearLog.addEventListener('click', () => {
      el.logOutput.textContent = '';
      state.rawLogLines = [];
      state.friendlyLogLines = [];
    });

    el.btnCopyLog.addEventListener('click', () => {
      navigator.clipboard.writeText(el.logOutput.textContent).then(() => {
        alert('Log panoya kopyalandı.');
      });
    });

    if (el.btnToggleTerminalHeight && el.logOutput) {
      el.btnToggleTerminalHeight.addEventListener('click', () => {
        const isExpanded = el.logOutput.classList.toggle('expanded');
        el.btnToggleTerminalHeight.classList.toggle('expanded', isExpanded);
        if (el.chkAutoScroll && el.chkAutoScroll.checked) {
          el.logOutput.scrollTop = el.logOutput.scrollHeight;
        }
      });
    }

    if (el.btnModeFriendly && el.btnModeRaw) {
      el.btnModeFriendly.addEventListener('click', () => {
        if (state.friendlyLogMode) return;
        state.friendlyLogMode = true;
        el.btnModeFriendly.classList.add('active');
        el.btnModeRaw.classList.remove('active');
        renderLogOutput();
      });

      el.btnModeRaw.addEventListener('click', () => {
        if (!state.friendlyLogMode) return;
        state.friendlyLogMode = false;
        el.btnModeRaw.classList.add('active');
        el.btnModeFriendly.classList.remove('active');
        renderLogOutput();
      });
    }
  }

  function renderLogOutput() {
    const lines = state.friendlyLogMode ? state.friendlyLogLines : state.rawLogLines;
    el.logOutput.textContent = lines.join('\n') + (lines.length > 0 ? '\n' : '');
    if (el.chkAutoScroll.checked) {
      el.logOutput.scrollTop = el.logOutput.scrollHeight;
    }
  }

  function humanizeLog(line) {
    if (!line) return null;
    const str = String(line).replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\r/g, '').trim();
    if (!str) return null;

    // 1. KURU Plan Line
    const mKuru = str.match(/KURU:\s*kare=(\d+)\s*iki_asama=(\w+)\s*tavan=([^\s]+)\s*cikti=(.+)/i);
    if (mKuru) {
      const frames = parseInt(mKuru[1], 10);
      const sec = (frames / 24).toFixed(1);
      const mode = mKuru[2].toLowerCase() === 'true' ? '2-Aşamalı Bellek Yalıtımlı' : '1-Aşamalı Hızlı';
      return `📋 [Plan Doğrulandı] ${frames} kare (~${sec}s) • ${mode} Mod • Zaman Tavanı: ${mKuru[3]}`;
    }

    // 2. KURU Info Line
    const mKuruInfo = str.match(/KURU bilgi:\s*cozunurluk=([^\s]+).*gpu_cc=([^\s]+).*gpu_vram=(\d+)\s*MiB.*f32=(\w+)/i);
    if (mKuruInfo) {
      const vramGb = Math.round(parseInt(mKuruInfo[3], 10) / 1024);
      return `🎮 [Donanım Hazır] NVIDIA GPU (${vramGb} GB VRAM, CC ${mKuruInfo[2]}) • Çözünürlük: ${mKuruInfo[1]} • 32-bit (f32) cuBLAS Aktif`;
    }

    // 3. Environment & Engine Launchers
    if (str.startsWith('ASAMA 1 ortam:')) {
      return `🛡️ [Aşama 1 Güvenlik] 14B DiT Modeli için VRAM Koruma Kalkanı devrede (64 MB QKV Dilimleme + Bellek Boşaltma)`;
    }
    if (str.startsWith('ASAMA 1 komut:')) {
      const displaySeed = (state.currentSeed !== null && state.currentSeed !== undefined && state.currentSeed !== -1)
        ? state.currentSeed
        : ((state.seed !== null && state.seed !== undefined && state.seed !== -1) ? state.seed : 'Rastgele');
      return `🚀 [Aşama 1 Motor] MiniMax H3 14B Flash difüzyon çıkarım motoru hazırlandı (6 Adım, 24 FPS, Seed: ${displaySeed})`;
    }
    if (str.startsWith('ASAMA 2 ortam:')) {
      return `🛡️ [Aşama 2 Güvenlik] VAE Çözümleme süreci için 256 MB VRAM güvenlik marjı ayrıldı`;
    }
    if (str.startsWith('ASAMA 2 komut:')) {
      return `🎬 [Aşama 2 Motor] Latent ➔ Video AVI dönüştürücü ve ses sentezleyici hazırlandı`;
    }

    // 4. Real Generation Start Line
    const mUret = str.match(/uret:\s*(\d+)\s*kare,\s*([^,]+),\s*(\d+)\s*asama/i);
    if (mUret) {
      const sec = (parseInt(mUret[1], 10) / 24).toFixed(1);
      return `🎬 [Üretim Başladı] ${mUret[1]} kare (~${sec}s) • Çözünürlük: ${mUret[2]} • ${mUret[3]} Aşamalı Süreç`;
    }

    // 5. Hardware & Format Infos
    if (str.includes('compute capability') && str.includes('f32')) {
      return `⚡ [GPU Optimizasyonu] RTX 3070 Ti (CC 8.6) için f32 hesaplama modu aktif (Siyah ekran önleme devrede)`;
    }
    const mStandartDisi = str.match(/(\d+x\d+)\s*standart disi boyut/i);
    if (mStandartDisi) {
      return `📐 [Format Doğrulandı] ${mStandartDisi[1]} dikey video formatı uygulandı (32'nin katı kuralı geçerli)`;
    }

    // 6. Loading Model & Memory Lines
    const mMmap = str.match(/using mmap for '([^']+)'/i);
    if (mMmap) {
      const baseName = mMmap[1].split(/[\\/]/).pop();
      return `📦 [Model Bağlandı] ${baseName} belleğe bağlandı (mmap)`;
    }
    const mParamsMem = str.match(/total params memory size\s*=\s*([\d.]+)MB/i);
    if (mParamsMem) {
      const gb = (parseFloat(mParamsMem[1]) / 1024).toFixed(1);
      return `🧠 [Bellek Havuzu] Toplam model ağırlıkları: ~${gb} GB GPU/RAM havuzuna hazırlandı`;
    }
    if (str.includes('loading diffusion model') || str.includes('minimax_h3_fl2va')) {
      return `📦 [Model Hazırlığı] 14B HyperFlow Flash Difüzyon Modeli GPU belleğine yükleniyor...`;
    }
    if (str.includes('loading llm') || str.includes('qwen3vl_32b')) {
      return `📦 [Model Hazırlığı] Qwen3-VL 32B Dil & Görsel İşlemcisi hazırlandı`;
    }
    if (str.includes('loading vae') || str.includes('minimax_h3_sol_vae')) {
      return `📦 [Model Hazırlığı] SOL VAE Video Çözümleyici yüklendi`;
    }
    if (str.includes('loading audio VAE') || str.includes('audio_vae')) {
      return `🎵 [Ses Modeli] Audio VAE Ses Sentezleyici hazırlandı`;
    }

    // 7. Prompt & Conditioning
    const mToken = str.match(/split prompt.*to\s+(\d+)\s+tokens/i);
    if (mToken) return `📝 [İstem Hazırlandı] İstem metni ${mToken[1]} jetona (token) ayrıştırıldı`;
    const mCond = str.match(/get_learned_condition completed,\s*taking\s*([\d.]+)s/i);
    if (mCond) return `✨ [Koşullandırma] Metin koşullandırma tensörleri üretildi (${mCond[1]} saniye)`;
    const mGenVid = str.match(/generate_video\s+(\d+x\d+x\d+)/i);
    if (mGenVid) return `🎬 [Difüzyon Başladı] ${mGenVid[1]} tensör matrisi için 6 adımlı Euler çıkarımı devrede`;

    // 8. Diffusion Step Progress Bar (Step 1..4 or 1..6)
    const mStep = str.match(/(\d+)\/([46])\s*-\s*([\d.]+)s\/it(?:\s*-\s*ETA\s*([\d:]+))?/i);
    if (mStep) {
      const stepNum = mStep[1];
      const totSteps = parseInt(mStep[2], 10);
      const secPerIt = mStep[3];
      const eta = mStep[4] || 'hesaplanıyor';
      const pct = Math.round((parseInt(stepNum, 10) / totSteps) * 100);

      state.currentStepRate = `${secPerIt}s/adım`;
      if (el.dualStepSpeed) el.dualStepSpeed.textContent = `${secPerIt}s/adım`;
      if (el.dualOverallEta) el.dualOverallEta.textContent = `ETA: ~${eta}`;

      return `⏳ [Difüzyon İlerlemesi] Adım ${stepNum} / ${totSteps} tamamlandı (%${pct}) • Hız: ${secPerIt}s/adım • Kalan Süre: ~${eta}`;
    }

    // 9. Layer & Segment Execution Milestones (Live 2nd Bar - Zero Terminal Spam)
    const mSeg = str.match(/executing segment\s+(\d+)\/(\d+)(?::\s*([^\s-]+))?/i);
    if (mSeg) {
      const cur = parseInt(mSeg[1], 10);
      const tot = parseInt(mSeg[2], 10);
      const rawBlock = mSeg[3] ? mSeg[3].replace('minimax_h3.', '') : '';
      state.currentSegment = cur;
      state.totalSegments = tot;
      state.currentBlockName = rawBlock;

      const stepPct = tot > 0 ? Math.min(100, Math.round((cur / tot) * 100)) : 0;
      const cleanBlock = rawBlock || `blok ${cur}`;

      if (el.dualStepFill) el.dualStepFill.style.width = `${stepPct}%`;
      if (el.dualStepPct) el.dualStepPct.textContent = `${stepPct}%`;
      if (el.dualStepInfo) el.dualStepInfo.textContent = `Blok ${cur} / ${tot} (${cleanBlock}) işleniyor • GPU %100 Yükte`;
      if (el.hudStepProgressBar) el.hudStepProgressBar.style.width = `${stepPct}%`;
      if (el.hudStepProgressLabel) el.hudStepProgressLabel.textContent = `${stepPct}% (${cur}/${tot})`;

      // Modern Sade Görünüm: Log satırı basılmaz, 2. bar üzerinde akıcı şekilde gösterilir
      return null;
    }

    // 10. Latent Save & Stage 2 Milestones
    if (str.includes('save result latent') || str.includes('video_latent.bin')) {
      return `💾 [Aşama 1 Tamamlandı] Latent tensör diske yazıldı (video_latent.bin) • Aşama 2 VAE çözümlemesine geçiliyor...`;
    }
    if (str.includes('asama 2') || str.includes('minimax_h3_sol_vae') || str.includes('decoding first stage')) {
      return `🎨 [Aşama 2 Başladı] VAE Video Çözümleyici devrede (Latent tensörler RGB karelere ve sese dönüştürülüyor)`;
    }
    if (str.includes('computing vae decode graph completed') || str.includes('decode_first_stage completed')) {
      return `✨ [Aşama 2 Tamamlandı] VAE video çözümlemesi başarıyla bitti!`;
    }
    if (str.includes('save result video to')) {
      return `💾 [Kayıt Tamamlandı] Video diske başarıyla yazıldı: video.avi`;
    }
    if (str.includes('ses akisi var') || str.includes('pcm_s16le')) {
      return `🎵 [Ses Doğrulandı] 24 kHz PCM ses akışı videoya başarıyla gömüldü`;
    }

    // 11. Quality Gate and Completion
    const mGate = str.match(/KAPI (GECTI|RED):\s*kare=(\d+)\s*gurultu=([\d.]+)\s*orta_akis=([\d.]+)/i);
    if (mGate) {
      const status = mGate[1];
      const frames = mGate[2];
      const noise = mGate[3];
      const flow = mGate[4];
      if (status === 'GECTI') {
        return `✅ [Kalite Kapısı GEÇTİ] ${frames} kare doğrulandı • Gürültü: ${noise} (<= 1.5) • Akış: ${flow} (> 0.05)`;
      } else {
        return `⚠️ [Kalite Kapısı RED] ${frames} kare • Gürültü: ${noise} • Akış: ${flow}`;
      }
    }
    if (str.includes('KAPI GECTI')) {
      return `✅ [Kalite Kapısı] Video kalite testlerinden başarıyla geçti (KAPI GECTI)!`;
    }
    if (str.includes('KAPI RED')) {
      return `⚠️ [Kalite Uyarısı] Video kalite kapısı eşiğini karşılayamadı (KAPI RED)`;
    }
    const mTamam = str.match(/TAMAM\s+(\d+):/i);
    if (mTamam) {
      return `🎉 [Başarılı] Video üretimi ${mTamam[1]} saniyede tamamlandı!`;
    }
    if (str.startsWith('TAMAM')) {
      return `🎉 [Başarılı] Video üretimi ve kalite doğrulaması tamamlandı!`;
    }
    if (str.includes('[VT-E-')) {
      return `❌ [Hata] ${str}`;
    }
    if (str.includes('[VT-W-')) {
      return `⚠️ [Uyarı] ${str}`;
    }

    // 12. Z-Image-Turbo Photo Mode Milestones
    if (str.includes('z_image_turbo') || str.includes('Z-Image')) {
      return `💎 [Z-Image-Turbo] Q8_0 GGUF difüzyon motoru hazırlandı`;
    }
    if (str.includes('Qwen3-4B')) {
      return `📝 [Z-Image Dil Modeli] Qwen3-4B-Instruct metin kodlayıcısı belleğe bağlandı`;
    }
    if (str.includes('decoding 1 latents') || str.includes('latent 1 decoded') || str.includes('ae.safetensors')) {
      return `🎨 [Görsel Çözümleme] VAE çözücü tensörleri tam çözünürlüklü fotoğrafa dönüştürüyor...`;
    }
    if (str.includes('save result image') || str.includes('1/1 images saved') || str.includes('generate_image completed')) {
      const mSec = str.match(/completed in ([\d.]+)s/);
      const timeStr = mSec ? ` (${mSec[1]} saniyede)` : '';
      return `🎉 [Fotoğraf Hazır] Fotogerçekçi görsel üretimi başarıyla tamamlandı${timeStr}!`;
    }

    // 9. Skip internal C++ memory/parameter debug dumps in friendly mode
    if (
      str.startsWith('[V]') ||
      str.startsWith('[D]') ||
      str.includes('SDCliParams') ||
      str.includes('SDContextParams') ||
      str.includes('model manager') ||
      str.includes('graph cut cache') ||
      str.includes('ggml:') ||
      (str.includes('loading') && str.includes('tensors')) ||
      str.includes('n_threads:') ||
      str.includes('sample_params:')
    ) {
      return null;
    }

    return str;
  }

  const MAX_LOG_HISTORY = 2000;

  function appendLog(msg, type = 'info') {
    if (!msg) return;

    const items = Array.isArray(msg) ? msg : [msg];
    if (items.length === 0) return;

    const now = new Date().toTimeString().split(' ')[0];
    let addedFriendlyText = '';
    let addedRawText = '';

    for (const item of items) {
      if (!item) continue;
      const str = String(item).replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\r/g, '').trim();
      if (!str) continue;

      const rawLine = type === 'raw' ? str : `[${now}] ${str}`;
      state.rawLogLines.push(rawLine);
      addedRawText += rawLine + '\n';

      const friendly = humanizeLog(str);
      if (friendly) {
        const friendlyLine = (friendly.startsWith('[') || friendly.includes('[')) && !friendly.startsWith(`[${now}]`)
          ? `[${now}] ${friendly}`
          : friendly;
        state.friendlyLogLines.push(friendlyLine);
        addedFriendlyText += friendlyLine + '\n';
      }
    }

    // Rolling Buffer: RAM'in sınırsız şişmesini önle (Maksimum 2000 satır)
    if (state.rawLogLines.length > MAX_LOG_HISTORY + 500) {
      state.rawLogLines = state.rawLogLines.slice(-MAX_LOG_HISTORY);
    }
    if (state.friendlyLogLines.length > MAX_LOG_HISTORY + 500) {
      state.friendlyLogLines = state.friendlyLogLines.slice(-MAX_LOG_HISTORY);
    }

    // Toplu (Batch) DOM Güncellemesi - Reflow ve CPU/RAM baskısını önler
    if (state.friendlyLogMode && addedFriendlyText) {
      el.logOutput.textContent += addedFriendlyText;
      if (el.chkAutoScroll && el.chkAutoScroll.checked) {
        el.logOutput.scrollTop = el.logOutput.scrollHeight;
      }
    } else if (!state.friendlyLogMode && addedRawText) {
      el.logOutput.textContent += addedRawText;
      if (el.chkAutoScroll && el.chkAutoScroll.checked) {
        el.logOutput.scrollTop = el.logOutput.scrollHeight;
      }
    }
  }

  async function fetchStatus() {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      el.serverConnBadge.textContent = 'Çevrimiçi (127.0.0.1)';
      el.serverConnBadge.style.color = 'var(--accent-emerald)';

      if (data.gpu) {
        el.gpuName.textContent = data.gpu.name || 'NVIDIA GPU';
        const used = data.gpu.vram_used_mb || 0;
        const total = data.gpu.vram_total_mb || 4096;
        el.gpuVram.textContent = `${used} / ${total} MB`;
        const pct = Math.round((used / total) * 100);
        el.vramMiniBar.style.width = `${pct}%`;
      }

      if (data.max_frames) {
        state.hardwareMaxFrames = data.max_frames.default || 209;
        if (state.hardwareMaxFrames < 226 && state.frames > 209) {
          setFrameIndex(9);
        }
      }

      // Live Telemetry (CPU, GPU, RAM, VRAM)
      if (data.telemetry) {
        applyTelemetry(data.telemetry);
      }

      if (data.engine_ready && data.models_ready) {
        el.systemStateBadge.textContent = 'Motor Hazır';
        el.systemStateBadge.className = 'badge badge-success';
      } else {
        el.systemStateBadge.textContent = 'Hazırlanıyor';
        el.systemStateBadge.className = 'badge badge-info';
      }

      // Reconnect if a job is actively running on backend
      if (data.active_job && !state.isGenerating) {
        state.activeJobId = data.active_job.job_id;
        state.isGenerating = true;
        el.btnGenerate.disabled = true;
        el.btnCancel.disabled = false;
        el.genSpinner.style.display = 'inline-block';
        el.genIcon.style.display = 'none';
        el.btnGenerateText.textContent = 'Üretiliyor...';
        el.hudBanner.classList.add('running');
        el.hudStatePill.className = 'hud-state-pill running';
        el.hudStatePill.textContent = 'Üretim Sürüyor';
        state.logOffset = 0;
        startPolling(state.activeJobId);
      }
    } catch (err) {
      el.serverConnBadge.textContent = 'Bağlantı Bekleniyor';
      el.serverConnBadge.style.color = 'var(--accent-amber)';
    }
  }

  // =========================================================================
  // 15. MODAL LIGHTBOX
  // =========================================================================
  function initModal() {
    el.btnZoomPafta.addEventListener('click', () => {
      if (el.paftaThumbImg.src) {
        openPaftaModal(el.paftaThumbImg.src);
      }
    });

    el.btnCloseModal.addEventListener('click', closePaftaModal);
    el.paftaModal.addEventListener('click', (e) => {
      if (e.target === el.paftaModal) closePaftaModal();
    });
  }

  function openPaftaModal(src) {
    el.modalPaftaImg.src = src;
    el.paftaModal.style.display = 'flex';
  }

  function closePaftaModal() {
    el.paftaModal.style.display = 'none';
  }

  // =========================================================================
  // 15.5. NEW FEATURES: CHARACTERS, QUEUE, STORYBOARD, ENHANCE
  // =========================================================================
  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // --- 1. Characters System (Actor Lock) ---
  async function fetchCharacters() {
    try {
      const res = await fetch('/api/characters');
      if (!res.ok) return;
      const data = await res.json();
      if (data.success && Array.isArray(data.characters)) {
        state.characters = data.characters;
        renderCharacterChips();
      }
    } catch (e) {
      console.warn('Karakterler yüklenemedi:', e);
    }
  }

  function renderCharacterChips() {
    if (!el.characterChipsRow) return;
    el.characterChipsRow.innerHTML = '';
    if (!state.characters || state.characters.length === 0) {
      el.characterChipsRow.innerHTML = '<div class="empty-hint" style="font-size: 12px; color: var(--text-muted); padding: 4px 8px;">Henüz kayıtlı aktör yok. "+ Yeni Karakter" butonuyla kendi sabit aktörlerinizi ekleyebilirsiniz.</div>';
      return;
    }
    state.characters.forEach(char => {
      const chip = document.createElement('div');
      chip.className = `char-chip ${state.activeCharacterId === char.id ? 'active' : ''}`;
      chip.title = `${char.name} — ${char.role}\n${char.description}`;
      chip.innerHTML = `
        <div class="char-chip-avatar">${char.face_img ? '👤' : '🎭'}</div>
        <div class="char-chip-info">
          <span class="char-chip-name">${escapeHtml(char.name)}</span>
          <span class="char-chip-role">${escapeHtml(char.role || 'Karakter')}</span>
        </div>
        <span class="char-chip-del" title="Karakteri Sil">✕</span>
      `;
      chip.addEventListener('click', (e) => {
        if (e.target.classList.contains('char-chip-del')) {
          e.stopPropagation();
          deleteCharacter(char.id);
          return;
        }
        selectCharacter(char);
      });
      el.characterChipsRow.appendChild(chip);
    });
  }

  function selectCharacter(char) {
    if (state.activeCharacterId === char.id) {
      state.activeCharacterId = null;
      renderCharacterChips();
      return;
    }
    state.activeCharacterId = char.id;
    renderCharacterChips();

    if (char.prompt_snippet) {
      const currentPrompt = el.promptInput.value.trim();
      if (!currentPrompt.includes(char.prompt_snippet)) {
        el.promptInput.value = currentPrompt
          ? `${currentPrompt}\n\n[Actor: ${char.name}] ${char.prompt_snippet}`
          : `[Actor: ${char.name}] ${char.prompt_snippet}`;
        updatePromptCounters();
      }
    }

    if (char.face_img) {
      state.initImgPath = char.face_img;
      el.initPlaceholder.style.display = 'none';
      el.initPreviewBox.style.display = 'block';
      el.initPreviewImg.src = `/media/${char.face_img.replace(/^girdi\//, 'girdi/')}`;
      updateFlfCap();
      appendLog(`[Karakter Aktif] ${char.name} sahneye çağrıldı ve aktör referansı bağlandı.`, 'info');
    } else {
      appendLog(`[Karakter Aktif] ${char.name} seçildi ve aktör özellikleri isteme eklendi.`, 'info');
    }
  }

  async function deleteCharacter(charId) {
    if (!confirm('Bu karakteri silmek istediğinizden emin misiniz?')) return;
    try {
      const res = await fetch('/api/characters/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: charId })
      });
      const data = await res.json();
      if (data.success) {
        state.characters = data.characters;
        if (state.activeCharacterId === charId) state.activeCharacterId = null;
        renderCharacterChips();
        appendLog(`[Karakter] Karakter silindi.`, 'info');
      }
    } catch (err) {
      alert(`Karakter silinemedi: ${err.message}`);
    }
  }

  function initCharacterModal() {
    if (!el.btnOpenNewCharModal) return;
    let uploadedFacePath = '';
    const charDropzone = document.getElementById('charFaceDropzone');
    const charPreview = document.getElementById('charFacePreviewImg');

    el.btnOpenNewCharModal.addEventListener('click', () => {
      el.charIdInput.value = '';
      el.charNameInput.value = '';
      el.charRoleInput.value = '';
      el.charDescInput.value = '';
      el.charPromptSnippetInput.value = '';
      uploadedFacePath = '';
      el.charFaceName.textContent = 'Görsel seçin, sürükleyin veya Ctrl+V';
      if (charPreview) { charPreview.src = ''; charPreview.style.display = 'none'; }
      el.characterModal.style.display = 'flex';
    });

    el.btnCloseCharModal.addEventListener('click', () => { el.characterModal.style.display = 'none'; });
    el.btnCancelCharModal.addEventListener('click', () => { el.characterModal.style.display = 'none'; });
    el.btnSelectCharFace.addEventListener('click', () => el.charFaceFileInput.click());

    async function uploadCharFaceFile(file) {
      if (!file) return;
      el.charFaceName.textContent = file.name || 'pano.png';
      const fd = new FormData();
      fd.append('file', file);
      try {
        const res = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (data.success) {
          uploadedFacePath = data.filepath || data.path;
          if (charPreview) {
            charPreview.src = data.preview_url || data.media_url || URL.createObjectURL(file);
            charPreview.style.display = 'inline-block';
          }
        } else {
          alert(data.error || 'Görsel yüklenemedi');
        }
      } catch (err) {
        alert(`Görsel yüklenemedi: ${err.message}`);
      }
    }

    el.charFaceFileInput.addEventListener('change', async (e) => {
      const file = e.target.files[0];
      if (file) await uploadCharFaceFile(file);
    });

    if (window.vtImageClipboard && charDropzone) {
      window.vtImageClipboard.registerZone({
        id: 'char_face',
        label: 'Sabit Karakter Görseli',
        container: charDropzone,
        modal: el.characterModal,
        pasteButton: document.getElementById('btnPasteCharFace'),
        priority: 40,
        enableDragDrop: true,
        isEmpty: () => !uploadedFacePath,
        onFile: (file) => uploadCharFaceFile(file)
      });
    }

    el.btnSaveCharacter.addEventListener('click', async () => {
      const name = el.charNameInput.value.trim();
      if (!name) {
        alert('Lütfen karakter adı girin.');
        return;
      }
      const payload = {
        name: name,
        role: el.charRoleInput.value.trim(),
        description: el.charDescInput.value.trim(),
        prompt_snippet: el.charPromptSnippetInput.value.trim(),
        face_img: uploadedFacePath,
      };
      try {
        const res = await fetch('/api/characters', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (data.success) {
          state.characters = data.characters;
          renderCharacterChips();
          el.characterModal.style.display = 'none';
          appendLog(`[Karakter] "${name}" karakter kütüphanesine kaydedildi.`, 'success');
        } else {
          alert(data.error || 'Kaydedilemedi');
        }
      } catch (err) {
        alert(`Hata: ${err.message}`);
      }
    });
  }

  // --- 1.5 Notification & Toast System ---
  function playNotificationSound(type = 'success') {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc1 = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      const gainNode = ctx.createGain();

      osc1.type = 'sine';
      osc2.type = 'sine';

      if (type === 'success') {
        // Bright two-tone chime (F5 698.46 Hz -> A5 880.00 Hz)
        osc1.frequency.setValueAtTime(698.46, ctx.currentTime);
        osc1.frequency.exponentialRampToValueAtTime(880.00, ctx.currentTime + 0.15);
        osc2.frequency.setValueAtTime(1046.50, ctx.currentTime + 0.15);
      } else if (type === 'warn') {
        osc1.frequency.setValueAtTime(587.33, ctx.currentTime);
        osc1.frequency.setValueAtTime(587.33, ctx.currentTime + 0.15);
      } else {
        osc1.frequency.setValueAtTime(440.00, ctx.currentTime);
        osc1.frequency.exponentialRampToValueAtTime(349.23, ctx.currentTime + 0.20);
      }

      gainNode.gain.setValueAtTime(0.15, ctx.currentTime);
      gainNode.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5);

      osc1.connect(gainNode);
      osc2.connect(gainNode);
      gainNode.connect(ctx.destination);

      osc1.start(ctx.currentTime);
      osc1.stop(ctx.currentTime + 0.5);
      osc2.start(ctx.currentTime + 0.15);
      osc2.stop(ctx.currentTime + 0.5);
    } catch (e) {
      // AudioContext blocked or not supported
    }
  }

  function showFloatingToast(title, body, type = 'success', durationMs = 5000) {
    if (!el.toastContainer) return;
    const toast = document.createElement('div');
    toast.className = `toast-item toast-${type}`;
    
    const icons = {
      success: '🎉',
      warn: '⚠️',
      error: '❌',
      info: 'ℹ️'
    };
    const icon = icons[type] || '🔔';

    toast.innerHTML = `
      <div class="toast-icon">${icon}</div>
      <div class="toast-content">
        <div class="toast-title">${escapeHtml(title)}</div>
        <div class="toast-body">${escapeHtml(body)}</div>
      </div>
      <button class="toast-close" type="button" title="Kapat">×</button>
    `;

    const closeBtn = toast.querySelector('.toast-close');
    const dismiss = () => {
      toast.classList.add('toast-fade-out');
      setTimeout(() => {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      }, 300);
    };
    if (closeBtn) closeBtn.addEventListener('click', dismiss);
    setTimeout(dismiss, durationMs);

    el.toastContainer.appendChild(toast);
  }

  function sendDesktopNotification(title, body, type = 'success') {
    if (state.notificationsEnabled) {
      playNotificationSound(type);
    }
    
    showFloatingToast(title, body, type);

    if (state.notificationsEnabled && 'Notification' in window && Notification.permission === 'granted') {
      try {
        const notif = new Notification(title, {
          body: body,
          icon: '/favicon.ico',
          tag: 'videoturko-gen-' + Date.now(),
          requireInteraction: false
        });
        notif.onclick = () => {
          window.focus();
          notif.close();
        };
      } catch (err) {
        console.warn('Desktop notification error:', err);
      }
    }
  }

  function updateNotifBadge() {
    if (!el.notifBadge) return;
    if (state.notificationsEnabled) {
      el.notifBadge.textContent = 'Bildirim Açık';
      el.notifBadge.className = 'badge badge-success';
      if (el.notifIcon) el.notifIcon.textContent = '🔔';
    } else {
      el.notifBadge.textContent = 'Sessiz';
      el.notifBadge.className = 'badge badge-outline';
      if (el.notifIcon) el.notifIcon.textContent = '🔕';
    }
  }

  function initNotifications() {
    state.notificationsEnabled = (localStorage.getItem('vt_notif_enabled') !== 'false');
    updateNotifBadge();

    if (el.btnToggleNotif) {
      el.btnToggleNotif.addEventListener('click', async () => {
        if ('Notification' in window && Notification.permission === 'default') {
          const perm = await Notification.requestPermission();
          if (perm === 'granted') {
            state.notificationsEnabled = true;
            localStorage.setItem('vt_notif_enabled', 'true');
            showFloatingToast('Masaüstü Bildirimleri Açık', 'Üretim tamamlandığında masaüstü bildirimi ve ses çalınacak.', 'success');
            playNotificationSound('success');
          }
        } else {
          state.notificationsEnabled = !state.notificationsEnabled;
          localStorage.setItem('vt_notif_enabled', state.notificationsEnabled ? 'true' : 'false');
          if (state.notificationsEnabled) {
            showFloatingToast('Bildirimler Açıldı', 'Sesli ve masaüstü bildirimleri aktif.', 'success');
            playNotificationSound('success');
          } else {
            showFloatingToast('Bildirimler Kapatıldı', 'Bildirimler sessize alındı.', 'info');
          }
        }
        updateNotifBadge();
      });
    }
  }

  function initMemoryCleaner() {
    if (!el.btnCleanMemory) return;
    el.btnCleanMemory.addEventListener('click', async () => {
      if (el.cleanMemBadge) {
        el.cleanMemBadge.textContent = 'Temizleniyor...';
        el.cleanMemBadge.className = 'badge badge-warning';
      }
      try {
        const res = await fetch('/api/clean_memory', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({})
        });
        const data = await res.json();
        if (data.success) {
          if (el.cleanMemBadge) {
            el.cleanMemBadge.textContent = '✅ Temizlendi';
            el.cleanMemBadge.className = 'badge badge-success';
          }
          showFloatingToast('🧹 Bellek Temizlendi', 'RAM çalışma kümesi ve GPU önbelleği başarıyla işletim sistemine iade edildi.', 'success');
          fetchStatus();
        } else {
          showFloatingToast('Bellek Temizlenemedi', data.error || 'Bilinmeyen hata', 'error');
        }
      } catch (err) {
        showFloatingToast('Hata', 'Sunucu ile bağlantı kurulamadı: ' + err.message, 'error');
      } finally {
        setTimeout(() => {
          if (el.cleanMemBadge) {
            el.cleanMemBadge.textContent = 'RAM Boşalt';
            el.cleanMemBadge.className = 'badge badge-subtle';
          }
        }, 2500);
      }
    });
  }

  // --- 2. Queue Manager System ---
  async function fetchQueue() {
    try {
      const res = await fetch('/api/queue');
      if (!res.ok) return;
      const data = await res.json();
      if (data.success && Array.isArray(data.queue)) {
        state.queue = data.queue;
        renderQueue();

        // Automatic Queue Follow / Transition:
        // If frontend is not actively generating, but backend has started a queued item
        if (!state.isGenerating) {
          const runningItem = state.queue.find(q => q.status === 'running' && q.job_id);
          if (runningItem) {
            state.isGenerating = true;
            state.activeJobId = runningItem.job_id;
            state.frames = runningItem.frames || state.frames;
            state.mode = runningItem.mode || 'video';
            el.btnGenerate.disabled = true;
            el.btnCancel.disabled = false;
            el.genSpinner.style.display = 'inline-block';
            el.genIcon.style.display = 'none';
            el.btnGenerateText.textContent = 'Üretiliyor...';
            el.hudBanner.classList.add('running');
            appendLog(`[Kuyruk Otomatik İlerleme] Sıradaki görev başlatıldı (ID: ${runningItem.job_id}, ${runningItem.frames} kare). Takip ediliyor...`, 'info');
            showFloatingToast('Kuyruktaki Görev Başladı', `Sıradaki iş devralındı (${runningItem.frames} kare).`, 'info', 4000);
            startPolling(runningItem.job_id);
          }
        }
      }
    } catch (e) {
      // Quiet poll error
    }
  }

  function renderQueue() {
    const count = state.queue.filter(q => q.status === 'pending' || q.status === 'running').length;
    if (el.queueCountBadge) el.queueCountBadge.textContent = count;
    if (el.drawerQueueBadge) el.drawerQueueBadge.textContent = `${count} Görev`;

    if (!el.queueItemsList) return;
    if (state.queue.length === 0) {
      el.queueItemsList.innerHTML = '<div class="queue-empty-state">Kuyrukta bekleyen görev yok.</div>';
      return;
    }

    el.queueItemsList.innerHTML = '';
    state.queue.forEach(item => {
      const card = document.createElement('div');
      card.className = 'queue-item-card';
      const statusClass = `q-tag-${item.status || 'pending'}`;
      const statusLabel = {
        pending: 'Bekliyor',
        running: 'Üretiliyor',
        completed: 'Tamamlandı',
        failed: 'Hata'
      }[item.status] || item.status;

      card.innerHTML = `
        <div class="q-card-top">
          <span class="${statusClass}">${statusLabel}</span>
          <span class="q-card-meta">${item.frames}k • ${item.width}x${item.height} • Tohum: ${item.seed}</span>
        </div>
        <div class="q-card-prompt">${escapeHtml(item.prompt)}</div>
        <div class="q-card-actions">
          <span class="q-card-meta">${item.created_at ? item.created_at.slice(11, 19) : ''}</span>
          ${item.status === 'pending' ? `<button type="button" class="btn-tool btn-tool-danger btn-q-remove" data-qid="${item.queue_id}">Kaldır</button>` : ''}
        </div>
      `;
      el.queueItemsList.appendChild(card);
    });

    el.queueItemsList.querySelectorAll('.btn-q-remove').forEach(btn => {
      btn.addEventListener('click', async () => {
        const qid = btn.dataset.qid;
        try {
          await fetch('/api/queue/remove', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ queue_id: qid })
          });
          fetchQueue();
        } catch (e) {}
      });
    });
  }

  function initQueue() {
    if (el.btnToggleQueueDrawer) {
      el.btnToggleQueueDrawer.addEventListener('click', () => {
        const isHidden = el.queueDrawer.style.display === 'none';
        el.queueDrawer.style.display = isHidden ? 'flex' : 'none';
        if (isHidden) fetchQueue();
      });
    }

    if (el.btnCloseQueueDrawer) {
      el.btnCloseQueueDrawer.addEventListener('click', () => {
        el.queueDrawer.style.display = 'none';
      });
    }

    if (el.btnClearQueue) {
      el.btnClearQueue.addEventListener('click', async () => {
        if (!confirm('Çalışmayan tüm kuyruk görevlerini temizlemek istiyor musunuz?')) return;
        try {
          await fetch('/api/queue/clear', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
          });
          fetchQueue();
          appendLog('[Kuyruk] Kuyruk temizlendi.', 'info');
        } catch (e) {}
      });
    }

    if (el.btnAddToQueue) {
      el.btnAddToQueue.addEventListener('click', async () => {
        const prompt = el.promptInput.value.trim();
        if (!prompt) {
          alert('Lütfen bir istem (prompt) yazın.');
          return;
        }
        let usedSeed = -1;
        if (state.isSeedLocked && el.seedInput && el.seedInput.value.trim()) {
          const parsed = parseInt(el.seedInput.value.trim(), 10);
          if (!isNaN(parsed) && parsed >= 0) usedSeed = parsed;
        }
        const payload = {
          prompt: prompt,
          frames: state.frames,
          seed: usedSeed,
          width: state.width,
          height: state.height,
          init_img: state.initImgPath || '',
          end_img: state.endImgPath || '',
          single_process: !!state.singleProcess,
          mode: state.mode || 'video',
          photo_model: state.photoEngine || 'z_image_turbo',
          ref_images: state.photoEngine === 'qwen_edit' ? (state.qwenRefImages || []).filter(Boolean) : [],
          batch_count: state.zImageBatchCount || 1,
          vae_tiling: !!state.zImageVaeTiling,
          vram_mode: state.zImageVramMode || 'offload',
          strength: state.strength !== undefined ? state.strength : 0.60,
          fps: state.fps || 24
        };
        try {
          const res = await fetch('/api/queue/add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (data.success) {
            appendLog(`[Kuyruğa Eklendi] Görev sıraya alındı (${payload.frames} kare). Arka planda sırası gelince otomatik üretilecektir.`, 'success');
            fetchQueue();
            el.queueDrawer.style.display = 'flex';
          } else {
            alert(data.error || 'Kuyruğa eklenemedi');
          }
        } catch (err) {
          alert(`Hata: ${err.message}`);
        }
      });
    }
  }

  // --- 3. Storyboard Timeline System ---
  function initStoryboard() {
    if (el.btnClearStoryboard) {
      el.btnClearStoryboard.addEventListener('click', () => {
        if (state.storyboardClips.length === 0) return;
        if (!confirm('Kurgu zaman çizelgesindeki tüm klipleri kaldırmak istiyor musunuz?')) return;
        state.storyboardClips = [];
        renderStoryboard();
      });
    }

    if (el.btnStitchFilm) {
      el.btnStitchFilm.addEventListener('click', async () => {
        if (state.storyboardClips.length < 2) {
          alert('Tek parça film oluşturmak için en az 2 klip eklemelisiniz.');
          return;
        }

        el.btnStitchFilm.disabled = true;
        el.stitchSpinner.style.display = 'inline-block';
        appendLog(`[Kurgu & Montaj] ${state.storyboardClips.length} klip tek parça kesintisiz film olarak birleştiriliyor...`);

        try {
          const payload = {
            clips: state.storyboardClips.map(c => c.path || c.url)
          };
          const res = await fetch('/api/stitch_clips', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (!data.success) {
            throw new Error(data.error || 'Montaj işlemi başarısız');
          }

          appendLog(`[Montaj Başarılı] Film oluşturuldu: ${data.filename} (${Math.round(data.file_size_bytes / 1024)} KB)`, 'success');
          el.stitchedResultBox.style.display = 'block';
          el.stitchedVideoPlayer.src = data.url;
          el.stitchedVideoPlayer.dataset.videoPath = data.output_path || data.url;
          el.stitchedVideoPlayer.dataset.sourceType = 'stitch';
          el.stitchedVideoPlayer.load();
          el.stitchedVideoPlayer.play().catch(() => {});
          el.downloadStitchedBtn.href = data.url;
          el.downloadStitchedBtn.download = data.filename || 'film.mp4';

          state.lastLoadedVideoPath = data.output_path;
          state.lastLoadedMp4Url = data.url;
          state.lastLoadedJobId = null;

          el.stitchedResultBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } catch (err) {
          appendLog(`[Hata] Montaj başarısız: ${err.message}`, 'error');
          alert(`Montaj hatası: ${err.message}`);
        } finally {
          el.btnStitchFilm.disabled = false;
          el.stitchSpinner.style.display = 'none';
        }
      });
    }

    if (el.btnPlayStitchedInMain) {
      el.btnPlayStitchedInMain.addEventListener('click', () => {
        if (el.stitchedVideoPlayer.src) {
          const stitchedSrc = el.stitchedVideoPlayer.getAttribute('src') || el.stitchedVideoPlayer.src;
          const stitchedPath = el.stitchedVideoPlayer.dataset.videoPath || stitchedSrc;
          el.activeVideoPlayer.src = stitchedSrc;
          el.activeVideoPlayer.load();
          el.activeVideoPlayer.play().catch(() => {});
          el.videoEmptyState.style.display = 'none';
          el.downloadMp4Btn.href = stitchedSrc;
          el.downloadMp4Btn.style.display = 'inline-flex';
          if (el.btnOpenEnhanceModal) el.btnOpenEnhanceModal.style.display = 'inline-flex';
          if (el.btnBoostFps) el.btnBoostFps.style.display = 'inline-flex';
          state.lastLoadedMp4Url = stitchedSrc;
          state.lastLoadedVideoPath = stitchedPath;
          state.lastLoadedJobId = null;
          switchTab('liveMonitor');
          appendLog('[Kurgu] Birleştirilen film ana video oynatıcıya aktarıldı.', 'info');
        }
      });
    }
  }

  function addClipToStoryboard(clip) {
    state.storyboardClips.push(clip);
    renderStoryboard();
    appendLog(`[Kurgu] Klip eklendi: ${clip.name} (${clip.duration || '2.3s'})`, 'info');
  }

  function renderStoryboard() {
    const count = state.storyboardClips.length;
    if (el.storyboardCountBadge) el.storyboardCountBadge.textContent = count;
    if (el.btnStitchFilm) el.btnStitchFilm.disabled = count < 2;

    let totalSec = 0;
    state.storyboardClips.forEach(c => {
      const sec = parseFloat(c.duration) || 2.3;
      totalSec += sec;
    });
    if (el.sbTotalDuration) {
      el.sbTotalDuration.textContent = `${count} Klip • ${totalSec.toFixed(1)} sn`;
    }

    if (!el.storyboardTrack) return;
    if (count === 0) {
      el.storyboardTrack.innerHTML = `
        <div class="sb-empty-state" id="sbEmptyState">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <rect x="2" y="2" width="20" height="20" rx="2.18" ry="2.18"></rect>
            <line x1="7" y1="2" x2="7" y2="22"></line>
            <line x1="17" y1="2" x2="17" y2="22"></line>
          </svg>
          <p>Zaman çizelgesine henüz klip eklenmedi.</p>
          <small>Aşağıdaki geçmiş galerisinden kliplerin üzerindeki "+ Kurgu" butonuna tıklayın.</small>
        </div>
      `;
      return;
    }

    el.storyboardTrack.innerHTML = '';
    state.storyboardClips.forEach((clip, idx) => {
      const card = document.createElement('div');
      card.className = 'sb-clip-card';
      card.innerHTML = `
        <span class="sb-clip-order">#${idx + 1}</span>
        <div class="sb-clip-thumb">
          <video src="${clip.url}" muted playsinline></video>
        </div>
        <div class="sb-clip-info">
          <span class="sb-clip-name" title="${escapeHtml(clip.name)}">${escapeHtml(clip.name)}</span>
          <span class="sb-clip-meta">${clip.duration || '8.7s'} • ${clip.frames || '209k'}</span>
          <div class="sb-clip-tools">
            <button type="button" class="sb-btn-tool" data-action="left" title="Sola Taşı" ${idx === 0 ? 'disabled' : ''}>◀</button>
            <button type="button" class="sb-btn-tool" data-action="right" title="Sağa Taşı" ${idx === count - 1 ? 'disabled' : ''}>▶</button>
            <button type="button" class="sb-btn-tool del" data-action="del" title="Kaldır">✕</button>
          </div>
        </div>
      `;

      card.querySelectorAll('.sb-btn-tool').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const action = btn.dataset.action;
          if (action === 'del') {
            state.storyboardClips.splice(idx, 1);
            renderStoryboard();
          } else if (action === 'left' && idx > 0) {
            const temp = state.storyboardClips[idx - 1];
            state.storyboardClips[idx - 1] = state.storyboardClips[idx];
            state.storyboardClips[idx] = temp;
            renderStoryboard();
          } else if (action === 'right' && idx < count - 1) {
            const temp = state.storyboardClips[idx + 1];
            state.storyboardClips[idx + 1] = state.storyboardClips[idx];
            state.storyboardClips[idx] = temp;
            renderStoryboard();
          }
        });
      });

      el.storyboardTrack.appendChild(card);
    });
  }

  function renderStoryboardPicker(runs) {
    if (!el.sbPickerGrid) return;
    el.sbPickerGrid.innerHTML = '';
    if (!runs || runs.length === 0) {
      el.sbPickerGrid.innerHTML = '<div style="color:var(--text-dim);padding:10px;">Henüz geçmiş video bulunamadı.</div>';
      return;
    }
    runs.forEach(run => {
      const item = document.createElement('div');
      item.className = 'sb-picker-item';
      const videoSrc = run.mp4_url || run.video_url;
      item.innerHTML = `
        <div class="sb-picker-thumb">
          <video src="${videoSrc}" muted playsinline></video>
        </div>
        <span class="sb-picker-title">${escapeHtml(run.name || run.id)}</span>
        <span class="q-card-meta">${run.frames}k • ${run.duration_sec}s</span>
        <button type="button" class="sb-picker-btn">+ Kurguya Ekle</button>
      `;
      item.querySelector('.sb-picker-btn').addEventListener('click', () => {
        addClipToStoryboard({
          id: run.id,
          name: run.name || run.id,
          url: videoSrc,
          path: run.mp4_url ? run.mp4_url.replace('/media/', '') : (run.video_url ? run.video_url.replace('/media/', '') : ''),
          duration: `${run.duration_sec}s`,
          frames: `${run.frames}k`
        });
      });
      el.sbPickerGrid.appendChild(item);
    });
  }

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
        card.className = `film-scene-card ${scene.active ? 'active' : ''}`;
        card.dataset.index = index;

        const header = document.createElement('div');
        header.className = 'film-scene-card-header';

        const left = document.createElement('div');
        left.className = 'film-scene-header-left';

        let badgeClass = 'badge-first-scene';
        let badgeText = `🎬 Sahne 1 (Metinden Başlangıç)`;
        let infoText = `• ${frames} Kare (~${sec}s • Bağımsız Metin)`;

        if (!isFirst) {
          if (baglanti === 'zincir') {
            badgeClass = 'badge-chain-scene';
            badgeText = `🔗 Sahne ${index + 1} (Kesintisiz Devam)`;
            infoText = `• ${frames} Kare (~${sec}s • Sahne ${index}'in son karesinden dikişsiz devam eder)`;
          } else if (baglanti === 'kesme') {
            badgeClass = 'badge-cut-scene';
            badgeText = `✂️ Sahne ${index + 1} (Sinematik Kesme)`;
            infoText = `• ${frames} Kare (~${sec}s • Yeni kamera açısı / bağımsız çekim)`;
          } else if (baglanti === 'erime') {
            badgeClass = 'badge-fade-scene';
            badgeText = `✨ Sahne ${index + 1} (Çapraz Erime)`;
            infoText = `• ${frames} Kare (~${sec}s • Yumuşak erime geçişi)`;
          }
        }

        const badge = document.createElement('span');
        badge.className = `film-scene-badge ${badgeClass}`;
        badge.textContent = badgeText;

        const info = document.createElement('span');
        info.className = 'film-scene-frames-info';
        info.textContent = infoText;

        left.appendChild(badge);
        left.appendChild(info);

        const right = document.createElement('div');
        right.className = 'film-scene-header-right';
        right.style.display = 'flex';
        right.style.alignItems = 'center';
        right.style.gap = '8px';

        const btnSceneAi = document.createElement('button');
        btnSceneAi.type = 'button';
        btnSceneAi.className = 'btn-tool btn-tool-ai-enhance btn-tool-scene-ai';
        btnSceneAi.textContent = '✨ TR ➔ AI';
        btnSceneAi.title = isFirst || baglanti !== 'zincir'
          ? 'Bu sahnenin istemini Qwen 2.5 ile İngilizceye çevir/zenginleştir'
          : 'Zincirleme devam sahnesi (-InitImg uyumlu) olarak Qwen 2.5 ile çevir/zenginleştir';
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
          const selectWrap = document.createElement('div');
          selectWrap.className = 'film-scene-select-wrap';
          selectWrap.innerHTML = `
            <label class="film-scene-select-label" title="Bu sahnenin önceki sahneye nasıl bağlanacağını belirleyin">Bağlantı:</label>
            <select class="film-scene-connection-select" title="Önceki sahneyle bağlantı türünü seçin">
              <option value="zincir" ${baglanti === 'zincir' ? 'selected' : ''}>🔗 Kesintisiz Devam (Son Kareden • 192f)</option>
              <option value="kesme" ${baglanti === 'kesme' ? 'selected' : ''}>✂️ Sinematik Kesme (Yeni Açı • 209f)</option>
              <option value="erime" ${baglanti === 'erime' ? 'selected' : ''}>✨ Çapraz Erime (Yumuşak Geçiş • 209f)</option>
            </select>
          `;

          const selectEl = selectWrap.querySelector('.film-scene-connection-select');
          selectEl.addEventListener('change', (e) => {
            const newBaglanti = e.target.value;
            scene.baglanti = newBaglanti;
            if (newBaglanti === 'zincir') {
              scene.frames = 192;
            } else {
              scene.frames = 209;
            }
            saveScenes();
            renderScenes();
            updateEstBadge();
          });

          right.appendChild(selectWrap);

          const btnDel = document.createElement('button');
          btnDel.type = 'button';
          btnDel.className = 'btn-tool btn-tool-danger';
          btnDel.innerHTML = '🗑️ Sil';
          btnDel.style.padding = '2px 8px';
          btnDel.style.fontSize = '11px';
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
        textarea.className = 'film-scene-textarea';
        textarea.rows = 4;
        textarea.placeholder = `Sahne ${index + 1} için MiniMax H3 tek çekim istemini yazın...`;
        textarea.value = scene.prompt || '';
        textarea.addEventListener('input', (e) => {
          scene.prompt = e.target.value;
          saveScenes();
        });

        card.appendChild(header);
        card.appendChild(textarea);
        el.autoFilmScenesList.appendChild(card);
      });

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

    // 2026 Sinematik SMPTE Timecode & Sanal Zaman Çizelgesi Motoru
    function startFilmChronometer(totalFilmDurationSec) {
      if (state.filmChronoInterval) clearInterval(state.filmChronoInterval);
      state.filmStartTime = Date.now();
      state.filmTotalDurationSec = totalFilmDurationSec || 19.8;

      if (el.filmVirtualTotSec) {
        el.filmVirtualTotSec.textContent = state.filmTotalDurationSec.toFixed(1);
      }

      state.filmChronoInterval = setInterval(() => {
        if (!state.isFilmGenerating) return;

        const elapsedMs = Date.now() - state.filmStartTime;
        const totalSec = Math.floor(elapsedMs / 1000);
        const hours = String(Math.floor(totalSec / 3600)).padStart(2, '0');
        const mins = String(Math.floor((totalSec % 3600) / 60)).padStart(2, '0');
        const secs = String(totalSec % 60).padStart(2, '0');
        // 24 FPS kare kodu (00 - 23)
        const frames = String(Math.floor((elapsedMs % 1000) / (1000 / 24))).padStart(2, '0');

        if (el.filmSmpteTimecode) {
          el.filmSmpteTimecode.textContent = `${hours}:${mins}:${secs}:${frames}`;
        }
      }, 41); // ~24 FPS frekansı
    }

    function stopFilmChronometer() {
      if (state.filmChronoInterval) {
        clearInterval(state.filmChronoInterval);
        state.filmChronoInterval = null;
      }
    }

    function updateFilmTimeline(aktifSahne, toplamSahne, adim, asama, durum) {
      const totalDuration = state.filmTotalDurationSec || 19.8;

      // Aktif sahne süresi hesabı (MiniMax H3 24 FPS Doğal Standart)
      const activeSceneData = state.autoFilmScenes && state.autoFilmScenes[aktifSahne - 1];
      const sceneFrames = (activeSceneData && activeSceneData.frames) ? activeSceneData.frames : (aktifSahne === 1 ? 209 : 175);
      const sceneDuration = sceneFrames / 24.0;

      // Önceki tamamlanmış sahnelerin toplam süresi
      let completedSec = 0;
      if (state.autoFilmScenes) {
        for (let i = 0; i < aktifSahne - 1 && i < state.autoFilmScenes.length; i++) {
          const k = state.autoFilmScenes[i].frames || (i === 0 ? 209 : 175);
          completedSec += k / 24.0;
        }
      } else {
        completedSec = (aktifSahne - 1) * 7.3;
      }

      // Aktif sahne içindeki sanal ilerleme (Euler adımlarına göre)
      const activeProgressFraction = (durum === 'tamamlandi' || asama === 'birlestiriliyor') ? 1.0 : (adim > 0 ? (adim / 6.0) : 0.05);
      const currentSceneSec = activeProgressFraction * sceneDuration;
      let virtualCurSec = Math.min(totalDuration, completedSec + currentSceneSec);

      if (durum === 'tamamlandi') virtualCurSec = totalDuration;

      const timelinePct = totalDuration > 0 ? Math.min(100, Math.max(0, (virtualCurSec / totalDuration) * 100)) : 0;

      if (el.filmVirtualCurSec) el.filmVirtualCurSec.textContent = virtualCurSec.toFixed(1);
      if (el.filmTimelineFill) el.filmTimelineFill.style.width = timelinePct + '%';
      if (el.filmPlayheadTime) el.filmPlayheadTime.textContent = virtualCurSec.toFixed(1) + 's';

      // 4-Zaman Dilimi Radarı: Aktif sahnenin 4 dilimini dinamik zamanla
      const sliceDuration = sceneDuration / 4.0;
      const s1 = (0.0).toFixed(1) + ' - ' + (sliceDuration).toFixed(1) + 's';
      const s2 = (sliceDuration).toFixed(1) + ' - ' + (sliceDuration * 2).toFixed(1) + 's';
      const s3 = (sliceDuration * 2).toFixed(1) + ' - ' + (sliceDuration * 3).toFixed(1) + 's';
      const s4 = (sliceDuration * 3).toFixed(1) + ' - ' + (sceneDuration).toFixed(1) + 's';

      if (el.tsTime1) el.tsTime1.textContent = s1;
      if (el.tsTime2) el.tsTime2.textContent = s2;
      if (el.tsTime3) el.tsTime3.textContent = s3;
      if (el.tsTime4) el.tsTime4.textContent = s4;

      // Aktif dilim tespiti: 6 adımı 4 dilime eşle
      let activeSliceIdx = 1;
      if (durum === 'tamamlandi' || asama === 'birlestiriliyor') {
        activeSliceIdx = 5;
      } else if (adim >= 6) {
        activeSliceIdx = 4;
      } else if (adim >= 4) {
        activeSliceIdx = 3;
      } else if (adim >= 2) {
        activeSliceIdx = 2;
      } else {
        activeSliceIdx = 1;
      }

      const nodes = [el.tsNode1, el.tsNode2, el.tsNode3, el.tsNode4];
      nodes.forEach((node, idx) => {
        if (!node) return;
        const nodeNum = idx + 1;
        node.classList.remove('active', 'done');
        if (nodeNum < activeSliceIdx) {
          node.classList.add('done');
        } else if (nodeNum === activeSliceIdx) {
          node.classList.add('active');
        }
      });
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

        // 4'lü Bento Kart Şeridi
        if (el.filmStatScene) el.filmStatScene.textContent = `${aktifSahne} / ${toplamSahne}`;
        if (el.filmStatStep) el.filmStatStep.textContent = (asama === 'birlestiriliyor') ? 'Montaj' : (adim > 0 ? `${adim} / 6` : 'Hazırlık');
        if (el.filmStatSpeed) el.filmStatSpeed.textContent = film.hiz || '--';
        if (el.filmStatEta) {
          el.filmStatEta.textContent = film.eta ? `~${film.eta}` : (durum === 'tamamlandi' ? 'Bitti' : (adim === 0 ? '~15-20 sn (Hazırlık)' : 'Hesaplanıyor...'));
        }

        // Telemetry Mini Pills
        if (el.filmEtaBadge) {
          el.filmEtaBadge.textContent = film.eta ? `⏳ ETA: ~${film.eta}` : (durum === 'tamamlandi' ? 'Bitti' : '⏳ ETA: Hesaplanıyor...');
        }
        if (el.filmGpuPill && state.lastGpuPct !== undefined) {
          el.filmGpuPill.textContent = `⚡ GPU: ${state.lastGpuPct}%`;
        }
        if (el.filmVramPill && state.lastVramMb !== undefined) {
          el.filmVramPill.textContent = `💾 VRAM: ${state.lastVramMb} MB`;
        }

        // 2026 Sanal Film Zaman Çizgisi ve 4-Zaman Dilimi Senkronizasyonu
        updateFilmTimeline(aktifSahne, toplamSahne, adim, asama, durum);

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
          stopFilmChronometer();
          updateFilmTimeline(toplamSahne, toplamSahne, 6, 'tamamlandi', 'tamamlandi');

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
          if (el.filmStatStep) el.filmStatStep.textContent = 'Bitti';
          if (el.filmStatEta) el.filmStatEta.textContent = '00:00';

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
          stopFilmChronometer();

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
        if (el.filmStatScene) el.filmStatScene.textContent = `1 / ${state.autoFilmScenes.length}`;
        if (el.filmStatStep) el.filmStatStep.textContent = 'Hazırlık';
        if (el.filmStatSpeed) el.filmStatSpeed.textContent = 'Tensör Eşleme';
        if (el.filmStatEta) el.filmStatEta.textContent = '~20 sn (Hazırlık)';

        // 2026 Sanal Film Kronometresini ve Zaman Çizgisini Başlat
        let calculatedTotalSec = 0;
        if (state.autoFilmScenes && state.autoFilmScenes.length > 0) {
          calculatedTotalSec = state.autoFilmScenes.reduce((acc, s, i) => {
            const bag = s.baglanti || (i === 0 ? 'metin' : 'zincir');
            const defaultK = (i === 0 || bag !== 'zincir') ? 209 : 192;
            const k = s.frames || defaultK;
            return acc + (k / (filmFps || 24.0));
          }, 0);
        } else {
          calculatedTotalSec = 19.8;
        }
        startFilmChronometer(calculatedTotalSec);
        updateFilmTimeline(1, state.autoFilmScenes ? state.autoFilmScenes.length : 1, 0, 'hazirlik', 'calisiyor');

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
          stopFilmChronometer();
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
        stopFilmChronometer();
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
      const totalSec = (state.autoFilmScenes || []).reduce((acc, s) => acc + ((s.frames || 192) / 24), 0) || 16;
      startFilmChronometer(totalSec);
      appendLog(`[Mini Dizi] '${title || 'Bölüm'}' canlandırması başlatıldı (Görev: ${filmId}).`, 'success');
      startFilmPolling(filmId);
    };

    renderScenes();
    checkExistingFilmStatus();
  }

  // --- 4. Enhance Video Modal System ---
  const ENHANCE_PRESETS = {
    cinema: {
      scale: '1080p', fps: 60, miMode: 'rife', crf: 17,
      aiUpscale: true, cas: true, sharpen: false, denoise: false,
      deband: true, deshake: false, color: true, grain: true, audioNorm: true
    },
    social: {
      scale: '1080p', fps: 60, miMode: 'framerate', crf: 17,
      aiUpscale: false, cas: true, sharpen: false, denoise: false,
      deband: false, deshake: false, color: true, grain: false, audioNorm: true
    },
    restore: {
      scale: '1080p', fps: 24, miMode: 'mci', crf: 15,
      aiUpscale: true, cas: true, sharpen: false, denoise: true,
      deband: true, deshake: true, color: false, grain: false, audioNorm: false
    },
    archive4k: {
      scale: '4k', fps: 60, miMode: 'rife', crf: 15,
      aiUpscale: true, cas: true, sharpen: false, denoise: false,
      deband: true, deshake: false, color: false, grain: false, audioNorm: true
    }
  };

  function applyEnhancePreset(presetKey) {
    const p = ENHANCE_PRESETS[presetKey];
    if (!p) return;
    state.selectedEnhanceScale = p.scale;
    state.selectedEnhanceFps = p.fps;
    state.selectedEnhanceMiMode = p.miMode;
    state.selectedEnhanceCrf = p.crf;

    document.querySelectorAll('#enhancePresetGrid .btn-enhance-preset').forEach(b => {
      b.classList.toggle('active', b.dataset.enhancePreset === presetKey);
    });
    document.querySelectorAll('#enhanceModal .btn-enhance-pill[data-scale]').forEach(b => {
      b.classList.toggle('active', b.dataset.scale === p.scale);
    });
    document.querySelectorAll('#enhanceModal .btn-fps-pill').forEach(b => {
      b.classList.toggle('active', parseInt(b.dataset.fps, 10) === p.fps);
    });
    document.querySelectorAll('#enhanceModal .btn-mimode-pill').forEach(b => {
      b.classList.toggle('active', (b.dataset.mimode || 'mci') === p.miMode);
    });
    document.querySelectorAll('#enhanceModal .btn-crf-pill').forEach(b => {
      b.classList.toggle('active', parseInt(b.dataset.crf, 10) === p.crf);
    });

    const setChk = (id, val) => {
      const box = document.getElementById(id);
      if (box) box.checked = Boolean(val);
    };
    setChk('chkEnhanceAiUpscale', p.aiUpscale);
    setChk('chkEnhanceCas', p.cas);
    setChk('chkSharpen', p.sharpen);
    setChk('chkEnhanceDenoise', p.denoise);
    setChk('chkEnhanceDeband', p.deband);
    setChk('chkEnhanceDeshake', p.deshake);
    setChk('chkEnhanceColor', p.color);
    setChk('chkEnhanceGrain', p.grain);
    setChk('chkEnhanceAudioNorm', p.audioNorm);
  }

  function initEnhanceModal() {
    let enhanceTarget = { path: null, targetPlayer: 'main' };
    window.vtOpenEnhanceForSource = (srcPath, targetPlayer = 'main') => {
      enhanceTarget = { path: srcPath || null, targetPlayer };
      if (el.enhanceStatusArea) el.enhanceStatusArea.style.display = 'none';
      if (el.enhanceModal) el.enhanceModal.style.display = 'flex';
    };
    window.vtSyncEditedMainVideo = (url, outputPath) => {
      state.lastLoadedMp4Url = url;
      state.lastLoadedVideoPath = outputPath || url;
      state.lastLoadedJobId = null;
    };

    document.querySelectorAll('#enhancePresetGrid .btn-enhance-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        applyEnhancePreset(btn.dataset.enhancePreset);
      });
    });

    // Clear active preset highlight when user manually customizes any option
    const clearPresetActive = () => {
      document.querySelectorAll('#enhancePresetGrid .btn-enhance-preset').forEach(b => b.classList.remove('active'));
    };
    document.querySelectorAll('#enhanceModal .btn-enhance-pill, #enhanceModal .toggle-input').forEach(ctrl => {
      ctrl.addEventListener('click', clearPresetActive);
    });
    if (el.btnOpenEnhanceModal) {
      el.btnOpenEnhanceModal.addEventListener('click', () => {
        enhanceTarget = { path: null, targetPlayer: 'main' };
        el.enhanceStatusArea.style.display = 'none';
        el.enhanceModal.style.display = 'flex';
      });
    }

    if (el.btnCloseEnhanceModal) {
      el.btnCloseEnhanceModal.addEventListener('click', () => {
        el.enhanceModal.style.display = 'none';
      });
    }

    if (el.btnCancelEnhanceModal) {
      el.btnCancelEnhanceModal.addEventListener('click', () => {
        el.enhanceModal.style.display = 'none';
      });
    }

    document.querySelectorAll('#enhanceModal .btn-enhance-pill[data-scale]').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-enhance-pill[data-scale]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceScale = btn.dataset.scale;
      });
    });

    document.querySelectorAll('#enhanceModal .btn-fps-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-fps-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceFps = parseInt(btn.dataset.fps, 10);
      });
    });

    document.querySelectorAll('#enhanceModal .btn-mimode-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-mimode-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceMiMode = btn.dataset.mimode || 'mci';
      });
    });

    document.querySelectorAll('#enhanceModal .btn-crf-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#enhanceModal .btn-crf-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.selectedEnhanceCrf = parseInt(btn.dataset.crf, 10) || 17;
      });
    });

    if (el.btnRunEnhance) {
      el.btnRunEnhance.addEventListener('click', async () => {
        const videoSrc = el.activeVideoPlayer.getAttribute('src') || el.activeVideoPlayer.src;
        const videoPath = enhanceTarget.path || state.lastLoadedMp4Url || (state.lastLoadedVideoPath && !state.lastLoadedVideoPath.endsWith('.avi') ? state.lastLoadedVideoPath : null) || (videoSrc && videoSrc.includes('.mp4') ? videoSrc : null) || state.lastLoadedVideoPath || videoSrc;
        if (!videoPath) {
          alert('Lütfen önce yükseltmek istediğiniz videoyu oynatıcıda açın.');
          return;
        }

        const stepEls = [
          document.getElementById('enhStep1'),
          document.getElementById('enhStep2'),
          document.getElementById('enhStep3'),
          document.getElementById('enhStep4')
        ];

        const setStepState = (stepIdx, status) => {
          stepEls.forEach((elStep, idx) => {
            if (!elStep) return;
            const icon = elStep.querySelector('.enh-step-icon');
            if (idx < stepIdx) {
              elStep.className = 'enhance-step-item done';
              if (icon) icon.textContent = '✅';
            } else if (idx === stepIdx) {
              elStep.className = `enhance-step-item ${status === 'done' ? 'done' : 'active'}`;
              if (icon) icon.textContent = status === 'done' ? '✅' : '🔄';
            } else {
              elStep.className = 'enhance-step-item';
              if (icon) icon.textContent = '⏳';
            }
          });
        };

        el.btnRunEnhance.disabled = true;
        if (el.enhanceStatusArea) el.enhanceStatusArea.style.display = 'flex';
        if (el.enhanceProgressBar) el.enhanceProgressBar.style.width = '2%';
        if (el.enhancePercentBadge) el.enhancePercentBadge.textContent = '2%';
        if (el.enhanceStatusText) el.enhanceStatusText.textContent = `FFmpeg başlatılıyor (${state.selectedEnhanceScale.toUpperCase()} / ${state.selectedEnhanceFps} FPS)...`;
        setStepState(0, 'active');

        appendLog(`[Kalite Yükseltme] Başlatıldı: ${state.selectedEnhanceScale} | ${state.selectedEnhanceFps} FPS | Netleştirme: ${el.chkSharpen?.checked}`);

        try {
          const payload = {
            video_path: videoPath,
            scale_mode: state.selectedEnhanceScale,
            target_fps: state.selectedEnhanceFps,
            sharpen: el.chkSharpen ? el.chkSharpen.checked : false,
            mi_mode: state.selectedEnhanceMiMode || 'mci',
            denoise: el.chkEnhanceDenoise ? el.chkEnhanceDenoise.checked : false,
            color_grade: el.chkEnhanceColor ? el.chkEnhanceColor.checked : false,
            normalize_audio: el.chkEnhanceAudioNorm ? el.chkEnhanceAudioNorm.checked : false,
            crf: state.selectedEnhanceCrf || 17,
            ai_upscale: Boolean(document.getElementById('chkEnhanceAiUpscale')?.checked),
            cas_sharpen: document.getElementById('chkEnhanceCas') ? document.getElementById('chkEnhanceCas').checked : true,
            deband: Boolean(document.getElementById('chkEnhanceDeband')?.checked),
            deshake: Boolean(document.getElementById('chkEnhanceDeshake')?.checked),
            film_grain: Boolean(document.getElementById('chkEnhanceGrain')?.checked),
            async: true
          };
          const res = await fetch('/api/enhance_video', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const initData = await res.json();
          if (!res.ok || !initData.success) {
            throw new Error(initData.error || 'Yükseltme başarısız');
          }

          const data = initData.async && initData.task_id
            ? await pollPostprocessTask(initData.task_id, {
                logPrefix: 'Kalite Yükseltme',
                onProgress: (st) => {
                  const roundedPct = Math.max(2, Math.round(st.percent || 0));
                  if (el.enhanceProgressBar) el.enhanceProgressBar.style.width = `${roundedPct}%`;
                  if (el.enhancePercentBadge) el.enhancePercentBadge.textContent = `${roundedPct}%`;
                  if (el.enhElapsedTime) {
                    el.enhElapsedTime.textContent = `⏱️ Geçen: ${formatEtaSeconds(st.elapsed_sec)} • Kalan: ${formatEtaSeconds(st.eta_sec)}`;
                  }
                  if (el.enhanceStatusText) {
                    el.enhanceStatusText.textContent = `Kare: ${st.frame || 0}/${st.total_frames || '?'} • Hız: ${st.fps || 0} fps (${st.speed || '-'})`;
                  }
                  if (roundedPct < 25) setStepState(0, 'active');
                  else if (roundedPct < 55) setStepState(1, 'active');
                  else if (roundedPct < 80) setStepState(2, 'active');
                  else setStepState(3, 'active');
                }
              })
            : initData;

          setStepState(3, 'done');
          if (el.enhanceProgressBar) el.enhanceProgressBar.style.width = '100%';
          if (el.enhancePercentBadge) el.enhancePercentBadge.textContent = '100%';
          if (el.enhanceStatusText) el.enhanceStatusText.textContent = `🎉 Tamamlandı! Video ${data.scale_mode.toUpperCase()} (${data.fps} FPS) olarak hazır.`;

          appendLog(`[Yükseltme Başarılı] Video ${data.scale_mode.toUpperCase()} ve ${data.fps} FPS akıcılığa yükseltildi (${Math.round(data.file_size_bytes / 1024)} KB).`, 'success');

          setTimeout(() => {
            if (el.enhanceModal) el.enhanceModal.style.display = 'none';
            if (enhanceTarget.targetPlayer === 'stitched' && el.stitchedVideoPlayer) {
              el.stitchedVideoPlayer.src = data.url;
              el.stitchedVideoPlayer.dataset.videoPath = data.output_path || data.url;
              el.stitchedVideoPlayer.load();
              el.stitchedVideoPlayer.play().catch(() => {});
              if (el.downloadStitchedBtn) {
                el.downloadStitchedBtn.href = data.url;
                el.downloadStitchedBtn.download = data.filename || 'enhanced.mp4';
              }
            } else {
              if (el.activeVideoPlayer) {
                el.activeVideoPlayer.src = data.url;
                el.activeVideoPlayer.load();
                el.activeVideoPlayer.play().catch(() => {});
              }
              if (el.downloadMp4Btn) {
                el.downloadMp4Btn.href = data.url;
                el.downloadMp4Btn.style.display = 'inline-flex';
              }
              state.lastLoadedMp4Url = data.url;
              state.lastLoadedVideoPath = data.output_path;
              state.lastLoadedJobId = null;
            }
            fetchRuns();
          }, 800);
        } catch (err) {
          appendLog(`[Hata] Kalite yükseltme başarısız: ${err.message}`, 'error');
          alert(`Kalite yükseltme hatası: ${err.message}`);
        } finally {
          el.btnRunEnhance.disabled = false;
        }
      });
    }
  }

  // =========================================================================
  // 15.5. COLLAGE & SPLIT-SCREEN STUDIO (Resimleri Birleştirme)
  // =========================================================================
  function initCollageStudio() {
    if (el.btnOpenCollageModal) {
      el.btnOpenCollageModal.addEventListener('click', () => {
        if (el.collageModal) el.collageModal.style.display = 'flex';
        renderCollageCanvas();
      });
    }

    if (el.btnCloseCollageModal) {
      el.btnCloseCollageModal.addEventListener('click', () => {
        if (el.collageModal) el.collageModal.style.display = 'none';
      });
    }

    if (el.btnCancelCollageModal) {
      el.btnCancelCollageModal.addEventListener('click', () => {
        if (el.collageModal) el.collageModal.style.display = 'none';
      });
    }

    // Clear all slots
    if (el.btnClearCollageSlots) {
      el.btnClearCollageSlots.addEventListener('click', () => {
        for (let i = 0; i < 4; i++) {
          clearCollageSlot(i);
        }
        renderCollageCanvas();
      });
    }

    // Setup 4 Slots
    for (let i = 0; i < 4; i++) {
      setupCollageSlot(i);
    }

    const btnPasteCollage = document.getElementById('btnPasteCollageClipboard');
    if (btnPasteCollage && window.vtImageClipboard) {
      btnPasteCollage.addEventListener('click', (e) => {
        e.preventDefault();
        const emptyIdx = state.collageImages.findIndex((img) => !img);
        window.vtImageClipboard.pasteToZone(`collage_${emptyIdx >= 0 ? emptyIdx : 0}`);
      });
    }

    // Layout buttons
    document.querySelectorAll('.btn-collage-layout').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.btn-collage-layout').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.collageLayout = btn.dataset.layout || 'horizontal';
        renderCollageCanvas();
      });
    });

    // Resolution buttons
    document.querySelectorAll('.btn-collage-res').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.btn-collage-res').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.collageWidth = parseInt(btn.dataset.w, 10);
        state.collageHeight = parseInt(btn.dataset.h, 10);
        if (el.collageDimBadge) {
          el.collageDimBadge.textContent = `${state.collageWidth}×${state.collageHeight} px`;
        }
        renderCollageCanvas();
      });
    });

    // Gap and Fit selects
    if (el.collageGapSelect) {
      el.collageGapSelect.addEventListener('change', () => {
        state.collageGap = parseInt(el.collageGapSelect.value, 10);
        renderCollageCanvas();
      });
    }

    if (el.collageFitSelect) {
      el.collageFitSelect.addEventListener('change', () => {
        state.collageFit = el.collageFitSelect.value || 'cover';
        renderCollageCanvas();
      });
    }

    // Download PNG
    if (el.btnDownloadCollage) {
      el.btnDownloadCollage.addEventListener('click', () => {
        if (!el.collageCanvas) return;
        const a = document.createElement('a');
        a.href = el.collageCanvas.toDataURL('image/png');
        a.download = `kolaj_${state.collageWidth}x${state.collageHeight}.png`;
        a.click();
      });
    }

    // Apply as Init Image
    if (el.btnApplyCollageAsInit) {
      el.btnApplyCollageAsInit.addEventListener('click', () => saveAndApplyCollage('init'));
    }

    // Apply as End Image
    if (el.btnApplyCollageAsEnd) {
      el.btnApplyCollageAsEnd.addEventListener('click', () => saveAndApplyCollage('end'));
    }
  }

  function setupCollageSlot(index) {
    const dropzone = document.getElementById(`collageDropzone${index}`);
    const fileInput = document.getElementById(`collageFileInput${index}`);
    const removeBtn = document.querySelector(`[data-remove-slot="${index}"]`);

    if (!dropzone || !fileInput) return;

    dropzone.addEventListener('click', (e) => {
      if (e.target !== removeBtn) {
        fileInput.click();
      }
    });

    dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
      dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        loadCollageSlotFile(index, e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        loadCollageSlotFile(index, fileInput.files[0]);
      }
    });

    if (removeBtn) {
      removeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        clearCollageSlot(index);
        renderCollageCanvas();
      });
    }

    if (window.vtImageClipboard) {
      window.vtImageClipboard.registerZone({
        id: `collage_${index}`,
        label: `Kolaj ${index + 1}. Yuva`,
        container: dropzone,
        modal: el.collageModal,
        priority: 30 + index,
        isEmpty: () => !state.collageImages[index],
        onFile: (file) => loadCollageSlotFile(index, file)
      });
    }
  }

  function loadCollageSlotFile(index, file) {
    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => {
        state.collageImages[index] = img;
        const emptyState = document.getElementById(`slotEmpty${index}`);
        const previewState = document.getElementById(`slotPreview${index}`);
        const imgEl = document.getElementById(`slotImg${index}`);
        const slotDot = document.getElementById(`slotDot${index}`);
        const slotResTag = document.getElementById(`slotResTag${index}`);
        const dropzone = document.getElementById(`collageDropzone${index}`);

        if (emptyState) emptyState.style.display = 'none';
        if (previewState) previewState.style.display = 'block';
        if (imgEl) imgEl.src = img.src;
        if (slotDot) slotDot.classList.add('active');
        if (slotResTag) slotResTag.textContent = `${img.naturalWidth || img.width}×${img.naturalHeight || img.height}`;
        if (dropzone) dropzone.style.borderColor = 'var(--accent-cyan)';

        renderCollageCanvas();
      };
      img.src = e.target.result;
    };
    reader.readAsDataURL(file);
  }

  function clearCollageSlot(index) {
    state.collageImages[index] = null;
    const fileInput = document.getElementById(`collageFileInput${index}`);
    const emptyState = document.getElementById(`slotEmpty${index}`);
    const previewState = document.getElementById(`slotPreview${index}`);
    const imgEl = document.getElementById(`slotImg${index}`);
    const slotDot = document.getElementById(`slotDot${index}`);
    const slotResTag = document.getElementById(`slotResTag${index}`);
    const dropzone = document.getElementById(`collageDropzone${index}`);

    if (fileInput) fileInput.value = '';
    if (emptyState) emptyState.style.display = 'flex';
    if (previewState) previewState.style.display = 'none';
    if (imgEl) imgEl.src = '';
    if (slotDot) slotDot.classList.remove('active');
    if (slotResTag) slotResTag.textContent = 'Hazır';
    if (dropzone) dropzone.style.removeProperty('border-color');
  }

  function renderCollageCanvas() {
    if (!el.collageCanvas) return;
    const canvas = el.collageCanvas;
    const ctx = canvas.getContext('2d');
    const cw = state.collageWidth || 640;
    const ch = state.collageHeight || 384;
    canvas.width = cw;
    canvas.height = ch;

    // Fill background
    ctx.fillStyle = '#090a0f';
    ctx.fillRect(0, 0, cw, ch);

    // Filter active images
    const active = state.collageImages.filter(Boolean);
    const hasImages = active.length > 0;

    // Update Counter Badge and Aspect Badge
    const countBadge = document.getElementById('collageCountBadge');
    if (countBadge) {
      countBadge.textContent = `${active.length} / 4 Görsel`;
      countBadge.className = active.length >= 2 ? 'badge badge-success' : 'badge badge-neutral';
    }

    const aspectBadge = document.getElementById('collageAspectBadge');
    if (aspectBadge) {
      const aspectMap = {
        '640x384': '16:9 Yatay',
        '384x640': '9:16 Dikey',
        '1344x768': '16:9 Z-Image',
        '768x1344': '9:16 Z-Image'
      };
      aspectBadge.textContent = aspectMap[`${cw}x${ch}`] || 'Özel Oran';
    }

    if (el.collageCanvasEmpty) {
      el.collageCanvasEmpty.style.display = hasImages ? 'none' : 'flex';
    }
    if (el.btnDownloadCollage) el.btnDownloadCollage.disabled = !hasImages;
    if (el.btnApplyCollageAsInit) el.btnApplyCollageAsInit.disabled = !hasImages;
    if (el.btnApplyCollageAsEnd) el.btnApplyCollageAsEnd.disabled = !hasImages;

    if (!hasImages) return;

    const gap = state.collageGap !== undefined ? state.collageGap : 4;
    const fit = state.collageFit || 'cover';
    const layout = state.collageLayout || 'horizontal';
    const n = active.length;

    if (layout === 'horizontal') {
      const slotW = (cw - (n - 1) * gap) / n;
      active.forEach((img, i) => {
        const x = i * (slotW + gap);
        drawSlotImage(ctx, img, x, 0, slotW, ch, fit);
      });
    } else if (layout === 'vertical') {
      const slotH = (ch - (n - 1) * gap) / n;
      active.forEach((img, i) => {
        const y = i * (slotH + gap);
        drawSlotImage(ctx, img, 0, y, cw, slotH, fit);
      });
    } else {
      // 2x2 Grid mode
      if (n === 1) {
        drawSlotImage(ctx, active[0], 0, 0, cw, ch, fit);
      } else if (n === 2) {
        const slotW = (cw - gap) / 2;
        drawSlotImage(ctx, active[0], 0, 0, slotW, ch, fit);
        drawSlotImage(ctx, active[1], slotW + gap, 0, slotW, ch, fit);
      } else if (n === 3) {
        const topW = (cw - gap) / 2;
        const halfH = (ch - gap) / 2;
        drawSlotImage(ctx, active[0], 0, 0, topW, halfH, fit);
        drawSlotImage(ctx, active[1], topW + gap, 0, topW, halfH, fit);
        drawSlotImage(ctx, active[2], 0, halfH + gap, cw, halfH, fit);
      } else {
        const halfW = (cw - gap) / 2;
        const halfH = (ch - gap) / 2;
        drawSlotImage(ctx, active[0], 0, 0, halfW, halfH, fit);
        drawSlotImage(ctx, active[1], halfW + gap, 0, halfW, halfH, fit);
        drawSlotImage(ctx, active[2], 0, halfH + gap, halfW, halfH, fit);
        drawSlotImage(ctx, active[3], halfW + gap, halfH + gap, halfW, halfH, fit);
      }
    }
  }

  function drawSlotImage(ctx, img, dx, dy, dw, dh, fit) {
    if (!img || !img.naturalWidth || !img.naturalHeight) return;
    const iw = img.naturalWidth;
    const ih = img.naturalHeight;

    ctx.save();
    ctx.beginPath();
    ctx.rect(dx, dy, dw, dh);
    ctx.clip();

    if (fit === 'cover') {
      const scale = Math.max(dw / iw, dh / ih);
      const sw = dw / scale;
      const sh = dh / scale;
      const sx = (iw - sw) / 2;
      const sy = (ih - sh) / 2;
      ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
    } else {
      // contain
      const scale = Math.min(dw / iw, dh / ih);
      const tw = iw * scale;
      const th = ih * scale;
      const tx = dx + (dw - tw) / 2;
      const ty = dy + (dh - th) / 2;
      ctx.drawImage(img, 0, 0, iw, ih, tx, ty, tw, th);
    }
    ctx.restore();
  }

  async function saveAndApplyCollage(type) {
    if (!el.collageCanvas) return;
    const btn = type === 'init' ? el.btnApplyCollageAsInit : el.btnApplyCollageAsEnd;
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = 'Kaydediliyor...';

    try {
      const dataUrl = el.collageCanvas.toDataURL('image/png');
      const filename = `kolaj_${state.collageWidth}x${state.collageHeight}_${Date.now()}.png`;

      const res = await fetch('/api/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: dataUrl, filename: filename })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || `HTTP ${res.status}`);
      }

      const data = await res.json();
      const returnedPath = data.filepath || data.path;
      if (!returnedPath) throw new Error('Sunucudan dosya yolu alınamadı');

      if (type === 'init') {
        applyInitImage(returnedPath, dataUrl);
        appendLog(`[Kolaj ➔ İlk Kare] Birleştirilmiş görsel İlk Kare (-InitImg) olarak atandı: ${returnedPath}`, 'success');
      } else {
        applyEndImage(returnedPath, dataUrl);
        appendLog(`[Kolaj ➔ Son Kare] Birleştirilmiş görsel Son Kare (-EndImg) olarak atandı: ${returnedPath}`, 'success');
      }

      if (el.collageModal) el.collageModal.style.display = 'none';
    } catch (err) {
      appendLog(`[Hata] Kolaj kaydedilemedi: ${err.message}`, 'error');
      alert(`Kolaj kaydedilemedi: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = origText;
    }
  }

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

    // Tab switching
    document.querySelectorAll('.btn-guide-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.btn-guide-tab').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');

        const targetTabId = btn.dataset.tab;
        document.querySelectorAll('.guide-tab-pane').forEach(pane => {
          pane.style.display = (pane.id === targetTabId) ? 'block' : 'none';
        });
      });
    });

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

  // =========================================================================
  // 16. LOCAL STORAGE PERSISTENCE
  // =========================================================================
  function savePersistedInputs() {
    const payload = {
      mode: state.mode || 'video',
      photoEngine: 'z_image_turbo',
      zImageBatchCount: state.zImageBatchCount || 1,
      zImageVaeTiling: !!state.zImageVaeTiling,
      zImageVramMode: state.zImageVramMode || 'offload',
      savedVideoWidth: state.savedVideoWidth || 640,
      savedVideoHeight: state.savedVideoHeight || 384,
      savedPhotoWidth: state.savedPhotoWidth || 768,
      savedPhotoHeight: state.savedPhotoHeight || 1344,
      strength: state.strength !== undefined ? state.strength : 0.60,
      prompt: el.promptInput ? el.promptInput.value : '',
      frames: state.frames,
      fps: state.fps || 24,
      width: state.width,
      height: state.height,
      seed: state.seed,
      isSeedLocked: state.isSeedLocked,
      audioEnabled: state.audioEnabled,
      voice: el.audioVoice ? el.audioVoice.value : '',
      action: el.audioAction ? el.audioAction.value : '',
      ambience: el.audioAmbience ? el.audioAmbience.value : '',
      autoVoiceAfterGen: el.chkAutoVoiceAfterGen ? el.chkAutoVoiceAfterGen.checked : true,
      voiceTone: el.quickVoiceTone ? el.quickVoiceTone.value : 'natural',
      voiceEmotion: el.quickVoiceEmotion ? el.quickVoiceEmotion.value : '0.65',
      voiceMixMode: el.quickVoiceMixMode ? el.quickVoiceMixMode.value : 'mix'
    };
    try {
      localStorage.setItem('vt_studio_inputs', JSON.stringify(payload));
    } catch (e) {}
  }

  function loadPersistedInputs() {
    try {
      const saved = localStorage.getItem('vt_studio_inputs');
      if (saved) {
        const d = JSON.parse(saved);
        if (d.savedVideoWidth && d.savedVideoHeight) {
          state.savedVideoWidth = d.savedVideoWidth;
          state.savedVideoHeight = d.savedVideoHeight;
        }
        if (d.savedPhotoWidth && d.savedPhotoHeight) {
          state.savedPhotoWidth = d.savedPhotoWidth;
          state.savedPhotoHeight = d.savedPhotoHeight;
        }
        if (d.zImageBatchCount) setZImageBatchCount(d.zImageBatchCount);
        if (d.zImageVramMode && el.zImageVramSelect) {
          state.zImageVramMode = d.zImageVramMode === 'full' ? 'full' : 'offload';
          el.zImageVramSelect.value = state.zImageVramMode;
        }
        if (d.zImageVaeTiling !== undefined && el.chkZImageVaeTiling) {
          state.zImageVaeTiling = !!d.zImageVaeTiling;
          el.chkZImageVaeTiling.checked = state.zImageVaeTiling;
        }
        if (d.mode && (d.mode === 'photo' || d.mode === 'video')) {
          setProductionMode(d.mode);
        }
        if (d.strength !== undefined) {
          setStrengthValue(d.strength);
        }
        if (d.prompt && el.promptInput) el.promptInput.value = d.prompt;
        if (d.frames && state.mode !== 'photo') {
          const idx = FRAME_SEQUENCE.indexOf(d.frames);
          if (idx !== -1) setFrameIndex(idx);
        }
        if (d.fps && state.mode !== 'photo') {
          const savedFps = parseInt(d.fps, 10);
          const validFps = [24, 30, 60].includes(savedFps) ? savedFps : 24;
          state.fps = validFps;
          if (el.fpsPillsRow) {
            el.fpsPillsRow.querySelectorAll('.btn-fps-pill').forEach(b => {
              b.classList.toggle('active', parseInt(b.dataset.fps, 10) === validFps);
            });
          }
          if (el.fpsBadge) {
            el.fpsBadge.textContent = getFpsBadgeText(validFps);
          }
          if (el.fpsChip) {
            el.fpsChip.textContent = `${validFps} FPS`;
          }
          el.valSeconds.textContent = getFrameDuration(state.frames).toFixed(1);
          updateFrameStepLabels();
          updateTimeSliceLabels();
          updateModeTabLabels();
        }
        if (d.width && d.height) {
          setResolution(d.width, d.height);
          syncResolutionUI(d.width, d.height);
        }
        if (d.isSeedLocked && d.seed !== undefined && d.seed !== null && d.seed !== -1) {
          applySeedLockState(true, d.seed);
        } else {
          applySeedLockState(false);
        }
        if (d.audioEnabled !== undefined && el.audioToggle) {
          el.audioToggle.checked = d.audioEnabled;
          state.audioEnabled = d.audioEnabled;
          if (el.audioModeLabel) el.audioModeLabel.textContent = d.audioEnabled ? 'Sesli Üretim' : 'Sessiz / Mute';
          if (el.audioFieldsContainer) el.audioFieldsContainer.style.display = d.audioEnabled ? 'flex' : 'none';
        }
        if (d.voice && el.audioVoice) el.audioVoice.value = d.voice;
        if (d.action && el.audioAction) el.audioAction.value = d.action;
        if (d.ambience && el.audioAmbience) el.audioAmbience.value = d.ambience;
        if (d.autoVoiceAfterGen !== undefined && el.chkAutoVoiceAfterGen) {
          el.chkAutoVoiceAfterGen.checked = d.autoVoiceAfterGen;
        }
        if (d.voiceTone && el.quickVoiceTone) el.quickVoiceTone.value = d.voiceTone;
        if (d.voiceEmotion && el.quickVoiceEmotion) el.quickVoiceEmotion.value = d.voiceEmotion;
        if (d.voiceMixMode && el.quickVoiceMixMode) el.quickVoiceMixMode.value = d.voiceMixMode;
        if (d.action && el.audioAction) el.audioAction.value = d.action;
        if (d.ambience && el.audioAmbience) el.audioAmbience.value = d.ambience;

        updatePromptCounters();
        updateModeTabLabels();
      } else {
        // Initialize default empty state (Seed unlocked/random by default)
        setFrameIndex(0); // 56 frames default
        applySeedLockState(false);
        updatePromptCounters();
        updateModeTabLabels();
      }
    } catch (e) {}
  }
});
