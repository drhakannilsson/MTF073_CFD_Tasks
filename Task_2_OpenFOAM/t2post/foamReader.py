"""
foamReader.py - read OpenFOAM ascii results of a Task 2 run and arrange them
as structured node arrays with the same layout as in the course Python code:

    nI = nx + 2, nJ = ny + 2 nodes: index 0 and nI-1 (nJ-1) are the boundary
    nodes (face centres), the others are the cell centres. Corner nodes are
    only for plotting (average of the two neighbouring boundary nodes).
"""
import glob
import json
import os
import re

import numpy as np

_NUM = r'[-+0-9.eE]+'
WALLS = ('south', 'east', 'north', 'west')
NORMALS = {'west': (-1, 0), 'east': (1, 0), 'south': (0, -1), 'north': (0, 1)}


def _parse_values(txt, pos):
    """Parse 'uniform X' or 'nonuniform List<T> N ( ... )' starting at pos.
    Returns (values, is_uniform)."""
    m = re.compile(r'\s*uniform\s+(\([^)]*\)|' + _NUM + ')').match(txt, pos)
    if m:
        v = m.group(1)
        if v.startswith('('):
            return np.array(v[1:-1].split(), dtype=float), True
        return float(v), True
    m = re.compile(r'\s*nonuniform\s+List<(\w+)>\s*(\d+)\s*\(').match(txt, pos)
    if not m:
        m0 = re.compile(r'\s*nonuniform\s+List<(\w+)>\s*0\s*\(\s*\)').match(txt, pos)
        if m0:
            return np.array([]), False
        raise ValueError(f"cannot parse field values at: {txt[pos:pos+80]!r}")
    kind, n = m.group(1), int(m.group(2))
    start = m.end()
    if kind == 'scalar':
        end = txt.index(')', start)
        vals = np.array(txt[start:end].split(), dtype=float)
    else:
        depth, i = 1, start
        while depth:
            c = txt[i]
            depth += (c == '(') - (c == ')')
            i += 1
        vals = np.array(re.findall(_NUM, txt[start:i - 1]), dtype=float).reshape(n, -1)
    if len(vals) != n:
        raise ValueError(f"expected {n} values, got {len(vals)}")
    return vals, False


def read_field(path, patches):
    """Read an ascii volField. Returns (internal, {patch: values or None})."""
    with open(path) as f:
        txt = f.read()
    m = re.search(r'\binternalField\b', txt)
    internal, _ = _parse_values(txt, m.end())
    bstart = txt.index('boundaryField', m.end())
    boundary = {}
    for p in patches:
        mp = re.compile(r'\n\s*' + re.escape(p) + r'\s*\n\s*\{').search(txt, bstart)
        if not mp:
            boundary[p] = None
            continue
        nxt = re.compile(r'\n    \w+\s*\n    \{').search(txt, mp.end())
        end = nxt.start() if nxt else len(txt)
        mv = re.compile(r'\n\s*value\s+').search(txt, mp.end(), end)
        if mv:
            boundary[p] = _parse_values(txt, mv.end() - 1)[0]
        else:
            # fixedGradient does not write its values: keep the gradient
            mg = re.compile(r'\n\s*gradient\s+').search(txt, mp.end(), end)
            boundary[p] = ('gradient', _parse_values(txt, mg.end() - 1)[0]) if mg else None
    return internal, boundary


def times(run_dir):
    """Sorted (value, name) of the time directories with results (> 0)."""
    out = []
    for d in os.listdir(run_dir):
        try:
            t = float(d)
        except ValueError:
            continue
        if t > 0 and os.path.isfile(os.path.join(run_dir, d, 'T')):
            out.append((t, d))
    return sorted(out)


def _read_table(path):
    """Columns of a whitespace-separated table with a '# name name ...' header."""
    names, rows, header = None, [], {}
    with open(path) as f:
        for line in f:
            if line.startswith('#'):
                s = line[1:].split()
                if s and s[0] in ('time', 'Time'):
                    names = s
                elif len(s) >= 3 and s[1] == '=':
                    header[s[0]] = s[2]
                continue
            if line.strip():
                rows.append(line.split())
    return names, rows, header


