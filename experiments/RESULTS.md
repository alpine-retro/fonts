# Sparse font experiments: compression and coverage

2026-12-03, build host (x86_64, Python 3.14).  Decoder code sizes are
measured from the FM-TOWNS i386 build tree (`-m32`,
`CONFIG_CC_OPTIMIZE_FOR_SIZE=y`).

Input: UnDotum.ttf rendered at 8x16/16x16 with
`cjktty_fontgen.py --size 16 --embolden 8 --sparse` (generator commit
6c350ca): 19,528 glyphs, 579,488 B of glyph data in a 591,421 B CJKF
v1 container.  Every scheme consumes that exact glyph stream in
codepoint order (narrow 16 B, wide 32 B blocks).  The
whole-collection section below repeats the measurement for all 15
fonts of the collection.

Measured decoder costs:

| decoder            | text B | workspace B | notes                       |
|--------------------|--------|-------------|-----------------------------|
| PackBits / RLE     | ~60    | 0           | hand-written decoder        |
| mask (zero bytes)  | ~120   | 0           | hand-written decoder        |
| LZ4 (kernel lib)   | 12,767 | block size  | `lz4_decompress_safe`, no state |
| DEFLATE (zlib)     | 9,841  | 42,284      | `sizeof(struct inflate_workspace)`, 32 KiB window + state |

## Compression (full font)

Totals include the 11,933 B header/license/page directory and every
per-block or per-glyph table (block dir 7 B/block: u32 offset, u16
length, u8 raw flag; glyph schemes add a 1 B length array + a u32
offset every 32 glyphs).  Glyphs across a block boundary: 64 of
19,528 at 8 KiB blocks, 255 at 2 KiB, 1,020 at 512 B.

| scheme        | block | total B | % of raw | decoder B | workspace B |
|---------------|-------|---------|----------|-----------|-------------|
| sparse raw    | -     | 591,421 | 100.0%   | 0         | 0           |
| mask per glyph| glyph | 579,903 | 98.1%    | 120       | 0           |
| PackBits/glyph| glyph | 580,860 | 98.2%    | 60        | 0           |
| dedup bitmaps | glyph | 601,933 | 101.8%   | 0         | 0           |
| RLE 8K        | 8192  | 580,168 | 98.1%    | 60        | 0           |
| PackBits 8K   | 8192  | 548,152 | 92.7%    | 60        | 0           |
| LZ4 512       | 512   | 424,475 | 71.8%    | 12,767    | 512         |
| LZ4 2K        | 2048  | 387,459 | 65.5%    | 12,767    | 2048        |
| LZ4 8K        | 8192  | 353,313 | 59.7%    | 12,767    | 8192        |
| LZ4 HC 2K     | 2048  | 353,983 | 59.9%    | 12,767    | 2048        |
| LZ4 HC 8K     | 8192  | 312,406 | 52.8%    | 12,767    | 8192        |
| DEFLATE 2K    | 2048  | 275,569 | 46.6%    | 9,841     | 42,284      |
| DEFLATE 8K    | 8192  | 240,941 | 40.7%    | 9,841     | 42,284      |

LZ4 HC runs at build time only; the kernel decoder is the ordinary
`lz4_decompress_safe`, so the ratio gain is free at runtime.

Per-glyph transforms are dead ends: emboldened CJK bitmaps are dense
(11,586 of 19,528 glyphs fall back to raw under a zero-byte mask) and
exact duplicates are rare (18,306 unique bitmaps; the u16 indirection
costs more than dedup saves).  RLE and PackBits as blocks save under
8%.  Compression is content dependent: the UnDotum JIS X 0208 subset
compresses poorly (LZ4 HC 86%), Hangul-led streams compress well
(ko-modern: LZ4 HC 38%, DEFLATE 28%).

## Coverage profiles (raw subset containers)

Charset sets are codec defined (euc_kr, gb2312, big5, euc_jp).
`towns-romdelta` removes everything the FM-TOWNS KROM serves: ASCII,
halfwidth katakana and the 6,730 entries of the JIS X 0208 mapping
table used by the KROM driver.  UnDotum has no halfwidth katakana of
its own, so the ROM delta is a natural fit.

