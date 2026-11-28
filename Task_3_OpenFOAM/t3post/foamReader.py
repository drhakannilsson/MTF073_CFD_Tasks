"""
foamReader.py - read OpenFOAM ascii results of a Task 3 run and arrange them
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
        if t > 0 and os.path.isfile(os.path.join(run_dir, d, 'U')):
            out.append((t, d))
    return sorted(out)


def _read_table(path):
    """Columns of a whitespace-separated table with a '# name name ...' header."""
    names, rows, header = None, [], {}
    with open(path) as f:
        for line in f:
            if line.startswith('#'):
                s = line[1:].split()
                if s and s[0] in ('time', 'Time', 'iteration'):
                    names = s
                elif len(s) >= 3 and s[1] == '=':
                    header[s[0]] = s[2]
                continue
            if line.strip():
                rows.append(line.split())
    return names, rows, header


def load_reference_velocity(data_dir, case, mesh):
    """Velocity in the nodes from velocityData.zip (the course code result),
    or None if not available."""
    import io
    import zipfile
    path = os.path.join(data_dir, 'velocityData.zip')
    if not os.path.isfile(path):
        return None
    with zipfile.ZipFile(path) as z:
        for member in z.namelist():
            if member.endswith(f'/Case_{case}_{mesh}.npz') or member == f'Case_{case}_{mesh}.npz':
                d = np.load(io.BytesIO(z.read(member)))
                return np.asarray(d['u'], float), np.asarray(d['v'], float)
    return None


class RunData:
    """All data of one run, as node arrays and convergence histories."""

    def __init__(self, run_dir, data_dir):
        self.run_dir = run_dir
        with open(os.path.join(run_dir, 't3foam.json')) as f:
            self.info = json.load(f)
        self.case = self.info['case']
        self.mesh = self.info['mesh']
        self.patches = self.info['patches']
        self.pointX1 = np.array(self.info['pointX'])
        self.pointY1 = np.array(self.info['pointY'])
        tl = times(run_dir)
        if not tl:
            raise RuntimeError(f"{run_dir}: no results found")
        self.time = tl[-1][1]
        self._read_fields()
        self._read_histories()
        self.ref = load_reference_velocity(data_dir, self.case, self.mesh)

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

        # boundary face -> node index, from the face centre position
        tol = 1e-9 * max(self.L, self.H)
        self._face_ij = {}
        for p in self.patches:
            fc = np.atleast_2d(Cb[p])
            i = np.searchsorted(x, fc[:, 0])
            j = np.searchsorted(y, fc[:, 1])
            for k, (fx, fy) in enumerate(fc[:, :2]):
                if abs(fx - x[0]) < tol:
                    i[k] = 0
                elif abs(fx - x[-1]) < tol:
                    i[k] = nI - 1
                elif abs(fy - y[0]) < tol:
                    j[k] = 0
                else:
                    j[k] = nJ - 1
            self._face_ij[p] = (i, j)

        # Velocity: walls (noSlip) zero, outlets (zeroGradient) = adjacent cell
        Ui, Ub = read_field(os.path.join(tdir, 'U'), self.patches)
        self.u, self.v = (
            self._nodes(Ui[:, k], {p: (None if Ub[p] is None else np.atleast_2d(Ub[p])[:, k])
                                   for p in Ub}, corners='zero', walls_zero=True)
            for k in (0, 1))
        pi, pb = read_field(os.path.join(tdir, 'p'), self.patches)
        self.p = self._nodes(pi, pb)

    def _nodes(self, internal, boundary, corners='average', walls_zero=False):
        nI, nJ = self.nI, self.nJ
        a = np.full((nI, nJ), np.nan)
        ci, cj = self._cell_ij
        a[ci, cj] = internal
        for p in self.patches:
            i, j = self._face_ij[p]
            b = boundary[p]
            if b is None:
                if walls_zero and p in WALLS:           # noSlip (velocity)
                    a[i, j] = 0.0
                else:                                   # zeroGradient
                    a[i, j] = a[np.clip(i, 1, nI - 2), np.clip(j, 1, nJ - 2)]
            elif isinstance(b, tuple):                  # gradient only: not used here
                a[i, j] = a[np.clip(i, 1, nI - 2), np.clip(j, 1, nJ - 2)]
            else:
                a[i, j] = b
        # corners, as in the course code: velocity zero, pressure averaged
        for i, j, i1, j1 in ((0, 0, 1, 0), (nI-1, 0, nI-2, 0), (0, nJ-1, 1, nJ-1),
                             (nI-1, nJ-1, nI-2, nJ-1)):
            jn = 1 if j == 0 else nJ - 2
            a[i, j] = 0.0 if corners == 'zero' else 0.5 * (a[i1, j1] + a[i, jn])
        return a

    def centreline(self):
        """Values in the nodes along j = nJ/2, as in the course code."""
        j = int(self.nJ / 2)
        out = {'x': self.nodeX[:, j], 'u': self.u[:, j], 'v': self.v[:, j], 'p': self.p[:, j]}
        if self.ref is not None:
            out['uRef'], out['vRef'] = self.ref[0][:, j], self.ref[1][:, j]
        return out

    def profiles(self):
        """u, v and p along the horizontal line y = H/2, interpolated between
        the nodes (for comparing meshes)."""
        ys = self.nodeY[0, :]
        j = int(np.clip(np.searchsorted(ys, 0.5 * self.H), 1, len(ys) - 1))
        w = (0.5 * self.H - ys[j - 1]) / (ys[j] - ys[j - 1])
        return {'x': self.nodeX[:, 0],
                **{k: (1 - w) * getattr(self, k)[:, j - 1] + w * getattr(self, k)[:, j]
                   for k in ('u', 'v', 'p')}}

    # ------------------------------------------------------------- histories
    def _read_histories(self):
        pp = os.path.join(self.run_dir, 'postProcessing')
        names, rows, header = _read_table(os.path.join(pp, 'courseResiduals.dat'))
        d = np.array(rows, dtype=float).reshape(-1, len(names))
        self.F_uv = float(header.get('F_uv', 'nan'))
        self.F_c = float(header.get('F_c', 'nan'))
        self.hist = {n: d[:, k] for k, n in enumerate(names)}

        self.foam_version, self.status = '', 'unknown'
        log = os.path.join(self.run_dir, 'log.simpleFoam')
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
            elif 'courseResiduals: converged' in txt:
                self.status = 'converged'
            else:
                self.status = 'not converged'

    # --------------------------------------------------------------- summary
    def summary(self):
        h = self.hist
        last = {k: float(v[-1]) for k, v in h.items()}
        out = {w: last['outflow' + w.capitalize()] for w in ('west', 'east', 'south', 'north')
               if abs(last['outflow' + w.capitalize()]) > 0}
        s = {
            'case': self.case, 'mesh': self.mesh, 'settings': self.info['settings'],
            'resTol': self.info['resTol'], 'nLinSolIter_uv': self.info['nLinSolIter_uv'],
            'nLinSolIter_pp': self.info['nLinSolIter_pp'], 'alphaUV': self.info['alphaUV'],
            'alphaP': self.info['alphaP'], 'openfoam': self.foam_version, 'status': self.status,
            'iterations': int(last['iteration']), 'resU': last['resU'], 'resV': last['resV'],
            'resCon': last['resCon'], 'F_uv': self.F_uv, 'F_c': self.F_c,
            'globalContinuityError': last['globalContinuityError'], 'inflow': last['inflow'],
            'outflow': out, 'wallTime': last.get('wallTime', float('nan')),
            'pMin': float(np.nanmin(self.p)), 'pMax': float(np.nanmax(self.p)),
            'meshInfo': self.info['meshInfo'],
        }
        if self.ref is not None and self.ref[0].shape == self.u.shape:
            # internal nodes only (the boundary nodes are defined differently)
            du = (self.u - self.ref[0])[1:-1, 1:-1]
            dv = (self.v - self.ref[1])[1:-1, 1:-1]
            s['diffRef'] = {'u_max': float(np.nanmax(np.abs(du))), 'v_max': float(np.nanmax(np.abs(dv))),
                            'u_rms': float(np.sqrt(np.nanmean(du**2))),
                            'v_rms': float(np.sqrt(np.nanmean(dv**2)))}
        return s
