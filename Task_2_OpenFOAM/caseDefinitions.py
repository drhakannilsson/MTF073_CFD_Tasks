"""
caseDefinitions.py - the 25 cases of MTF073 Task 2 (see Task_2_description.pdf).

Each case is a dict with:
  rho, k, cp    fluid properties
  T_in          inlet temperature
  inlet, outlet positions of the inlet and outlet(s) (Fig. 1 of the task description)
  bc            dict wall -> boundary condition, for the walls that do not have
                dT/dn = 0:
                  ('T', value)                    T = value
                  ('T', value, 'upper'|'lower')   T = value for y/H >= 0.5 (upper)
                                                  or y/H <= 0.5 (lower), dT/dn = 0
                                                  on the rest of the wall
                  ('q', value)                    heat flux q_in = value [W/m2] into
                                                  the domain
  probes        monitoring points, as fractions of L and H

Walls and OpenFOAM patches (the inlet and outlet faces are in the patches
'inlet' and 'outlet'):
  south (y = 0), east (x = L), north (y = H), west (x = 0)
L and H are given by the mesh.
"""

WALLS = ('south', 'east', 'north', 'west')
WALL_TEXT = {'south': 'y = 0', 'east': 'x = L', 'north': 'y = H', 'west': 'x = 0'}

# Monitoring points (fractions of L and H), as in the course code
PROBES = [(0.1, 0.1), (0.9, 0.1), (0.1, 0.9), (0.9, 0.9)]

_GROUPS = {
    # cases: (T_in, cp, inlet, outlet)
    (1, 5): (20.0, 500.0, 'A', 'C'),
    (6, 10): (20.0, 500.0, 'A', 'B'),
    (11, 20): (10.0, 200.0, 'D', 'B and C'),
    (21, 25): (10.0, 200.0, 'D', 'C'),
}

_BC = {
    1: {'north': ('T', 10)},
    2: {'north': ('q', 100)},
    3: {'east': ('T', 10)},
    4: {'east': ('T', 50)},
    5: {'south': ('q', 100)},
    6: {'west': ('T', 10)},
    7: {'west': ('T', 5)},
    8: {'west': ('q', 100)},
    9: {'west': ('T', 10, 'upper')},
    10: {'west': ('T', 10, 'lower')},
    11: {'west': ('T', 20), 'east': ('T', 20), 'south': ('T', 0)},
    12: {'west': ('T', 0), 'east': ('T', 20), 'south': ('T', 0)},
    13: {'east': ('T', 20), 'south': ('T', 10)},
    14: {'west': ('T', 20), 'east': ('T', 20)},
    15: {'south': ('q', 100)},
    16: {'west': ('T', 20), 'east': ('T', 0), 'south': ('T', 20)},
    17: {'east': ('T', 40), 'south': ('T', 20)},
    18: {'west': ('T', 20), 'east': ('q', -100), 'south': ('T', 30)},
    19: {'west': ('T', 70), 'east': ('T', 0), 'south': ('T', 30)},
    20: {'west': ('T', 40), 'south': ('q', 50)},
    21: {'west': ('T', 20), 'south': ('T', 10)},
    22: {'west': ('T', 20), 'east': ('T', 30), 'south': ('T', 10)},
    23: {'west': ('T', 20), 'east': ('T', 0), 'south': ('T', 10)},
    24: {'east': ('T', 30), 'south': ('T', 30)},
    25: {'west': ('T', 10), 'east': ('q', 150), 'south': ('T', 40)},
}

CASES = {}
for (a, b), (T_in, cp, inlet, outlet) in _GROUPS.items():
    for n in range(a, b + 1):
        CASES[n] = dict(id=n, rho=1.0, k=1.0, cp=cp, T_in=T_in, inlet=inlet,
                        outlet=outlet, bc=_BC[n], probes=PROBES)


def get_case(n):
    if n not in CASES:
        raise KeyError(f"Case {n} does not exist (valid: 1-25)")
    return CASES[n]


def bc_text(bc):
    if bc is None:
        return 'dT/dn = 0'
    if bc[0] == 'q':
        return f'q_in = {bc[1]:g} W/m2'
    if len(bc) == 3:
        part = 'y/H >= 0.5' if bc[2] == 'upper' else 'y/H <= 0.5'
        return f'T = {bc[1]:g} for {part}, dT/dn = 0 elsewhere'
    return f'T = {bc[1]:g}'


def describe(c):
    """Human-readable description of a case, as a list of (label, text)."""
    rows = [('Fluid properties', f"rho = {c['rho']:g}, k = {c['k']:g}, cp = {c['cp']:g}"),
            ('Inlet', f"{c['inlet']}, T = {c['T_in']:g}"),
            ('Outlet', f"{c['outlet']}, dT/dn = 0")]
    for w in WALLS:
        rows.append((f"Wall {w} ({WALL_TEXT[w]})", bc_text(c['bc'].get(w))))
    return rows
