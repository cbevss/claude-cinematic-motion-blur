# Intermediate: accumulation, sample counts and the limit of interpolation

`compare.py` draws a moving bar and a six-spoke wheel at 32 sub-frames per frame, accumulates them with different settings, renders the same jobs through FFmpeg `tmix` and reports the difference.

```bash
python examples/intermediate/compare.py --work out/compare --sheet out/sheet.png
python examples/intermediate/interpolation_limit.py --work out/interp
```

Needs numpy, Pillow and FFmpeg (or the `FFMPEG` variable).

Expected from `compare.py`: `max_code_difference` 1 for each of the three window positions. The sheet (committed as `assets/previews/accumulation-sheet.png`) shows four samples ghosting, sixteen smooth, and code-value averaging darker than linear.

Result of `interpolation_limit.py` here (striped 44 px block):

| speed, px per frame | mean error, px | max error, px |
|---|---|---|
| 8 | 0.2 | 0.7 |
| 16 | 0.2 | 0.6 |
| 32 | 0.4 | 1.8 |
| 64 | 6.1 | 12.0 |

One pattern on a plain background is an easy case; treat the numbers as an upper bound on what real footage will do.

`make_subframes.py --output sub --frames 12 --subframes 16` writes the sequence on its own for use with the scripts.

Status: Tested, Python 3.13, numpy 2.5.5, Pillow 13.0.0, FFmpeg 9.1.
