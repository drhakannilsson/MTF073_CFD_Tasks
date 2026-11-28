"""
htmlReport.py - static HTML pages for browsing the results.

results/index.html          overview table of all post-processed cases
results/Case_XX/index.html  all results of one case, ordered as the sections
                            of the Task 2 report template
"""
import glob
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import caseDefinitions as cd  # noqa: E402

CSS = """
:root { --bg:#ffffff; --fg:#1d1d1f; --muted:#6b6b70; --line:#dedee3; --card:#f6f6f8;
        --accent:#2a5db0; --ok:#1d7a3a; --bad:#b3261e; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#17171a; --fg:#e8e8ea; --muted:#9a9aa2; --line:#34343a; --card:#202024;
          --accent:#8ab4f8; --ok:#6fcf8a; --bad:#f28b82; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1250px; margin: 0 auto; padding: 16px 20px 60px; }
nav.top { position: sticky; top: 0; background: var(--bg); border-bottom: 1px solid var(--line);
          padding: 8px 20px; z-index: 2; font-size: 14px; overflow-x: auto; white-space: nowrap; }
nav.top a { margin-right: 14px; }
a { color: var(--accent); text-decoration: none; } a:hover { text-decoration: underline; }
h1 { font-size: 26px; margin: 12px 0 4px; } h2 { font-size: 21px; margin-top: 34px;
     border-bottom: 1px solid var(--line); padding-bottom: 4px; }
h3 { font-size: 17px; margin-top: 22px; }
.muted { color: var(--muted); }
table { border-collapse: collapse; margin: 8px 0 14px; font-size: 14px; }
th, td { border: 1px solid var(--line); padding: 4px 9px; text-align: left; vertical-align: top; }
th { background: var(--card); }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 12px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
figure { margin: 0; background: var(--card); border: 1px solid var(--line); border-radius: 6px;
         padding: 6px; }
figure img { width: 100%; height: auto; display: block; background: #fff; border-radius: 3px; }
figcaption { font-size: 13px; color: var(--muted); padding: 4px 2px 0; }
details { border: 1px solid var(--line); border-radius: 6px; padding: 6px 12px; margin: 10px 0; }
summary { cursor: pointer; font-weight: 600; }
.ok { color: var(--ok); font-weight: 600; } .bad { color: var(--bad); font-weight: 600; }
.note { background: var(--card); border-left: 3px solid var(--accent); padding: 8px 12px;
        margin: 10px 0; font-size: 14px; }
pre { background: var(--card); padding: 10px; overflow-x: auto; font-size: 13px; }
@media (max-width: 760px) { .grid2 { grid-template-columns: 1fr; } main { padding: 12px 16px; } }
"""


def _e(s):
    return html.escape(str(s))


def _fig(src, caption):
    return (f'<figure><a href="{_e(src)}"><img src="{_e(src)}" loading="lazy" alt="{_e(caption)}">'
            f'</a><figcaption>{_e(caption)}</figcaption></figure>')


def _page(title, body, nav=''):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{_e(title)}</title><style>{CSS}</style></head><body>'
            f'{nav}<main>{body}</main></body></html>')


def _status(s):
    unit = 'it.' if s['steady'] else 'time steps'
    cls = 'ok' if s['status'] in ('converged', 'finished') else 'bad'
    return f'<span class="{cls}">{_e(s["status"])}</span> ({s["iterations"]} {unit})'


def _kind(s):
    return 'steady' if s['steady'] else f'unsteady, &Delta;t = {s["deltaT"]:g} s'


DIFFERENCES = """<div class="note"><b>Differences from the course Python code.</b>
<ul>
<li>The OpenFOAM results use the {scheme} scheme. The hybrid scheme is not available in
OpenFOAM. Reference results with another scheme than the OpenFOAM results are marked as
such, and are not expected to be the same.</li>
<li>Course settings: Gauss-Seidel sweeps as in the course code (2 sweeps for each of the
nLinSolIter linear solver iterations), but OpenFOAM sweeps through the cells in the same
order in both sweeps, while the course code changes direction, so the convergence history
differs slightly. TDMA is not available in OpenFOAM. Unsteady: in each time step, blocks of
2&times;nLinSolIter sweeps are done until &epsilon; &lt; resTol. Each block is an iteration in the residual
plot.</li>
<li>The probe values are interpolated by OpenFOAM (cellPoint), not exactly as in the
course code, which interpolates linearly between the nodes. The final values are also
given with bilinear interpolation between the nodes.</li>
<li>The colour scales are set by each solution, so compare the temperature ranges as
well as the patterns.</li>
</ul></div>"""


