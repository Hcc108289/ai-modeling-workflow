#!/usr/bin/env python3
"""Python 3.8+, stdlib. Check a user-selected, project-local showcase manifest, never scan a user's disk."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import sys

STAGES = {"model", "render", "export", "review", "inference", "capture", "preflight", "package"}
STATES = {"ok", "failed", "timeout", "partial", "started", "not_launched"}


def nonempty(v, name):
    if not isinstance(v, str) or not v.strip():
        raise ValueError(name + " must be nonempty text")
    return v


def project_file(root, name):
    name = nonempty(name, "relative file")
    parts = name.split("/")
    if ("\\" in name or ":" in name or "\0" in name or PurePosixPath(name).is_absolute() or
            PureWindowsPath(name).drive or any(t in ("", ".", "..") for t in parts)):
        raise ValueError("use a forward-slashed project-relative file, not a URL or traversal")
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("symlink not accepted in portable evidence set: " + name)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("missing or empty file: " + name)
    return path


def digest_image(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        head = f.read(32)
        known = head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff") or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")
        if not known:
            raise ValueError("not a recognized PNG, JPEG or WebP signature: " + path.name)
        h.update(head)
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def ptr_line(path, line):
    if line is None:
        return
    if type(line) is not int or not 1 <= line <= 10_000_000:
        raise ValueError("line must be a positive integer up to 10000000")
    with path.open("rb") as f:
        for i, v in enumerate(f, start=1):
            if i == line and v.strip():
                return
            if i >= line:
                break
    raise ValueError("proof line absent or empty: " + path.name + ":" + str(line))


def empty_counts(counts):
    return {k: counts[k] for k in sorted(counts)}


def audit(path):
    root = path.parent.resolve()
    issues, counts, bins, unique = [], Counter(), Counter(), {}
    records, starts, not_launched = [], 0, 0
    if path.stat().st_size > 4 * (1 << 20):
        raise ValueError("manifest exceeds 4 MiB")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("manifest must be a JSON object")
    scope = nonempty(data.get("scope"), "scope")
    imgs, runs = data.get("images", []), data.get("runs", [])
    if not isinstance(imgs, list) or not isinstance(runs, list) or len(imgs) + len(runs) > 10000:
        raise ValueError("images and runs must be lists, total no more than 10000 rows")
    if not imgs and not runs:
        raise ValueError("declare at least one image or run; an empty manifest does not establish coverage")
    for idx, row in enumerate(imgs):
        try:
            if not isinstance(row, dict):
                raise ValueError("expected an image row")
            name = row.get("file")
            label = nonempty(row.get("label"), "image label")
            role = nonempty(row.get("role"), "image role")
            p = project_file(root, name)
            digest = digest_image(p)
            already_seen = digest in unique
            first = unique.setdefault(digest, name)
            records.append({"label": label, "role": role, "file": name, "sha256": digest,
                            "same_bytes_as": first if already_seen else None})
        except (OSError, ValueError) as e:
            issues.append("images[{}]: {}".format(idx, e))
    ids, proof_ptrs = set(), {}
    for idx, row in enumerate(runs):
        try:
            if not isinstance(row, dict):
                raise ValueError("expected a run row")
            rid = nonempty(row.get("id"), "run id")
            stage = nonempty(row.get("stage"), "stage")
            state = nonempty(row.get("state"), "state")
            if rid in ids:
                raise ValueError("duplicate run id: " + rid)
            if stage not in STAGES or state not in STATES:
                raise ValueError("unsupported stage/state: " + stage + "/" + state)
            proof, line = row.get("proof"), row.get("line")
            p = project_file(root, proof)
            ptr_line(p, line)
            taken = proof_ptrs.get(proof, set())
            if taken and (line is None or None in taken or line in taken):
                raise ValueError("shared proof needs a distinct record line per invocation: " + proof)
            proof_ptrs.setdefault(proof, set()).add(line)
            ids.add(rid)
            if state == "not_launched":
                not_launched += 1
            else:
                starts += 1
                counts[stage] += 1
                bins[state] += 1
        except (ValueError, OSError) as e:
            issues.append("runs[{}]: {}".format(idx, e))
    return {"status": "incomplete_or_conflicting" if issues else "listed_references_found", "scope": scope,
            "declared_image_rows": len(imgs), "readable_image_rows": len(records), "byte_distinct_images": len(unique),
            "images": records, "declared_run_rows": len(runs), "listed_starts_with_reference": starts,
            "listed_starts_by_main_stage": empty_counts(counts), "listed_starts_by_state": empty_counts(bins),
            "listed_not_launched_separate": not_launched, "issues": issues,
            "limit": "Checks only listed files, image signatures/checksums and receipt locations. Does not decode or judge pixels, discover unlisted files, interpret a log, prove a claimed state or grant distribution rights. Counts for an incomplete manifest are partial."}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path, help="UTF-8 JSON manifest stored at the root of the allowed project files")
    arg = p.parse_args(argv)
    try:
        r = audit(arg.manifest)
    except (ValueError, OSError, UnicodeError, RecursionError) as e:
        r = {"status": "incomplete_or_conflicting", "issues": [str(e)]}
    print(json.dumps(r, ensure_ascii=True, indent=2))
    return int(r["status"] != "listed_references_found")

if __name__ == "__main__":
    sys.exit(main())
