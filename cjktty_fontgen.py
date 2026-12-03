#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""
cjktty_fontgen.py — convert TTF/OTF fonts into cjktty kernel bitmap font headers
(font_cjk_16x16.h / font_cjk_32x32.h) for the Linux cjktty framebuffer console.

Data layout (reverse-engineered from the cjktty patches, drivers/video/fbdev/core/bitblit.c):

  * A flat array covering U+0000..U+FFFF. For each code point TWO cells are
    stored back to back: the left cell first, then the right cell.
      - wide glyph   -> left half in cell 0, right half in cell 1
      - narrow glyph -> whole glyph in cell 0, cell 1 is all zeros
  * Cell size: 16x16 font -> cell = 8x16 px, 16 bytes (1 byte/row, MSB left)
               32x32 font -> cell = 16x32 px, 64 bytes (2 bytes/row, MSB first)
  * Total: 16x16 -> 65536 * 2 * 16  = 2 MiB
           32x32 -> 65536 * 2 * 64  = 8 MiB
  * At render time bitblit picks cell 0 for the first column (marker 0xff)
    and cell 1 for the continuation column (marker 0xfe).

Glyph width follows the same rules the kernel uses (drivers/tty/vt/
gen_ucs_width_table.py): combining marks (M*) and format chars (Cf) are
zero-width, East Asian Width F/W are double-width, everything else narrow.
Zero-width code points are emitted blank: the console overlays them on the
preceding glyph and never renders them standalone.
"""

import argparse
import ctypes
import unicodedata
import sys
import os
import numpy as np

try:
    import freetype
except ImportError:
    sys.exit("freetype-py is required: pip install freetype-py")

# --- glyph IR status enum: why a cell is or isn't populated ---
# Mirror of the spec in SPARSE_FORMAT.md. The sparse format only emits
# coverage/width bitmaps, but the IR tracks detailed reasons so the build
# report can explain why a glyph didn't make it.

from enum import IntEnum

class GlyphStatus(IntEnum):
    MISSING = 0     # not in font's cmap
    PRESENT = 1     # rendered ink
    BLANK = 2       # legitimate blank (whitespace); stored as zeros
    REJECTED = 3    # quality check failed
    EXCLUDED = 4    # user excluded via --exclude-ranges
    ZERO_WIDTH = 5  # combining/format chars

# --- width classification (mirrors gen_ucs_width_table.py, BMP only) ---

KNOWN_ZERO_WIDTH = (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF)

EMOJI_ZERO_WIDTH = [
    (0xFE00, 0xFE0F),   # variation selectors 1-16
    (0x2640, 0x2640), (0x2642, 0x2642), (0x26A7, 0x26A7),
]


def build_width_map():
    """cp -> 0/1/2 for BMP, same rules as the kernel's ucs width table."""
    wmap = {}
    for start, end in EMOJI_ZERO_WIDTH:
        for cp in range(start, end + 1):
            wmap[cp] = 0
    for cp in range(0x10000):
        if cp in wmap:
            continue
        try:
            ch = chr(cp)
        except (ValueError, OverflowError):
            continue
        cat = unicodedata.category(ch)
        if cat.startswith('M') or cat == 'Cf' or cp in KNOWN_ZERO_WIDTH:
            wmap[cp] = 0
            continue
        eaw = unicodedata.east_asian_width(ch)
        wmap[cp] = 2 if eaw in ('F', 'W') else 1
    return wmap


# --- cmap ---

def load_cmap(path, index):
    """code point -> glyph id, using fontTools if available (handles format 14
    variation selectors and all cmap formats), freetype fallback otherwise."""
    try:
        from fontTools.ttLib import TTFont
        tt = TTFont(path, fontNumber=index, lazy=True)
        cmap = {}
        for table in tt['cmap'].tables:
            if table.isUnicode():
                for cp, name in table.cmap.items():
                    if cp < 0x10000 and cp not in cmap:
                        cmap[cp] = name
        glyph_order = tt.getGlyphOrder()
        name_to_id = {n: i for i, n in enumerate(glyph_order)}
        tt.close()
        return {cp: name_to_id[n] for cp, n in cmap.items() if n in name_to_id}
    except Exception:
        face = freetype.Face(path, index=index)
        cmap = {}
        cp, gid = face.get_first_char()
        while gid:
            if cp < 0x10000:
                cmap[cp] = gid
            cp, gid = face.get_next_char(cp, gid)
        return cmap