def write_case_page(outdir, case, run_items, comp, errors):
    n = case['id']

    def figpath(it, key):
        fn = it['figs'].get(key)
        return f"{it['summary']['sim']}/figures/{fn}" if fn else None

    b = [f'<h1>Case {n} <span class="muted">— OpenFOAM results for MTF073 Task 2</span></h1>',
         '<p><a href="../index.html">&larr; All cases</a></p>']
    if run_items:
        s = run_items[0]['summary']
        b.append(f'<p class="muted">OpenFOAM {_e(s["openfoam"])} · scalarTransportFoam · '
                 f'{_e(s["settings"])} settings · resTol = {s["resTol"]:g}'
                 + (f' · nLinSolIter = {s["nLinSolIter"]} (= {2*s["nLinSolIter"]} Gauss-Seidel sweeps) per iteration'
                    if s['settings'] == 'course' else '') + '</p>')
    for m, e in errors:
        b.append(f'<p class="bad">{_e(m)}: no results ({_e(e)})</p>')

    # Runs table
    b.append('<table><tr><th>Simulation</th><th>Cells</th><th>Scheme</th><th>Status</th>'
             '<th>&epsilon;</th><th>GS sweeps</th><th>Wall time [s]</th><th>T min / max [K]</th>'
             '<th>Files</th></tr>')
    for it in run_items:
        s = it['summary']
        mi = s['meshInfo']
        rd = os.path.relpath(it['run'].run_dir, outdir)
        b.append(f'<tr><td>{_e(s["sim"])}<br><span class="muted">{_kind(s)}</span></td>'
                 f'<td class="num">{mi["nx"]} x {mi["ny"]}</td><td>{_e(s["scheme"])}</td>'
                 f'<td>{_status(s)}</td><td class="num">{s["epsilon"]:.3g}</td>'
                 f'<td class="num">{s["linearSolverIterations"] if s["settings"] == "course" else "–"}</td>'
                 f'<td class="num">{s["wallTime"]:.3g}</td>'
                 f'<td class="num">{s["Tmin"]:.4g} / {s["Tmax"]:.4g}</td>'
                 f'<td><a href="{_e(s["sim"])}/summary.txt">summary</a> · '
                 f'<a href="{_e(rd)}/log.scalarTransportFoam">log</a> · '
                 f'<a href="{_e(rd)}">case</a></td></tr>')
    b.append('</table><p class="muted">GS sweeps = total number of Gauss-Seidel sweeps. Wall '
             'time = wall-clock time after the first iteration (the first one includes '
             'compiling the courseResiduals code).</p>')

    # 1 Case description
    b.append('<h2 id="s1">1 Case description</h2><div class="grid2"><div><table>')
    for k, v in cd.describe(case):
        b.append(f'<tr><th>{_e(k)}</th><td>{_e(v)}</td></tr>')
    b.append('</table><p class="muted">OpenFOAM patches: <code>inlet</code>, '
             '<code>outlet</code>, and the walls <code>south</code>, <code>east</code>, '
             '<code>north</code>, <code>west</code>. They are found from the velocity in the '
             'boundary nodes.</p></div>')
    if comp.get('schematic'):
        b.append(_fig(f"comparison/{comp['schematic']}", 'Domain and boundary conditions'))
    b.append('</div>')
    if run_items:
        b.append('<div class="grid">' + _fig(figpath(run_items[0], 'velocityVectors'),
                                             'Given velocity field (coarse mesh)') + '</div>')

    # 3 Validation
    b.append('<h2 id="s3">3 Validation</h2>')
    scheme = run_items[0]['summary']['scheme'] if run_items else 'upwind'
    b.append(DIFFERENCES.format(scheme=_e(scheme)))
    nval = 0
    for it in run_items:
        s = it['summary']
        for ref in it['refs']:
            nval += 1
            same = ref['scheme'] == s['scheme']
            tag = '' if same else (f' <span class="bad">different scheme '
                                   f'({_e(ref["scheme"])})</span>')
            b.append(f'<details{" open" if nval == 1 else ""}><summary>{_e(s["sim"])} '
                     f'({_e(s["scheme"])}) vs reference {_e(ref["label"])}{tag}</summary>')
            for key, cap in (('temperatureDistribution', 'Temperature'),
                             ('wallHeatFlux', 'Wall-normal heat flux'),
                             ('timeEvolution', 'Probe values over time'),
                             ('residualConvergence', 'Residual convergence'),
                             ('scarboroughCriterion', 'Scarborough criterion'),
                             ('velocityVectors', 'Velocity vectors'),
                             ('mesh', 'Mesh')):
                if key in ref['files'] and figpath(it, key):
                    b.append('<div class="grid2">' + _fig(figpath(it, key), f'OpenFOAM: {cap}')
                             + _fig(ref['files'][key], f'Reference ({ref["label"]}): {cap}')
                             + '</div>')
            b.append('</details>')
    if not nval:
        b.append('<p class="muted">No reference results for these simulations.</p>')

    # 4 and 5, per run
    def run_section(it, open_):
        s = it['summary']
        x = [f'<details{" open" if open_ else ""}><summary>{_e(s["sim"])} — {_kind(s)}, '
             f'{_e(s["scheme"])} — {_status(s)}</summary>']
        x.append('<h3>4.1 Temperature and heat flow</h3><div class="grid">')
        for key, cap in (('temperatureDistribution', 'Temperature'),
                         ('wallHeatFlux', 'Wall-normal heat flux at the wall faces'),
                         ('heatFlux', 'Diffusive heat flux vectors in the cells')):
            if figpath(it, key):
                x.append(_fig(figpath(it, key), cap))
        x.append('</div><table><tr><th>Patch</th><th>Heat rate into the domain [W/m]</th></tr>')
        for k2, val in s['heatRates'].items():
            name = 'continuity error' if k2 == 'continuity' else k2
            x.append(f'<tr><td>{_e(name)}</td><td class="num">{val:.6g}</td></tr>')
        x.append(f'<tr><th>sum</th><td class="num">{s["heatRateSum"]:.4g}</td></tr></table>')
        x.append('<p class="muted">Heat rate through a patch = convection '
                 '&rho;c<sub>p</sub>T<sub>b</sub>(velocity into the domain) + diffusion '
                 'k dT/dn, per unit depth. Face fluxes from a linear interpolation of the given '
                 'velocity to the faces do not fulfil continuity, and the continuity error is omitted from the discretized equations, as required '
                 'in the task. It therefore acts as a heat source, &rho;c<sub>p</sub>T<sub>P</sub> '
                 '&times; (net mass flux out of cell P), which is given as "continuity error". '
                 'The sum is zero for a converged steady solution, and the rate of change of the '
                 'stored heat for an unsteady one.</p>')
        x.append('<h3>4.3 Scarborough criterion · 5 Convergence</h3><div class="grid">')
        for key, cap in (('scarboroughCriterion', '4.3 Scarborough criterion'),
                         ('residualConvergence', '5.1 Normalized residual'),
                         ('timeEvolution', '5.2 Monitored temperatures'),
                         ('probeTemperature', '5.2 Monitored temperatures'),
                         ('heatRates', 'Heat rates'),
                         ('mesh', 'Mesh')):
            if figpath(it, key):
                x.append(_fig(figpath(it, key), cap))
        x.append('</div>')
        if s['scarborough']:
            x.append(f'<p>Scarborough criterion: min {s["scarborough"][0]:.4g}, max '
                     f'{s["scarborough"][1]:.4g}.</p>')
        x.append('<table><tr><th>Probe</th><th>T, OpenFOAM (cellPoint) [K]</th>'
                 '<th>T, bilinear between nodes [K]</th></tr>')
        for k, p in enumerate(s['probes']):
            x.append(f'<tr><td>{k+1}: ({p["point"][0]:g}, {p["point"][1]:g})</td>'
                     f'<td class="num">{p["T"]:.6g}</td>'
                     f'<td class="num">{p["T_bilinear"]:.6g}</td></tr>')
        x.append('</table></details>')
        return '\n'.join(x)

    b.append('<h2 id="s4">4 Physical and numerical results · 5 Convergence</h2>')
    b.append('<p>One section per simulation (click to expand).</p>')
    for k, it in enumerate(run_items):
        b.append(run_section(it, k == 0))

    by_sim = {it['summary']['sim']: it['summary'] for it in run_items}

    def value_table(sims):
        ss = [by_sim[x] for x in sims]
        nprobe = max(len(s['probes']) for s in ss)
        names = list(ss[0]['heatRates'])
        hdr = (['Simulation', 'Cells'] + [f'T probe {k+1} [K]' for k in range(nprobe)]
               + ['T min [K]', 'T max [K]'] + [f'Q {nm} [W/m]' for nm in names])
        t = ['<div style="overflow-x:auto"><table><tr>'
             + ''.join(f'<th>{_e(h)}</th>' for h in hdr) + '</tr>']
        for s in ss:
            mi = s['meshInfo']
            cells = [_e(s['sim']), f'{mi["nx"]} x {mi["ny"]}']
            cells += [f'{p["T_bilinear"]:.5g}' for p in s['probes']]
            cells += [f'{s["Tmin"]:.5g}', f'{s["Tmax"]:.5g}']
            cells += [f'{s["heatRates"][nm]:.5g}' for nm in names]
            t.append('<tr>' + ''.join(f'<td class="num">{c}</td>' for c in cells) + '</tr>')
        t.append('</table></div>')
        return '\n'.join(t)

    # 6 Mesh study
    b.append('<h2 id="s6">6 Mesh study</h2>')
    if comp.get('mesh'):
        b.append('<h3>6.1 Meshes</h3><table><tr><th>Mesh</th><th>Cells</th><th>dx min..max</th>'
                 '<th>dy min..max</th><th>Max adjacent size ratio x / y</th></tr>')
        seen = set()
        for it in run_items:
            s = it['summary']
            if s['mesh'] in seen:
                continue
            seen.add(s['mesh'])
            mi = s['meshInfo']
            b.append(f'<tr><td>{_e(s["mesh"])}</td><td class="num">{mi["nx"]} x {mi["ny"]}</td>'
                     f'<td class="num">{mi["dx_min"]:.4g} .. {mi["dx_max"]:.4g}</td>'
                     f'<td class="num">{mi["dy_min"]:.4g} .. {mi["dy_max"]:.4g}</td>'
                     f'<td class="num">{mi["max_ratio_x"]:.3f} / {mi["max_ratio_y"]:.3f}</td></tr>')
        b.append('</table>')
        for m in comp['mesh']:
            b.append('<h3>6.2 Comparison of results</h3>')
            b.append(_fig(f'comparison/{m["fig"]}', 'Temperature along the centrelines'))
            b.append(value_table(m['runs']))
        b.append('<p class="muted">Probe temperatures are interpolated bilinearly between the '
                 'nodes, so that the same physical point is compared on both meshes. The '
                 'solutions are only converged to resTol, which also affects the '
                 'differences.</p>')
    else:
        b.append('<p class="muted">Needs steady simulations on both meshes '
                 '(coarse_steady and fine_steady).</p>')

    # 7 Time step study
    b.append('<h2 id="s7">7 Time step study</h2>')
    if comp.get('time'):
        for t in comp['time']:
            b.append(_fig(f'comparison/{t["fig"]}', 'Monitored temperatures vs time'))
            b.append(value_table(t['runs'] + t['steady']))
        b.append('<p class="muted">Run more time steps with e.g. '
                 '<code>--sims coarse_dt1,coarse_dt0.5,coarse_dt0.25</code>.</p>')
    else:
        b.append('<p class="muted">Needs unsteady simulations (e.g. coarse_dt1).</p>')

    nav = ('<nav class="top"><a href="../index.html">All cases</a>'
           '<a href="#s1">1 Case</a><a href="#s3">3 Validation</a>'
           '<a href="#s4">4–5 Results &amp; convergence</a>'
           '<a href="#s6">6 Mesh study</a><a href="#s7">7 Time step study</a></nav>')
    with open(os.path.join(outdir, 'index.html'), 'w') as f:
        f.write(_page(f'Case {n} – OpenFOAM', '\n'.join(b), nav))


