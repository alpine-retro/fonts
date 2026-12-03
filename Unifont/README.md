# GNU Unifont — cjktty bitmap font

Source font: `unifont.pcf` v18.0.02, downloaded from <https://unifoundry.com/pub/unifont/unifont-18.0.02/font-builds/unifont-18.0.02.pcf.gz>. Included in this directory.

License: GPL-2.0-or-later with font embedding exception — see <https://unifoundry.com/license.txt>. Embedding in a kernel console font is explicitly permitted by the exception.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen_bitmap.py unifont.pcf font_cjk_16x16.h --size 16` |
| `unifont.pcf` | original 16x16 bitmap strike |

Stats: 42,255 wide + 13,402 narrow glyphs rendered; only 8,450 BMP codepoints missing; 17 blank.

## Notes

- **Perfect size match**: Unifont's PCF strike is exactly 16×16 for wide glyphs and 8×16 for narrow — exactly the cjktty cell geometry. No scaling, pure 1:1 copy.
- **Widest coverage of any font in this collection**: 20,992 Han, 11,172 Hangul syllables, full hiragana/katakana, Cyrillic, Greek, Hebrew, Arabic, Armenian, Georgian, many other scripts. First font here that actually covers Hangul.
- Style is utilitarian bitmapped — uniform stroke weight, no anti-aliasing. Some find it crude; it is however exceptionally complete and perfectly legible at 16×16.
- Pairs naturally with ChillBitmap (a redesigned Unifont derivative) for users who prefer refined aesthetics on common characters and can fall back to Unifont for rare scripts.