| profile         | cps   | covered | covered % | container B | % of full | % of 6 MiB |
|-----------------|-------|---------|-----------|-------------|-----------|------------|
| ascii           | 95    | 94      | 98.9%     | 1,733       | 0.3%      | 0.03%      |
| ko-essential    | 3,700 | 3,694   | 99.8%     | 114,189     | 19.3%     | 1.81%      |
| ko-modern       | 11,267| 11,266  | 100.0%    | 362,581     | 61.3%     | 5.76%      |
| ko-full         | 17,142| 17,136  | 100.0%    | 550,565     | 93.1%     | 8.75%      |
| zh-gb2312       | 7,540 | 3,375   | 44.8%     | 108,389     | 18.3%     | 1.72%      |
| zh-big5         | 13,801| 4,928   | 35.7%     | 160,317     | 27.1%     | 2.55%      |
| ja-jis0208      | 6,974 | 4,681   | 67.1%     | 151,941     | 25.7%     | 2.42%      |
| towns-romdelta  | 14,913| 14,913  | 100.0%    | 448,121     | 75.8%     | 7.12%      |
| all (font)      | 19,528| 19,528  | 100.0%    | 591,421     | 100.0%    | 9.40%      |

UnDotum covers only 45% of GB2312 and 36% of Big5: it is a Korean
font, not a pan-CJK one.  Profile overlaps are in `overlap.csv`; the
notable ones: ko-essential ∩ ja-jis0208 = 595, ko-full ∩ ja-jis0208 =
4,680, zh-gb2312 ∩ zh-big5 = 4,979.

## Subsets under compression

| variant         | raw B   | LZ4 HC 8K B | % of 6 MiB | DEFLATE 8K B | % of 6 MiB |
|-----------------|---------|-------------|------------|--------------|------------|
| all (font)      | 591,421 | 312,406     | 4.97%      | 240,941      | 3.83%      |
| towns-romdelta  | 448,121 | 191,098     | 3.04%      | 143,919      | 2.29%      |
| ko-modern       | 362,581 | 139,230     | 2.21%      | 100,781      | 1.60%      |
| ja-jis0208      | 151,941 | 130,478     | 2.07%      | 105,904      | 1.68%      |
| ko-essential    | 114,189 | 59,290      | 0.94%      | 46,021       | 0.73%      |

All emitted subsets pass `check_cjkf.py` (the kernel decoder's
validation rules) and round-trip their glyph stream in codepoint
order; they have not yet been loaded by the kernel.

## The whole collection (15 fonts)

`run_all_fonts.py` converts every font in the collection with the
command documented in its README (k8x12 via the wide header), checks
each container with `check_cjkf.py`, and runs `exp_compress.py --quick`
(8 KiB block points plus LZ4 2K) and `exp_coverage.py` on it.
Per-font totals are in `all-fonts.csv`, profile rows in
`coverage-all.csv`, Korean subset codecs in `all-fonts-subsets.csv`.
Licenses are read from the existing generated headers; OFL, IPA,
CC-BY-ND and LicenseRef fonts are measured for statistics only and are
not kernel-distributable.

### Compression (full containers, 8 KiB blocks)

