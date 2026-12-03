# Fusion Bold Pixel Font — cjktty bitmap font

Source font: [fusion-bold-pixel-font](https://github.com/pixel-font-studio/fusion-bold-pixel-font) v2026.11.10, 12px monospaced PCF, `zh_hans` variant. Original PCF included under `fp-12px/`.

License: SIL OFL 1.1 (`fp-12px/OFL.txt`).

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen_bitmap.py fp-12px/fusion-bold-pixel-12px-monospaced-zh_hans.pcf font_cjk_16x16.h --size 16 --scale 1.33` |
| `sample.png` | visual proof |

Stats: 33,993 wide + 2,172 narrow glyphs rendered; 27,954 missing; 5 blank.

## Notes

- Bold-weight sibling of `fusion-pixel-font`; identical character coverage, thicker strokes. Often more readable than regular weight at small pixel sizes, at some cost to very dense Han glyphs.
- Conversion pipeline identical to FusionPixel: nearest-neighbor ×1.33 upscale of the hand-tuned 12px bitmap into the 16x16 cell.
- Ships per-region variants (`zh_hans`, `zh_hant`, `zh_tw`, `zh_hk`, `ja`, `ko`, `latin`); we use `zh_hans`.
- No Hangul in this variant.
