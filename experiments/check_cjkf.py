#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
#
# Validate CJKF v1 containers against the kernel sparse decoder's
# rules (drivers/video/fontrom/cjkfont-sparse.c, cjk_sparse_validate)
# and check that the glyph area is consistent in codepoint order.
# Both raw and LZ4-block-packed containers (CJK_SPARSE_FLAG_LZ4_BLOCKS)
# are accepted; the latter need liblz4.so.1 for decompression.
#
# Usage: check_cjkf.py FILE.cjkf [MORE.cjkf ...]
# Exits non-zero on the first invalid file.

import ctypes
import struct
import sys

HEADER = struct.Struct("<4sHBBHHHHIIIIIHHI20s")
PAGE_ENTRY = struct.Struct("<IB3xI32s32s")
FLAG_WIDE = 0x01
FLAG_LZ4 = 0x02
BLOCK_ENTRY = struct.Struct("<IHB")
BLOCK_RAW = 0x01
MIN_BLOCK = 512
MAX_BLOCK = 8192

_lz4 = None


def lz4_decompress(comp, out_len):
    global _lz4
    if _lz4 is None:
        _lz4 = ctypes.CDLL("liblz4.so.1")
        _lz4.LZ4_decompress_safe.restype = ctypes.c_int
        _lz4.LZ4_decompress_safe.argtypes = [ctypes.c_char_p,
                                             ctypes.c_char_p,
                                             ctypes.c_int, ctypes.c_int]
    dst = ctypes.create_string_buffer(out_len)
    n = _lz4.LZ4_decompress_safe(comp, dst, len(comp), out_len)
    if n != out_len:
        return None
    return dst.raw


def validate(path):
    blob = open(path, "rb").read()
    size = len(blob)
    if size < HEADER.size:
        return f"{path}: shorter than a header"
    (magic, version, cell_w, cell_h, narrow, wide, flags, pages,
     dir_off, glyph_off, glyph_len, lic_off, lic_len,
     _baseline, _em, _uv, res) = HEADER.unpack_from(blob, 0)

    if magic != b"CJKF" or version != 1:
        return f"{path}: not a CJKF v1 blob"
    if cell_w < 8 or cell_w > 128 or cell_w % 8 or not cell_h or cell_h > 64:
        return f"{path}: bad cell geometry"
    nb = (cell_w // 8) * cell_h
    if narrow != nb or wide != 2 * nb or 2 * nb > 128 or \
       flags & ~(FLAG_WIDE | FLAG_LZ4):
        return f"{path}: bad byte counts or flags"
    if dir_off < 64 or dir_off + pages * 76 > size or \
       glyph_off < dir_off + pages * 76 or glyph_off + glyph_len > size or \
       lic_off < 64 or lic_off + lic_len > size:
        return f"{path}: directory, glyph or license area out of bounds"

    lz4 = flags & FLAG_LZ4
    block_size = 0
    if lz4:
        block_size = struct.unpack_from("<I", res, 0)[0]
        if block_size < MIN_BLOCK or block_size > MAX_BLOCK or \
           block_size & (block_size - 1):
            return f"{path}: bad LZ4 block size"
        if any(res[4:]):
            return f"{path}: nonzero reserved bytes"

    prev_end = 0 if lz4 else glyph_off
    prev_page = 0
    glyphs = []
    for i in range(pages):
        off = dir_off + i * 76
        page_id, ptype, data, cov, wbm = PAGE_ENTRY.unpack_from(blob, off)
        if page_id > 0x10ff or (i and page_id <= prev_page):
            return f"{path}: page ids unsorted"
        prev_page = page_id
        if ptype != 6:
            return f"{path}: page {page_id:#x} is not SPARSE_MIXED"
        count = sum(bin(b).count("1") for b in cov)
        wid = sum(bin(b).count("1") for b in wbm)
        for j in range(32):
            if wbm[j] & ~cov[j]:
                return f"{path}: page {page_id:#x} width outside coverage"
        if lz4:
            if data != prev_end:
                return f"{path}: page {page_id:#x} does not tile the stream"
        elif data < prev_end or data + (count + wid) * narrow > \
                glyph_off + glyph_len:
            return f"{path}: page {page_id:#x} block out of order"
        prev_end = data + (count + wid) * narrow
        glyphs.append((data, cov, wbm))

    stream = blob[glyph_off:glyph_off + glyph_len]
    if lz4:
        stream_len = prev_end
        nblocks = (stream_len + block_size - 1) // block_size
        block_dir = dir_off + pages * 76
        if block_dir + nblocks * BLOCK_ENTRY.size > glyph_off:
            return f"{path}: block directory overlaps the glyph area"
        block_end = glyph_off
        stream = bytearray()
        for i in range(nblocks):
            boff, blen, bflags = BLOCK_ENTRY.unpack_from(
                blob, block_dir + i * BLOCK_ENTRY.size)
            expect = min(block_size, stream_len - i * block_size)
            if bflags & ~BLOCK_RAW or not blen:
                return f"{path}: block {i}: bad entry"
            if boff < block_end or boff + blen > glyph_off + glyph_len:
                return f"{path}: block {i}: out of bounds or overlapping"
            comp = blob[boff:boff + blen]
            if bflags & BLOCK_RAW:
                if blen != expect:
                    return f"{path}: block {i}: bad raw length"
                stream += comp
            else:
                if blen >= expect:
                    return f"{path}: block {i}: bad compressed length"
                out = lz4_decompress(comp, expect)
                if out is None:
                    return f"{path}: block {i}: decompression failed"
                stream += out
            block_end = boff + blen

    order = []
    for data, cov, wbm in glyphs:
        base = data if lz4 else data - glyph_off
        rank = 0
        for idx in range(256):
            if not cov[idx >> 3] >> (idx & 7) & 1:
                continue
            w = wbm[idx >> 3] >> (idx & 7) & 1
            order.append(stream[base + rank * narrow:
                                base + rank * narrow +
                                (wide if w else narrow)])
            rank += 2 if w else 1

    if b"".join(order) != bytes(stream):
        return f"{path}: glyph area does not match codepoint order"
    kind = f", LZ4 {block_size} B blocks" if lz4 else ""
    return f"OK {path}: {size} B, {pages} pages, {len(order)} glyphs{kind}"


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: check_cjkf.py FILE.cjkf [...]")
    for path in sys.argv[1:]:
        print(validate(path))


if __name__ == "__main__":
    main()
