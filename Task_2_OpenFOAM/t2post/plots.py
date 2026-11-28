"""
plots.py - figures in the style of T2_codeFunctions_template.py.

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


def _temperature(ax, r):
    m = ax.contourf(r.nodeX.T, r.nodeY.T, r.T.T, cmap='coolwarm', levels=30)
    cbar = plt.colorbar(m, ax=ax)
    cbar.set_label('Temperature $[K]$')
    return m


def _xlabel(r):
    return 'Iterations' if r.steady else 'Time [s]'


def residual_history(r):
    """Course residual vs iteration, as in the course code: epsilon = 1 before
    the first iteration, then epsilon after each iteration.

    Steady: one iteration per time step. Unsteady, course settings: each
    block of 2*nLinSolIter Gauss-Seidel sweeps is an iteration (the residuals
    are printed by the linear solver with "log 2"). Otherwise: epsilon after
    each time step."""
    h = r.hist
    if not r.steady and r.info['settings'] == 'course' and len(r.block_residuals):
        eps = r.block_residuals / r.F
    else:
        eps = h['epsilon']
    return np.arange(len(eps) + 1), np.r_[1.0, eps]


def run_plots(r, figdir):
    """All figures for one run. Returns {key: filename}."""
    os.makedirs(figdir, exist_ok=True)
    pre = os.path.join(figdir, f"Case_{r.case}_{r.mesh}_")
    out = {}
    h = r.hist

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

    # Temperature
    fig, ax = plt.subplots()
    _temperature(ax, r)
    ax.set_title('Temperature $[K]$')
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.axis('equal')
    out['temperatureDistribution'] = _save(fig, pre + 'temperatureDistribution.png')

    # Wall-normal heat flux at the wall faces
    fig, ax = plt.subplots()
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.set_title('Wall-normal heat flux vectors\n (from internal temperature gradient)')
    ax.set_aspect('equal', adjustable='box')
    _temperature(ax, r)
    ax.quiver(r.nodeX, r.nodeY, r.qWallX, r.qWallY, color='black')
    ax.set_xlim(-0.5 * r.L, 1.5 * r.L)
    ax.set_ylim(-0.5 * r.H, 1.5 * r.H)
    out['wallHeatFlux'] = _save(fig, pre + 'wallHeatFlux.png')

    # Heat flux vectors in the cells
    fig, ax = plt.subplots()
    ax.set_title('Diffusive heat flux vectors $q = -k\\nabla T$')
    _temperature(ax, r)
    ax.quiver(r.nodeX, r.nodeY, r.qX, r.qY, color='black')
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.set_aspect('equal', adjustable='box')
    out['heatFlux'] = _save(fig, pre + 'heatFlux.png')

    # Residual convergence
    it, eps = residual_history(r)
    fig, ax = plt.subplots()
    ax.set_title('Residual convergence')
    ax.set_xlabel('Iterations' if r.steady or r.info['settings'] == 'course' else 'Time steps')
    ax.set_ylabel('Residual [-]')
    ax.plot(it, eps)
    ax.axhline(r.info['resTol'], color='k', ls=':', lw=1, label=f"resTol = {r.info['resTol']:g}")
    ax.legend()
    ax.grid()
    ax.set_yscale('log')
    out['residualConvergence'] = _save(fig, pre + 'residualConvergence.png')

    # Scarborough criterion
    if r.scarborough is not None:
        val = r.scarborough[1:-1, 1:-1]
        vmin, vmax = np.nanmin(val), np.nanmax(val)
        fig, ax = plt.subplots()
        levels = np.linspace(vmin, vmax, 31) if vmax > vmin else 31
        m = ax.contourf(r.nodeX[1:-1, 1:-1].T, r.nodeY[1:-1, 1:-1].T, val.T,
                        levels=levels, cmap='coolwarm')
        if vmin <= 1.0 + 1e-10 <= vmax and vmax > vmin:
            cl = ax.contour(r.nodeX[1:-1, 1:-1].T, r.nodeY[1:-1, 1:-1].T, val.T,
                            levels=[1.0], colors='black', linewidths=1.5)
            ax.clabel(cl, fmt={1.0: '1'}, inline=True, fontsize=9)
        cbar = plt.colorbar(m, ax=ax)
        cbar.set_label(r'$\frac{\sum |a_{nb}|}{|a_P|}$')
        ax.set_title('Scarborough criterion\n(should ideally be less than or equal to 1)')
        ax.set_xlabel('x [m]')
        ax.set_ylabel('y [m]')
        ax.axis('equal')
        out['scarboroughCriterion'] = _save(fig, pre + 'scarboroughCriterion.png')

    # Monitored temperatures
    if r.probe_hist is not None:
        fig, ax = plt.subplots()
        for k, (px, py) in enumerate(r.probe_points):
            ax.plot(r.probe_hist[:, 0], r.probe_hist[:, k + 1],
                    label=f'Probe {k+1} ({px:.2f}, {py:.2f})')
        ax.set_xlabel(_xlabel(r))
        ax.set_ylabel('Temperature [K]')
        ax.set_title('Evolution of Probe Values Over Time' if not r.steady
                     else 'Monitored temperature')
        ax.legend()
        ax.grid(True)
        out['timeEvolution' if not r.steady else 'probeTemperature'] = _save(
            fig, pre + ('timeEvolution.png' if not r.steady else 'probeTemperature.png'))

    # Heat rates through the patches
    fig, ax = plt.subplots()
    ax.set_title('Heat rates into the domain')
    ax.set_xlabel(_xlabel(r))
    ax.set_ylabel('Heat rate [W/m]')
    for n in r.heat_names:
        ax.plot(h['time'], h['Q_' + n], '--' if n == 'continuity' else '-',
                label=n if n != 'continuity' else 'continuity error')
    ax.plot(h['time'], h['Q_sum'], 'k:', label='sum')
    ax.grid()
    ax.legend(fontsize=9)
    out['heatRates'] = _save(fig, pre + 'heatRates.png')
    return out


# ---------------------------------------------------------------------------
# Case-level figures
# ---------------------------------------------------------------------------
def case_schematic(case, L, H, path):
    """Sketch of the domain with the boundary conditions of the case."""
    import caseDefinitions as cd
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ax.add_patch(plt.Rectangle((0, 0), L, H, fc='#f3f3f3', ec='k', lw=1.5))
    h, hD = 0.15, 0.2
    pos = {'A': ((0, H - h), (0, H)), 'B': ((0, 0), (0, h)), 'C': ((L, 0), (L, h)),
           'D': ((0.5 * L - hD / 2, H), (0.5 * L + hD / 2, H))}
    for name in [case['inlet']] + case['outlet'].split(' and '):
        (x0, y0), (x1, y1) = pos[name]
        ax.plot([x0, x1], [y0, y1], color='C0' if name == case['inlet'] else 'C3', lw=5)
    d = 0.06 * max(L, H)
    t = {w: cd.bc_text(case['bc'].get(w)) for w in cd.WALLS}
    ax.text(L / 2, -d, f"south wall: {t['south']}", ha='center', va='top')
    ax.text(L + d, H / 2, f"east wall:\n{t['east']}", ha='left', va='center')
    ax.text(L / 2, H + 2 * d, f"north wall: {t['north']}", ha='center', va='bottom')
    ax.text(-d, H / 2, f"west wall:\n{t['west']}", ha='right', va='center')
    ax.text(L / 2, H / 2, f"inlet {case['inlet']} (blue): T = {case['T_in']:g}\n"
            f"outlet {case['outlet']} (red): dT/dn = 0\n"
            f"rho = {case['rho']:g}, k = {case['k']:g}, cp = {case['cp']:g}",
            ha='center', va='center', fontsize=10)
    ax.set_xlim(-0.75 * L, 1.75 * L)
    ax.set_ylim(-0.3 * H, 1.35 * H)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_title(f"Case {case['id']}: L = {L:g}, H = {H:g}")
    return _save(fig, path, tight=True)


def profile_comparison(runs, path):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2))
    for r in runs:
        p = r.profiles()
        axs[0].plot(p['x'], p['T_yMid'], '.-', ms=3, label=r.sim)
        axs[1].plot(p['T_xMid'], p['y'], '.-', ms=3, label=r.sim)
    axs[0].set_title('T along y = H/2')
    axs[0].set_xlabel('x [m]')
    axs[0].set_ylabel('Temperature [K]')
    axs[1].set_title('T along x = L/2')
    axs[1].set_xlabel('Temperature [K]')
    axs[1].set_ylabel('y [m]')
    for ax in axs:
        ax.grid()
        ax.legend(fontsize=9)
    return _save(fig, path)


def probe_comparison(runs, steady_runs, path):
    """Monitored temperatures vs time for several unsteady runs, with the
    steady values as horizontal lines."""
    fig, ax = plt.subplots(figsize=(8, 5))
    styles = ['-', '--', ':', '-.']
    for m, r in enumerate(runs):
        for k, (px, py) in enumerate(r.probe_points):
            ax.plot(r.probe_hist[:, 0], r.probe_hist[:, k + 1], styles[m % 4], color=f'C{k}',
                    label=f'{r.sim}, probe {k+1}' if m == 0 or k == 0 else None)
    for s in steady_runs:
        for k in range(len(s.probe_points)):
            ax.axhline(s.probe_hist[-1, k + 1], color=f'C{k}', lw=0.8, alpha=0.6)
    ax.set_xlabel('Time [s]')
    ax.set_ylabel('Temperature [K]')
    ax.set_title('Monitored temperatures' + (' (thin lines: steady)' if steady_runs else ''))
    ax.grid(True)
    ax.legend(fontsize=8, ncol=2)
    return _save(fig, path)
