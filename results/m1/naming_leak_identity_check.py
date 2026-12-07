"""ADR-004 identity proof: the naming-leak projection changes no sampled value.

Usage: python results/m1/naming_leak_identity_check.py <old fixtures/m1> <new dir> <manifest_reproducible.json>

Checks (exit 0 only if all hold):
 1. private/t*/labels.json and private/t*/true_topology.json (and corruption.json):
    sha256(new) == sha256(old) == hash in the committed reproducible manifest.
 2. Every detector-visible t*/ file, with visible property ids mapped back to
    internal ids through the private id_map and observation/ownership lists
    re-sorted by internal id, equals the old file byte for byte (canonical JSON).
    This shows every sampled value, mask, time and outcome is unchanged and only
    property ids and list order differ.
 3. Reports every other file that differs (expected: counterexample parts,
    manifest, new id_map and cx_map files).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from opsmem.fixtures.canonical_json import canonical_dumps  # noqa: E402


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def back(node, inv):
    if isinstance(node, dict):
        return {k: (inv[v] if k == "property_id" and isinstance(v, str) else back(v, inv)) for k, v in node.items()}
    if isinstance(node, list):
        items = [back(x, inv) for x in node]
        if items and all(isinstance(x, dict) and "property_id" in x for x in items):
            items.sort(key=lambda x: x["property_id"])
        return items
    return node


def main(old: Path, new: Path, manifest: Path) -> int:
    ok = True
    mh = json.loads(manifest.read_text(encoding="utf-8"))["reproducible"]["file_hashes"]
    seeds = sorted(p.name for p in (new / "private").iterdir() if p.is_dir() and p.name.startswith("t"))
    print(f"topologies: {len(seeds)} ({seeds[0]}..{seeds[-1]})")
    print("\n[1] private files that must be byte-identical (new == old == manifest)")
    n1 = 0
    for tid in seeds:
        for name in ("labels.json", "true_topology.json", "corruption.json"):
            rel = f"private/{tid}/{name}"
            a, b, m = sha(new / rel), sha(old / rel), mh[rel]
            same = a == b == m
            ok &= same
            n1 += same
            print(f"  {'OK  ' if same else 'FAIL'} {rel} {a}")
    print(f"  identical: {n1}/{len(seeds) * 3}")

    print("\n[2] detector-visible t*/ files equal old after mapping ids back to internal")
    n2 = total2 = 0
    for tid in seeds:
        idm = json.loads((new / f"private/{tid}/id_map.json").read_text(encoding="utf-8"))["id_map"]
        inv = {v: k for k, v in idm.items()}
        assert len(inv) == len(idm)
        for f in sorted((new / tid).glob("*.json")):
            total2 += 1
            new_obj = json.loads(f.read_text(encoding="utf-8"))
            old_obj = json.loads((old / tid / f.name).read_text(encoding="utf-8"))
            same = canonical_dumps(back(new_obj, inv)) == canonical_dumps(old_obj)
            raw_same = sha(f) == sha(old / tid / f.name)
            ok &= same
            n2 += same
            if not same:
                print(f"  FAIL {tid}/{f.name}")
            elif raw_same:
                print(f"  NOTE {tid}/{f.name} raw bytes identical (no renamed id in file)")
    print(f"  equal after inverse projection: {n2}/{total2}")

    print("\n[3] files whose bytes differ, are new, or are gone (expected: visible ids, cx fixtures, manifest)")
    old_files = {p.relative_to(old).as_posix() for p in old.rglob("*") if p.is_file()}
    new_files = {p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file()}
    changed = sorted(r for r in old_files & new_files if sha(old / r) != sha(new / r))
    same_bytes = sorted(r for r in old_files & new_files if sha(old / r) == sha(new / r))
    print(f"  byte-identical files: {len(same_bytes)}; changed: {len(changed)}; new: {len(new_files - old_files)}; removed: {len(old_files - new_files)}")
    for r in changed:
        print(f"  changed {r}")
    for r in sorted(new_files - old_files):
        print(f"  new     {r}")
    for r in sorted(old_files - new_files):
        print(f"  removed {r}")
    print("\nRESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
