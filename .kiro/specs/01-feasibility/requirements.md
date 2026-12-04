# M0 requirements
G1: WHEN installing on actual target, system SHALL pin exact working package and Python version and record import output.
G2: WHEN process A writes and closes a persistent store, process B SHALL reopen and return identical expected IDs/counts.
G3: WHEN querying a hand-checked two-procedure graph, Relate SHALL return correct multi-hop closure and explanation path, excluding unrelated component.
G4: WHEN comparing contract reads to closure, system SHALL identify unchecked property using real scoped Relate queries (Python set difference permitted, documented).
G5: WHEN querying successful history for exact procedure version, Relate SHALL aggregate correct distinct counts and numeric min/max; categorical seen sets correct; exclude failed and other-version rows.
G6: WHEN current value is unfamiliar, exploratory check SHALL warn; removing history SHALL change result to insufficient, never familiar.
G7: WHEN sandbox evaluates hand-checked 65+45>100 case, independent oracle SHALL report overload while original contract is valid; safe 150 W case succeeds.
G8: WHEN timebox ends, report SHALL contain commands, outputs, limitations and actual status for every gate. Four hours maximum. All gates required for pass; owner decides next milestone.
