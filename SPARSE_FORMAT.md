# CJKF v1 sparse font format — design specification

This document is the authoritative spec for the sparse bitmap font format
consumed by the linux-retro kernel Font Provider. Conversion tools in this
repo generate both this format and legacy cjktty `font_cjk_*.h` headers.

## Status semantics — three levels of representation

| Level | Representation | Purpose |
|---|---|---|
| Font Generator IR | explicit `GlyphStatus` enum | quality analysis, composition, reporting |
| Sparse Format disk/ROM | Coverage Bitmap + Width Bitmap | compact storage |
| Kernel Provider API | explicit return value / errno | multi-font fallback |

**Generator IR (Python)**:

```python
class GlyphStatus(IntEnum):
    MISSING = 0     # not in font's cmap
    PRESENT = 1     # rendered ink
    BLANK = 2       # legitimate blank (whitespace); stored, all-zero
    REJECTED = 3    # quality check failed (too thin, degenerate)
    EXCLUDED = 4    # user excluded via --exclude-ranges
    ZERO_WIDTH = 5  # combining/format chars — do not advance cursor
```

**IR → sparse mapping**:

| IR Status | Coverage bit | Glyph data |
|---|---|---|
| PRESENT | 1 | stored |
| BLANK | 1 | stored as zeros — explicit blank |
| MISSING | 0 | not stored |
| REJECTED | 0 | not stored |
| EXCLUDED | 0 | not stored (fallback may fill) |
| ZERO_WIDTH | v1: not stored | future: combination policy |

**Kernel Provider return values** (errno-style):

```
0        glyph found (including blank)
-ENOENT  glyph absent — try next provider
-EAGAIN  glyph not ready — deferred loading in progress
-EIO     backend read failure
-EINVAL  invalid data or request
```

`-ENOENT` and `-EAGAIN` are distinct so a disk-backed font that's still
loading a glyph doesn't get permanently preempted by a lower-priority font.

## Why not byte-count inference

Rejects the simple "0=missing, 16=narrow, 32=wide" encoding because it
conflates existence, width, and physical size — breaking down for legitimate
blanks, compressed glyph data, composed Hangul, and corruption detection.
Existence is explicit (Coverage), width is explicit (Width), storage length
is independent.

## Binary layout (little-endian)

### Header (64 bytes, fixed)

```
off  size  field
0    4     magic "CJKF"
4    2     format_version  = 1
6    1     cell_w          pixels per narrow cell (8 typical)
7    1     cell_h          row height (8/12/16/24/32)
8    2     narrow_bytes    = cell_w/8 * cell_h  (e.g. 16 for 8x16)
10   2     wide_bytes      = narrow_bytes * 2   (e.g. 32)
12   2     flags           bit0=wide_glyphs_present, bit1=LZ4 blocks
14   2     page_count      number of present Unicode pages
16   4     dir_offset      byte offset of page directory
20   4     glyph_offset    byte offset of glyph data blob
24   4     glyph_length    total bytes of glyph data
28   4     license_offset  byte offset of NUL-terminated license text
32   4     license_length
36   2     baseline        pixels from top of cell to baseline
38   2     em_size         design em square in pixels
40   4     unicode_version (e.g. 0x0F00 for 15.0) — pin Unicode data version
44   20    reserved (must be zero; block_size u32 at 44 when bit1 set)
```

### Page directory entry (sparse, one per present Unicode page)

Each Unicode page covers 256 consecutive codepoints (`cp & ~0xFF`). Pages
that have no PRESENT/BLANK glyphs at all are not stored.

```
off  size  field
0    4     page_id         Unicode page number (cp >> 8)
4    1     page_type       EMPTY=0, DENSE_NARROW=1, DENSE_WIDE=2,
                           DENSE_MIXED=3, SPARSE_NARROW=4, SPARSE_WIDE=5,
                           SPARSE_MIXED=6
5    3     reserved
8    4     data_offset     byte offset into glyph blob for this page's first glyph
12   32    coverage_bitmap (256 bits, only for SPARSE_* and DENSE_MIXED)
44   32    width_bitmap    (256 bits, only for *_MIXED types)
```

Entry size varies by type:
- DENSE_NARROW: 12 bytes (no bitmaps)
- DENSE_WIDE:   12 bytes
- SPARSE_NARROW: 44 bytes (coverage only)
- SPARSE_WIDE:   44 bytes (coverage only — all present glyphs are wide)
- DENSE_MIXED:   44 bytes (width bitmap only — all present)
- SPARSE_MIXED:  76 bytes (both bitmaps)

v1 minimum viable implementation: only `SPARSE_MIXED`. Dense types are
lossless optimizations to add after benchmarking.

