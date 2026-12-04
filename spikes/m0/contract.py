"""Spike contract evaluator: typed conjunctive equality predicates over declared reads only."""


def evaluate(predicates, observed):
    """predicates: list of (property, expected). observed: property -> value or None.
    Any known-false predicate -> INVALID; else any unknown -> UNKNOWN; else VALID."""
    states = []
    for prop, expected in predicates:
        v = observed.get(prop)
        states.append("UNKNOWN" if v is None else ("TRUE" if v == expected else "FALSE"))
    if "FALSE" in states:
        return "INVALID"
    return "UNKNOWN" if "UNKNOWN" in states else "VALID"


CONTRACT_A1 = [("cooling_a.availability", "available"), ("cooling_a.maintenance", "none"),
               ("cooling_a.permission", "granted")]
