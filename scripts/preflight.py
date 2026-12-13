#!/usr/bin/env python3
"""Read-only, Python 3.8+, standard library. Discover CLI candidates; estimate RGBA8 textures."""
import argparse
from decimal import Decimal, InvalidOperation
import json
import os
import re
import shutil
import sys

TOOLS = ("blender", "openscad")
MIB = 1 << 20


def texspec(value):
    m = re.fullmatch(r"([1-9][0-9]{0,4})[xX]([1-9][0-9]{0,4})(?:[xX]([1-9][0-9]{0,4}))?", value)
    if not m:
        raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT or WIDTHxHEIGHTxCOUNT, positive integers")
    w, h, count = int(m[1]), int(m[2]), int(m[3] or 1)
    if w > 65536 or h > 65536:
        raise argparse.ArgumentTypeError("dimensions above 65536 unsupported by this estimate")
    return w, h, count


def nonneg(value):
    try:
        n = Decimal(value)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("budget must be a finite nonnegative number")
    if not n.is_finite() or n < 0 or len(value) > 30 or (n and n.adjusted() > 18):
        raise argparse.ArgumentTypeError("budget must be a finite nonnegative number up to 1e18 MiB")
    return n


def levels(w, h, mips):
    base = w * h * 4
    total = base
    if mips:
        while w > 1 or h > 1:
            w = max(1, w // 2)
            h = max(1, h // 2)
            total += w * h * 4
    return base, total


def inspect(args):
    issues = []
    found = {name: bool(shutil.which(name)) for name in TOOLS}
    for name in sorted(set(args.require)):
        if not found[name]:
            issues.append("required command not found on PATH: " + name)
    affinity = None
    if hasattr(os, "sched_getaffinity"):
        try:
            affinity = len(os.sched_getaffinity(0))
        except OSError:
            pass
    specs, total = [], 0
    for w, h, cnt in args.texture:
        base, item = levels(w, h, not args.no_mips)
        total += item * cnt
        specs.append({"width": w, "height": h, "copies": cnt, "level0_bytes_each": base,
                      "estimated_bytes_all_copies": item * cnt})
    over = None if args.budget_mib is None else Decimal(total) / MIB > args.budget_mib
    if over:
        issues.append("declared decoded texture budget exceeded (under the chosen RGBA8 assumption)")
    return {"status": "input_conflict" if issues else "no_conflict_detected_within_inputs", "issues": issues,
            "tool_presence_on_PATH_not_execution": found,
            "cpu": {"logical_reported": os.cpu_count(), "affinity_visible": affinity,
                    "process_quota_throttling_gpu_memory_runtime": "not_measured"},
            "texture": {"model": "uncompressed RGBA8, 4 bytes per pixel", "full_mip_chain": not args.no_mips,
                        "groups": specs, "estimated_bytes": total if specs else None,
                        "estimated_MiB": round(total / MIB, 4) if specs else None,
                        "budget_MiB": str(args.budget_mib) if args.budget_mib is not None else None,
                        "over_budget": over},
            "not_tested": ["tool launch", "permission to process or upload", "render time", "target device memory or FPS",
                           "actual GPU texture format, transfer size, meshes, attachments or driver overhead"]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--require", action="append", choices=TOOLS, default=[], metavar="TOOL",
                   help="fail if specified CLI (blender, openscad) is absent from PATH")
    p.add_argument("--texture", action="append", metavar="WxH[xCOUNT]", type=texspec, default=[],
                   help="repeat for each distinct texture size; count shared images only once")
    p.add_argument("--budget-mib", type=nonneg, help="user's decoded-texture budget (not file size)")
    p.add_argument("--no-mips", action="store_true", help="estimate only the full-resolution level")
    a = p.parse_args(argv)
    if a.budget_mib is not None and not a.texture:
        p.error("a budget without texture dimensions cannot be checked; supply --texture")
    data = inspect(a)
    print(json.dumps(data, indent=2, ensure_ascii=True, allow_nan=False))
    return 1 if data["issues"] else 0

if __name__ == "__main__":
    sys.exit(main())