| font | license | container B | glyphs | packbits 8K | LZ4 2K | LZ4 8K | LZ4HC 8K | DEFLATE 8K |
|------|---------|-----------|--------|-------------|--------|--------|----------|------------|
| chillbitmap | GPL-2.0+ WITH Font-exception-2.0 OR OFL-1.1 | 1,576,042 | 55,176 | 90.8% | 67.4% | 62.5% | 880,282 (55.9%) | 709,870 (45.0%) |
| cubic11 | OFL-1.1 | 326,304 | 10,182 | 95.1% | 74.7% | 69.4% | 201,687 (61.8%) | 155,048 (47.5%) |
| edukai | CC-BY-ND-3.0-TW | 442,709 | 13,834 | 94.1% | 88.6% | 85.4% | 354,664 (80.1%) | 292,921 (66.2%) |
| free-hk-kai | LicenseRef-FreeHKKai | 318,900 | 13,259 | 81.7% | 74.7% | 72.1% | 208,321 (65.3%) | 168,411 (52.8%) |
| fusion-bold-pixel | GPL-2.0 | 1,136,592 | 36,170 | 95.1% | 63.9% | 58.4% | 563,789 (49.6%) | 398,252 (35.0%) |
| fusion-pixel | OFL-1.1 | 1,136,587 | 36,170 | 95.1% | 65.8% | 60.1% | 584,242 (51.4%) | 417,295 (36.7%) |
| hannari | IPA | 367,563 | 11,591 | 96.2% | 87.9% | 84.3% | 295,159 (80.3%) | 243,943 (66.4%) |
| ipa-mincho | IPA | 45,677 | 1,792 | 79.7% | 71.3% | 67.8% | 27,503 (60.2%) | 21,948 (48.1%) |
| k8x12-wide | LicenseRef-k8x12 | 236,769 | 7,167 | 90.5% | 69.6% | 64.9% | 126,544 (53.4%) | 86,211 (36.4%) |
| muzai-pixel | OFL-1.1 | 483,989 | 15,207 | 93.0% | 66.6% | 61.9% | 235,768 (48.7%) | 163,465 (33.8%) |
| poxiao-pixel | OFL-1.1 | 1,000,360 | 36,211 | 90.5% | 60.6% | 55.9% | 465,843 (46.6%) | 342,341 (34.2%) |
| quan-pixel | OFL-1.1 | 570,683 | 18,045 | 91.5% | 59.1% | 55.6% | 224,314 (39.3%) | 158,498 (27.8%) |
| undotum | GPL-2.0 | 591,421 | 19,528 | 92.7% | 65.5% | 59.7% | 312,406 (52.8%) | 240,941 (40.7%) |
| unifont | GPL-2.0+ WITH Font-exception-2.0 | 1,584,437 | 55,701 | 92.4% | 67.5% | 62.7% | 889,202 (56.1%) | 693,772 (43.8%) |
| wqy-bitmapsong | GPL-2.0 | 951,417 | 30,079 | 96.2% | 82.0% | 76.8% | 677,027 (71.2%) | 537,773 (56.5%) |

Median LZ4 HC ratio 55.9%, range 39.3% (QuanPixel) to 80.3%
(Hannari).  Content dominates: hand-tuned dense CJK bitmaps (edukai,
Hannari, WQY) compress worst, stylized or sparse collections
(QuanPixel, PoxiaoPixel, Fusion*, Muzai) best.  The codec ranking is
identical for all 15 fonts: LZ4 HC < DEFLATE < LZ4 < PackBits < RLE.
PackBits never drops below ~80% and RLE stays within 2% of raw
everywhere, so neither can replace LZ4 HC.

### Coverage (covered % / raw subset bytes)

| font | ko-essential | ko-modern | ko-full | gb2312 | big5 | jis0208 | towns-romdelta |
|------|--------------|-----------|---------|--------|------|---------|----------------|
| chillbitmap | 99.9% / 112K | 100.0% / 354K | 100.0% / 538K | 99.9% / 236K | 100.0% / 433K | 99.9% / 220K | 100.0% / 1330K |
| cubic11 | 18.0% / 16K | 0.8% / 2K | 29.1% / 157K | 78.0% / 186K | 54.0% / 236K | 99.9% / 220K | 100.0% / 109K |
| edukai | 13.3% / 11K | 0.8% / 2K | 28.3% / 153K | 65.6% / 156K | 98.6% / 428K | 81.9% / 181K | 100.0% / 261K |
| free-hk-kai | 28.9% / 26K | 0.8% / 2K | 27.8% / 148K | 50.9% / 120K | 39.8% / 174K | 68.3% / 151K | 100.0% / 169K |
| fusion-bold-pixel | 94.9% / 106K | 100.0% / 354K | 98.7% / 531K | 99.1% / 234K | 93.7% / 406K | 99.5% / 219K | 100.0% / 901K |
| fusion-pixel | 94.9% / 106K | 100.0% / 354K | 98.7% / 531K | 99.1% / 234K | 93.7% / 406K | 99.5% / 219K | 100.0% / 901K |
| hannari | 20.6% / 18K | 0.8% / 2K | 30.6% / 164K | 63.4% / 151K | 59.7% / 260K | 99.9% / 220K | 100.0% / 149K |
| ipa-mincho | 20.3% / 18K | 0.8% / 2K | 4.4% / 18K | 8.5% / 16K | 4.3% / 15K | 8.8% / 15K | 100.0% / 30K |
| k8x12-wide | 17.4% / 21K | 0.8% / 3K | 27.6% / 155K | 52.1% / 130K | 42.9% / 192K | 100.0% / 225K | 100.0% / 10K |
| muzai-pixel | 20.0% / 17K | 0.8% / 2K | 31.3% / 168K | 99.9% / 236K | 72.6% / 315K | 99.9% / 220K | 100.0% / 263K |
| poxiao-pixel | 99.9% / 112K | 100.0% / 354K | 99.2% / 534K | 99.9% / 236K | 66.6% / 289K | 99.9% / 220K | 100.0% / 767K |
| quan-pixel | 85.3% / 96K | 39.6% / 141K | 55.9% / 303K | 99.0% / 235K | 62.2% / 270K | 99.6% / 219K | 100.0% / 348K |
| undotum | 99.8% / 112K | 100.0% / 354K | 100.0% / 538K | 44.8% / 106K | 35.7% / 157K | 67.1% / 148K | 100.0% / 438K |
| unifont | 99.9% / 112K | 100.0% / 354K | 100.0% / 538K | 100.0% / 236K | 100.0% / 433K | 100.0% / 220K | 100.0% / 1338K |
| wqy-bitmapsong | 27.9% / 27K | 0.8% / 2K | 33.0% / 177K | 99.6% / 236K | 99.9% / 433K | 99.8% / 220K | 100.0% / 721K |

