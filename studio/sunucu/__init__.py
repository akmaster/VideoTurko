"""studio/sunucu: the parts of the Studio HTTP server (studio/server.py), split by topic.

studio/server.py keeps the paths, constants, shared state, the HTTP routers (do_GET/do_POST)
and main(). It imports these modules, sets each module's ``srv`` attribute to itself and
re-exports every name, so ``import studio.server as srv`` exposes the same names as before
the split. Code in these modules reads shared names as ``srv.NAME`` at call time, which is
why ``mock.patch.object(srv, NAME)`` in the tests still reaches it. Route modules (rota_*)
hold mixin classes that StudioRequestHandler inherits from.

Modules:
  foto.py           Photo engines: model readiness checks and the advanced photo overrides (sampler,
                    scheduler, negative prompt, flow shift).
  profiller.py      Video speed profiles (yuksek832, yuksek896, uzun260): engine check, status for
                    /api/status and request resolution.
  surec.py          Process and path helpers: PID checks, safe paths, media path resolution, Qwen
                    CLI prompt helper and the Auto Film launcher.
  mesgul.py         The one answer to "is the graphics card taken, and by what?": single renders, films, series
                    pictures, voice-overs and speed tests reserve it here (srv.surec.mesgul_*).
  medya.py          ffmpeg helpers: locating ffmpeg, AVI to MP4, audio/video probing and clip
                    stitching.
  iyilestirme.py    ffmpeg video enhancement (upscale, sharpen, FPS interpolation and filters) used
                    by /api/enhance_video and /api/fps_boost.
  kayitlar.py       Character and prompt-template (sablon) storage under girdi/.
  kuyruk.py         Generation queue: persistence in runs/queue.json and the background worker.
  telemetri.py      System telemetry: CPU, RAM and GPU readings, the quality-gate check and
                    /api/status.
  isler.py          Studio jobs: job metadata/state, log parsing, progress and gate parsing, memory
                    cleanup.
  sure_tahmini.py   Time estimates from the user's own finished jobs: /api/estimate, /api/estimate/table.
  sure_kayitlari.py Measured times of finished jobs: log extraction and the incremental archive scan.
  sure_modeli.py    The estimation model behind sure_tahmini.py.
  uretim.py         Builds the job folder and run.ps1 for a video or photo generation and starts it
                    (start_generation_job).
  rota_is.py        GET /api/job/<id> route.
  rota_galeri.py    Gallery routes: GET /api/runs and GET /api/video_thumb.
  galeri_bilgi.py   Size, length, frame rate and gate result read from the media files, for the gallery.
  rota_uretim.py    Generation routes: POST /api/generate, /api/cancel_all and /api/cancel.
  rota_dosya.py     File routes: uploads, frame extraction, MP4 conversion, /media/ serving and
                    static studio files.
  rota_kuyruk.py    Queue, restart, character and template routes.
  rota_sonislem.py  Post-processing routes: clip stitching, enhancement, FPS boost and their status.
  rota_film.py      Auto Film routes and the Qwen prompt/script helpers.
  film_durumu.py    Film status as the interface shows it: scenes, running work, time left, render plan.
  film_bilgi.py     Film request bodies, media addresses, takes, versions and the film list.
  film_yeniden.py   Film retake routes: takes, retake, take_select, version_select, restitch, plan.
  hiz_olcumu.py     Speed test of the user's card and the active speed setting: /api/speed/*.
  dizi_ses.py       Character voices and lip-sync for Mini Dizi episodes (studio/series_voice*.py does the work).
  ek_rotalar.py     Route tables of the feature modules: GET_ROTALARI and POST_ROTALARI of film_yeniden,
                    sure_tahmini, hiz_olcumu and dizi_ses. A new route there needs no change in server.py.
  sayfa.py          index.html partial includes (<!-- include partials/NAME.html -->).
"""