### Glyph data blob

Concatenated row-major MSB-first bitmaps. Narrow = narrow_bytes, wide =
wide_bytes (fixed ratio 2×). No per-glyph length prefix — offset computed
from bitmaps.

### LZ4 block variant (flag bit1)

When bit1 is set the glyph data blob is stored as fixed-size LZ4 blocks.
The rest of the container keeps its shape:

- `reserved[0..3]` holds the block size as a u32 (a power of two between
  512 and 8192); `reserved[4..19]` must be zero.
- Page `data_offset` values become offsets into the uncompressed glyph
  stream (starting at 0), and the pages must tile that stream without
  gaps or overlap, in directory order.
- A block directory of 7-byte entries follows the page directory
  immediately (`dir_offset + page_count * 76`), one entry per block:
  u32 file offset, u16 stored length, u8 flags (bit0 = stored raw). A
  compressed block must be shorter than its uncompressed size; a raw
  block must be exactly equal to it. Blocks appear in stream order and
  must not overlap.
- The block directory ends at or before `glyph_offset`; the stored
  blocks live inside `[glyph_offset, glyph_offset + glyph_length)`.
- `glyph_length` is the compressed storage size; the uncompressed
  stream length is implied by the page table.

`scripts/cjk/cjkfpack.py` (kernel tree) performs the packing with LZ4 HC
and stores incompressible blocks raw, and `check_cjkf.py` validates both
variants. The kernel decoder keeps one decompressed block per font and
splices glyphs that cross a block boundary.

## O(1) bounded random access via rank

Wide bytes are exactly 2× narrow bytes, so:

```
offset(cp) = page.data_offset + narrow_bytes * (rank_p + rank_w)
```

where `rank_p` = number of set coverage bits before `cp & 0xFF` in this
page, `rank_w` = number of set width bits before the same index. Length =
wide_bytes if wide bit set, else narrow_bytes.

```c
int cjkf_lookup(const struct cjkf_page *page, unsigned int index,
                uint32_t *offset, unsigned int *length)
{
    unsigned int p, w;
    if (!bitmap_test(page->coverage, index))
        return -ENOENT;
    p = bitmap_rank(page->coverage, index);
    w = bitmap_rank(page->width, index);
    *offset = page->data_offset + narrow_bytes * (p + w);
    *length = bitmap_test(page->width, index) ? wide_bytes : narrow_bytes;
    return 0;
}
```

File load must validate: offsets in-bounds, integer overflow, width bitmap
is a subset of coverage bitmap, total glyph_length consistent.

No POPCNT on 386: use 256-byte popcount LUT; max scan 32 bytes per page.
If rank becomes a bottleneck, add per-page segmented rank index later.

## Storage overhead per font

Per-font fixed cost: 64 B header + sparse page directory + glyph data.

Estimated for current fonts (8x16 narrow / 16x16 wide profile, all-SPARSE_MIXED
worst case):

| font | glyph data | est. dir | total | vs 2048 KiB fixed |
|---|---|---|---|---|
| IPAexMincho | ~43 KiB | few KiB | ~50 KiB | -98% |
| Hannari | ~349 KiB | ~10 KiB | ~360 KiB | -82% |
| UnDotum | ~566 KiB | ~15 KiB | ~580 KiB | -72% |
| WQY | ~919 KiB | ~20 KiB | ~940 KiB | -54% |
| Fusion Pixel | ~1096 KiB | ~25 KiB | ~1120 KiB | -45% |
| Unifont | ~1530 KiB | ~40 KiB | ~1570 KiB | -23% |

Dense-page optimization shaves the directory cost significantly for the
continuous CJK blocks.

## Byte count placement

Byte counts belong to **storage**, not character semantics:

| Where | byte count? |
|---|---|
| Single glyph fixed-size | NO — derived from geometry |
| Unicode page | yes, derivable; optionally stored for validation |
| Compressed block (flag bit1) | yes — stored length; size from header |
| Whole file | MUST validate header/glyph lengths |
| Provider output buffer | yes — return actual length written |

## Coverage profiles this format serves

- PC-98 CG-RAM: read 32 B on demand
- FM TOWNS sprite: read 32 B then expand
- PS2 GS: convert to 4bpp atlas
- Linux fbcon: narrow/wide read paths
- Xorg: build-time export to BDF/PCF
- ISA 汉卡: same page directory, ROM-resident data

## Open items deferred to v2+

- Hangul composition glyphs (jamo → syllable)
- Non-BMP support (header has room; v1 implements BMP only)
- Combining character rendering policy
- Per-glyph advance width override (rare; geometry handles most cases)
