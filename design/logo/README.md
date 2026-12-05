# ggtui logo record (December 2026)

## Final mark

`p1-aligned`: a filled terminal window with a prompt, a cursor and three plain bars.
The prompt top matches the tallest bar and the cursor sits on the bar baseline.
Assets and generator are in `final/` (`cd final && python3 build.py`).

## How we got there

| Sheet | Tried | Feedback |
| --- | --- | --- |
| `sheet.png` | A hex prompt, B panes, C prompt scatter, D cells | prefer the icon already on datavil.org |
| `refine.png` | r1 balanced, r2 solid, r3 pillars, r4 title bar, r5 open | something between r1, r2, r3 |
| `mix.png` | blends with Datavil pillars | plain bars are better |
| `bars.png` | the blends with plain bars | refine n3 (solid with cursor) |
| `n3.png` | p1 aligned, p2 blue prompt, p3 square, p4 accent cursor | p1 chosen |

## Palette

ink `#1c1b19` / `#f7f5f0`, paper `#f7f5f0` / `#161513`, blue `#0161bd` / `#047df1`,
orange `#ef6505` / `#ff772f` (light / dark). The wordmark is Space Grotesk 600 with
-0.03em tracking (the datavil.org setting), baked to a path by `final/bake.py`; it was
custom monoline strokes until December 2026.

Palette update (December 2026): orange and blue moved to the "p4 vivid cobalt" pair. The
old pair (`#e4572e` / `#2485f1` light, `#f26b43` / `#3e95fe` dark) had identical luminance
and hues 142 degrees apart in OKLCH, so neither color led. p4 keeps orange near hue 45 at
full chroma and makes blue clearly darker (OKLCH lightness 0.67 vs 0.50 on light pages).
The colors were swapped by hex code and the PNGs recolored pixel by pixel; the study is in
datavil.github.io `design/palette/`.
