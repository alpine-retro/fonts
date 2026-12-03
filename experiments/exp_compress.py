#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
#
# Compression experiments for the CJKF v1 sparse glyph stream.
#
# Every scheme operates on exactly the same input: the concatenated
# glyph area of a .cjkf blob (narrow 16-byte cells, wide glyphs as
# left+right 16-byte cells, ascending codepoint order).  Reported
# totals include the container's own header/license/page directory
# plus every per-block or per-glyph table a decoder would need, so
# the numbers are directly comparable to the raw .cjkf size.
#
# Schemes:
#   packbits/rle/lz4/lz4hc/deflate  fixed-size blocks (512..8192 B),
#       block directory of 7 bytes (u32 offset, u16 length, u8 flags),
#       blocks that do not shrink are stored raw (flag bit 0)
#   mask    per glyph: zero-byte mask (2 B narrow / 4 B wide) plus the
#       nonzero bytes, u8 length array with raw fallback (bit 7) and a
#       u32 absolute offset every 32 glyphs for random access
#   packbits-glyph  same index structure, PackBits per glyph
#   dedup   identical bitmaps stored once, u16 glyph -> unique index
#
# Decoder text sizes (bytes) are measured with the kernel build flags
# of the FM-TOWNS tree (-m32 -Os): lz4_decompress.o 12767, the four
# zlib_inflate objects 9841.  The mask/packbits/rle decoders are tiny
# and measured separately (see results/README notes).
#
# Usage: exp_compress.py INPUT.cjkf [-o compress.csv]

import argparse
import csv
import ctypes
import struct
import sys
import zlib

HEADER = struct.Struct("<4sHBBHHHHIIIIIHHI20s")
PAGE_ENTRY = struct.Struct("<IB3xI32s32s")

LZ4_TEXT_BYTES = 12767
ZLIB_TEXT_BYTES = 9841
ZLIB_WORKSPACE = 42284		# sizeof(struct inflate_workspace): 32 KiB window + state
DIR_ENTRY = 7			# u32 compressed offset + u16 length + u8 flags
INDEX_STRIDE = 32

lz4 = ctypes.CDLL("liblz4.so.1")
lz4.LZ4_compressBound.restype = ctypes.c_int
lz4.LZ4_compressBound.argtypes = [ctypes.c_int]
lz4.LZ4_compress_default.restype = ctypes.c_int
lz4.LZ4_compress_default.argtypes = [ctypes.c_char_p, ctypes.c_char_p,
				     ctypes.c_int, ctypes.c_int]
lz4.LZ4_compress_HC.restype = ctypes.c_int
lz4.LZ4_compress_HC.argtypes = [ctypes.c_char_p, ctypes.c_char_p,
				ctypes.c_int, ctypes.c_int, ctypes.c_int]
lz4.LZ4_decompress_safe.restype = ctypes.c_int
lz4.LZ4_decompress_safe.argtypes = [ctypes.c_char_p, ctypes.c_char_p,
				    ctypes.c_int, ctypes.c_int]


def lz4_compress(block, hc=False):
    cap = lz4.LZ4_compressBound(len(block))
    dst = ctypes.create_string_buffer(cap)
    if hc:
        n = lz4.LZ4_compress_HC(block, dst, len(block), cap, 12)
    else:
        n = lz4.LZ4_compress_default(block, dst, len(block), cap)
    if n <= 0:
        return None
    comp = dst.raw[:n]
    back = ctypes.create_string_buffer(len(block))
    if lz4.LZ4_decompress_safe(comp, back, n, len(block)) != len(block) or \
       back.raw != block:
        sys.exit("liblz4 round-trip mismatch")
    return comp


def packbits(data):
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        run = 1
        while i + run < n and data[i + run] == data[i] and run < 128:
            run += 1
        if run >= 3:
            out.append(256 - (run - 1))
            out.append(data[i])
            i += run
            continue
        lit = bytearray()
        while i < n and len(lit) < 128:
            if i + 2 < n and data[i] == data[i + 1] == data[i + 2]:
                break
            lit.append(data[i])
            i += 1
        out.append(len(lit) - 1)
        out += lit
    return bytes(out)