Unifont and ChillBitmap are the only pan-CJK entries (GB2312, Big5,
JIS X 0208 and Hangul all ~100%); PoxiaoPixel covers pan-CJK plus full
Hangul; the two Fusion fonts cover zh + full Hangul but miss 189 KS
symbols (140 So, 37 Sm: soft hyphen, ligatures, math); UnDotum is
Korean + KS hanja with 6 missing symbols; k8x12-wide (JIS only) has a
10.6 KB romdelta, i.e. with the KROM it adds almost nothing; wqy is
Chinese only (no Hangul).  A 0.8% ko-modern floor appears for every
non-Korean font: the 95 ASCII cps are included in every profile, and
Latin-only fonts have 95/11,267 = 0.8%.

### Korean candidates under compression

Subset containers from `exp_coverage.py --emit`, codecs from
`exp_compress.py --quick` (`all-fonts-subsets.csv`):

| font | ko-essential raw / HC / DEFL | ko-modern raw / HC / DEFL | towns-romdelta raw / HC / DEFL |
|------|------------------------------|---------------------------|-------------------------------|
| undotum | 114,189 / 59,290 (51.9%) / 46,021 | 362,581 / 139,230 (38.4%) / 100,781 | 448,121 / 191,098 (42.6%) / 143,919 |
| poxiao-pixel | 114,244 / 43,781 (38.3%) / 32,673 | 362,620 / 102,444 (28.3%) / 70,351 | 785,784 / 336,531 (42.8%) / 245,293 |
| fusion-bold-pixel | 108,824 / 44,629 (41.0%) / 32,022 | 362,564 / 106,749 (29.4%) / 70,543 | 922,496 / 443,488 (48.1%) / 311,595 |
| fusion-pixel | 108,819 / 44,349 (40.8%) / 32,334 | 362,559 / 109,074 (30.1%) / 73,621 | 922,491 / 460,585 (49.9%) / 327,449 |
| chillbitmap | 114,266 / 46,778 (40.9%) / 35,858 | 362,642 / 97,796 (27.0%) / 68,101 | 1,361,466 / 744,298 (54.7%) / 597,725 |
| unifont | 114,277 / 45,338 (39.7%) / 34,349 | 362,621 / 95,330 (26.3%) / 65,625 | 1,369,813 / 751,508 (54.9%) / 584,548 |

Every full-Hangul subset is the same 11,267 cps and ~354 KB raw, so
the compressed number is a direct bitmap-quality measure: Unifont and
ChillBitmap Hangul compress to ~95-98 KB, the Fusion pair to ~107-109
KB, PoxiaoPixel to 102 KB, UnDotum's emboldened Hangul to 139 KB.
On the romdelta profile UnDotum stays smallest because it is the only
candidate that does not also carry the full GB2312/Big5 repertoires.

## Conclusions (UnDotum)

* Ship profiles, not one 577 KiB font, on 6 MiB machines:
  ko-essential is 114 KB raw and 59 KB with LZ4 HC; ko-modern is
  363 KB raw and 139 KB compressed.  With the KROM providing
  Japanese and ASCII, towns-romdelta covers the full Korean and
  hanja repertoire in 448 KB raw / 191 KB LZ4 HC.