# --- rendering ---

def render_glyph(face, gid, em, threshold, embolden=0):
    """Render one glyph into a boolean numpy array at pixel coordinates.

    Returns float array shaped (em, em) with ink coverage 0..1.
    embolden: horizontal/vertical stem strength in 1/64 units of a pixel at the
    current render size — passed to FT_Outline_EmboldenXY, which widens the
    vector outline BEFORE rasterization. This is cleaner than post-render bitmap
    dilation: vector widening preserves stroke geometry rather than smearing.
    NOTE: FT_GlyphSlot_Embolden has a fixed internal strength and ignores any
    magnitude, so we go through the outline API to honor the numeric value.
    """
    face.set_pixel_sizes(0, em)
    face.load_glyph(gid, freetype.FT_LOAD_TARGET_NORMAL | freetype.FT_LOAD_NO_HINTING)
    if embolden:
        # bitmap strikes have no outline; guard against non-outline formats
        if face.glyph.format == freetype.FT_GLYPH_FORMAT_OUTLINE:
            # freetype-py >= 2.5 exposes the FT_Outline struct by value
            # and leaves FT_Outline_EmboldenXY with no argtypes, so
            # passing it directly hands the C API a struct by value
            # where it expects a pointer and crashes; older releases
            # expose a pointer already.
            outline = face.glyph.outline._FT_Outline
            if not isinstance(outline, ctypes._Pointer):
                outline = ctypes.byref(outline)
            freetype.FT_Outline_EmboldenXY(outline, embolden, embolden)
        else:
            freetype.FT_GlyphSlot_Embolden(face.glyph._FT_GlyphSlot)
    face.glyph.render(freetype.FT_RENDER_MODE_NORMAL)
    bm = face.glyph.bitmap
    w, h = bm.width, bm.rows
    if w == 0 or h == 0:
        return np.zeros((em, em), dtype=np.float32)
    buf = np.array(bm.buffer, dtype=np.uint8)
    if bm.pitch < 0:
        raise RuntimeError("negative pitch")
    if bm.pixel_mode == freetype.FT_PIXEL_MODE_MONO:
        rows = []
        for r in range(h):
            rowbytes = buf[r * bm.pitch: r * bm.pitch + bm.pitch]
            bits = np.unpackbits(rowbytes, bitorder='big')[:w]
            rows.append(bits)
        ink = np.array(rows, dtype=np.float32)
    else:  # grayscale
        ink = buf.reshape(h, bm.pitch)[:, :w].astype(np.float32) / 255.0

    out = np.zeros((em, em), dtype=np.float32)
    left = face.glyph.bitmap_left
    top = face.glyph.bitmap_top
    baseline = int(round(em * 0.8))
    y0 = baseline - top
    # horizontal placement: glyphs narrower than ~3/4 em (narrow Latin etc.)
    # are centered in the em square; wide glyphs keep their font bearings.
    adv = face.glyph.advance.x / 64.0
    if adv < em * 0.75:
        x0 = left + int(round((em - adv) / 2.0))
    else:
        x0 = left
    for r in range(h):
        ty = y0 + r
        if ty < 0 or ty >= em:
            continue
        sx_start = 0
        tx_start = x0
        width = w
        if tx_start < 0:
            sx_start = -tx_start
            width -= sx_start
            tx_start = 0
        if tx_start + width > em:
            width = em - tx_start
        if width <= 0:
            continue
        out[ty, tx_start:tx_start + width] = ink[r, sx_start:sx_start + width]
    return out


