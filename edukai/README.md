# edukai — cjktty bitmap font

Source font: edukai-5.1_20251208.ttf from [TW-fonts](https://github.com/Jiehong/TW-fonts), included in this directory. (See `README` for upstream license note.)

License: **CC-BY-ND 3.0** — redistribution of unmodified copies permitted; whether converting to bitmap constitutes a "derivative" is a grey area. Use with caution.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py edukai-5.1_20251208.ttf font_cjk_16x16.h --size 16 --exclude-ranges 3040-30ff` |
| `sample_zones.png` | visual proof |

Stats: 13,328 wide + 506 narrow glyphs rendered.

## Scope decision

**Kana excluded** (`--exclude-ranges 3040-30ff`). The font ships with empty glyph shells for all 84 hiragana codepoints (they exist in the cmap but have zero contours) and 10 small-kana shells in katakana — a defect of the font itself, not the conversion.

Retained zones:
- CJK punctuation and brackets (100%)
- Fullwidth forms (100%)
- Traditional Chinese: 13,087 Han glyphs — extensive coverage, includes simplified common chars partially (simplified `这说为产时…` still missing as it's a Taiwanese traditional font)
- ASCII Latin narrow

Excluded zones:
- Hiragana U+3040–309F, katakana U+30A0–30FF
