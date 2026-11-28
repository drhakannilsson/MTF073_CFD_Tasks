"""
htmlReport.py - static HTML pages for browsing the results.

results/index.html          overview table of all post-processed cases
results/Case_XX/index.html  all results of one case, ordered as the sections
                            of the Task 3 report template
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
    cls = 'ok' if s['status'] == 'converged' else 'bad'
    return f'<span class="{cls}">{_e(s["status"])}</span> ({s["iterations"]} it.)'


DIFFERENCES = """<div class="note"><b>Differences from the course Python code.</b>
<ul>
<li>The hybrid scheme and TDMA are not available in OpenFOAM. The OpenFOAM results
therefore use the upwind scheme for the momentum equations and Gauss-Seidel, and are
compared with reference results of the course code with the same settings
(<code>scheme = 'FOU_CD'</code>, <code>linSol_pp = 'GS'</code>). These settings are used
only to make the comparison as direct as possible. They are not recommendations: in the
course code, hybrid and TDMA are the default. Reference results with another scheme are
marked as such, and are not expected to be the same. The velocity validation plots compare with
the velocity in <code>velocityData.zip</code> (crosses), which is computed with the hybrid
scheme, also in the reference figures with the upwind scheme. This shows the effect of
the scheme.</li>
<li>OpenFOAM's SIMPLE algorithm solves for the pressure directly, not for a pressure
correction, and uses its own form of the Rhie &amp; Chow interpolation. The converged
solution is the same kind of solution, but the convergence history differs.</li>
<li>Course settings: Gauss-Seidel sweeps as in the course code (2 sweeps for each of the
nLinSolIter linear solver iterations). TDMA is not available in OpenFOAM.</li>
<li>The pressure at the walls and the inlet is the value in the adjacent cell (zero
gradient), while the course code extrapolates it linearly from the two adjacent nodes. The
velocity at the outlets is the value in the adjacent cell (zero gradient).</li>
<li>The laminar viscous stress in OpenFOAM includes the term
&minus;div(&nu; dev2((&nabla;U)<sup>T</sup>)), which is zero for a divergence-free
velocity field, and is not in the course equations.</li>
<li>The colour scales are set by each solution, so compare the ranges as well as the
patterns.</li>
</ul></div>"""


def write_case_page(outdir, case, run_items, comp, errors):
    n = case['id']

    def figpath(it, key):
        fn = it['figs'].get(key)
        return f"{it['summary']['mesh']}/figures/{fn}" if fn else None

    same = f"{case['same'][0]}-{case['same'][-1]}"
    b = [f'<h1>Case {n} <span class="muted">(same flow as cases {same}) — OpenFOAM results '
         f'for MTF073 Task 3</span></h1>',
         '<p><a href="../index.html">&larr; All cases</a></p>']
    if run_items:
        s = run_items[0]['summary']
        b.append(f'<p class="muted">OpenFOAM {_e(s["openfoam"])} · simpleFoam (laminar) · '
                 f'upwind · {_e(s["settings"])} settings · resTol = {s["resTol"]:g} · '
                 f'alphaUV = {s["alphaUV"]:g} · alphaP = {s["alphaP"]:g}'
                 + (f' · nLinSolIter_uv = {s["nLinSolIter_uv"]}, nLinSolIter_pp = '
                    f'{s["nLinSolIter_pp"]} (each 2 Gauss-Seidel sweeps)'
                    if s['settings'] == 'course' else '') + '</p>')
    for m, e in errors:
        b.append(f'<p class="bad">{_e(m)}: no results ({_e(e)})</p>')

    b.append('<table><tr><th>Mesh</th><th>Cells</th><th>Status</th><th>resU / resV / resCon</th>'
             '<th>Global continuity error</th><th>Outflow [% of inflow]</th>'
             '<th>Wall time [s]</th><th>Files</th></tr>')
    for it in run_items:
        s = it['summary']
        mi = s['meshInfo']
        rd = os.path.relpath(it['run'].run_dir, outdir)
        outs = ', '.join(f'{w} {100*q/s["inflow"]:.2f}' for w, q in s['outflow'].items())
        b.append(f'<tr><td>{_e(s["mesh"])}</td><td class="num">{mi["nx"]} x {mi["ny"]}</td>'
                 f'<td>{_status(s)}</td>'
                 f'<td class="num">{s["resU"]:.2g} / {s["resV"]:.2g} / {s["resCon"]:.2g}</td>'
                 f'<td class="num">{s["globalContinuityError"]:.2g}</td><td>{_e(outs)}</td>'
                 f'<td class="num">{s["wallTime"]:.3g}</td>'
                 f'<td><a href="{_e(s["mesh"])}/summary.txt">summary</a> · '
                 f'<a href="{_e(rd)}/log.simpleFoam">log</a> · '
                 f'<a href="{_e(rd)}">case</a></td></tr>')
    b.append('</table><p class="muted">Wall time = wall-clock time after the first iteration '
             '(the first one includes compiling the courseResiduals code).</p>')

    # 1 Case description
    b.append('<h2 id="s1">1 Case description</h2><div class="grid2"><div><table>')
    for k, v in cd.describe(case):
        b.append(f'<tr><th>{_e(k)}</th><td>{_e(v)}</td></tr>')
    b.append('</table><p class="muted">OpenFOAM patches: <code>inlet</code>, '
             '<code>outlet</code>, and the walls <code>south</code>, <code>east</code>, '
             '<code>north</code>, <code>west</code>. They are set by their positions.</p></div>')
    if comp.get('schematic'):
        b.append(_fig(f"comparison/{comp['schematic']}", 'Domain and boundary conditions'))
    b.append('</div>')

    # 3 Validation
    b.append('<h2 id="s3">3 Validation</h2>')
    b.append(DIFFERENCES)
    nval = 0
    for it in run_items:
        s = it['summary']
        if 'diffRef' in s:
            d = s['diffRef']
            b.append(f'<p>{_e(s["mesh"])} mesh: difference from the velocity in velocityData.zip '
                     f'(hybrid), in the internal nodes: u max {d["u_max"]:.3g}, rms {d["u_rms"]:.3g}; v max '
                     f'{d["v_max"]:.3g}, rms {d["v_rms"]:.3g} m/s (inlet velocity 1 m/s).</p>')
        for ref in it['refs']:
            nval += 1
            same = ref['scheme'] == 'upwind'
            tag = '' if same else (f' <span class="bad">different scheme '
                                   f'({_e(ref["scheme"])})</span>')
            b.append(f'<details{" open" if nval == 1 else ""}><summary>{_e(s["mesh"])} mesh vs '
                     f'reference {_e(ref["label"])}{tag}</summary>')
            for key, cap in (('velocityValidation', 'Velocity along the horizontal centreline'),
                             ('uVelocityContour', 'U velocity'),
                             ('vVelocityContour', 'V velocity'),
                             ('pressureContour', 'Pressure'),
                             ('velocityVectors', 'Velocity vectors'),
                             ('residualConvergence', 'Residual convergence'),
                             ('mesh', 'Mesh')):
                if key in ref['files'] and figpath(it, key):
                    b.append('<div class="grid2">' + _fig(figpath(it, key), f'OpenFOAM: {cap}')
                             + _fig(ref['files'][key], f'Reference ({ref["label"]}): {cap}')
                             + '</div>')
            b.append('</details>')
    if not nval:
        b.append('<p class="muted">No reference results for these runs.</p>')

    # 4 and 5, per mesh
    b.append('<h2 id="s4">4.1 Velocity and pressure distributions · 5 Convergence</h2>')
    b.append('<p>One section per mesh (click to expand).</p>')
    for k, it in enumerate(run_items):
        s = it['summary']
        x = [f'<details{" open" if k == 0 else ""}><summary>{_e(s["mesh"])} — {_status(s)}'
             '</summary><div class="grid">']
        for key, cap in (('velocityVectors', 'Velocity vectors'),
                         ('uVelocityContour', 'U velocity'),
                         ('vVelocityContour', 'V velocity'),
                         ('pressureContour', 'Pressure'),
                         ('velocityValidation', 'Velocity along the horizontal centreline'),
                         ('residualConvergence', '5.1 Normalized residuals'),
                         ('flowRates', 'Volume flow through the inlet and outlets'),
                         ('mesh', 'Mesh')):
            if figpath(it, key):
                x.append(_fig(figpath(it, key), cap))
        x.append('</div>')
        x.append(f'<p>Inflow {s["inflow"]:.4g} m<sup>2</sup>/s; '
                 + '; '.join(f'outflow {w} {q:.4g} m<sup>2</sup>/s ({100*q/s["inflow"]:.2f} %)'
                             for w, q in s['outflow'].items())
                 + f'. Global continuity error {s["globalContinuityError"]:.3g}. '
                 f'Pressure {s["pMin"]:.4g} to {s["pMax"]:.4g} Pa. Final residuals: resU '
                 f'{s["resU"]:.3g}, resV {s["resV"]:.3g}, resCon {s["resCon"]:.3g} '
                 f'(F_uv = {s["F_uv"]:.4g}, F_c = {s["F_c"]:.4g}).</p></details>')
        b.append('\n'.join(x))

    # 6 Mesh study
    b.append('<h2 id="s6">6 Mesh study</h2>')
    if comp.get('profiles'):
        b.append('<h3>6.1 Meshes</h3><table><tr><th>Mesh</th><th>Cells</th><th>dx min..max</th>'
                 '<th>dy min..max</th><th>Max adjacent size ratio x / y</th></tr>')
        for it in run_items:
            mi = it['summary']['meshInfo']
            b.append(f'<tr><td>{_e(it["summary"]["mesh"])}</td>'
                     f'<td class="num">{mi["nx"]} x {mi["ny"]}</td>'
                     f'<td class="num">{mi["dx_min"]:.4g} .. {mi["dx_max"]:.4g}</td>'
                     f'<td class="num">{mi["dy_min"]:.4g} .. {mi["dy_max"]:.4g}</td>'
                     f'<td class="num">{mi["max_ratio_x"]:.3f} / {mi["max_ratio_y"]:.3f}</td></tr>')
        b.append('</table><h3>6.2 Comparison of results</h3>')
        b.append(_fig(f'comparison/{comp["profiles"]}', 'U, V and p along y = H/2'))
        b.append('<table><tr><th>Mesh</th><th>Iterations</th><th>p max [Pa]</th>'
                 '<th>Outflow [% of inflow]</th></tr>')
        for it in run_items:
            s = it['summary']
            outs = ', '.join(f'{w} {100*q/s["inflow"]:.2f}' for w, q in s['outflow'].items())
            b.append(f'<tr><td>{_e(s["mesh"])}</td><td class="num">{s["iterations"]}</td>'
                     f'<td class="num">{s["pMax"]:.4g}</td><td>{_e(outs)}</td></tr>')
        b.append('</table>')
    else:
        b.append('<p class="muted">Needs runs on both meshes.</p>')

    nav = ('<nav class="top"><a href="../index.html">All cases</a>'
           '<a href="#s1">1 Case</a><a href="#s3">3 Validation</a>'
           '<a href="#s4">4.1 Results &amp; 5 Convergence</a><a href="#s6">6 Mesh study</a></nav>')
    with open(os.path.join(outdir, 'index.html'), 'w') as f:
        f.write(_page(f'Case {n} – OpenFOAM', '\n'.join(b), nav))


def write_index(results_root):
    b = ['<h1>MTF073 Task 3 — OpenFOAM results</h1>',
         '<p class="muted">Cases 1–5, 6–10, 11–20 and 21–25 have the same flow, so only cases '
         '1, 6, 11 and 21 are computed. One page per case, with the results ordered as the '
         'sections of the report template.</p>',
         '<table><tr><th>Case</th><th>Same flow as</th><th>Meshes</th><th>Status</th>'
         '<th>Iterations</th><th>Settings</th><th>OpenFOAM</th></tr>']
    ncases = 0
    for cdir in sorted(glob.glob(os.path.join(results_root, 'Case_*'))):
        sums = []
        for jf in glob.glob(os.path.join(cdir, '*', 'summary.json')):
            with open(jf) as f:
                sums.append(json.load(f))
        if not sums or not os.path.isfile(os.path.join(cdir, 'index.html')):
            continue
        ncases += 1
        sums.sort(key=lambda s: s['mesh'] != 'coarse')
        s = sums[0]
        c = cd.get_case(s['case'])
        ok = all(x['status'] == 'converged' for x in sums)
        name = os.path.basename(cdir)
        b.append(f'<tr><td><a href="{name}/index.html">Case {s["case"]}</a></td>'
                 f'<td>{c["same"][0]}-{c["same"][-1]}</td>'
                 f'<td>{_e(", ".join(x["mesh"] for x in sums))}</td>'
                 f'<td>{"<span class=ok>all converged</span>" if ok else "<span class=bad>check</span>"}'
                 f'</td><td>{_e(", ".join(str(x["iterations"]) for x in sums))}</td>'
                 f'<td>{_e(s["settings"])}</td><td class="muted">{_e(s["openfoam"])}</td></tr>')
    b.append('</table>')
    if not ncases:
        b.append('<p class="muted">No post-processed cases.</p>')
    with open(os.path.join(results_root, 'index.html'), 'w') as f:
        f.write(_page('Task 3 OpenFOAM results', '\n'.join(b)))
