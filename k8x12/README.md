# k8x12 — cjktty bitmap font

Source font: `k8x12.bdf` v2021-05-05 by Num Kadoma, downloaded from <https://littlelimit.net/arc/k8x12/k8x12_bdf_2021-05-05.zip>. Included; original zip retained as `k8x12.zip`. JIS X 0208 Japanese bitmap font — every glyph including kanji is designed for an 8×12 pixel box.

License: free for use, see `k8x12.txt` / `readme.txt` (Japanese). Author explicitly encourages derivative extensions; the k8x12j / MuzaiPixel project is one such.

## Contents

| file | conversion |
|---|---|
| `font_narrow_8x16.h` | `python3 ../cjktty_fontgen_bitmap.py k8x12.bdf font_narrow_8x16.h --size 16 --force-narrow` |
| `font_wide_16x16.h` | `python3 ../cjktty_fontgen_bitmap.py k8x12.bdf font_wide_16x16.h --size 16 --force-wide --scale-x 2.0 --scale-y 1.33` |

Stats per variant: 7,165 rendered glyphs; 56,957 BMP codepoints missing; 2 blank.

## Variants

- **narrow**: every glyph (including kanji) is squeezed into the left 8×16 cell, cell 1 zeroed. For use with a cjktty fork that overrides east_asian_width and renders everything narrow. Result is extremely dense but matches the original pixel design — k8x12 was *built* for 8-wide kanji.
- **wide**: every glyph is horizontally stretched ×2 and vertically ×1.33 to fill a full 16×16 cell. Kanji become 14-15 px wide, latin 6-8 px wide. Artifacts of non-integer vertical scaling are present but minor.

## Coverage notes

- Strong: JIS X 0208 kanji (first + second level), hiragana, katakana, fullwidth forms, ASCII.
- **No simplified Chinese**: 这/说/为/产/时/测/试 etc are absent — this is a pure Japanese font. Pair with another font for simplified coverage.

## Other variants in the zip

- `k8x12L.bdf` — kana drawn one scanline taller. Not converted (kana-only difference).
- `k8x12S.bdf` — non-kanji redrawn in 8×8 for retro console use. Not converted.