class RunData:
    """All data of one run, as node arrays and convergence histories."""

    def __init__(self, run_dir):
        self.run_dir = run_dir
        with open(os.path.join(run_dir, 't2foam.json')) as f:
            self.info = json.load(f)
        self.case = self.info['case']
        self.sim = self.info['sim']
        self.mesh = self.info['mesh']
        self.steady = self.info['steady']
        self.patches = self.info['patches']
        self.pointX1 = np.array(self.info['pointX'])
        self.pointY1 = np.array(self.info['pointY'])
        tl = times(run_dir)
        if not tl:
            raise RuntimeError(f"{run_dir}: no results found")
        self.time = tl[-1][1]
        self._read_fields()
        self._read_histories()

    # ---------------------------------------------------------------- fields
    def _read_fields(self):
        x, y = self.pointX1, self.pointY1
        nx, ny = len(x) - 1, len(y) - 1
        self.nI, self.nJ = nI, nJ = nx + 2, ny + 2
        self.L, self.H = x[-1], y[-1]
        tdir = os.path.join(self.run_dir, self.time)

        xn = np.concatenate(([x[0]], 0.5 * (x[1:] + x[:-1]), [x[-1]]))
        yn = np.concatenate(([y[0]], 0.5 * (y[1:] + y[:-1]), [y[-1]]))
        self.nodeX, self.nodeY = np.meshgrid(xn, yn, indexing='ij')
        self.pointX, self.pointY = np.meshgrid(x, y, indexing='ij')

        C, Cb = read_field(os.path.join(tdir, 'C'), self.patches)
        C = np.atleast_2d(C)
        ci = np.searchsorted(x, C[:, 0])
        cj = np.searchsorted(y, C[:, 1])
        self._cell_ij = (ci, cj)

        # boundary face -> node index and side, from the face centre position
        tol = 1e-9 * max(self.L, self.H)
        self._face_ij, self._face_side = {}, {}
        for p in self.patches:
            fc = np.atleast_2d(Cb[p])
            i = np.searchsorted(x, fc[:, 0])
            j = np.searchsorted(y, fc[:, 1])
            side = np.empty(len(fc), dtype=object)
            for k, (fx, fy) in enumerate(fc[:, :2]):
                if abs(fx - x[0]) < tol:
                    i[k], side[k] = 0, 'west'
                elif abs(fx - x[-1]) < tol:
                    i[k], side[k] = nI - 1, 'east'
                elif abs(fy - y[0]) < tol:
                    j[k], side[k] = 0, 'south'
                else:
                    j[k], side[k] = nJ - 1, 'north'
            self._face_ij[p] = (i, j)
            self._face_side[p] = side

        self.T = self._scalar_nodes(os.path.join(tdir, 'T'))
        sc = os.path.join(tdir, 'scarborough')
        self.scarborough = None
        if os.path.isfile(sc):
            internal, _ = read_field(sc, self.patches)
            self.scarborough = np.full((nI, nJ), np.nan)
            self.scarborough[ci, cj] = internal

        # Velocity in the nodes
        Ui, Ub = read_field(os.path.join(tdir, 'U'), self.patches)
        self.u = np.zeros((nI, nJ))
        self.v = np.zeros((nI, nJ))
        self.u[ci, cj], self.v[ci, cj] = Ui[:, 0], Ui[:, 1]
        for p in self.patches:
            i, j = self._face_ij[p]
            vals = np.broadcast_to(np.atleast_2d(Ub[p]), (len(i), 3))
            self.u[i, j], self.v[i, j] = vals[:, 0], vals[:, 1]

        # Heat flux vectors in the cells
        qi, _ = read_field(os.path.join(tdir, 'q'), self.patches)
        self.qX = np.full((nI, nJ), np.nan)
        self.qY = np.full((nI, nJ), np.nan)
        self.qX[ci, cj] = qi[:, 0]
        self.qY[ci, cj] = qi[:, 1]

        # Wall-normal heat flux out of the domain at the wall faces, as vectors
        _, qwb = read_field(os.path.join(tdir, 'qWall'), self.patches)
        self.qWallX = np.full((nI, nJ), np.nan)
        self.qWallY = np.full((nI, nJ), np.nan)
        for p in self.patches:
            if p not in WALLS:
                continue
            i, j = self._face_ij[p]
            vals = np.broadcast_to(np.asarray(qwb[p], dtype=float), i.shape)
            nxv, nyv = NORMALS[p]
            self.qWallX[i, j] = vals * nxv
            self.qWallY[i, j] = vals * nyv

    def _scalar_nodes(self, path):
        nI, nJ = self.nI, self.nJ
        internal, boundary = read_field(path, self.patches)
        a = np.full((nI, nJ), np.nan)
        ci, cj = self._cell_ij
        a[ci, cj] = internal
        for p in self.patches:
            i, j = self._face_ij[p]
            ii, jj = np.clip(i, 1, nI - 2), np.clip(j, 1, nJ - 2)
            if boundary[p] is None:
                # zeroGradient: boundary value = value in the adjacent cell
                a[i, j] = a[ii, jj]
            elif isinstance(boundary[p], tuple):
                # fixedGradient: T_b = T_P + gradient*(distance cell centre - face)
                dist = (np.abs(self.nodeX[i, j] - self.nodeX[ii, jj])
                        + np.abs(self.nodeY[i, j] - self.nodeY[ii, jj]))
                a[i, j] = a[ii, jj] + boundary[p][1] * dist
            else:
                a[i, j] = boundary[p]
        for i, j, i1, j1 in ((0, 0, 1, 0), (nI-1, 0, nI-2, 0), (0, nJ-1, 1, nJ-1),
                             (nI-1, nJ-1, nI-2, nJ-1)):
            jn = 1 if j == 0 else nJ - 2
            a[i, j] = 0.5 * (a[i1, j1] + a[i, jn])
        return a

    def interpolate(self, px, py):
        """Bilinear interpolation of T between the nodes."""
        xs, ys = self.nodeX[:, 0], self.nodeY[0, :]
        i = int(np.clip(np.searchsorted(xs, px), 1, len(xs) - 1))
        j = int(np.clip(np.searchsorted(ys, py), 1, len(ys) - 1))
        wx = (px - xs[i - 1]) / (xs[i] - xs[i - 1])
        wy = (py - ys[j - 1]) / (ys[j] - ys[j - 1])
        T = self.T
        return float((1 - wx) * (1 - wy) * T[i - 1, j - 1] + wx * (1 - wy) * T[i, j - 1]
                     + (1 - wx) * wy * T[i - 1, j] + wx * wy * T[i, j])

    def profiles(self):
        """T along the horizontal (y = H/2) and vertical (x = L/2) centrelines."""
        xs, ys = self.nodeX[:, 0], self.nodeY[0, :]

        def interp_y(yv):
            j = np.clip(np.searchsorted(ys, yv), 1, len(ys) - 1)
            w = (yv - ys[j - 1]) / (ys[j] - ys[j - 1])
            return (1 - w) * self.T[:, j - 1] + w * self.T[:, j]

        def interp_x(xv):
            i = np.clip(np.searchsorted(xs, xv), 1, len(xs) - 1)
            w = (xv - xs[i - 1]) / (xs[i] - xs[i - 1])
            return (1 - w) * self.T[i - 1, :] + w * self.T[i, :]

        return {'x': xs, 'T_yMid': interp_y(0.5 * self.H),
                'y': ys, 'T_xMid': interp_x(0.5 * self.L)}

    # ------------------------------------------------------------- histories
    def _read_histories(self):
        pp = os.path.join(self.run_dir, 'postProcessing')
        names, rows, header = _read_table(os.path.join(pp, 'courseResiduals.dat'))
        d = np.array(rows, dtype=float).reshape(-1, len(names))
        self.F = float(header.get('F', 'nan'))
        self.hist = {n: d[:, k] for k, n in enumerate(names)}
        self.heat_names = [n[2:] for n in names if n.startswith('Q_') and n != 'Q_sum']

        # Probes (interpolated by OpenFOAM, cellPoint)
        pf = sorted(glob.glob(os.path.join(pp, 'probes', '*', 'T')))
        self.probe_points, self.probe_hist = [], None
        if pf:
            with open(pf[0]) as f:
                for line in f:
                    m = re.match(r'#\s*Probe\s+\d+\s+\((' + _NUM + r')\s+(' + _NUM + r')\s+', line)
                    if m:
                        self.probe_points.append((float(m.group(1)), float(m.group(2))))
            self.probe_hist = np.loadtxt(pf[0], comments='#', ndmin=2)

        # Linear solver: initial and final residual, and number of iterations
        sf = sorted(glob.glob(os.path.join(pp, 'solverInfo', '*', 'solverInfo.dat')))
        self.solver = None
        if sf:
            rows = []
            with open(sf[0]) as f:
                for line in f:
                    s = line.split()
                    if line.startswith('#') or len(s) < 5:
                        continue
                    rows.append((float(s[0]), float(s[2]), float(s[3]), float(s[4])))
            if rows:
                a = np.array(rows)
                self.solver = {'time': a[:, 0], 'initial': a[:, 1], 'final': a[:, 2],
                               'iters': a[:, 3]}

        # Log file information
        self.foam_version, self.status = '', 'unknown'
        self.block_residuals = np.array([])
        self.execution_time = float('nan')
        log = os.path.join(self.run_dir, 'log.scalarTransportFoam')
        if os.path.isfile(log):
            with open(log, errors='replace') as f:
                txt = f.read()
            m = re.search(r'^Build\s*:\s*(.*)$', txt, re.M)
            if m:
                self.foam_version = m.group(1).strip()
            m = re.search(r'version=(v\d+)', self.foam_version)
            if m:
                self.foam_version = m.group(1)
            if 'courseResiduals: diverged' in txt:
                self.status = 'diverged'
            elif not self.steady:
                self.status = 'finished' if re.search(r'^End\s*$', txt, re.M) else 'failed'
            elif 'courseResiduals: converged' in txt:
                self.status = 'converged'
            else:
                self.status = 'not converged'
            # Unsteady, course settings ("log 2"): residual after each block of
            # sweeps, i.e. after each iteration of the course code
            self.block_residuals = np.array(
                [float(v) for n, v in re.findall(
                    r'smoothSolver:\s+Iteration (\d+) residual = (' + _NUM + ')', txt)
                 if int(n) > 0])
            m = re.findall(r'ExecutionTime = ([0-9.eE+-]+) s', txt)
            self.execution_time = float(m[-1]) if m else float('nan')

    # --------------------------------------------------------------- summary
    def summary(self):
        h = self.hist
        last = {k: float(v[-1]) for k, v in h.items()}
        s = {
            'case': self.case, 'sim': self.sim, 'mesh': self.mesh, 'steady': self.steady,
            'deltaT': self.info['deltaT'], 'endTime': self.info['endTime'],
            'scheme': self.info['scheme'], 'settings': self.info['settings'],
            'resTol': self.info['resTol'], 'nLinSolIter': self.info['nLinSolIter'],
            'openfoam': self.foam_version, 'status': self.status,
            'iterations': len(h['time']), 'time': last['time'], 'epsilon': last['epsilon'],
            'F': self.F, 'wallTime': last.get('wallTime', float('nan')),
            'linearSolverIterations': (int(self.solver['iters'].sum())
                                       if self.solver is not None else None),
            'heatRates': {n: last['Q_' + n] for n in self.heat_names},
            'heatRateSum': last['Q_sum'],
            'Tmin': float(np.nanmin(self.T)), 'Tmax': float(np.nanmax(self.T)),
            'scarborough': ([float(np.nanmin(self.scarborough)), float(np.nanmax(self.scarborough))]
                            if self.scarborough is not None else None),
            'meshInfo': self.info['meshInfo'],
            'probes': [],
        }
        for k, (px, py) in enumerate(self.probe_points):
            s['probes'].append({'point': [px, py], 'T': float(self.probe_hist[-1, k + 1]),
                                'T_bilinear': self.interpolate(px, py)})
        return s
