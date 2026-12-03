# IPAMincho — cjktty bitmap font

Source font: ipaexm.ttf (IPAex Mincho / IPAex明朝), included in this directory.

License: IPA Font License v1.0 (`IPA_Font_License_Agreement_v1.0.txt` included) — redistribution permitted.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py ipaexm.ttf font_cjk_16x16.h --size 16 --exclude-ranges 3400-4dbf,4e00-9fff,f900-faff` |
| `sample_zones.png` | visual proof |

Stats: 940 wide + 852 narrow glyphs rendered.

## Scope decision

**Han ideographs are excluded** (`--exclude-ranges 3400-4dbf,4e00-9fff,f900-faff`). User decision: IPA Mincho's mincho-style Han glyphs were deemed unsuitable at 16x16; this font is used as a kana + symbols + latin source only, with Han supplied by another font (e.g. WenQuanYi Bitmap Song) under cjktty's dynamic loading.

Retained zones:
- Hiragana / katakana (full coverage)
- CJK punctuation and brackets
- Fullwidth Latin/digits
- ASCII Latin narrow glyphs

Excluded zones:
- CJK Unified Ideographs (U+4E00–9FFF), Extension A (U+3400–4DBF), Compatibility Ideographs (U+F900–FAFF)
