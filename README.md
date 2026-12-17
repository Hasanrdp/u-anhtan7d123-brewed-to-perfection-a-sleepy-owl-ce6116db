# Brewed to Perfection: A Sleepy Owl Barista's First Latte Art

[![make.fun bounty](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![rank](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/Hasanrdp/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/rank.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![reward](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/Hasanrdp/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/reward.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

One picture, drawn entirely by a pure-stdlib Python program: a tiny sleepy
owl barista in a sage cafe apron, one eye half-shut under a heavy lid,
feathers ruffled, Zzz drifting up, carefully pouring steamed milk from a
steel jug into a hero-sized ceramic mug — where the latte heart comes out
hilariously crooked, one fat lobe and one shy one, leaning hard. A
chalkboard in the cozy morning cafe says it all: "first shift".

## How it works

`main.py` is a small deterministic rasterizer (no Pillow, no dependencies):
scanline ellipses and polygons, capsule strokes, Catmull-Rom curves for the
milk stream and steam, a parametric heart squashed flat onto the coffee
surface, and a tiny stroke font for the chalkboard. Shapes render at 2x and
box-downsample to a 1024x1024 PNG. The output is pinned by byte count and
SHA-256 inside the program, so any drift fails loudly instead of silently.

## Run

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # local trial path
```

Output: 1024x1024 PNG, 63,584 bytes, deterministic across runs.
