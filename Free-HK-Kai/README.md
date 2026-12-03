# Free-HK-Kai — cjktty bitmap font

Source font: [Free-HK-Kai 4700 v1.02](https://www.freehkfonts.org/) (香港自由字型), original TTF included in this directory (`Free-HK-Kai_4700-v1.02.ttf`).

License: free for redistribution. Coverage: ~4,819 traditional Chinese characters (Hong Kong common set), plus hiragana/katakana, CJK punctuation, fullwidth forms. **No simplified Chinese, no Hangul.**

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py Free-HK-Kai_4700-v1.02.ttf font_cjk_16x16.h --size 16` |
| `sample_zones.png` | visual proof: hiragana/katakana/punctuation/brackets/fullwidth/symbols/arrows |

Stats: 6,046 wide + 7,213 narrow glyphs rendered; 50,750 BMP codepoints missing (expected — font is HK-traditional-only).

## Notes

- Latin narrow glyphs in this font are thin and were deemed unsuitable; the cjktty console falls back to the system console font for narrow characters anyway, so only wide-glyph quality matters here.
- Traditional Chinese coverage is excellent; simplified high-frequency characters (这来国个说为产…) are missing and will render as blanks. Combine with other fonts if simplified coverage is needed.
