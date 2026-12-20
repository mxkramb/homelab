#!/usr/bin/env python3
"""Analyzes the output of measure-write-load.sh.

Usage: python3 tools/analyze_write_load.py raw/write-load-6h.txt

Prints: duration, data written per disk (MB, MB/h, extrapolated GB/day),
peak minute and the biggest writers (write I/Os per cgroup, share of the total).
"""
import sys
from collections import defaultdict

SECTOR = 512


def parse(path):
    containers = {}
    samples = []  # (ts, {disk: (sectors_written, writes_completed)}, {cgroup: wios}, vmstat_bo)
    cur = None
    section = None
    with open(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line == "#CONTAINERS":
                section = "containers"
                continue
            if line.startswith("#SAMPLE"):
                section = "sample"
                cur = [int(line.split()[1]), {}, {}, None]
                samples.append(cur)
                continue
            if section == "containers" and line.strip():
                cid, name = line.split(maxsplit=1)
                containers[cid] = name
            elif section == "sample" and cur is not None:
                if line.startswith("#VMSTAT"):
                    parts = line.split()[1:]
                    if len(parts) >= 10:
                        cur[3] = int(parts[9])  # bo: blocks/s written
                elif line.startswith("#CG"):
                    _, cg, w = line.split()
                    cur[2][cg] = int(w)
                else:
                    f = line.split()
                    if len(f) >= 10 and f[2] in ("sda", "sdb"):
                        cur[1][f[2]] = (int(f[9]), int(f[7]))
    return containers, samples


def label(cg, containers):
    if cg.startswith("docker-") and cg.endswith(".scope"):
        cid = cg[len("docker-"):-len(".scope")]
        return "Container " + containers.get(cid, cid[:12])
    return cg


def main(path):
    containers, samples = parse(path)
    samples = [s for s in samples if "sda" in s[1]]
    if len(samples) < 2:
        sys.exit("too few samples")
    first, last = samples[0], samples[-1]
    hours = (last[0] - first[0]) / 3600
    print(f"Samples: {len(samples)}, duration: {hours:.2f} h")

    for disk, name in (("sda", "Boot SSD"), ("sdb", "Second SSD")):
        if disk not in first[1] or disk not in last[1]:
            continue
        mb = (last[1][disk][0] - first[1][disk][0]) * SECTOR / 1e6
        ios = last[1][disk][1] - first[1][disk][1]
        per_h = mb / hours
        peak = 0.0
        for a, b in zip(samples, samples[1:]):
            d = (b[1][disk][0] - a[1][disk][0]) * SECTOR / 1e6
            peak = max(peak, d / ((b[0] - a[0]) / 60))
        print(f"{name}: {mb:,.0f} MB in {hours:.1f} h = {per_h:,.1f} MB/h "
              f"≈ {per_h * 24 / 1000:.1f} GB/day, {ios:,} writes, "
              f"peak {peak:,.1f} MB/min")

    deltas = defaultdict(int)
    for cg in last[2]:
        start = first[2].get(cg, 0)
        if last[2][cg] >= start:
            deltas[cg] = last[2][cg] - start
    total = sum(deltas.values()) or 1
    print("\nWrite I/Os to the boot SSD per cgroup (share):")
    for cg, d in sorted(deltas.items(), key=lambda x: -x[1])[:12]:
        if d:
            print(f"  {label(cg, containers):40s} {d:>9,}  {100 * d / total:5.1f} %")
    print("  (Bytes per cgroup not measurable: cgroup v2 without memory controller.)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "raw/write-load-6h.txt")
