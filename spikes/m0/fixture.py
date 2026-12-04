"""M0 hand-checkable fixture. Pure Python data, no Relate import.

HAND holds expected values written out by hand (NOT computed from the data
below), so the checks compare Relate output against an independent source.
"""

# ---- structure ---------------------------------------------------------
COMPONENTS = {
    "cooling_a": [("cooling_a.availability", "categorical", None),
                  ("cooling_a.maintenance", "categorical", None),
                  ("cooling_a.permission", "categorical", None),
                  ("cooling_a.mode", "categorical", None)],
    "psu_shared": [("psu_shared.load_w", "numeric", "W"),
                   ("psu_shared.capacity_w", "numeric", "W")],
    "grid_feed": [("grid_feed.state", "categorical", None)],
    "pump_b": [("pump_b.speed", "numeric", "rpm")],
    "aux_b": [("aux_b.temp", "numeric", "C")],
    "unrelated_x": [("unrelated_x.value", "numeric", "u")],
}
DEPENDS_ON = [("cooling_a", "psu_shared"), ("psu_shared", "grid_feed"),
              ("pump_b", "psu_shared"), ("pump_b", "aux_b")]
PROCEDURES = [  # id, procedure_id, version, actuated components
    ("A@v1", "A", "v1", ["cooling_a"]),
    ("A@v2", "A", "v2", ["cooling_a"]),
    ("B@v1", "B", "v1", ["pump_b"]),
]
# contract id, procedure version, version, property reads
CONTRACTS = [
    ("CA-1", "A@v1", 1, ["cooling_a.availability", "cooling_a.maintenance", "cooling_a.permission"]),
    ("CB-1", "B@v1", 1, ["pump_b.speed"]),
]

PROP_META = {pid: (typ, unit) for comp in COMPONENTS.values() for pid, typ, unit in comp}


def _obs(prop, value, t, state_version="s1"):
    typ, unit = PROP_META[prop]
    return {"prop": prop, "value": value, "type": typ, "unit": unit,
            "observed_at": t, "state_version": state_version}


def _a_obs(i, load, mode, avail, t):
    return [_obs("psu_shared.load_w", load, t), _obs("psu_shared.capacity_w", 100.0, t),
            _obs("cooling_a.availability", avail, t), _obs("cooling_a.maintenance", "none", t),
            _obs("cooling_a.permission", "granted", t), _obs("cooling_a.mode", mode, t),
            _obs("grid_feed.state", "stable", t)]


def build_executions():
    ex = []
    loads = [15.0 + 2 * i for i in range(19)] + [55.0]          # 15,17,...,51,55
    for i, load in enumerate(loads, start=1):
        t = 1000 + 100 * i
        obs = _a_obs(i, load, "eco" if i % 2 else "normal",
                     "degraded" if i % 5 == 0 else "available", t - 5)
        if i == 5:  # duplicate observation of same property in same execution
            obs.append(dict(_obs("psu_shared.load_w", load, t - 4)))
        ex.append({"id": f"A1-e{i:03d}", "pv": "A@v1", "outcome": "success", "started_at": t, "obs": obs})
    # failed v1 execution at 90 W with unseen categorical values: must be excluded
    ex.append({"id": "A1-fail", "pv": "A@v1", "outcome": "failure", "started_at": 5000,
               "obs": _a_obs(0, 90.0, "overdrive", "unavailable", 4995)})
    # successful v1 execution whose load value is missing (null): must not count
    ex.append({"id": "A1-nullload", "pv": "A@v1", "outcome": "success", "started_at": 5100,
               "obs": [_obs("psu_shared.load_w", None, 5095)]})
    # other-version success at 95 W with unseen mode 'boost': must be excluded
    ex.append({"id": "A2-e001", "pv": "A@v2", "outcome": "success", "started_at": 6000,
               "obs": _a_obs(0, 95.0, "boost", "available", 5995)})
    # procedure B shares the PSU; its 70 W history must never leak into A@v1
    for j in range(1, 6):
        t = 7000 + 100 * j
        ex.append({"id": f"B1-e{j:03d}", "pv": "B@v1", "outcome": "success", "started_at": t,
                   "obs": [_obs("psu_shared.load_w", 70.0, t - 5), _obs("pump_b.speed", 1200.0 + j, t - 5)]})
    return ex


# ---- hand-computed expectations ---------------------------------------
HAND = {
    "counts": {"ProcedureVersion": 3, "Component": 6, "Property": 10, "Execution": 28,
               "Observation": 20 * 7 + 1 + 7 + 1 + 7 + 5 * 2,  # =166
               "ContractVersion": 2, "Predicate": 4},
    "closure_A_v1": {
        "cooling_a.availability", "cooling_a.maintenance", "cooling_a.permission", "cooling_a.mode",
        "psu_shared.load_w", "psu_shared.capacity_w", "grid_feed.state"},
    "closure_B_v1": {"pump_b.speed", "aux_b.temp", "psu_shared.load_w", "psu_shared.capacity_w",
                     "grid_feed.state"},
    "excluded_from_A_v1": {"pump_b.speed", "aux_b.temp", "unrelated_x.value"},
    "paths_A_v1": {
        "psu_shared.load_w": ["A@v1", "cooling_a", "psu_shared", "psu_shared.load_w"],
        "grid_feed.state": ["A@v1", "cooling_a", "psu_shared", "grid_feed", "grid_feed.state"],
        "cooling_a.mode": ["A@v1", "cooling_a", "cooling_a.mode"],
    },
    "unread_A_v1": {"cooling_a.mode", "psu_shared.load_w", "psu_shared.capacity_w", "grid_feed.state"},
    "unread_B_v1": {"aux_b.temp", "psu_shared.load_w", "psu_shared.capacity_w", "grid_feed.state"},
    # per property for A@v1, successful, exact version, non-null
    "history_A_v1": {
        "psu_shared.load_w": {"n": 20, "min": 15.0, "max": 55.0},
        "psu_shared.capacity_w": {"n": 20, "min": 100.0, "max": 100.0},
        "cooling_a.availability": {"n": 20, "seen": ["available", "degraded"]},
        "cooling_a.maintenance": {"n": 20, "seen": ["none"]},
        "cooling_a.permission": {"n": 20, "seen": ["granted"]},
        "cooling_a.mode": {"n": 20, "seen": ["eco", "normal"]},
        "grid_feed.state": {"n": 20, "seen": ["stable"]},
    },
}
