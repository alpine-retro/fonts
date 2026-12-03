# PoxiaoPixel (FZG) — cjktty bitmap font

Source font: PoxiaoPixel 破晓像素 v1.0.0 from <https://diaowinner.itch.io/poxiaopixel>, upstream git forge <https://forge.poxiao-labs.work/Fonts/fzg>. Based on Fairfax, ZLabs Bitmap, and Galmuri.

License: SIL OFL 1.1 (declared in font name table). Copyright (c) 2023-2025 Astro_2539, 2008-2025 Kreative Software, 2021-2025 Lee Minseo, 2025 Poxiao Labs.

## Contents

| file | conversion |
|---|---|
| `font_cjk_16x16.h` | `python3 ../cjktty_fontgen.py FZG_CN.ttf font_cjk_16x16.h --size 16` |
| `FZG_CN.ttf` | Chinese variant — the file converted |
| `FZG_HAX.ttf` | "Hax" alternative stylistic variant — retained for reference, not converted |
| `sample.png` | visual proof |

## Stats

25,264 wide + 10,920 narrow glyphs; 27,886 missing; 54 blank_fallback.

## Coverage notes

- Very wide: 12,509 Han ideographs (simplified+traditional), **11,172/11,172 Hangul syllables (complete)**, kana, ASCII.
- Largest coverage of any pixel font in this collection after Unifont/ChillBitmap.
- Designed at 16 px vertical grid — at `--size 16` outlines reproduce the author's hand-tuned pixels exactly.

## Notes

- The itch.io download was a `.7z` containing both `FZG_CN` and `FZG_HAX` in multiple formats (ttf/otf/woff/woff2). Only the two TTFs are kept here.
