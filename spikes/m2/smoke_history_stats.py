"""Task 4.1 smoke: history_stats on t4101 procedure_1 vs hand computation from JSON."""
import json, tempfile, os, math
from collections import defaultdict
from opsmem.repository.store import OpsMemRepository
from opsmem.repository import loader

d = "fixtures/m1_demo/t4101/"
topo = loader.read_topology_view(d + "topology_view_1.json")
pv = [t.version for t in topo.procedure_targets if t.procedure_id == "t4101-procedure_1"][0]
with tempfile.TemporaryDirectory() as tmp:
    with OpsMemRepository(os.path.join(tmp, "s")) as repo:
        repo.load_topology_view(d + "topology_view_1.json")
        repo.load_history(d + "history_procedure_1.json")
        ids = [e.property_id for e in repo.closure(pv)]
        st = repo.history_stats(pv, ids)
# hand computation
raw = json.load(open(d + "history_procedure_1.json"))
hand = defaultdict(lambda: defaultdict(list)); excl = defaultdict(int)
for ex in raw["executions"]:
    if ex["outcome"] != "SUCCESS": continue
    by = defaultdict(set)
    for o in ex["observations"]:
        if o["value"] is not None and o["property_id"] in ids:
            by[(o["property_id"], o["type"], o["unit"])].add(json.dumps(o["value"]))
    byp = defaultdict(set)
    for (p, t, u), vs in by.items(): byp[p] |= vs
    for (p, t, u), vs in by.items():
        if len(byp[p]) > 1: continue
        hand[p][(t, u)].append(json.loads(next(iter(vs))))
    for p, vs in byp.items():
        if len(vs) > 1: excl[p] += 1
print("pv", pv, "closure props", len(ids))
ok = True
for p in ids:
    gs = st.groups.get(p, [])
    for g in gs:
        h = hand[p][(g.type, g.unit)]
        num = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in h)
        exp = (len(h), min(h) if num else None, max(h) if num else None)
        got = (g.n_exec, g.vmin, g.vmax)
        match = exp == got
        ok &= match
        print(p, g.type, g.unit, "n=", g.n_exec, "min/max", g.vmin, g.vmax, "seen", len(g.seen), "hand", exp, "OK" if match else "MISMATCH")
    ok &= set(hand[p]) == {(g.type, g.unit) for g in gs}
ok &= dict(excl) == st.excluded_conflicts
print("excluded", st.excluded_conflicts, "hand", dict(excl))
print("ALL MATCH" if ok else "MISMATCH")