* For the container, build-time LZ4 HC with an 8 KiB block directory
  (u32 offset, u16 length, u8 raw flag) halves the glyph area with an
  unchanged kernel decoder and no extra workspace beyond the block
  buffer.  DEFLATE buys another 12 points of ratio but costs a
  42,284 B workspace and a much slower inflate on a 16 MHz 386SX;
  keep it off the default path until on-machine timing says
  otherwise.
* Block size is a size/latency dial (2K: 59.9%, 8K: 52.8% with LZ4
  HC; 255 vs 64 straddling glyphs).  Pick it based on measured cold
  glyph decode time on hardware, not on ratio alone.
* Hangul johab composition is a separate visual-quality study; it is
  not a compression of UnDotum's bitmaps and was not attempted here.

## Conclusions (whole collection)

* The 6 MiB decision does not change when all 15 fonts are measured.
  With the KROM supplying Japanese and ASCII, UnDotum towns-romdelta
  is still the smallest complete Korean+hanja delta (448 KB raw,
  191 KB LZ4 HC, 144 KB DEFLATE); full pan-CJK fonts cost 0.9-1.4 MB
  raw in the same profile because they carry GB2312/Big5 as well.
* Best per-profile alternatives, restricted to GPL-compatible fonts:
  ko-essential FusionBoldPixel 44.6 KB LZ4HC vs UnDotum 59.3 KB;
  ko-modern Unifont 95.3 KB / ChillBitmap 97.8 KB / FusionBold
  106.7 KB vs UnDotum 139.2 KB; romdelta UnDotum wins outright.
  Unifont and UnDotum are GPL-2.0(+exception); ChillBitmap is
  dual-licensed (GPL-2.0+exception or OFL); FusionBoldPixel is
  GPL-2.0.  PoxiaoPixel/FusionPixel/QuanPixel are OFL, edukai is
  CC-BY-ND, Hannari/IPAMincho are IPA, Free-HK-Kai and k8x12 use
  LicenseRef terms: all statistics-only for the kernel tree.
* Unifont covers 55.7k BMP codepoints and compresses its Hangul
  better than UnDotum, but its romdelta profile is 1.37 MB raw /
  750 KB LZ4 HC: only justified when the KROM is absent and full
  pan-CJK output is required.
* Compression ratio is a font-quality signal: identical cp sets,
  identical codecs, 26-52% LZ4 HC range across full-Hangul fonts.
  Dense hand-tuned CJK bitmaps (wqy, edukai, Hannari) sit at 66-80%;
  PackBits/RLE are unusable on every font (~80-99%).
* k8x12-wide covers JIS X 0208 completely and its romdelta is 10.6 KB
  raw: a k8x12-sized font adds nothing on top of the KROM.  The
  interesting non-Korean split is Chinese: wqy 721 KB romdelta raw
  (99.6% GB2312) vs Unifont 1.34 MB (100%), both GPL-2.0.
* pc98-romdelta and Hangul johab composition (cjk-composed) from the
  review checklist were not measured here: the former is PC-98
  territory, the latter is a separate visual-quality study.

## Reproduce

    python3 exp_compress.py undotum.cjkf -o compress.csv
    python3 exp_coverage.py undotum.cjkf \
        --jis-map ../linux-6.12/drivers/video/fontrom/cjk-jis0208.c \
        -o coverage.csv --overlap overlap.csv \
        --emit ko-essential=out/undotum-ko-essential.cjkf \
        --emit ko-modern=out/undotum-ko-modern.cjkf \
        --emit towns-romdelta=out/undotum-towns-romdelta.cjkf \
        --emit ja-jis0208=out/undotum-ja-jis0208.cjkf
    python3 check_cjkf.py out/*.cjkf

All fonts (needs the full /shared/fonts collection and a kernel tree
with drivers/video/fontrom/cjk-jis0208.c):

    python3 run_all_fonts.py          # convert + validate + compress + coverage
    python3 summarize_all.py          # markdown tables from the CSVs

`run_all_fonts.py` writes `all-fonts.csv`, `coverage-all.csv` (both
committed) and per-font CSVs under `out/all/` (not committed).  The
Korean subset codecs in `all-fonts-subsets.csv` come from running
`exp_coverage.py --emit` and `exp_compress.py --quick` on the emitted
containers; `out/` is regenerated deterministically by the scripts.