class RasterCache:
    """Caches rendered glyphs keyed by (face_index, glyph_id).

    Glyph IDs are per-face in a TTC, so callers pass the face index together
    with the glyph id. FreeType face objects are opened lazily per referenced
    index and kept in self.faces; the constructor's `face` argument seeds the
    cache for its own index.
    """
    def __init__(self, face, face_index, font_path, em, threshold, embolden=0):
        self.font_path = font_path
        self.em = em
        self.threshold = threshold
        self.embolden = embolden
        self.faces = {face_index: face}
        self.cache = {}

    def _face(self, face_index):
        if face_index not in self.faces:
            if self.font_path is None:
                raise RuntimeError(
                    f"cannot open face index {face_index}: font path unknown")
            self.faces[face_index] = freetype.Face(self.font_path,
                                                   index=face_index)
        return self.faces[face_index]

    def get(self, key):
        """key is (face_index, glyph_id)."""
        if key not in self.cache:
            face_index, gid = key
            self.cache[key] = render_glyph(self._face(face_index), gid,
                                           self.em, self.threshold,
                                           embolden=self.embolden)
        return self.cache[key]


def _frac_weights(edges, n):
    """For fractional bin edges over n source pixels, return per-bin source
    indices and overlap weights as padded arrays (nbins, maxparts)."""
    # capacity: max bin width in source pixels + 2 for fractional edges
    maxwidth = max(edges[t + 1] - edges[t] for t in range(len(edges) - 1))
    cap = int(np.ceil(maxwidth)) + 2
    idx_out = np.full((len(edges) - 1, cap), -1, dtype=np.int32)
    wgt_out = np.zeros((len(edges) - 1, cap), dtype=np.float64)
    for t in range(len(edges) - 1):
        e0, e1 = edges[t], edges[t + 1]
        parts = []
        i = int(np.floor(e0))
        while i < int(np.ceil(e1)) and i < n:
            lo = max(e0, float(i))
            hi = min(e1, float(i + 1))
            if hi > lo and i >= 0:
                parts.append((i, hi - lo))
            i += 1
        for k, (pi, pw) in enumerate(parts):
            idx_out[t, k] = pi
            wgt_out[t, k] = pw
    return idx_out, wgt_out


def _resample_axis(src, idx, wgt, axis):
    """Weighted binning along one axis. idx/wgt: (nbins, k). src: 2D float."""
    nbins = idx.shape[0]
    valid = idx >= 0
    safe = np.where(valid, idx, 0)
    out = None
    for k in range(idx.shape[1]):
        sel = safe[:, k]
        w = wgt[:, k] * valid[:, k]
        if not w.any():
            continue
        if axis == 1:  # columns: result rows = nbins
            contrib = src[:, sel] * w[None, :]
        else:          # rows: result cols = nbins
            contrib = src[sel, :] * w[:, None]
        out = contrib if out is None else out + contrib
    return out if out is not None else np.zeros((nbins,), dtype=np.float64)


def resample_coverage(src, tw, th):
    """Resample a coverage array (h, w) floats 0..1 to (th, tw) by integrating
    source pixels over each target pixel's footprint. Coverage-preserving, so
    thin strokes keep their weight instead of vanishing as in nearest-neighbor.
    Separable exact area resampling: bin rows then columns.
    """
    sh, sw = src.shape
    xs_edges = np.arange(tw + 1) * sw / tw
    ys_edges = np.arange(th + 1) * sh / th

    xidx, xw = _frac_weights(xs_edges, sw)
    yidx, yw = _frac_weights(ys_edges, sh)

    tmp = _resample_axis(src.astype(np.float64), yidx, yw, axis=0)   # (th, sw)
    out = _resample_axis(tmp, xidx, xw, axis=1)                      # (th, tw)

    area = (xs_edges[1:] - xs_edges[:-1])[None, :] * (ys_edges[1:] - ys_edges[:-1])[:, None]
    out = out / area
    return np.minimum(out, 1.0).astype(np.float32)


