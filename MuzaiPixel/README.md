# MuzaiPixel — cjktty bitmap font

Source font: [MuzaiPixel](https://github.com/DWNfonts/MuzaiPixel) v2.0.20260705 (aka 目哉像素 / former k8x12j) — a k8x12 derivative with simplified Chinese supplementary glyphs. Both TTFs included.

License: SIL OFL 1.1 (`LICENSE.md`).

## Contents

| file | conversion |
|---|---|
| `font_wide_16x16.h` | `python3 ../cjktty_fontgen.py MZPXflat.ttf font_wide_16x16.h --size 16` |
| `MZPXflat.ttf` | wide variant — kanji glyphs pre-extended to fill the full 16 px width |
| `MZPXorig.ttf` | narrow variant — kanji at original k8x12 proportions (~11 px wide). Retained for reference but **not converted** (a force-narrow rendering was generated and evaluated; user rejected it as illegible) |

Stats: 14,422 wide + 785 narrow glyphs rendered in `font_wide_16x16.h`; 48,911 missing; 6 blank_fallback.

## Coverage notes

- Strong: simplified Chinese — the project's raison d'être is supplementing k8x12 with simplified glyphs (`这说为产时测试` all present). 13,659 Han ideographs total.
- Strong: hiragana / katakana, fullwidth forms, ASCII.
- No Hangul.

## Notes

- MuzaiPixel ships as a TTF whose outlines trace axis-aligned pixel squares (same technique as ChillBitmap). The vector converter therefore reproduces the original pixels exactly.
- `MZPXflat` is the recommended source for cjktty's 16x16 wide cell — the font author has already done the horizontal expansion work carefully by hand, better than any programmatic ×2 upscale of `MZPXorig`.
