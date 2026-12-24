// VideoTurko Studio: 1. Sabitler
// Üst düzey adlar bütün js/ dosyalarınca paylaşılır; sıra index.html'deki <script> sırasıdır (bkz. studio/MODULLER.md).
  // =========================================================================
  // 1. SABİTLER
  // =========================================================================
  const PHOTO_ENGINE_LABELS = {
    z_image_turbo: 'Z-Image-Turbo',
    qwen_edit: 'Qwen-Image-Edit 2509',
    qwen_edit_2511: 'Qwen-Image-Edit 2511',
    realvis_xl: 'RealVisXL 5.0',
    minimax_h3: 'MiniMax H3',
  };
  const isQwenEditEngine = (v) => v === 'qwen_edit' || v === 'qwen_edit_2511';
  const HORROR_KEEP_ID = 'Keep the exact face, identity, facial structure, hairstyle and body proportions of the person in image 1 so they are clearly recognizable.';
  const HORROR_PRESETS = {
    vampire: `Transform the person in image 1 into a cinematic horror-film vampire. ${HORROR_KEEP_ID} Pale porcelain skin with faint blue veins, glowing crimson eyes, small sharp fangs visible in a slight snarl, dark Victorian gothic clothing with a high collar. Night, candle-lit gothic castle hall, thin fog, cold blue moonlight from a tall window with warm candle rim light. Photorealistic 35mm film still, shallow depth of field, natural skin texture, subtle film grain.`,
    zombie: `Transform the person in image 1 into a horror-film zombie made with practical prosthetic makeup. ${HORROR_KEEP_ID} Grey-green decaying skin, sunken cloudy eyes, cracked lips, torn dirty clothes, dried mud stains. Abandoned foggy street at dusk, flickering street lamp, overcast cold light. Photorealistic movie still, 35mm lens, gritty color grade, subtle film grain.`,
    ghost: `Transform the person in image 1 into a ghost from a classic horror film. ${HORROR_KEEP_ID} Translucent pale skin, hollow dark-ringed eyes, long wet hair, old white nightgown, faint ethereal glow. Dark abandoned Victorian corridor, peeling wallpaper, drifting mist, moonlight through a cracked window. Photorealistic cinematic still, low-key lighting, desaturated cold tones, subtle film grain.`,
  };

  // Modelin üretebildiği kare sayıları (17k + 5)
  const FRAME_SEQUENCE = [56, 73, 90, 107, 124, 141, 158, 175, 192, 209, 226, 243];

  const ISTEM_SINIRI = 20000;         // sunucunun kabul ettiği en uzun istem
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

  // Fotoğraf modunda "Bu modelde iyi sonuç için" altındaki öneriler
  const QWEN_ONERILERI = [
    'Görselleri istemde numarasıyla anın: "the man from image 1", "the woman from image 2".',
    'Neyin aynı kalacağını, neyin değişeceğini açıkça yazın: yüz, saç, kıyafet, arka plan.',
    'Flow shift ayarına yalnız sonuç tutarsızsa dokunun; varsayılanı 3.'
  ];
  const PHOTO_ENGINE_TIPS = {
    z_image_turbo: [
      '"Şunu değiştir" demek yerine görmek istediğiniz fotoğrafı İngilizce anlatın: "realistic portrait of the woman wearing a royal blue dress, natural light".',
      'Yüz benzesin istiyorsanız kişinin yaşını, saçını ve yüz hatlarını istemde de yazın.',
      'Kıyafet, renk ya da sahne değişecekse değişim miktarını Orta bırakın.'
    ],
    qwen_edit: QWEN_ONERILERI,
    qwen_edit_2511: QWEN_ONERILERI,
    realvis_xl: [
      'İngilizce ve betimleyerek yazın: kişi, ışık, lens, ortam.',
      '1024x1024, 1152x896, 896x1152, 1344x768 ve 768x1344 en iyi sonucu verir; küçük boyutlar bunlara büyütülür.',
      'Yüzü korumak için değişim miktarını 0,40 ile 0,60 arasında tutun.'
    ],
    minimax_h3: [
      'Bu model 56 karelik kısa bir video üretir, ortadaki kareyi fotoğraf olarak verir.',
      'Video istemi gibi yazın. Hareket azsa kare daha net çıkar.'
    ],
  };

  // İstem çeviri biçimleri (js/06). Sunucudaki beyaz listeyle aynı olmalı: llm_bridge.py ALLOWED_PROMPT_MODES
  const AI_MODE_LABELS = {
    cinematic: 'Video',
    slices: 'Dört dilim',
    realistic_raw: 'Doğal',
    photo: 'Fotoğraf',
    translate_only: 'Birebir',
    short: 'Kısa',
  };
