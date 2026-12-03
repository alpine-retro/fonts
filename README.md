# cjktty_fontgen — TTF/OTF → cjktty bitmap font converter

Converts scalable fonts into the bitmap headers used by the
[cjktty](https://github.com/gentoo-zh/cjktty-patches) Linux kernel patches,
so the framebuffer console can display CJK (and any other BMP) text in a font
of your choice.

Produces `font_cjk_16x16.h` / `font_cjk_32x32.h` drop-in replacements for
`lib/fonts/` in a cjktty-patched kernel tree.

## Install

```sh
python3 -m venv .venv
.venv/bin/pip install fonttools freetype-py numpy pillow
```

## Usage

```sh
# 16x16 header (about 2 MiB of font data inside the kernel image)
.venv/bin/python cjktty_fontgen.py "SomeFont.ttf" font_cjk_16x16.h --size 16

# 32x32 header (about 8 MiB), for HiDPI screens
.venv/bin/python cjktty_fontgen.py "SomeFont.ttf" font_cjk_32x32.h --size 32

# TTC collections: pick a face
.venv/bin/python cjktty_fontgen.py "Hiragino Sans GB.ttc" out.h --face-index 0

# raw binary instead of a C header (useful for inspection)
.venv/bin/python cjktty_fontgen.py font.ttf font.bin --raw
```

Then copy the header into your kernel tree at `lib/fonts/font_cjk_16x16.h`
(or `font_cjk_32x32.h`), enable `CONFIG_FONT_CJK_16x16` / `CONFIG_FONT_CJK_32x32`
and rebuild.

## Options

| option | default | meaning |
|---|---|---|
| `--size {16,32}` | 16 | glyph matrix size |
| `--face-index N` | 0 | face index inside TTC/OTC collections |
| `--threshold 0-255` | 60 | coverage needed to light a pixel; thin strokes cover under half a pixel at these sizes, values above ~100 erase them |
| `--padding-x N` | 0 | horizontal padding in pixels inside the glyph span |
| `--padding-y N` | 0 | vertical padding in pixels |
| `--fill` | off | crop to the ink bbox and stretch into the span instead of scaling the full em square (inconsistent baselines; mainly for icon fonts) |
| `--supersample N` | 4 | render at N× resolution and average down; smooths stroke weight |
| `--pua-map FILE` | — | lines of `cp_hex src_cp_hex` remapping code points (fonts with CJK glyphs at nonstandard positions) |
| `--raw` | off | write raw binary instead of a C header |
| `--verbose-cp HEX,...` | — | dump the bitmap of specific code points for debugging |

## How it works

The kernel side (see `drivers/video/fbdev/core/bitblit.c` in the cjktty
patch) stores **two cells per BMP code point**, back to back:

* 16x16 font: each cell is 8x16 px = 16 bytes (1 byte per row, MSB left);
  65536 × 2 × 16 = 2 MiB total.
* 32x32 font: each cell is 16x32 px = 64 bytes (2 bytes per row, MSB first);
  65536 × 2 × 64 = 8 MiB total.

Wide glyphs (East Asian Width F/W — kanji, kana, fullwidth forms) are drawn
across **both** cells: left half in cell 0, right half in cell 1. Narrow
glyphs (ASCII, halfwidth kana) live entirely in cell 0; cell 1 stays zero.
At render time the console emits `0xff` for the first column of a wide
character and `0xfe` for the continuation column, and bitblit picks the
matching cell.

Width classification duplicates the kernel's own rules
(`drivers/tty/vt/gen_ucs_width_table.py`): combining marks and format
characters are zero-width (rendered blank — the console overlays them on the
preceding glyph), EAW F/W are double-width, everything else narrow.

Rendering: each glyph is rasterized by FreeType at `--supersample`× the em
size in grayscale, averaged down, then resampled into the cell span with
exact area-coverage convolution (thin strokes keep their ink instead of
vanishing as with nearest-neighbor). Narrow glyphs are squeezed horizontally
2:1 into a single cell — exactly what the console's half-width columns look
like — and centered when their advance width is small (Latin lowercase).

Glyphs missing from the font's cmap, zero-width code points, and glyphs that
degenerate to noise are emitted blank, matching the kernel's fallback
behavior.

## Verification

`font16.raw`/`font32.raw` generated from Hiragino Sans GB were re-decoded
with the same indexing math bitblit uses and rendered into test images —
ASCII, kana, kanji and fullwidth forms all compose correctly with proper
narrow/wide cell placement. The generated header compiles as a C array and
byte-matches the raw binary exactly.

---

# Font collection

Converted bitmap fonts in per-font subdirectories. Each contains the original
font file(s), the converted header(s), a sample image (`sample.png`), and a
per-font `README.md` with download URL, license, exact conversion command,
and coverage notes.

| directory | font | license | coverage (wide+narrow) | notes |
|---|---|---|---|---|
| `ChillBitmap/` | ChillBitmap 16px | GPL-2+OFL dual | 42,254w + 12,895n | Unifont redesign, includes Hangul |
| `Cubic11/` | Cubic 11 (俐方體11號) | SIL OFL 1.1 | Big5 + GB 2312 L1 | pixel-outline TTF, traditional-focus |
| `Free-HK-Kai/` | Free HK Kai | free redistribution | 6,046w + 7,213n | Hong Kong traditional kai |
| `FusionPixel/` | Fusion Pixel 12px | SIL OFL 1.1 | 33,993w + 2,172n | scaled ×1.33 from 12px strike |
| `FusionBoldPixel/` | Fusion Bold Pixel 12px | SIL OFL 1.1 | 33,993w + 2,172n | bold variant |
| `Hannari/` | HannariMincho | IPA Font License v1.0 | 10,741w + 850n | Japanese mincho, full coverage incl. Han |
| `IPAMincho/` | IPAMincho | IPA Font License v1.0 | 940w + 852n | kana + symbols + Latin only; Han excluded (empty shells in font) |
| `MuzaiPixel/` | MuzaiPixel (目哉像素) | SIL OFL 1.1 | 14,422w + 785n | k8x12 derivative with simplified supplement; `font_wide_16x16.h` only |
| `PoxiaoPixel/` | PoxiaoPixel (FZG) | SIL OFL 1.1 | 25,264w + 10,920n | based on Fairfax/ZLabs/Galmuri; **complete Hangul** (11,172/11,172) |
| `QuanPixel_May7/` | QuanPixel (全小素) | SIL OFL 1.1 | 16,757w + 1,288n | Galmuri extension, 8×8 design grid ×2 upscale |
| `Unifont/` | GNU Unifont 18.0.02 | GPL-2+ w/ embedding exception | 42,255w + 13,402n | widest BMP coverage, includes Hangul |
| `edukai/` | edukai (教育部標準楷書) | CC-BY-ND 3.0 TW | 13,328w + 506n | Taiwan Ministry of Education standard kai |
| `k8x12/` | k8x12 | free for use | 7,165 glyphs | Japanese only; `font_narrow_8x16.h` + `font_wide_16x16.h` variants |
| `unfonts/` | UnDotum | GPL v2 | 16,690w + 2,849n | Korean gothic, `--embolden 8` |
| `wqy-bitmapsong/` | WenQuanYi Bitmap Song | GPLv2 | 28,738w + 1,334n | bitmap-native Song |

## Conversion cheatsheet

Pixel-outline TTFs (Cubic11, MuzaiPixel, ChillBitmap, PoxiaoPixel, QuanPixel,
unfonts) — outlines trace axis-aligned pixel squares, vector converter
reproduces the original pixels exactly at `--size 16`:

```sh
.venv/bin/python ../cjktty_fontgen.py FONT.ttf font_cjk_16x16.h --size 16 \
    [--embolden 8]   # for thin-stroked vector fonts like UnDotum
```

Bitmap strike fonts (PCF/BDF) — nearest-neighbor scaling:

```sh
.venv/bin/python ../cjktty_fontgen_bitmap.py FONT.pcf font_cjk_16x16.h --size 16 \
    [--scale 1.33 | --scale-x 2.0 --scale-y 1.33] [--force-narrow|--force-wide]
```

`--embolden N` (vector converter): applies `FT_GlyphSlot_Embolden` BEFORE
rasterization in units of 1/64 of a final pixel — preserves stroke geometry
unlike post-render bitmap dilation. Use 8–32 for thin vector fonts at 16 px.

## Rejected / dropped

- **Fonsung 坊宋 / Lyusung 柳宋** — derived from 1988 Academia Sinica bitmaps
  with no explicit redistribution license; copyright unclear.
- **Taipei16 / Chusung 粗宋** — failed visual review.
- **hanazono HanaMinA** — vector mincho; even with `--embolden` 8/16/32/64 the
  strokes stayed too thin at 16 px.
- **UnBatang / UnDotumBold / UnGraphic / UnGungseo** — visual review.
- **SoukouMincho** — strokes too thin at 16 px, many blank_fallbacks.
- **Source Han Sans / Serif / Mono** — vector CJK, not bitmap-suitable.
- **MuzaiPixel narrow variant** — programmatic narrow-squeeze of kanji was
  illegible; only fonts *designed* narrow (k8x12) survive `--force-narrow`.
