"""G5: scoped history aggregation in Relate vs hand-computed values (store seeded by a separate process in G2)."""
import json, sys
from pathlib import Path

import fixture as fx
from repo import Repo

ROOT = Path(__file__).resolve().parents[2]
r = Repo(str(ROOT / "results" / "m0" / "stores" / "g2_dir"), read_only=True)
res, ok = {}, True


def check(name, cond, detail):
    global ok
    ok &= bool(cond); res[name] = {"pass": bool(cond), **detail}
    print(("PASS " if cond else "FAIL ") + name, json.dumps(detail, sort_keys=True))


pids = sorted(fx.HAND["history_A_v1"])
st = r.history_stats("A@v1", pids)
for pid, want in fx.HAND["history_A_v1"].items():
    rows = st.get(pid, [])
    row = rows[0] if len(rows) == 1 else None
    good = row is not None and row["n_exec"] == want["n"]
    if "min" in want:
        good = good and row["min"] == want["min"] and row["max"] == want["max"]
    if "seen" in want:
        good = good and row["seen"] == want["seen"]
    check(f"G5.A@v1[{pid}]", good, {"got": {k: row[k] for k in ("n_exec", "n_obs", "min", "max", "seen")} if row else None, "want": want})

load = st["psu_shared.load_w"][0]
check("G5.duplicate_observation_does_not_inflate_count", load["n_obs"] == 21 and load["n_exec"] == 20,
      {"n_obs": load["n_obs"], "n_exec": load["n_exec"]})
ev = set(load["evidence"])
bad = {"A1-fail", "A1-nullload", "A2-e001"} | {f"B1-e{j:03d}" for j in range(1, 6)}
check("G5.failed_nullvalue_otherversion_othersprocedure_excluded", not (ev & bad), {"leaked": sorted(ev & bad), "evidence_count": len(ev)})
check("G5.max_not_90_or_95_or_70", load["max"] == 55.0, {"max": load["max"]})
mode = st["cooling_a.mode"][0]
check("G5.categorical_excludes_overdrive_and_boost", "overdrive" not in mode["seen"] and "boost" not in mode["seen"], {"seen": mode["seen"]})

st2 = r.history_stats("A@v2", pids)
check("G5.other_version_has_own_history_only",
      st2["psu_shared.load_w"][0]["n_exec"] == 1 and st2["psu_shared.load_w"][0]["max"] == 95.0 and st2["cooling_a.mode"][0]["seen"] == ["boost"],
      {"load": st2["psu_shared.load_w"][0], "mode_seen": st2["cooling_a.mode"][0]["seen"]})
stb = r.history_stats("B@v1", ["psu_shared.load_w"])
check("G5.shared_property_scoped_per_procedure", stb["psu_shared.load_w"][0]["n_exec"] == 5 and stb["psu_shared.load_w"][0]["min"] == 70.0,
      {"B": stb["psu_shared.load_w"][0]})
check("G5.unknown_version_empty", r.history_stats("A@v3", pids) == {}, {})
r.close()
(ROOT / "results" / "m0" / "g5_result.json").write_text(json.dumps(res, indent=2))
print("G5", "OK" if ok else "FAIL"); sys.exit(0 if ok else 1)