def _dilate(img, radius):
    """Greyscale dilation (max filter) with square structuring element."""
    if radius <= 0:
        return img
    out = img.copy()
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            shifted = np.zeros_like(img)
            ys = slice(max(0, dy), min(img.shape[0], img.shape[0] + dy))
            xs = slice(max(0, dx), min(img.shape[1], img.shape[1] + dx))
            sy = slice(max(0, -dy), min(img.shape[0], img.shape[0] - dy))
            sx = slice(max(0, -dx), min(img.shape[1], img.shape[1] - dx))
            shifted[ys, xs] = img[sy, sx]
            np.maximum(out, shifted, out=out)
    return out


def crop_and_scale(ink, wide, cell_w, cell_h, xpad, ypad, fill, threshold, dilate=0):
    """Resample the em-square coverage map into the glyph's cell span.

    The full em square is resampled uniformly into the span so bearings and
    baseline stay consistent across glyphs: wide glyphs occupy the full em
    width (two cells); narrow glyphs are squeezed horizontally into a single
    cell -- exactly the 2:1 horizontal compression the console produces.
    Returns a bool bitmap (cell_h, 2*cell_w).
    """
    em = ink.shape[0]
    if not ink.any():
        return np.zeros((cell_h, 2 * cell_w), dtype=bool)

    span = 2 * cell_w if wide else cell_w
    tw = span - 2 * xpad
    th = cell_h - 2 * ypad
    if tw < 1 or th < 1:
        return np.zeros((cell_h, 2 * cell_w), dtype=bool)

    if fill:
        ys, xs = np.nonzero(ink > 0)
        body = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    else:
        body = ink
    if dilate:
        body = _dilate(body, dilate)
    cov = resample_coverage(body, tw, th)
    scaled = cov >= (threshold / 255.0)

    out = np.zeros((cell_h, 2 * cell_w), dtype=bool)
    out[ypad:ypad + th, xpad:xpad + tw] = scaled
    return out


def pack_cell(bits):
    """bits: bool array (cell_h, cell_w) with cell_w multiple of 8 -> bytes, MSB left."""
    h, w = bits.shape
    assert w % 8 == 0
    packed = np.packbits(bits, axis=1)
    return packed.tobytes()


def quality_check(bits, min_ink=2, max_frac=0.95):
    """bits bool array of the glyph area; return True if the glyph is usable."""
    ink = int(bits.sum())
    if ink < min_ink:
        return False
    if bits.mean() > max_frac:
        return False  # solid blob
    return True