def write_index(results_root):
    b = ['<h1>MTF073 Task 2 — OpenFOAM results</h1>',
         '<p class="muted">One page per case, with the results ordered as the sections of the '
         'report template. The numbers below are for the first simulation of each case '
         '(normally coarse_steady).</p>',
         '<table><tr><th>Case</th><th>Simulations</th><th>Status</th>'
         '<th>T min / max [K]</th><th>Scheme</th><th>Settings</th><th>OpenFOAM</th></tr>']
    ncases = 0
    for cdir in sorted(glob.glob(os.path.join(results_root, 'Case_*'))):
        sums = []
        for jf in glob.glob(os.path.join(cdir, '*', 'summary.json')):
            with open(jf) as f:
                sums.append(json.load(f))
        if not sums or not os.path.isfile(os.path.join(cdir, 'index.html')):
            continue
        ncases += 1
        sums.sort(key=lambda s: (not s['steady'], s['mesh'] != 'coarse', s['sim']))
        s = sums[0]
        ok = all(x['status'] in ('converged', 'finished') for x in sums)
        name = os.path.basename(cdir)
        b.append(f'<tr><td><a href="{name}/index.html">Case {s["case"]}</a></td>'
                 f'<td>{_e(", ".join(x["sim"] for x in sums))}</td>'
                 f'<td>{"<span class=ok>all OK</span>" if ok else "<span class=bad>check</span>"}'
                 f'</td><td class="num">{s["Tmin"]:.4g} / {s["Tmax"]:.4g}</td>'
                 f'<td>{_e(s["scheme"])}</td><td>{_e(s["settings"])}</td>'
                 f'<td class="muted">{_e(s["openfoam"])}</td></tr>')
    b.append('</table>')
    if not ncases:
        b.append('<p class="muted">No post-processed cases.</p>')
    with open(os.path.join(results_root, 'index.html'), 'w') as f:
        f.write(_page('Task 2 OpenFOAM results', '\n'.join(b)))
