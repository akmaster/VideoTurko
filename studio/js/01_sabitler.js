// VideoTurko Studio — 1. Sabitler ve yapılandırma
// app.js'den bölündü. Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 1. CONSTANTS & CONFIGURATION
  // =========================================================================
  // CHG-123: photo engines and horror-film transformation presets
  const PHOTO_ENGINE_LABELS = {
    z_image_turbo: 'Z-Image-Turbo Q8_0',
    qwen_edit: 'Qwen-Image-Edit 2509',
    qwen_edit_2511: 'Qwen-Image-Edit 2511',
    realvis_xl: 'RealVisXL V5.0 (SDXL)',
    minimax_h3: 'MiniMax H3',
  };
  const isQwenEditEngine = (v) => v === 'qwen_edit' || v === 'qwen_edit_2511';
  const HORROR_KEEP_ID = 'Keep the exact face, identity, facial structure, hairstyle and body proportions of the person in image 1 so they are clearly recognizable.';
  const HORROR_PRESETS = {
    vampire: `Transform the person in image 1 into a cinematic horror-film vampire. ${HORROR_KEEP_ID} Pale porcelain skin with faint blue veins, glowing crimson eyes, small sharp fangs visible in a slight snarl, dark Victorian gothic clothing with a high collar. Night, candle-lit gothic castle hall, thin fog, cold blue moonlight from a tall window with warm candle rim light. Photorealistic 35mm film still, shallow depth of field, natural skin texture, subtle film grain.`,
    zombie: `Transform the person in image 1 into a horror-film zombie made with practical prosthetic makeup. ${HORROR_KEEP_ID} Grey-green decaying skin, sunken cloudy eyes, cracked lips, torn dirty clothes, dried mud stains. Abandoned foggy street at dusk, flickering street lamp, overcast cold light. Photorealistic movie still, 35mm lens, gritty color grade, subtle film grain.`,
    ghost: `Transform the person in image 1 into a ghost from a classic horror film. ${HORROR_KEEP_ID} Translucent pale skin, hollow dark-ringed eyes, long wet hair, old white nightgown, faint ethereal glow. Dark abandoned Victorian corridor, peeling wallpaper, drifting mist, moonlight through a cracked window. Photorealistic cinematic still, low-key lighting, desaturated cold tones, subtle film grain.`,
  };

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

  const MAX_LOG_HISTORY = 2000;

  // ---- Per-engine photo capabilities ---------------------------------------
  // Mirrors what the backend does today; GET /api/status photo_engine_params wins when present.
  const PHOTO_ENGINE_FALLBACK = {
    z_image_turbo: { init_img: true, strength: true, batch: true, vram_mode: true, vae_tiling: true, refs: 0, negative: false, flow_shift: false, resolution: true, advanced: true },
    qwen_edit: { init_img: false, strength: false, batch: true, vram_mode: true, vae_tiling: true, refs: 4, negative: true, flow_shift: true, resolution: true, advanced: true },
    qwen_edit_2511: { init_img: false, strength: false, batch: true, vram_mode: true, vae_tiling: true, refs: 4, negative: true, flow_shift: true, resolution: true, advanced: true },
    realvis_xl: { init_img: true, strength: true, batch: true, vram_mode: true, vae_tiling: true, refs: 0, negative: true, flow_shift: false, resolution: true, advanced: true },
    minimax_h3: { init_img: true, strength: false, batch: false, vram_mode: false, vae_tiling: false, refs: 0, negative: false, flow_shift: false, resolution: false, advanced: false },
  };
  const PHOTO_ENGINE_STEPS = { z_image_turbo: 8, qwen_edit: 20, qwen_edit_2511: 20, realvis_xl: 30, minimax_h3: 6 };
  const PHOTO_ENGINE_SHORT = { z_image_turbo: 'Z-Image', qwen_edit: 'Qwen 2509', qwen_edit_2511: 'Qwen 2511', realvis_xl: 'RealVisXL', minimax_h3: 'MiniMax H3' };
  const PHOTO_ENGINE_BADGES = { z_image_turbo: 'Z-Image-Turbo Q8_0', qwen_edit: 'Qwen-Image-Edit 2509', qwen_edit_2511: 'Qwen-Image-Edit 2511', realvis_xl: 'RealVisXL V5.0 (SDXL)', minimax_h3: 'MiniMax H3 (56 kare → orta kare)' };
  const PHOTO_ENGINE_RECIPES = {
    z_image_turbo: 'Reçete: 8 adım • CFG 1.0 • Euler + Simple • Flash-Attn • negatif istem kullanılmaz',
    qwen_edit: 'Reçete: 20 adım • CFG 2.5 • Euler • flow-shift 3 • çoklu referans (<code>-r</code>)',
    qwen_edit_2511: 'Reçete: 20 adım • CFG 2.5 • Euler • flow-shift 3 • çoklu referans (<code>-r</code>) • <code>qwen_image_zero_cond_t</code>',
    realvis_xl: 'Reçete: 30 adım • CFG 5.0 • DPM++ 2M Karras • yerleşik negatif istem • 1024 px SDXL kovası (küçük boyutlar kovaya büyütülür)',
    minimax_h3: 'Reçete: 56 kare video (6 adım • CFG 1.0 • 24 FPS) → orta kare otomatik ayıklanır',
  };
  const PHOTO_ENGINE_CHIPS = {
    z_image_turbo: ['8 adım', 'CFG 1.0', 'Euler + Simple'],
    qwen_edit: ['20 adım', 'CFG 2.5', 'Flow-shift 3'],
    qwen_edit_2511: ['20 adım', 'CFG 2.5', 'Flow-shift 3'],
    realvis_xl: ['30 adım', 'CFG 5.0', 'DPM++ 2M Karras'],
    minimax_h3: ['56 kare', '6 adım', 'CFG 1.0', 'Tiled VAE kapalı'],
  };
  const PHOTO_ENGINE_TIPS = {
    z_image_turbo: [
      '<strong>Betimlemeli istem:</strong> "şunu değiştir" yerine <strong>oluşmasını istediğiniz son fotoğrafı İngilizce tarif edin</strong> (örn. <em>"realistic portrait of the woman wearing a vibrant royal blue dress, natural light"</em>) veya <strong>✨ TR ➔ Sinematik EN</strong> menüsünden <em>Fotoğraf</em> modunu kullanın.',
      '<strong>Yüz ve kimlik:</strong> Referanstaki kişinin ana hatlarını istemde koruyun.',
      '<strong>Dönüşüm gücü:</strong> 8 adımlı modelde <code>0.25</code> altı 0–1 adım çalıştırdığı için alt sınır <strong>0.25</strong>\'tir; kıyafet/renk/sahne değişimi için <strong>0.60</strong> önerilir.'
    ],
    qwen_edit: [
      '<strong>Referansları adıyla anın:</strong> <em>"the man from image 1"</em>, <em>"the woman from image 2"</em>.',
      '<strong>Neyin korunacağını yazın:</strong> yüz, saç, kıyafet ve arka plandan hangisinin değişeceğini açıkça belirtin.',
      '<strong>Negatif istem</strong> isteğe bağlıdır; yerleşik çıplaklık engeli her zaman eklenir.',
      '<strong>Flow shift</strong> (Gelişmiş) varsayılan 3\'tür; yalnız sonuç tutarsızsa değiştirin.'
    ],
    realvis_xl: [
      '<strong>İngilizce ve betimleyici yazın:</strong> özne, ışık, lens, ortam.',
      '<strong>SDXL kovaları</strong> en iyi sonucu verir (1024×1024, 1152×896, 896×1152, 1344×768, 768×1344); küçük boyutlar sunucuda kovaya büyütülür.',
      '<strong>Dönüşüm gücü</strong> 30 adım üzerinden çalışır; yüzü korumak için 0.40–0.60 deneyin.'
    ],
    minimax_h3: [
      'Bu motor <strong>56 karelik kısa bir video</strong> üretip orta kareyi fotoğraf olarak alır.',
      'Video istemi gibi yazın; hareket az olursa orta kare daha net olur.',
      'Boyut sabittir: yalnız yatay (640×384) veya dikey (384×640) seçilir.'
    ],
  };
  PHOTO_ENGINE_TIPS.qwen_edit_2511 = PHOTO_ENGINE_TIPS.qwen_edit;
  const PHOTO_ENGINE_DEFAULT_RES = { z_image_turbo: [768, 1344], qwen_edit: [1024, 1024], qwen_edit_2511: [1024, 1024], realvis_xl: [1024, 1024], minimax_h3: [640, 384] };


  const AI_MODE_LABELS = {
    cinematic: '✨ TR ➔ Sinematik EN ▾',
    slices: '🎞️ TR ➔ 4 Zaman Dilimi ▾',
    realistic_raw: '📷 TR ➔ Sıfır Efekt EN ▾',
    photo: '📸 TR ➔ Fotoğraf EN ▾',
    translate_only: '🌐 TR ➔ Birebir Çeviri ▾',
    short: '⚡ TR ➔ Kısa Taslak ▾',
  };