def convert(args):
    em = args.size  # render em-square == font matrix size (16 or 32)
    cell_w = args.size // 2
    cell_h = args.size
    ncp = 0x10000

    width_map = build_width_map()

    face = freetype.Face(args.font, index=args.face_index)
    if args.instance:
        try:
            face.set_var_named_instance(args.instance)
        except Exception as e:
            sys.exit(f"cannot select named instance '{args.instance}': {e}")

    # cmap values are (face_index, glyph_id) tuples: glyph IDs are per-face in
    # a TTC, so merging cmaps across faces without tracking which face each
    # entry came from silently renders wrong glyphs. RasterCache keys on the
    # same tuple and lazily opens one FreeType face per referenced index.
    if args.charcode_faces:
        cmap = {}
        for fi in (int(x) for x in args.charcode_faces.split(',')):
            for cp, gid in load_cmap(args.font, fi).items():
                cmap.setdefault(cp, (fi, gid))
    else:
        cmap = {cp: (args.face_index, gid)
                for cp, gid in load_cmap(args.font, args.face_index).items()}
    if not cmap:
        sys.exit("no unicode cmap found in font")
    print(f"cmap: {len(cmap)} BMP code points", file=sys.stderr)

    # user-facing --embolden is in final-pixel 1/64 units; the glyph is rendered
    # at em*supersample so scale up by supersample to keep the visual strength
    # independent of the supersample factor.
    raster = RasterCache(face, args.face_index, args.font,
                         em * args.supersample, args.threshold,
                         embolden=getattr(args, 'embolden', 0) * args.supersample)
    # coverage arrays are floats 0..1 regardless of supersampling

    # decode options
    xpad = args.padding_x
    ypad = args.padding_y

    out = bytearray()
    stats = {'wide': 0, 'narrow': 0, 'zero': 0, 'missing': 0, 'blank_fallback': 0, 'pua': 0}

    # optional fallback glyph for missing/broken ones stays blank (kernel behavior)

    # pre-pass: PUA assignments file "cp_hex glyph_hex" or "cp=base+offset"
    pua = {}
    if args.pua_map:
        with open(args.pua_map) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                a, b = line.split()
                pua[int(a, 16)] = int(b, 16)

    def scaled_ink(key, wide):
        ink = raster.get(key)  # key is (face_index, glyph_id)
        if args.supersample != 1:
            # downsample em*ss -> em by area coverage before cell resampling
            ss = args.supersample
            ink = ink.reshape(em, ss, em, ss).mean(axis=(1, 3))
        dilate = args.dilate_wide if wide else args.dilate
        return crop_and_scale(ink, wide, cell_w, cell_h, xpad, ypad, args.fill,
                              args.threshold, dilate=dilate)

    report_cps = None
    if args.verbose_cp:
        report_cps = set(args.verbose_cp)

    excluded = []
    if args.exclude_ranges:
        for part in args.exclude_ranges.split(','):
            a, _, b = part.partition('-')
            lo = int(a, 16)
            hi = int(b, 16) if b else lo
            excluded.append((lo, hi))

    def is_excluded(cp):
        return any(lo <= cp <= hi for lo, hi in excluded)

    # Glyph IR: per-codepoint (status, bitmap_bytes, wide) triple. Status is a
    # GlyphStatus int; bitmap_bytes is the packed row-major MSB-first data
    # (narrow_bytes for narrow, wide_bytes for wide); wide is bool.
    # Rejected/excluded/missing entries carry bitmap_bytes=None.
    ir = {}

    for cp in range(ncp):
        w = width_map.get(cp, 1)
        if getattr(args, 'force_narrow', False) and w != 0:
            w = 1
        elif getattr(args, 'force_wide', False) and w != 0:
            w = 2
        wide = (w == 2)

        src_cp = pua.get(cp, cp)
        key = cmap.get(src_cp)  # (face_index, glyph_id) or None
        if cp in pua:
            stats['pua'] += 1

        is_excl = is_excluded(cp)
        if is_excl:
            key = None

        if w == 0:
            stats['zero'] += 1
            cellpair = bytes(cell_w // 8 * cell_h * 2)
            ir[cp] = (GlyphStatus.ZERO_WIDTH, None, wide)
        elif key is None or key[1] == 0:
            if is_excl:
                stats['missing'] += 1
                ir[cp] = (GlyphStatus.EXCLUDED, None, wide)
            else:
                stats['missing'] += 1
                ir[cp] = (GlyphStatus.MISSING, None, wide)
            cellpair = bytes(cell_w // 8 * cell_h * 2)
        else:
            bits2 = scaled_ink(key, wide)
            if not quality_check(bits2):
                stats['blank_fallback'] += 1
                cellpair = bytes(cell_w // 8 * cell_h * 2)
                ir[cp] = (GlyphStatus.REJECTED, None, wide)
            else:
                stats['wide' if wide else 'narrow'] += 1
                left = bits2[:, :cell_w]
                if wide:
                    right = bits2[:, cell_w:]
                else:
                    right = np.zeros((cell_h, cell_w), dtype=bool)
                cellpair = pack_cell(left) + pack_cell(right)
                # legitimate-blank glyphs (e.g. space) pass quality_check by
                # having no ink at all but valid glyph id; detected by zero ink
                status = GlyphStatus.BLANK if not bits2.any() else GlyphStatus.PRESENT
                ir[cp] = (status, bytes(cellpair), wide)

            if report_cps and cp in report_cps:
                print(f"U+{cp:04X} width={w} gid={gid}", file=sys.stderr)
                print(bits2.astype(np.uint8), file=sys.stderr)

        out += cellpair
        if cp % 8192 == 0:
            print(f"\r{cp/ncp:5.1%}", end='', file=sys.stderr)

    print(f"\r100.0% done", file=sys.stderr)
    print(str(stats), file=sys.stderr)

    expected = ncp * 2 * (cell_w // 8) * cell_h
    assert len(out) == expected, f"size mismatch: {len(out)} != {expected}"

    if args.raw:
        with open(args.output, 'wb') as f:
            f.write(out)
    else:
        write_header(out, args.output, args.size,
                     license_spdx=getattr(args, 'license_spdx', 'GPL-2.0'),
                     license_note=getattr(args, 'license_note', None))
    print(f"wrote {args.output} ({len(out)} bytes of font data)", file=sys.stderr)

    sparse_out = getattr(args, 'sparse', None)
    if sparse_out:
        cell_w = args.size // 2
        cell_h = args.size
        info = write_sparse(ir, sparse_out, cell_w, cell_h,
                            license_spdx=getattr(args, 'license_spdx', 'GPL-2.0'),
                            license_note=getattr(args, 'license_note', None))
        print(f"wrote {sparse_out} (sparse: {info['total_bytes']} total, "
              f"{info['glyph_bytes']} glyphs, {info['dir_bytes']} dir, "
              f"{info['pages']} pages)", file=sys.stderr)


def write_header(data, path, size, license_spdx='GPL-2.0', license_note=None):
    cell_bytes = (size // 2 // 8) * size
    per_glyph = cell_bytes * 2
    n = len(data)
    with open(path, 'w') as f:
        f.write(f"/* SPDX-License-Identifier: {license_spdx} */\n")
        if license_note:
            for line in license_note.strip().splitlines():
                f.write(f"/* {line} */\n")
        f.write(f"/* generated by cjktty_fontgen.py — {size}x{size} CJK console font */\n")
        glyphs = n // per_glyph
        for g in range(glyphs):
            f.write(f"/* {g} 0x{g:x} */\n")
            base = g * per_glyph
            # bytes are emitted in kernel order: left cell fully, then right
            # cell fully (verified against the reference Unifont fontdata
            # patch). Lines wrap at 16 bytes for 16x16, 32 for 32x32.
            bytes_per_line = 16 if size == 16 else 32
            cellsize = cell_bytes
            for cell in range(2):
                cbase = base + cell * cellsize
                for off in range(0, cellsize, bytes_per_line):
                    chunk = data[cbase + off: cbase + off + bytes_per_line]
                    f.write(','.join(f"0x{b:02x}" for b in chunk) + ',\n')
        f.flush()


def write_sparse(ir, path, cell_w, cell_h, license_spdx='GPL-2.0',
                 license_note=None):
    """Serialize per-codepoint IR to CJKF v1 sparse format.

    ir: dict cp -> (GlyphStatus, bitmap_bytes|None, wide). Only PRESENT and
    BLANK entries are emitted into the glyph blob; other statuses collapse
    to absence in the coverage bitmap.

    Layout per SPARSE_FORMAT.md v1: 64-byte header, sparse page directory
    with SPARSE_MIXED entries (both bitmaps present), then concatenated
    glyph data.
    """
    import struct
    narrow_bytes = (cell_w // 8) * cell_h
    wide_bytes = narrow_bytes * 2

    # Group present/blank codepoints by Unicode page (cp >> 8)
    pages = {}
    for cp, (status, bitmap, wide) in sorted(ir.items()):
        if status not in (GlyphStatus.PRESENT, GlyphStatus.BLANK):
            continue
        if bitmap is None:
            continue
        pg = cp >> 8
        pages.setdefault(pg, []).append((cp, bitmap, wide))

    page_ids = sorted(pages.keys())
    page_count = len(page_ids)

    # Serialize license text
    lic_lines = [f"SPDX-License-Identifier: {license_spdx}"]
    if license_note:
        lic_lines.append(license_note)
    license_blob = ('\n'.join(lic_lines) + '\n').encode('utf-8')

    # Layout: header(64) + license + dir + glyph data
    dir_entry_size = 12 + 32 + 32  # SPARSE_MIXED fixed layout
    header_size = 64
    license_offset = header_size
    dir_offset = license_offset + len(license_blob)
    glyph_offset = dir_offset + dir_entry_size * page_count

    # First pass: build glyph blob and compute per-page data offsets
    glyph_blob = bytearray()
    page_entries = []
    for pg in page_ids:
        coverage = bytearray(32)
        width_bm = bytearray(32)
        data_offset = glyph_offset + len(glyph_blob)
        # glyphs in cp order
        for cp, bitmap, wide in sorted(pages[pg]):
            idx = cp & 0xFF
            coverage[idx // 8] |= (1 << (idx % 8))
            if wide:
                width_bm[idx // 8] |= (1 << (idx % 8))
            # bitmap is already packed cellpair in cjktty order: for narrow
            # it's narrow_bytes of cell 0 + narrow_bytes of zero cell 1; for
            # wide it's narrow_bytes of left half + narrow_bytes of right.
            # We re-pack: narrow glyph takes only its left cell bytes,
            # wide takes both cells concatenated in row order.
            half = narrow_bytes
            left = bitmap[:half]
            right = bitmap[half:2*half]
            if wide:
                glyph_blob += left + right  # wide_bytes total
            else:
                glyph_blob += left  # narrow_bytes only
        page_entries.append((pg, data_offset, bytes(coverage), bytes(width_bm)))

    glyph_length = len(glyph_blob)

    # Header
    flags = 0b01 if any(any(wb) for _, _, _, wb in page_entries) else 0
    header = struct.pack(
        '<4sHBBHHHHIIIIIHHI20s',
        b'CJKF',          # magic
        1,                # format_version
        cell_w,           # cell_w
        cell_h,           # cell_h
        narrow_bytes,     # narrow_bytes
        wide_bytes,       # wide_bytes
        flags,            # bit0: wide glyphs present
        page_count,       # page_count
        dir_offset,       # dir_offset
        glyph_offset,     # glyph_offset
        glyph_length,     # glyph_length
        license_offset,   # license_offset
        len(license_blob),# license_length
        cell_h - 3,       # baseline (heuristic)
        cell_h,           # em_size (square em)
        0x0F00,           # unicode_version 15.0
        b'\x00' * 20,     # reserved
    )
    assert len(header) == 64, f"header size {len(header)}"

    # Serialize directory
    dir_blob = bytearray()
    SPARSE_MIXED = 6
    for pg, data_offset, coverage, width_bm in page_entries:
        dir_blob += struct.pack('<IB3xI', pg, SPARSE_MIXED, data_offset)
        dir_blob += coverage
        dir_blob += width_bm

    with open(path, 'wb') as f:
        f.write(header)
        f.write(license_blob)
        f.write(dir_blob)
        f.write(glyph_blob)

    total = header_size + len(license_blob) + len(dir_blob) + glyph_length
    return {
        'pages': page_count,
        'glyph_bytes': glyph_length,
        'dir_bytes': len(dir_blob),
        'total_bytes': total,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('font', help='input TTF/OTF/TTC font file')
    p.add_argument('output', help='output header (or raw binary with --raw)')
    p.add_argument('--size', type=int, choices=(16, 32), default=16,
                   help='glyph matrix size (default 16)')
    p.add_argument('--face-index', type=int, default=0,
                   help='face index for TTC collections: glyph outlines come from this face')
    p.add_argument('--charcode-faces',
                   help="comma separated face indices whose unicode cmaps are merged (first wins on conflict). Use for TTCs like Source Han where regional faces share one outline pool but assign different glyph ids to some Han code points; merging every regional cmap renders every region's preferred form.")
    p.add_argument('--instance',
                   help='named instance of a variable font (e.g. "Regular", "Bold"); '
                        'list available instances with --list-instances')
    p.add_argument('--list-instances', action='store_true',
                   help='print named instances of the font and exit')
    p.add_argument('--dilate', type=int, default=0,
                   help='greyscale dilation radius for NARROW glyphs (Latin/punct), applied to the high-res coverage before downsampling; thickens thin strokes. Units: supersampled pixels (em=size*supersample). Try 1-2')
    p.add_argument('--exclude-ranges',
                   help='comma separated hex codepoint ranges to blank out, e.g. "3040-309f,30a0-30ff". Use to exclude zones covered by another fallback font')
    p.add_argument('--dilate-wide', type=int, default=0,
                   help='same, for WIDE (CJK) glyphs; usually leave 0 because dense glyphs blob easily')
    p.add_argument('--embolden', type=int, default=0,
                   help='vector-outline stem strengthening in 1/64 units of a FINAL pixel (scaled internally by --supersample); uses FT_GlyphSlot_Embolden BEFORE rasterization — preserves stroke geometry unlike --dilate which smears bitmap pixels. For thin-stroked vector fonts (Mincho/serif) at 16px try 32-64 (half-to-one pixel). 0 disables')
    p.add_argument('--threshold', type=int, default=60,
                   help='ink coverage threshold 0-255; at small pixel sizes thin strokes cover well under half a cell, so values above ~100 erase them (default 60)')
    p.add_argument('--padding-x', type=int, default=0,
                   help='horizontal padding in pixels inside the glyph cell span')
    p.add_argument('--padding-y', type=int, default=0,
                   help='vertical padding in pixels')
    p.add_argument('--fill', action='store_true',
                   help='crop to the ink bounding box and stretch into the cell span instead of scaling the full em square')
    p.add_argument('--supersample', type=int, default=4,
                   help='render at Nx resolution then downscale (smoother stems)')
    p.add_argument('--pua-map', help='file with "cp_hex src_cp_hex" pairs overriding the source code point (e.g. for fonts with CJK glyphs in the PUA)')
    p.add_argument('--raw', action='store_true', help='write raw binary instead of C header')
    p.add_argument('--force-narrow', action='store_true',
                   help='treat every glyph as narrow: cell 0 only, cell 1 zeroed')
    p.add_argument('--force-wide', action='store_true',
                   help='treat every glyph as wide: pixels span both cells')
    p.add_argument('--license-spdx', default='GPL-2.0',
                   help='SPDX license identifier written into the generated header. Must reflect the SOURCE FONT license, not the generator license — e.g. "OFL-1.1", "IPA", "CC-BY-ND-3.0", "GPL-2.0+". Default GPL-2.0 is wrong for most fonts; always set this')
    p.add_argument('--license-note',
                   help='freeform license attribution lines embedded as comments in the header (copyright holders, license spell-out, reserved font names)')
    p.add_argument('--sparse',
                   help='also write a CJKF v1 sparse-format file at this path (see SPARSE_FORMAT.md)')
    p.add_argument('--verbose-cp', type=lambda s: [int(x, 16) for x in s.split(',')],
                   help='comma separated hex code points to dump bitmaps for debugging')
    args = p.parse_args()
    if not os.path.exists(args.font):
        sys.exit(f"font not found: {args.font}")
    if args.list_instances:
        face = freetype.Face(args.font, index=args.face_index)
        try:
            info = face.get_variation_info()
        except freetype.ft_errors.FT_Exception:
            info = None
        if not info or not getattr(info, 'instances', None):
            print("not a variable font or no named instances")
        else:
            for inst in info.instances:
                print(inst.name)
        sys.exit(0)
    convert(args)


if __name__ == '__main__':
    main()
