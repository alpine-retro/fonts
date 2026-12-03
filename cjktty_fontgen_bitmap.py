#!/usr/bin/env python3
"""Direct 1:1 pixel-copy converter for bitmap (PCF/BDF) fonts to cjktty C header format.

Unlike cjktty_fontgen.py (which renders vector outlines through supersampling and
area-coverage resampling), this tool copies the font's hand-tuned bitmap strikes
directly into cjktty cells. Use for fonts that already are bitmaps at exactly the
target size (e.g. WenQuanYi Bitmap Song 12pt == 16x16).
"""

import argparse
import os
import sys

import numpy as np
import freetype

from cjktty_fontgen import (GlyphStatus, build_width_map, load_cmap,
                            pack_cell, write_header, write_sparse)


def scale_bitmap(arr, fx, fy=None):
    """Nearest-neighbor scale a bool bitmap. fx horizontal, fy vertical (defaults to fx)."""
    if fy is None:
        fy = fx
    if fx == 1 and fy == 1:
        return arr
    h, w = arr.shape
    th = max(1, int(round(h * fy)))
    tw = max(1, int(round(w * fx)))
    ys = (np.arange(th) / fy).astype(int).clip(0, h - 1)
    xs = (np.arange(tw) / fx).astype(int).clip(0, w - 1)
    return arr[ys][:, xs]


def render_bitmap_direct(face, cp, cell_w, cell_h, scale=1.0, scale_x=None, scale_y=None):
    """Render one glyph's bitmap into a (cell_h, 2*cell_w) bool bitmap.

    Returns None if the codepoint is not in the font.
    """
    try:
        face.load_char(chr(cp), freetype.FT_LOAD_DEFAULT)
    except Exception:
        return None
    try:
        face.glyph.render(freetype.FT_RENDER_MODE_MONO)
    except Exception:
        return None
    bm = face.glyph.bitmap
    if bm.width == 0 or bm.rows == 0:
        return np.zeros((cell_h, 2 * cell_w), dtype=bool)

    buf = np.array(bm.buffer, dtype=np.uint8)
    rows_bits = []
    for r in range(bm.rows):
        rowbytes = buf[r * bm.pitch: r * bm.pitch + bm.pitch]
        bits = np.unpackbits(rowbytes, bitorder='big')[:bm.width]
        rows_bits.append(bits)
    glyph = np.array(rows_bits, dtype=bool)
    fx = scale_x if scale_x is not None else scale
    fy = scale_y if scale_y is not None else scale
    if fx != 1 or fy != 1:
        glyph = scale_bitmap(glyph, fx, fy)

    out = np.zeros((cell_h, 2 * cell_w), dtype=bool)
    ascent = face.size.ascender // 64 if face.size else cell_h - 2
    baseline_row = min(int(ascent), cell_h - 1)

    top = int(round(face.glyph.bitmap_top * fy))
    left = int(round(face.glyph.bitmap_left * fx))
    gh, gw = glyph.shape
    scaled_baseline = int(round(baseline_row * fy)) if fy != 1 else baseline_row
    scaled_baseline = min(scaled_baseline, cell_h - 1)
    y0 = scaled_baseline - top
    x0 = left

    for r in range(gh):
        ty = y0 + r
        if ty < 0 or ty >= cell_h:
            continue
        for c in range(gw):
            tx = x0 + c
            if 0 <= tx < 2 * cell_w:
                if glyph[r, c]:
                    out[ty, tx] = True
    return out



