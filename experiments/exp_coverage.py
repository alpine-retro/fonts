#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
#
# Language coverage profiles for a CJKF v1 sparse font.
#
# Computes, for a set of target codepoint profiles, how much a font
# covers and what a profile-restricted sparse container would cost
# (exact glyph bytes at 16/32 B per glyph, 76 B per surviving page,
# header and license area unchanged).  Also computes pairwise profile
# overlaps and the FM-TOWNS ROM delta: the glyphs a font must supply
# on top of what the KROM already serves (ASCII, halfwidth katakana
# and the JIS X 0208 mapping table used by the KROM driver).
#
# Charset sets come from the host Python codecs (euc_kr, gb2312,
# big5, euc_jp) and are therefore codec-defined: e.g. euc_kr yields
# the KS X 1001 repertoire, euc_jp without the 0x8f row is JIS X 0208.
#
# Usage: exp_coverage.py INPUT.cjkf --jis-map CJK-JIS0208.C
#            [-o coverage.csv] [--overlap overlap.csv]

import argparse
import csv
import struct
import sys

HEADER = struct.Struct("<4sHBBHHHHIIIIIHHI20s")
PAGE_ENTRY = struct.Struct("<IB3xI32s32s")

FMTOWNS_RAM = 6 * 1024 * 1024


def enum_two_byte(codec, lead_lo, lead_hi):
    out = set()
    for b in range(lead_lo, lead_hi + 1):
        for t in range(0x40, 0x100):
            if t == 0x7f:
                continue
            try:
                s = bytes([b, t]).decode(codec)
            except UnicodeDecodeError:
                continue
            if len(s) == 1:
                out.add(ord(s))
    return out


def parse_cjkf(path):
    with open(path, "rb") as f:
        blob = f.read()
    (magic, version, cell_w, cell_h, narrow, wide, _flags, pages,
     dir_off, _glyph_off, _glyph_len, lic_off, lic_len,
     _baseline, _em, _uv, _res) = HEADER.unpack_from(blob, 0)
    if magic != b"CJKF" or version != 1:
        sys.exit("not a CJKF v1 blob: " + path)

    cov = {}
    for i in range(pages):
        off = dir_off + i * PAGE_ENTRY.size
        page_id, _ptype, _data_off, cmap, wmap = PAGE_ENTRY.unpack_from(blob, off)
        for idx in range(256):
            if cmap[idx >> 3] >> (idx & 7) & 1:
                cov[(page_id << 8) | idx] = \
                    bool(wmap[idx >> 3] >> (idx & 7) & 1)

    return {
        "path": path, "blob": blob, "cell": f"{cell_w}x{cell_h}",
        "narrow": narrow, "wide": wide,
        "license": lic_len, "coverage": cov,
        "container": len(blob),
        "header": (cell_w, cell_h, narrow, wide, _flags, pages, dir_off,
                   lic_off, lic_len, _baseline, _em, _uv, _res),
    }


def parse_jis_map(path):
    import re
    ents = re.findall(r"\{\s*0x([0-9a-fA-F]{4}),\s*0x([0-9a-fA-F]{4})\s*\}",
                      open(path, encoding="utf-8").read())
    return {int(a, 16) for a, _ in ents}


def profile_sets(font_cov, jis):
    ascii_set = set(range(0x20, 0x7f))
    han = set(range(0xac00, 0xd7a4))
    halfwidth = set(range(0xff61, 0xffa0))
    ks = enum_two_byte("euc_kr", 0xa1, 0xfe)
    ks_hanja = {c for c in ks if 0x4e00 <= c <= 0x9fff}
    gb = enum_two_byte("gb2312", 0xa1, 0xf7)
    big5 = enum_two_byte("big5", 0xa1, 0xf9)
    jp = enum_two_byte("euc_jp", 0xa1, 0xfe)

    rom = ascii_set | halfwidth | jis
    sets = {
        "ascii": ascii_set,
        "ko-essential": ascii_set | (ks - ks_hanja),
        "ko-modern": ascii_set | han,
        "ko-full": ascii_set | han | ks,
        "zh-gb2312": ascii_set | gb,
        "zh-big5": ascii_set | big5,
        "ja-jis0208": ascii_set | jp,
        "towns-romdelta": set(font_cov) - rom,
    }
    return sets, rom


def subset_size(font, cps):
    glyphs = 0
    pages = set()
    for cp in cps:
        wide = font["coverage"].get(cp)
        if wide is None:
            continue
        glyphs += font["wide"] if wide else font["narrow"]
        pages.add(cp >> 8)
    total = 64 + font["license"] + 76 * len(pages) + glyphs
    return glyphs, len(pages), total


