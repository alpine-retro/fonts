#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
#
# Render the all-font CSVs (run_all_fonts.py output) as markdown
# tables for RESULTS.md.
#
# Usage: summarize_all.py [--out DIR]

import argparse
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILES = ["ko-essential", "ko-modern", "ko-full", "zh-gb2312",
            "zh-big5", "ja-jis0208", "towns-romdelta"]
SHORT = {"ko-essential": "ko-ess", "ko-modern": "ko-mod", "ko-full": "ko-full",
         "zh-gb2312": "gb2312", "zh-big5": "big5", "ja-jis0208": "jis0208",
         "towns-romdelta": "romdelta"}


def kb(n):
    return f"{int(n) / 1024:.0f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "out", "all"))
    args = ap.parse_args()

    rows = list(csv.DictReader(open(os.path.join(args.out, "all-fonts.csv"))))
    cov = {}
    for r in csv.DictReader(open(os.path.join(args.out,
                                              "coverage-all.csv"))):
        cov.setdefault(r["font"], {})[r["profile"]] = r

    print("| font | license | container | glyphs | packbits 8K | "
          "LZ4 2K | LZ4 8K | LZ4HC 8K | DEFLATE 8K |")
    print("|------|---------|-----------|--------|-------------|"
          "-------|--------|----------|------------|")
    for r in rows:
        print(f"| {r['font']} | {r['license']} | {r['cjkf_bytes']} B | "
              f"{r['covered_cps']} | {r['packbits8k_pct']} | "
              f"{r['lz4_2k_pct']} | {r['lz4_8k_pct']} | "
              f"{r['lz4hc8k']} B ({r['lz4hc8k_pct']}) | "
              f"{r['deflate8k']} B ({r['deflate8k_pct']}) |")

    print()
    print("| font | " + " | ".join(SHORT[p] for p in PROFILES) + " |")
    print("|------|" + "|".join("------" for _ in PROFILES) + "|")
    for r in rows:
        cells = []
        for p in PROFILES:
            c = cov.get(r["font"], {}).get(p)
            if not c:
                cells.append("-")
                continue
            cells.append(f"{c['coverage_pct']} / {kb(c['container_bytes'])}K")
        print(f"| {r['font']} | " + " | ".join(cells) + " |")

    print()
    print("| font | " + " | ".join(SHORT[p] for p in PROFILES) + " |")
    print("|------|" + "|".join("------" for _ in PROFILES) + "|")
    for r in rows:
        cells = []
        for p in PROFILES:
            cells.append(str(r.get("sub_" + p.replace("-", "_"), "-")))
        print(f"| {r['font']} | " + " | ".join(cells) + " |")

    ratios = sorted(float(r["lz4hc8k_pct"].rstrip("%")) for r in rows)
    med = ratios[len(ratios) // 2]
    print()
    print(f"fonts: {len(rows)}; LZ4HC 8K ratio median {med:.1f}%, "
          f"min {ratios[0]:.1f}%, max {ratios[-1]:.1f}%")
    print()
    print("best coverage per profile (covered cps, subset bytes):")
    for p in PROFILES:
        best = max(rows, key=lambda r: int(cov[r['font']][p]["covered"]))
        c = cov[best["font"]][p]
        print(f"  {p:16s} {best['font']:16s} {c['covered']:6s} cps, "
              f"{c['container_bytes']:>8s} B")


if __name__ == "__main__":
    main()