def convert_bitmap(args):
    cell_w = args.size // 2
    cell_h = args.size
    ncp = 0x10000

    width_map = build_width_map()
    face = freetype.Face(args.font, index=args.face_index)
    try:
        face.select_size(args.strike)
    except Exception as e:
        sys.exit(f"cannot select strike {args.strike}: {e}")

    cmap = load_cmap(args.font, args.face_index)
    if not cmap:
        sys.exit("no unicode cmap found in font")
    print(f"cmap: {len(cmap)} BMP code points", file=sys.stderr)

    excluded = []
    if args.exclude_ranges:
        for part in args.exclude_ranges.split(','):
            a, _, b = part.partition('-')
            lo = int(a, 16)
            hi = int(b, 16) if b else lo
            excluded.append((lo, hi))

    def is_excluded(cp):
        return any(lo <= cp <= hi for lo, hi in excluded)

    out = bytearray()
    ir = {}
    stats = {'wide': 0, 'narrow': 0, 'zero': 0, 'missing': 0, 'blank': 0}

    empty_cell = bytes(cell_w // 8 * cell_h * 2)

    for cp in range(ncp):
        w = width_map.get(cp, 1)
        if getattr(args, 'force_narrow', False) and w != 0:
            w = 1
        elif getattr(args, 'force_wide', False) and w != 0:
            w = 2
        wide = (w == 2)

        gid = cmap.get(cp, 0)
        if w == 0 or gid == 0 or is_excluded(cp):
            stats['zero' if w == 0 else 'missing'] += 1
            cellpair = empty_cell
        else:
            bits = render_bitmap_direct(face, cp, cell_w, cell_h, scale=args.scale,
                                        scale_x=getattr(args, 'scale_x', None),
                                        scale_y=getattr(args, 'scale_y', None))
            if bits is None or not bits.any():
                stats['blank'] += 1
                cellpair = empty_cell
                ir[cp] = (GlyphStatus.BLANK, cellpair, wide)
            else:
                stats['wide' if wide else 'narrow'] += 1
                left = bits[:, :cell_w]
                right = bits[:, cell_w:] if wide else np.zeros((cell_h, cell_w), dtype=bool)
                cellpair = pack_cell(left) + pack_cell(right)
                ir[cp] = (GlyphStatus.PRESENT, cellpair, wide)
        out.extend(cellpair)

        if cp % 8192 == 0:
            print(f"\r{cp/ncp:5.1%}", end='', file=sys.stderr)
    print(f"\r{'100.0%':>6} done", file=sys.stderr)
    print(stats, file=sys.stderr)

    if args.raw:
        with open(args.output, 'wb') as f:
            f.write(bytes(out))
        print(f"wrote {args.output} ({len(out)} bytes)")
    else:
        write_header(bytes(out), args.output, args.size,
                     license_spdx=getattr(args, 'license_spdx', 'GPL-2.0'),
                     license_note=getattr(args, 'license_note', None))

    if args.sparse:
        write_sparse(ir, args.sparse, cell_w, cell_h,
                     license_spdx=getattr(args, 'license_spdx', 'GPL-2.0'),
                     license_note=getattr(args, 'license_note', None))
        print(f"wrote {args.sparse} (sparse CJKF)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('font')
    p.add_argument('output')
    p.add_argument('--size', type=int, choices=[16, 32], default=16)
    p.add_argument('--face-index', type=int, default=0)
    p.add_argument('--strike', type=int, default=0,
                   help='bitmap strike index (use 0 if font has only one size)')
    p.add_argument('--scale', type=float, default=1.0,
                   help='nearest-neighbor scale factor applied to source bitmaps before placing in the cell, e.g. 2.0 to upscale an 8px font into a 16x16 cell')
    p.add_argument('--scale-x', type=float, default=None, dest='scale_x',
                   help='horizontal scale factor; overrides --scale on x axis')
    p.add_argument('--scale-y', type=float, default=None, dest='scale_y',
                   help='vertical scale factor; overrides --scale on y axis')
    p.add_argument('--force-narrow', action='store_true',
                   help='treat every glyph as narrow: cell 0 only, cell 1 zeroed')
    p.add_argument('--force-wide', action='store_true',
                   help='treat every glyph as wide: pixels span both cells')
    p.add_argument('--exclude-ranges',
                   help='comma separated hex ranges to blank, e.g. "3040-30ff"')
    p.add_argument('--raw', action='store_true',
                   help='write raw bytes instead of C header')
    p.add_argument('--license-spdx', default='GPL-2.0',
                   help='SPDX license identifier written into the generated header. Must reflect the SOURCE FONT license (e.g. "OFL-1.1", "IPA", "GPL-2.0+"), NOT the converter license')
    p.add_argument('--license-note',
                   help='freeform license attribution lines embedded as comments in the header')
    p.add_argument('--sparse',
                   help='also write a sparse CJKF container (kernel cjkfont format) to this path')
    args = p.parse_args()
    if not os.path.exists(args.font):
        sys.exit(f"font not found: {args.font}")
    convert_bitmap(args)


if __name__ == '__main__':
    main()
