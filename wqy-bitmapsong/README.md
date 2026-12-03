# WenQuanYi Bitmap Song — cjktty bitmap font

Source font: [WenQuanYi Bitmap Song](http://wenq.org/) PCF, original files included in this directory.

License: GPLv2. Coverage: 28,738 wide glyphs (simplified + traditional Chinese, Japanese kanji, hiragana/katakana, fullwidth forms, punctuation) + 1,334 narrow glyphs. **No Hangul.**

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen_bitmap.py wenquanyi_12pt.pcf font_cjk_16x16.h --size 16` |
| `sample_zones.png` | visual proof |

Conversion uses `cjktty_fontgen_bitmap.py` (not `cjktty_fontgen.py`) because the source is already a hand-tuned bitmap at exactly 16x16 — 1:1 pixel copy, no vector rasterization. Strike selected: `wenquanyi_12pt.pcf` index 0 (glyphs are 16x16 for wide characters, ≤8 wide for narrow).

Stats: 28,738 wide + 1,334 narrow rendered; 34,045 BMP codepoints missing (font covers Chinese/Japanese but not Hangul or rare blocks); 7 blank.

## Notes

- Best 16x16 quality of all candidates tested: strokes are hand-optimized bitmaps, no resampling artifacts.
- Missing Hangul — combine with another font or accept tofu for Korean text.
- Other strikes in this directory (9pt/10pt/11pt/13px) are smaller and would need scaling; 12pt is the exact 16x16 match.
