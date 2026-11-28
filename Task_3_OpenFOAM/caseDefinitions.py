"""
caseDefinitions.py - the cases of MTF073 Task 3 (see Task_3_description.pdf).

Task 3 computes the velocity and pressure fields that are used in Task 2.
Cases 1-5, 6-10, 11-20 and 21-25 have the same flow (they differ only in
the temperature boundary conditions of Task 2), so only cases 1, 6, 11 and
21 are computed. Any other case number is mapped to its flow.

Each case is a dict with:
  rho, mu     fluid properties
  inlet       (side, smin, smax, velocity): the inlet is the part of the side
              where smin < s < smax, with s = y on west/east and s = x on
              south/north, and the velocity is the inlet velocity vector
  outlets     list of (side, smin, smax), with fixed pressure p = 0
The inlets and outlets are set by their positions (Fig. 1 of the Task 2
description), not from the reference velocity.
"""

CASES = {
    1: dict(rho=1.0, mu=0.002, inlet=('west', 1.85, 2.0, (1, 0)),
            outlets=[('east', 0.0, 0.15)], letters=('A', 'C')),
    6: dict(rho=1.0, mu=0.001, inlet=('west', 1.85, 2.0, (1, 0)),
            outlets=[('west', 0.0, 0.15)], letters=('A', 'B')),
    11: dict(rho=1.0, mu=0.003, inlet=('north', 1.4, 1.6, (0, -1)),
             outlets=[('west', 0.0, 0.15), ('east', 0.0, 0.15)], letters=('D', 'B and C')),
    21: dict(rho=1.0, mu=0.003, inlet=('north', 1.4, 1.6, (0, -1)),
             outlets=[('east', 0.0, 0.15)], letters=('D', 'C')),
}
GROUPS = {1: range(1, 6), 6: range(6, 11), 11: range(11, 21), 21: range(21, 26)}
for n, c in CASES.items():
    c['id'] = n
    c['same'] = list(GROUPS[n])


def flow_case(n):
    """The computed case (1, 6, 11 or 21) with the same flow as case n."""
    for m, r in GROUPS.items():
        if n in r:
            return m
    raise KeyError(f"Case {n} does not exist (valid: 1-25)")


def get_case(n):
    return CASES[flow_case(n)]


def describe(c):
    """Human-readable description of a case, as a list of (label, text)."""
    side, a, b, (ux, uy) = c['inlet']
    s = 'y' if side in ('west', 'east') else 'x'
    rows = [('Same flow as cases', f"{c['same'][0]}-{c['same'][-1]}"),
            ('Fluid properties', f"rho = {c['rho']:g}, mu = {c['mu']:g}, "
                                 f"nu = mu/rho = {c['mu']/c['rho']:g}"),
            ('Inlet ' + c['letters'][0], f"{side}, {a:g} < {s} < {b:g}, U = ({ux:g}, {uy:g})")]
    for side, a, b in c['outlets']:
        s = 'y' if side in ('west', 'east') else 'x'
        rows.append(('Outlet', f"{side}, {a:g} < {s} < {b:g}, p = 0"))
    rows.append(('Walls', 'no slip'))
    return rows
