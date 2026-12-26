# wan-2.2

A small video workshop that runs on a plain computer without a graphics card. It draws pictures, makes them move, records voices, builds music and sound effects, and puts it all together as vertical videos (1080 x 1920) and posters (1080 x 1350).

| Step | Tool | Command |
|---|---|---|
| Pictures | FLUX.2 klein 4B | `venv/bin/python flux.py jobs.json out_folder` |
| Motion | Wan 2.2 5B (3-step FastWan version) | `venv/bin/python wan22.py --batch shots.json --out .` |
| Voices | Chatterbox Nano with stock Kokoro voices | `voice-venv/bin/python studio/voice/say.py lines.json out_folder --voice am_michael` |
| Speech check | faster-whisper | `voice-venv/bin/python studio/voice/check.py lines.json out_folder` |
| Music and effects | written in Python, no samples | `studio/beats.py`, `studio/score.py`, `studio/sound.py`, `studio/promo/foley.py` |
| Posters | web page to picture | `node studio/posters/poster.js project_folder` |
| Short ads from a poster | canvas drawing + sound | `venv/bin/python studio/quick/quick.py project_folder name` |
| Longer ads | a `scene.js` per ad | `venv/bin/python studio/promo/ad.py project_folder` |

## Set up

```
./setup.sh
```

You need Linux with 16 GB of memory, about 50 GB of free disk space, Python 3.12, git, curl, ffmpeg, and Node.js with Playwright.

`setup.sh` was put together from the commands used on December 26, 2026. They all worked one by one, but the script has not yet been run from start to finish on an empty machine.

## Try the example

The shop in `examples/donuts` is invented. The first command draws its picture, the second makes the picture move, and the rest build the poster and the video.

```
venv/bin/python flux.py examples/donuts/art.json examples/donuts/art
venv/bin/python wan22.py --batch examples/donuts/motion.json --out .
venv/bin/python studio/queue/frames.py examples/donuts donut
node studio/posters/poster.js examples/donuts
python3 studio/quick/voices.py examples/donuts
venv/bin/python studio/quick/quick.py examples/donuts donut
```

The motion step is optional: without it, the video uses the still picture.

## Good to know

- **Speed:** on 4 processor cores, a picture takes 3 to 5 minutes and a 2-second clip 5 to 9 minutes. `studio/queue/run.sh` works through a list of jobs one after another.
- **Memory:** never run `flux.py` and `wan22.py` at the same time on 16 GB.
- **First frames:** the video model shifts the colors in the first 5 frames. `frames.py` leaves them out.
- **Label AI ads:** every video carries the line "Characters and voice made with AI". New York requires a clear label on ads with AI-made performers. Keep it.
- **Voices:** all of them are stock synthetic voices. Do not copy a real person's voice without their permission.

## What is not here

This repository is public. Customer work, contact lists, emails, personal files, photos, finished videos and the models stay out. Before saving anything new, run:

```
git add -A && python3 check_private.py
```

## Licences

The models and tools keep their own licences: Wan 2.2, FLUX.2 klein 4B, Qwen3, Kokoro and IS-Net are Apache 2.0; Chatterbox, taehv and faster-whisper are MIT. Each font in `studio/fonts` has its licence next to it.
