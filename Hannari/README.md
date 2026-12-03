# HannariMincho — cjktty bitmap font

Source font: HannariMincho-Regular.otf (はんなり明朝), included in this directory.

License: IPA Font License v1.0 (`IPA_Font_License_Agreement_v1.0.txt` included) — redistribution permitted.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py HannariMincho-Regular.otf font_cjk_16x16.h --size 16` |
| `sample_zones.png` | visual proof |

Stats: 10,741 wide + 850 narrow glyphs rendered; 47 blank_fallback; 52,486 BMP codepoints missing.

## Coverage notes

- **Strong**: hiragana/katakana (100%), fullwidth forms, punctuation, traditional Chinese / Japanese kanji.
- **Weak**: simplified Chinese. High-frequency simplified-only characters (`测`, `试`, etc.) are absent from the font's cmap because Hannari is a Japanese font — they were never drawn. Traditional counterparts (`測`, `試`) are present.
- **Absent**: Hangul.

## Style

はんなり明朝 ("soft mincho") — rounded stroke terminals, gentle contrast. Renders cleanly at 16x16 with very few blank_fallbacks (47 vs SoukouMincho's 1928 for comparison).
