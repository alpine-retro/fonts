# ChillBitmap — cjktty bitmap font

Source font: `ChillBitmap_New/ChillBitmap_16px.ttf` v2.502 from <https://github.com/Warren2060/ChillBitmap>, included. A redesign / improvement of GNU Unifont's pixel forms.

License: GPL-2.0-or-later with font embedding exception, plus SIL OFL 1.1 — see `ChillBitmap_New/ChillBitmap_16px_License.txt`.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py ChillBitmap_New/ChillBitmap_16px.ttf font_cjk_16x16.h --size 16` |
| `ChillBitmap_New/ChillBitmap_16px.ttf` | original font (vector outlines that draw pixel-perfect squares) |

Stats: 42,254 wide + 12,895 narrow glyphs rendered; 8,955 BMP codepoints missing; 20 blank_fallback.

## Notes

- Unlike the PCF bitmap fonts elsewhere in this collection, ChillBitmap ships as a TTF whose outlines trace axis-aligned squares — it *looks* like a bitmap font when rendered but is technically vector. We therefore use the vector converter (`cjktty_fontgen.py`); rendered output is pixel-sharp because the outlines snap to the pixel grid.
- Coverage essentially matches Unifont (same Han/Hangul/kana/fullwidth repertoire), as expected — ChillBitmap is a derivative work.
- The SE variant (`ChillBitmapSE_16px.ttf`) is a stripped-down build with only ~4k glyphs; not converted.
- The 7px variant is too small for cjktty's 16x16 cell; not converted.
- Aesthetically more refined than Unifont on common Han/kana characters — compare side-by-side in `../unifont_vs_chill.png`.
