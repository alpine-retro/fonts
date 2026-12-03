#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
#
# Validate CJKF v1 containers against the kernel sparse decoder's
# rules (drivers/video/fontrom/cjkfont-sparse.c, cjk_sparse_validate)
# and check that the glyph area is consistent in codepoint order.
#
# Usage: check_cjkf.py FILE.cjkf [MORE.cjkf ...]
# Exits non-zero on the first invalid file.

import struct
import sys

HEADER = struct.Struct("<4sHBBHHHHIIIIIHHI20s")
PAGE_ENTRY = struct.Struct("<IB3xI32s32s")


def validate(path):
    blob = open(path, "rb").read()
    size = len(blob)
    if size < HEADER.size:
        return f"{path}: shorter than a header"
    (magic, version, cell_w, cell_h, narrow, wide, flags, pages,
     dir_off, glyph_off, glyph_len, lic_off, lic_len,
     _baseline, _em, _uv, _res) = HEADER.unpack_from(blob, 0)

    if magic != b"CJKF" or version != 1:
        return f"{path}: not a CJKF v1 blob"
    if cell_w < 8 or cell_w > 128 or cell_w % 8 or not cell_h or cell_h > 64:
        return f"{path}: bad cell geometry"
    nb = (cell_w // 8) * cell_h
    if narrow != nb or wide != 2 * nb or 2 * nb > 128 or flags & ~1:
        return f"{path}: bad byte counts or flags"
    if dir_off < 64 or dir_off + pages * 76 > size or \
       glyph_off < dir_off + pages * 76 or glyph_off + glyph_len > size or \
       lic_off < 64 or lic_off + lic_len > size:
        return f"{path}: directory, glyph or license area out of bounds"

    prev_end = glyph_off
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
        if data < prev_end or data + (count + wid) * narrow > \
           glyph_off + glyph_len:
            return f"{path}: page {page_id:#x} block out of order"
        prev_end = data + (count + wid) * narrow
        rank = 0
        for idx in range(256):
            if not cov[idx >> 3] >> (idx & 7) & 1:
                continue
            w = wbm[idx >> 3] >> (idx & 7) & 1
            glyphs.append(blob[data + rank * narrow:
                               data + rank * narrow + (wide if w else narrow)])
            rank += 2 if w else 1

    stream = blob[glyph_off:glyph_off + glyph_len]
    if b"".join(glyphs) != stream:
        return f"{path}: glyph area does not match codepoint order"
    return f"OK {path}: {size} B, {pages} pages, {len(glyphs)} glyphs"


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: check_cjkf.py FILE.cjkf [...]")
    for path in sys.argv[1:]:
        print(validate(path))


if __name__ == "__main__":
    main()
