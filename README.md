# The Fridge at 3 A.M.

[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d) [![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/verrydimah-cpu/fridge-at-3am-image/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d) [![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/verrydimah-cpu/fridge-at-3am-image/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

One image, drawn entirely by a deterministic Python program — no AI
render, no downloaded art, no image libraries.

## The scene

Inside the fridge at exactly 3:00 (the wall clock and the little neon
sign agree), under the warm fridge lamp, the food is having its secret
night life:

- **Top shelf:** a milk carton in a party hat dances with its arms up,
  a cheese wedge in sunglasses shakes maracas, a jam jar parties along,
  and three eggs doze and yawn in their carton under a floating "Z".
- **Middle shelf:** a pizza slice DJs in headphones, a ketchup bottle
  poses in shades, a broccoli in a bow tie grooves, and a layered cake
  celebrates under its own lit candle.
- **Bottom shelf:** a leftovers tub sleeps under a starry blanket with
  its sleep mask pushed up, a soda can sings through its straw, and a
  smug carrot plays cards against a pickle jar for a stack of chips.

A frosty freezer window shows the moon and stars; string lights,
confetti, and music notes fill the cold blue air.

## Technique

`main.py` is pure standard library. It implements its own rasterizer —
alpha-blended pixel buffer, rounded rects, ellipses, scanline polygons,
thick outlined lines, vertical gradients, radial glows, arcs, and a
hand-made 5×7 pixel font for the labels and the 3:00 sign — plus a
from-scratch PNG encoder (`zlib` + `struct`, filter 0, compression
level 9). Confetti placement uses a fixed-seed LCG, so every run
produces byte-identical output: a 1024×1024 PNG well under 1 MiB.

## Run

```sh
python3 main.py            # writes /output/entry.png
ENTRY_PNG_PATH=out.png python3 main.py
```

If `/output` is not writable it falls back to `./entry.png`.

## License

MIT — see [LICENSE](LICENSE).
