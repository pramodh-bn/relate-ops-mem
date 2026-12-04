"""G2: process A seeds + closes; process B (separate interpreter) reopens and returns IDs/counts.

Extra probes (documented as extras, not required by G2): crash without close(), and
concurrent access while a writer holds the store.
Usage: python g2_persist.py            (orchestrator)
       python g2_persist.py worker MODE PATH
"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

import fixture as fx
from repo import Repo

ROOT = Path(__file__).resolve().parents[2]
STORES = ROOT / "results" / "m0" / "stores"


def worker(mode, path):
    if mode == "write":
        r = Repo(path); r.seed(); r.close(); print("WROTE")
    elif mode == "write_crash":  # no close(): hard exit after acknowledged writes
        r = Repo(path); r.seed(); sys.stdout.flush(); os._exit(0)
    elif mode == "read":
        r = Repo(path)
        out = {"counts": r.counts(), "ids": {l: r.ids(l) for l in ["ProcedureVersion", "Component", "Property", "Execution"]}}
        r.close(); print(json.dumps(out))
    elif mode == "read_only":
        r = Repo(path, read_only=True); print(json.dumps({"counts": r.counts()})); r.close()
    elif mode == "hold":  # hold the writer open until stdin gets a line
        r = Repo(path); print("READY", flush=True); sys.stdin.readline(); r.close()


def run(mode, path, timeout=120):
    p = subprocess.run([sys.executable, __file__, "worker", mode, str(path)], capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def expected():
    ex = fx.build_executions()
    return {
        "counts": {**{k: v for k, v in fx.HAND["counts"].items()}},
        "ids": {"ProcedureVersion": sorted(p[0] for p in fx.PROCEDURES), "Component": sorted(fx.COMPONENTS),
                "Property": sorted(fx.PROP_META), "Execution": sorted(e["id"] for e in ex)},
    }


def check(label, got_json, want, results):
    got = json.loads(got_json)
    ok_counts = all(got["counts"][k] == v for k, v in want["counts"].items())
    ok_ids = got["ids"] == want["ids"]
    results[label] = {"counts_match": ok_counts, "ids_match": ok_ids, "counts": got["counts"]}
    print(f"[{label}] counts_match={ok_counts} ids_match={ok_ids} counts={got['counts']}")
    return ok_counts and ok_ids


def main():
    shutil.rmtree(STORES, ignore_errors=True); STORES.mkdir(parents=True)
    want = expected(); res = {}; ok = True
    for layout, name in [("directory", "g2_dir"), ("single_file", "g2_file.rl")]:
        path = STORES / name
        rc, out, err = run("write", path); print(f"[{layout}] writer rc={rc} out={out} err={err}")
        ok &= rc == 0
        rc, out, err = run("read", path); print(f"[{layout}] reader rc={rc} err={err}")
        ok &= rc == 0 and check(layout, out, want, res)
    # read-only reopen of single-file after writer exited
    rc, out, err = run("read_only", STORES / "g2_file.rl"); print(f"[read_only .rl] rc={rc} out={out} err={err}")
    res["read_only_after_exit_single_file"] = {"rc": rc, "out": out}
    # crash without close (directory)
    cp = STORES / "g2_crash"
    rc, out, err = run("write_crash", cp); print(f"[crash] writer rc={rc} err={err}")
    rc, out, err = run("read", cp); print(f"[crash] reader rc={rc} err={err}")
    res["crash_no_close_dir"] = {"writer_rc": 0, "reader_rc": rc, **({"match": check("crash", out, want, res)} if rc == 0 else {"err": err})}
    # concurrency: a second process while a writer holds the store
    hp = STORES / "g2_hold"
    holder = subprocess.Popen([sys.executable, __file__, "worker", "hold", str(hp)], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    print("[hold] holder:", holder.stdout.readline().strip())
    rc, out, err = run("write", hp); print(f"[concurrent writer] rc={rc} out={out} err={err.splitlines()[-1][:300] if err else ""}")
    res["second_writer_while_held"] = {"rc": rc, "stderr": err.splitlines()[-1][:300] if err else ""}
    rc, out, err = run("read_only", hp); print(f"[concurrent read-only] rc={rc} out={out[:200]} err={err.splitlines()[-1][:300] if err else ""}")
    res["read_only_while_held_dir"] = {"rc": rc, "stdout": out[:200], "stderr": err.splitlines()[-1][:300] if err else ""}
    holder.stdin.write("\n"); holder.stdin.flush(); holder.wait(timeout=30)
    res["overall_required_ok"] = bool(ok)
    out_path = ROOT / "results" / "m0" / "g2_result.json"
    out_path.write_text(json.dumps(res, indent=2))
    print("G2", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "worker":
        worker(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
