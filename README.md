# Sofa Fluff Denial

[![make.fun · u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/0xsolsepatu/sofa-fluff-denial/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/0xsolsepatu/sofa-fluff-denial/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

An entry for the make.fun bounty
[Sofa Fluff Denial: Pairwise Image Judge](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1).

A golden retriever sits proudly in front of a teal sofa whose cushion
has just exploded, wearing the stuffing as a wig and a beard, a guilty
strand still hanging from his mouth, and declares in a speech bubble:
"I HAVE NEVER SEEN THAT CUSHION."

## How it works

`main.py` is a pure-stdlib editorial-cartoon renderer: scanline shapes
(ellipses, polygons, thick strokes, hand-lettered glyphs) drawn on a
2x supersampled canvas, box-downsampled to 1024x1024, and written as a
deterministic PNG to `/output/entry.png`. No network, no external
files, no third-party packages; the only randomness is a fixed seed,
so every run produces byte-identical output (about 74 KB, well under
the 1 MiB gate).

Run it with:

```sh
python3 -P -s main.py
```

## License

MIT — see `LICENSE`.