def emit_subset(font, cps, path):
    (cw, ch, narrow, wide, flags, pages, dir_off, lic_off, lic_len,
     baseline, em, uv, res) = font["header"]
    blob = font["blob"]
    lic = blob[lic_off:lic_off + lic_len]

    out_pages = []
    for i in range(pages):
        off = dir_off + i * PAGE_ENTRY.size
        page_id, _ptype, data_off, cov, wbm = PAGE_ENTRY.unpack_from(blob, off)
        rank = 0
        keep_cov = bytearray(32)
        keep_wbm = bytearray(32)
        glyphs = []
        for idx in range(256):
            if not cov[idx >> 3] >> (idx & 7) & 1:
                continue
            w = wbm[idx >> 3] >> (idx & 7) & 1
            size = wide if w else narrow
            start = data_off + rank * narrow
            if ((page_id << 8) | idx) in cps:
                keep_cov[idx >> 3] |= 1 << (idx & 7)
                if w:
                    keep_wbm[idx >> 3] |= 1 << (idx & 7)
                glyphs.append(blob[start:start + size])
            rank += 2 if w else 1
        if glyphs:
            out_pages.append((page_id, bytes(keep_cov), bytes(keep_wbm),
                              b"".join(glyphs)))

    new_dir_off = 64 + len(lic)
    new_glyph_off = new_dir_off + 76 * len(out_pages)
    glyph_off = new_glyph_off
    area = bytearray()
    dir_area = bytearray()
    for page_id, cov, wbm, glyphs in out_pages:
        dir_area += PAGE_ENTRY.pack(page_id, 6, glyph_off + len(area),
                                    cov, wbm)
        area += glyphs

    hdr = HEADER.pack(b"CJKF", 1, cw, ch, narrow, wide, flags,
                      len(out_pages), new_dir_off, new_glyph_off,
                      len(area), 64, len(lic),
                      baseline, em, uv, res)
    with open(path, "wb") as f:
        f.write(hdr + lic + dir_area + area)
    return new_glyph_off + len(area)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--jis-map", required=True)
    ap.add_argument("-o", "--output", default="coverage.csv")
    ap.add_argument("--overlap", default="overlap.csv")
    ap.add_argument("--emit", action="append", default=[],
                    metavar="NAME=PATH")
    args = ap.parse_args()

    font = parse_cjkf(args.input)
    jis = parse_jis_map(args.jis_map)
    sets, rom = profile_sets(font["coverage"], jis)

    cov = font["coverage"]
    full_total = font["container"]
    rows = []
    for name, cps in sets.items():
        covered = len(cps & cov.keys())
        glyphs, pages, total = subset_size(font, cps)
        rows.append({
            "profile": name, "font": args.input,
            "profile_size": len(cps), "covered": covered,
            "coverage_pct": f"{100.0 * covered / len(cps):.1f}%",
            "glyph_bytes": glyphs, "pages": pages,
            "container_bytes": total,
            "pct_of_full": f"{100.0 * total / full_total:.1f}%",
            "pct_of_6mb": f"{100.0 * total / FMTOWNS_RAM:.2f}%",
        })
    rows.append({
        "profile": "all (font)", "font": args.input,
        "profile_size": len(cov), "covered": len(cov),
        "coverage_pct": "100.0%",
        "glyph_bytes": sum(font["wide"] if w else font["narrow"]
                           for w in cov.values()),
        "pages": len({cp >> 8 for cp in cov}),
        "container_bytes": full_total,
        "pct_of_full": "100.0%",
        "pct_of_6mb": f"{100.0 * full_total / FMTOWNS_RAM:.2f}%",
    })

    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    names = list(sets)
    with open(args.overlap, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["profile_a", "profile_b", "intersection"])
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                w.writerow([a, b, len(sets[a] & sets[b])])

    print(f"{args.input}: cell {font['cell']}, {len(cov)} covered "
          f"codepoints, {full_total} B container; JIS map {len(jis)} "
          f"codepoints, ROM union {len(rom)}")
    for r in rows:
        print(f"  {r['profile']:16s} profile {r['profile_size']:6d} "
              f"covered {r['covered']:6d}  {r['coverage_pct']:>6s}  "
              f"{r['container_bytes']:7d} B  {r['pct_of_full']:>6s} of full  "
              f"{r['pct_of_6mb']:>5s} of 6 MiB")

    for spec in args.emit:
        name, _, path = spec.partition("=")
        if not path or name not in sets:
            sys.exit("bad --emit: " + spec)
        size = emit_subset(font, sets[name], path)
        print(f"  emitted {name} -> {path} ({size} B)")


if __name__ == "__main__":
    main()
