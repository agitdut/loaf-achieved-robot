# Loaf Achieved: A Flour-Dusted Robot's First Sourdough

[![make.fun · u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![rank](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/agitdut/loaf-achieved-robot/rank.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![reward](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/agitdut/loaf-achieved-robot/reward.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)

A tiny teal kitchen robot, dusted head-to-apron in flour, hoists its very
first sourdough overhead on a wooden board. The loaf is gloriously
lopsided — its right end sags past the board's edge, crumbs already
falling — but the robot's one glowing amber eye squints up at it with
undiluted pride. A chalkboard keeps score: FIRST LOAF!

## How it works

`main.py` is a pure-stdlib deterministic renderer (no dependencies, no
network, no randomness beyond a fixed-seed speck field):

- draws the scene with scanline spans (ellipses, rounded rects,
  Catmull-Rom blobs, capsules, arcs) on a 2x supersampled canvas,
- box-downsamples to 1024x1024 for clean anti-aliased edges,
- writes a PNG (zlib + struct) to `/output/entry.png`, falling back to
  `./entry.png` when `/output` does not exist.

Two runs produce byte-identical output.

## Run

```sh
python3 -P -s main.py
```

Entry for the [make.fun bounty](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7).
