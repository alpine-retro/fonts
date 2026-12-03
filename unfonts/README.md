# UnDotum — cjktty bitmap font

Source font: `UnDotum.ttf` from the Un fonts project (은글꼴), binary mirror at <https://github.com/deepin-community/fonts-unfonts-core>. Original author Koanughi Un (고궁희), upstream at <https://kldp.net/unfonts/>.

License: GPL v2 (`COPYING`). Copyright (c) 1998-2004 Koanughi Un.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py UnDotum.ttf font_cjk_16x16.h --size 16 --embolden 8` |
| `UnDotum.ttf` | vector source — Dotum (돋움) Korean gothic style |
| `sample.png` | visual proof |

## Stats

16,690 wide + 2,849 narrow glyphs; 44,512 missing; 73 blank_fallback.

## Coverage notes

- Strong: Hangul syllables (the font's design goal), Korean-hanja Han ideographs, kana, ASCII.
- Chinese: covers the common Han subset shared with Korean hanja but not the full GB 2312 simplified set.

## Conversion notes

- UnDotum is a vector font with thin strokes. Converted with `--embolden 8` — a 1/8-pixel vector-outline stem strengthening applied BEFORE rasterization via `FT_GlyphSlot_Embolden`. This preserves stroke geometry unlike bitmap dilation, which would smear pixels. The `--embolden` flag was added to `cjktty_fontgen.py` for this conversion.
- Other unfont variants (UnBatang myeongjo, UnDotumBold, UnGraphic, UnGungseo) were evaluated with the same pipeline and rejected in user review.
