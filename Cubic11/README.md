# Cubic 11 (俐方體11號) — cjktty bitmap font

Source font: `Cubic_11.ttf` v1.500 from <https://github.com/ACh-K/Cubic-11>, included.

License: SIL OFL 1.1 (`OFL.txt`). "Cubic" and "俐方體" are reserved names — this redistribution keeps the original filename.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py Cubic_11.ttf font_cjk_16x16.h --size 16` |
| `sample.png` | visual proof |

## Notes

- Source is a TTF whose outlines trace axis-aligned pixel squares — like ChillBitmap and MuzaiPixel. The vector converter at `--size 16` therefore reproduces hand-tuned pixels exactly; no explicit upscale step is needed. The font's *design* grid is 11×11 but the outlines scale geometrically, so rendering at 16 px yields hand-tuned forms scaled by the font author's integer-pixel placement, not nearest-neighbor doubling artifacts.
- Coverage: traditional Chinese (Big5 first level, common-use 4808), GB 2312 level-1 simplified, 注音, hiragana/katakana, periodic-table element chars. No Hangul.
- Based on M⁺ gothic 12r, modified for traditional Chinese + Taiwan-standard punctuation.
