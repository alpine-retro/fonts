# Sparse font experiments: compression and coverage

2026-12-03, build host (x86_64, Python 3.14).  Decoder code sizes are
measured from the FM-TOWNS i386 build tree (`-m32`,
`CONFIG_CC_OPTIMIZE_FOR_SIZE=y`).

Input: UnDotum.ttf rendered at 8x16/16x16 with
`cjktty_fontgen.py --size 16 --embolden 8 --sparse` (generator commit
6c350ca): 19,528 glyphs, 579,488 B of glyph data in a 591,421 B CJKF
v1 container.  Every scheme consumes that exact glyph stream in
codepoint order (narrow 16 B, wide 32 B blocks).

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

## Conclusions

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

`out/` is not committed; the scripts regenerate it deterministically.