def rle(data):
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        run = 1
        while i + run < n and data[i + run] == data[i] and run < 255:
            run += 1
        out.append(run)
        out.append(data[i])
        i += run
    return bytes(out)


def mask_encode(glyph):
    mask = 0
    payload = bytearray()
    for i, b in enumerate(glyph):
        if b:
            mask |= 1 << i
            payload.append(b)
    return mask.to_bytes((len(glyph) + 7) // 8, "little") + bytes(payload)


def deflate(block):
    co = zlib.compressobj(9, zlib.DEFLATED, 15)
    return co.compress(block) + co.flush()


def parse_cjkf(path):
    with open(path, "rb") as f:
        blob = f.read()
    (magic, version, cell_w, cell_h, narrow, wide, flags, pages,
     dir_off, glyph_off, glyph_len, lic_off, lic_len,
     _baseline, _em, _uv, _res) = HEADER.unpack_from(blob, 0)
    if magic != b"CJKF" or version != 1:
        sys.exit("not a CJKF v1 blob: " + path)

    glyphs = []
    for i in range(pages):
        off = dir_off + i * PAGE_ENTRY.size
        page_id, _ptype, data_off, cov, wbm = PAGE_ENTRY.unpack_from(blob, off)
        rank = 0
        for idx in range(256):
            if not cov[idx >> 3] >> (idx & 7) & 1:
                continue
            w = wbm[idx >> 3] >> (idx & 7) & 1
            size = wide if w else narrow
            start = data_off + rank * narrow
            glyphs.append(((page_id << 8) | idx, size, blob[start:start + size]))
            rank += 2 if w else 1

    stream = blob[glyph_off:glyph_off + glyph_len]
    rebuilt = b"".join(g[2] for g in glyphs)
    if rebuilt != stream:
        sys.exit("glyph area does not round-trip in codepoint order")
    return blob, glyphs, stream, len(blob) - glyph_len


def block_stats(stream, glyphs, bs, fn, name, dec_text, workspace):
    nblocks = (len(stream) + bs - 1) // bs
    payload = 0
    raw_blocks = 0
    comp_sizes = []
    for i in range(nblocks):
        block = stream[i * bs:(i + 1) * bs]
        comp = fn(block)
        if comp is None or len(comp) >= len(block):
            comp = block
            raw_blocks += 1
        comp_sizes.append(len(comp))
        payload += len(comp)

    off = 0
    straddles = 0
    for _cp, size, _g in glyphs:
        if off // bs != (off + size - 1) // bs:
            straddles += 1
        off += size

    return {
        "scheme": name, "block": bs, "payload": payload,
        "dir": nblocks * DIR_ENTRY, "index": 0,
        "raw_blocks": raw_blocks, "straddles": straddles,
        "decoder": dec_text, "workspace": workspace,
        "note": f"{nblocks} blocks, max clen {max(comp_sizes)}",
    }


def glyph_stats(glyphs, encode, name, dec_text, note):
    payload = 0
    raw_fallback = 0
    lengths = bytearray()
    for _cp, size, g in glyphs:
        enc = encode(g)
        if enc is None or len(enc) >= size:
            enc = g
            raw_fallback += 1
            lengths.append(0x80 | len(g))
        else:
            if len(enc) > 0x7f:
                sys.exit("glyph encoding exceeds length byte")
            lengths.append(len(enc))
        payload += len(enc)
    index = 4 * ((len(glyphs) + INDEX_STRIDE - 1) // INDEX_STRIDE)
    return {
        "scheme": name, "block": "glyph", "payload": payload,
        "dir": 0, "index": len(lengths) + index,
        "raw_blocks": raw_fallback, "straddles": 0,
        "decoder": dec_text, "workspace": 0,
        "note": f"{len(lengths)} len bytes + {index} B offset table; "
                f"{raw_fallback} raw glyphs; {note}",
    }


def dedup_stats(glyphs):
    uniq = {}
    order = []
    for _cp, _size, g in glyphs:
        uid = uniq.get(g)
        if uid is None:
            uid = len(uniq)
            uniq[g] = uid
        order.append(uid)
    payload = sum(len(g) for g in uniq)
    index = 2 * len(glyphs)
    return {
        "scheme": "dedup", "block": "glyph", "payload": payload,
        "dir": 0, "index": index, "raw_blocks": 0, "straddles": 0,
        "decoder": 0, "workspace": 0,
        "note": f"{len(glyphs)} glyphs -> {len(uniq)} unique bitmaps, "
                f"{len(glyphs) - len(uniq)} duplicates",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("-o", "--output", default="compress.csv")
    ap.add_argument("--quick", action="store_true",
                    help="only the representative points (8 KiB blocks, "
                         "2/8 KiB LZ4): for per-font sweeps")
    args = ap.parse_args()

    blob, glyphs, stream, overhead = parse_cjkf(args.input)
    raw_total = len(blob)
    rows = [{
        "scheme": "sparse-raw", "block": "-", "payload": len(stream),
        "dir": 0, "index": 0, "raw_blocks": 0, "straddles": 0,
        "decoder": 0, "workspace": 0,
        "note": "CJKF v1 baseline, header+license+page dir in overhead",
    }]

    if args.quick:
        pb_bs, rle_bs = (8192,), (8192,)
        lz4_bs, hc_bs, def_bs = (2048, 8192), (8192,), (8192,)
    else:
        pb_bs = rle_bs = lz4_bs = (512, 1024, 2048, 4096, 8192)
        hc_bs, def_bs = (2048, 8192), (2048, 4096, 8192)
    for bs in pb_bs:
        rows.append(block_stats(stream, glyphs, bs, packbits,
                                "packbits", 60, 0))
    for bs in rle_bs:
        rows.append(block_stats(stream, glyphs, bs, rle, "rle", 60, 0))
    for bs in lz4_bs:
        rows.append(block_stats(stream, glyphs, bs, lz4_compress,
                                "lz4", LZ4_TEXT_BYTES, bs))
    for bs in hc_bs:
        rows.append(block_stats(stream, glyphs, bs,
                                lambda b: lz4_compress(b, hc=True),
                                "lz4hc", LZ4_TEXT_BYTES, bs))
    for bs in def_bs:
        rows.append(block_stats(stream, glyphs, bs, deflate, "deflate",
                                ZLIB_TEXT_BYTES, ZLIB_WORKSPACE))

    rows.append(glyph_stats(glyphs, mask_encode, "mask", 120,
                            "zero-byte mask, 2/4 B per glyph"))
    rows.append(glyph_stats(glyphs, packbits, "packbits-glyph", 60,
                            "PackBits within one glyph"))
    rows.append(dedup_stats(glyphs))

    fields = ["scheme", "block", "raw_bytes", "payload_bytes",
              "dir_bytes", "index_bytes", "total_bytes", "vs_container",
              "vs_glyphs", "raw_blocks", "straddles", "decoder_bytes",
              "workspace_bytes", "note"]
    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            r = dict(r)
            total = overhead + r["payload"] + r["dir"] + r["index"]
            r["raw_bytes"] = len(stream)
            r["payload_bytes"] = r["payload"]
            r["dir_bytes"] = r["dir"]
            r["index_bytes"] = r["index"]
            r["total_bytes"] = total
            r["vs_container"] = f"{100.0 * total / raw_total:.1f}%"
            r["vs_glyphs"] = f"{100.0 * total / len(stream):.1f}%"
            r["decoder_bytes"] = r["decoder"]
            r["workspace_bytes"] = r["workspace"]
            w.writerow({k: r[k] for k in fields})

    print(f"{args.input}: {raw_total} B container, {len(stream)} B glyphs, "
          f"{len(glyphs)} glyphs, {overhead} B overhead -> {args.output}")


if __name__ == "__main__":
    main()
