"""Independent synthetic oracle for the M0 sandbox. Imports nothing from repo/detect/contract and never
sees contract or detector outputs. It applies the physics rule directly to the sandbox state."""


def simulate(state: dict) -> dict:
    """state: {psu_load_w, psu_capacity_w, procedure_draw_w}. Returns outcome label and the numbers behind it."""
    total = state["psu_load_w"] + state["procedure_draw_w"]
    overload = total > state["psu_capacity_w"]
    return {"outcome": "OVERLOAD" if overload else "SUCCESS", "total_draw_w": total,
            "capacity_w": state["psu_capacity_w"]}
