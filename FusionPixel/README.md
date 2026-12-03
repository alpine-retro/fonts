# Fusion Pixel Font — cjktty bitmap font

Source font: [fusion-pixel-font](https://github.com/TakWolf/fusion-pixel-font) v2026.11.10, 12px monospaced PCF, `zh_hans` variant. Original PCF included under `fp-12px/`. The 8px strike (`fp-8px/`) is also present but was evaluated and rejected for this use — traditional characters like `體` blob when upscaled ×2.

License: SIL OFL 1.1 (`fp-12px/OFL.txt`).

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen_bitmap.py fp-12px/fusion-pixel-12px-monospaced-zh_hans.pcf font_cjk_16x16.h --size 16 --scale 1.33` |
| `compare.png` | side-by-side visual proof: 8px ×2 vs 12px ×1.33 |

Stats: 33,993 wide + 2,172 narrow glyphs rendered; 27,954 missing; 5 blank.

## Notes

- Source is a hand-tuned bitmap at 12px; nearest-neighbor scaled ×1.33 into the 16x16 cell via `cjktty_fontgen_bitmap.py --scale`.
- ×1.33 is a non-integer ratio so some pixel rows/columns double-up unevenly, but at this size the artifacts are minor; user reviewed and accepted.
- The font ships per-region variants (`zh_hans`, `zh_hant`, `zh_tw`, `zh_hk`, `ja`, `ko`, `latin`). We use `zh_hans`; character coverage is similar across variants but glyph forms follow the region's preferred standard. Switch by swapping the input PCF if a different regional form is wanted.
- Coverage includes simplified and traditional Chinese, hiragana/katakana, fullwidth forms — no Hangul (use `ko` variant for that, or another font).
