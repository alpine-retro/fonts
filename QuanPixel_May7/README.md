# QuanPixel (全小素) — cjktty bitmap font

Source font: QuanPixel "May 7 版" from <https://diaowinner.itch.io/galmuri-extended>. An extension of Galmuri (Korean bitmap font by Lee Minseo/quiple) with CJK coverage.

License: SIL OFL 1.1 — `(c) Galmuri8, Chill Bitmap, diaowinner, 2022. OFL`

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py quan.ttf font_cjk_16x16.h --size 16` |
| `quan.ttf` | pixel-outline TTF — design grid is 8×8, at `--size 16` outlines upscale ×2 perfectly |
| `quan.bdf` | original 8×8 bitmap source (kept for reference) |
| `quan.hex` | hex format reference |
| `sample.png` | visual proof |

## Stats

16,757 wide + 1,288 narrow glyphs; 46,072 missing; 7 blank_fallback.

## Coverage notes

- Strong simplified+traditional Chinese, kana, ASCII.
- Designed as an 8 px font — at size 16 each logical pixel is exactly 2×2 screen pixels, giving a deliberately chunky "big pixel" look.
- Name is a play on Galmuri (갈무리, "trimming/keeping") extended to cover 小 (small) + 素 (element/plain).

## Notes

- 8×8 design grid means strokes are thick — glyphs look bold at 16x16. User accepted this aesthetic.
