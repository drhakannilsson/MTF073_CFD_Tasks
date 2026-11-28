"""
plots.py - figures in the style of T3_codeFunctions_template.py.

All data come from OpenFOAM (fields and function-object output), read by
foamReader.RunData. Nothing is computed here except interpolation for
profiles.
"""
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

plt.rcParams.update({'font.size': 12})


def _save(fig, path, tight=False):
    fig.tight_layout()
    fig.savefig(path, dpi=100, bbox_inches='tight' if tight else None)
    plt.close(fig)
    return os.path.basename(path)


def _contour(r, field, title, label, path):
    fig, ax = plt.subplots()
    m = ax.contourf(r.nodeX.T, r.nodeY.T, field.T, cmap='coolwarm', levels=30)
    cbar = plt.colorbar(m, ax=ax)
    cbar.set_label(label)
    ax.set_title(title)
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.axis('equal')
    return _save(fig, path)


def run_plots(r, figdir):
    """All figures for one run. Returns {key: filename}."""
    os.makedirs(figdir, exist_ok=True)
    pre = os.path.join(figdir, f"Case_{r.case}_{r.mesh}_")
    out = {}

    # Mesh
    fig, ax = plt.subplots()
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.set_title('Computational mesh')
    ax.axis('equal')
    ax.vlines(r.pointX[:, 0], r.pointY[0, 0], r.pointY[0, -1], colors='k')
    ax.hlines(r.pointY[0, :], r.pointX[0, 0], r.pointX[-1, 0], colors='k')
    out['mesh'] = _save(fig, pre + 'mesh.png')

    # Velocity vectors
    fig, ax = plt.subplots()
    ax.quiver(r.nodeX.T, r.nodeY.T, r.u.T, r.v.T)
    ax.set_title('Velocity vectors')
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.axis('equal')
    out['velocityVectors'] = _save(fig, pre + 'velocityVectors.png')

    # Contours
    out['uVelocityContour'] = _contour(r, r.u, 'U velocity $[m/s]$', '$[m/s]$',
                                       pre + 'uVelocityContour.png')
    out['vVelocityContour'] = _contour(r, r.v, 'V velocity $[m/s]$', '$[m/s]$',
                                       pre + 'vVelocityContour.png')
    out['pressureContour'] = _contour(r, r.p, 'Pressure $[Pa]$', '$[Pa]$',
                                      pre + 'pressureContour.png')

    # Velocity validation along the horizontal centreline
    c = r.centreline()
    fig, ax = plt.subplots()
    ax.plot(c['x'], c['u'], 'b', label='U')
    if 'uRef' in c:
        ax.plot(c['x'], c['uRef'], 'bx', label='U ref')
    ax.plot(c['x'], c['v'], 'r', label='V')
    if 'vRef' in c:
        ax.plot(c['x'], c['vRef'], 'rx', label='V ref')
    ax.set_title('Velocity validation (horizontal centerline)')
    ax.set_xlabel('x [m]')
    ax.set_ylabel('Velocity [m/s]')
    ax.legend()
    out['velocityValidation'] = _save(fig, pre + 'velocityValidation.png')

    # Residual convergence
    h = r.hist
    fig, ax = plt.subplots()
    ax.semilogy(h['iteration'], h['resU'], 'blue', label='U')
    ax.semilogy(h['iteration'], h['resV'], 'red', label='V')
    ax.semilogy(h['iteration'], h['resCon'], 'green', label='Continuity')
    ax.axhline(r.info['resTol'], color='k', ls=':', lw=1, label=f"resTol = {r.info['resTol']:g}")
    ax.set_title('Residual convergence')
    ax.set_xlabel('Iterations')
    ax.set_ylabel('Residual [-]')
    ax.legend()
    out['residualConvergence'] = _save(fig, pre + 'residualConvergence.png')

    # Flow through the outlets
    fig, ax = plt.subplots()
    ax.plot(h['iteration'], h['inflow'], 'k', label='inflow')
    for w in ('West', 'East', 'South', 'North'):
        if np.any(h['outflow' + w] != 0):
            ax.plot(h['iteration'], h['outflow' + w], label=f'outflow {w.lower()}')
    ax.set_title('Volume flow through the inlet and outlets')
    ax.set_xlabel('Iterations')
    ax.set_ylabel('Volume flow per unit depth [m$^2$/s]')
    ax.grid()
    ax.legend()
    out['flowRates'] = _save(fig, pre + 'flowRates.png')
    return out


# ---------------------------------------------------------------------------
# Case-level figures
# ---------------------------------------------------------------------------
def case_schematic(case, L, H, path):
    """Sketch of the domain with the inlet and outlets."""
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ax.add_patch(plt.Rectangle((0, 0), L, H, fc='#f3f3f3', ec='k', lw=1.5))

    def seg(side, a, b):
        return {'west': ((0, a), (0, b)), 'east': ((L, a), (L, b)),
                'south': ((a, 0), (b, 0)), 'north': ((a, H), (b, H))}[side]

    side, a, b, (ux, uy) = case['inlet']
    (x0, y0), (x1, y1) = seg(side, a, b)
    ax.plot([x0, x1], [y0, y1], color='C0', lw=5)
    xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    ax.annotate('', xy=(xm, ym), xytext=(xm - 0.4 * ux, ym - 0.4 * uy),
                arrowprops=dict(arrowstyle='->', color='C0', lw=2))
    for side, a, b in case['outlets']:
        (x0, y0), (x1, y1) = seg(side, a, b)
        ax.plot([x0, x1], [y0, y1], color='C3', lw=5)
    ax.text(L / 2, H / 2, f"inlet {case['letters'][0]} (blue): U = ({ux:g}, {uy:g}) m/s\n"
            f"outlet {case['letters'][1]} (red): p = 0\nwalls: no slip\n"
            f"rho = {case['rho']:g}, mu = {case['mu']:g}", ha='center', va='center', fontsize=10)
    ax.set_xlim(-0.5, L + 0.5)
    ax.set_ylim(-0.3, H + 0.5)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_title(f"Case {case['id']} (same flow as cases {case['same'][0]}-{case['same'][-1]}): "
                 f"L = {L:g}, H = {H:g}")
    return _save(fig, path, tight=True)


def profile_comparison(runs, path):
    """u, v and p along y = H/2 for several meshes."""
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.2))
    for r in runs:
        p = r.profiles()
        for ax, k in zip(axs, ('u', 'v', 'p')):
            ax.plot(p['x'], p[k], '.-', ms=3, label=r.mesh)
    for ax, k, unit in zip(axs, ('U velocity', 'V velocity', 'Pressure'),
                           ('[m/s]', '[m/s]', '[Pa]')):
        ax.set_title(f'{k} along y = H/2')
        ax.set_xlabel('x [m]')
        ax.set_ylabel(f'{k} {unit}')
        ax.grid()
        ax.legend()
    return _save(fig, path)
