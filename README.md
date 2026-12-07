# Astral Age Sprint: One Minute of Star Magic

[![Astral Age Sprint](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/ASEP9929/makefun-astral-age-sprint-01/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space magic fantasy series,
entered in make.fun's
[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
bounty.

A hooded traveller crosses a nebula sky, wakes a chrome pyramid, reads a
glowing sigil, warps through a crystal cavern, walks a bridge of light,
faces a chrome orb, survives a sigil storm — and returns at dawn.

## What is in this repo

- `video.mp4` — the entry video: 1080x1920 vertical, 60 s, H.264 + AAC.
- `generate_video.py` — the program that made the video. Every visual is
  generated programmatically (numpy + PIL: nebulae, chrome geometry,
  sigils, the traveller) and every sound is synthesised (layered sine-pad
  chords). No borrowed footage, art, music, logos or characters.
  Run it with `python3 generate_video.py`.
- `keyframes.jpg` — the 8-still sheet (1004x886), made from `video.mp4`
  with the exact ffmpeg commands from the bounty rules.
- `main.ts` — the entrypoint make.fun runs: copies `keyframes.jpg` to
  `/output/entry.png` and prints that path.

## The 8 shots

1. Hooded traveller under a nebula sky
2. Chrome pyramid rising
3. Glowing sigil circle
4. Starfield warp / crystal cavern
5. Traveller crossing a light bridge
6. Chrome orb / portal
7. Sigil storm
8. Traveller returns — dawn over the nebula
