"""
postProcess.py - post-process all runs of the given cases:

    results/Case_XX/<simulation>/figures/*.png   figures for each run
    results/Case_XX/<simulation>/summary.json    key numbers for each run
    results/Case_XX/<simulation>/summary.txt     the same, human readable
    results/Case_XX/comparison/*.png             mesh study and time step study
    results/Case_XX/reference/<set>/*.png        reference results (course Python code)
    results/Case_XX/index.html                   everything for the case, by report section
    results/index.html                           overview of all cases

Reference results are taken from the files Task_2_Reference_results_*.zip in
the data directory. The file name tells the mesh, steady or time step, and
the convection scheme, e.g.
    Task_2_Reference_results_coarse_steady_upwind_GS.zip
    Task_2_Reference_results_coarse_deltaT_1_endTime_100_upwind_GS.zip
"""
import concurrent.futures
import glob
import json
import os
import re
import sys
import traceback
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import caseDefinitions as cd  # noqa: E402
from t2post import htmlReport, plots  # noqa: E402
from t2post.foamReader import RunData  # noqa: E402

REF_RE = re.compile(r'Task_2_Reference_results_(coarse|fine)_'
                    r'(steady|deltaT_([0-9.]+)_endTime_([0-9.]+))_(\w+?)\.zip$')


def reference_sets(data_dir):
    """All reference zips: list of dicts with mesh, deltaT (None = steady),
    scheme, label and path."""
    out = []
    for p in sorted(glob.glob(os.path.join(data_dir, 'Task_2_Reference_results_*.zip'))):
        m = REF_RE.search(os.path.basename(p))
        if not m:
            continue
        rest = m.group(5).split('_')
        out.append({'mesh': m.group(1),
                    'deltaT': None if m.group(2) == 'steady' else float(m.group(3)),
                    'endTime': None if m.group(2) == 'steady' else float(m.group(4)),
                    'scheme': rest[0], 'solver': ' '.join(rest[1:]),
                    'label': os.path.basename(p)[len('Task_2_Reference_results_'):-4],
                    'path': p})
    return out


def matching_references(run, refs):
    """Reference sets for the same mesh and the same steady/time step,
    with the same convection scheme first."""
    out = [r for r in refs if r['mesh'] == run.mesh
           and ((run.steady and r['deltaT'] is None)
                or (not run.steady and r['deltaT'] is not None
                    and abs(r['deltaT'] - run.info['deltaT']) < 1e-12
                    and abs(r['endTime'] - run.info['endTime']) < 1e-9))]
    return sorted(out, key=lambda r: r['scheme'] != run.info['scheme'])


def extract_reference(n, ref, outdir):
    """Extract the figures of case n. Returns {key: relative path}."""
    files = {}
    d = os.path.join(outdir, ref['label'])
    with zipfile.ZipFile(ref['path']) as z:
        for member in z.namelist():
            m = re.search(rf'(?:^|/)Case_{n}_{ref["mesh"]}_(\w+)\.png$', member)
            if m:
                os.makedirs(d, exist_ok=True)
                fn = os.path.basename(member)
                with open(os.path.join(d, fn), 'wb') as f:
                    f.write(z.read(member))
                files[m.group(1)] = f"reference/{ref['label']}/{fn}"
    return files


def summary_text(s):
    kind = 'steady' if s['steady'] else f"unsteady, deltaT = {s['deltaT']:g}, endTime = {s['endTime']:g}"
    lines = [f"Case {s['case']}, {s['sim']}: {s['mesh']} mesh, {kind}",
             f"Convection scheme {s['scheme']}, {s['settings']} settings",
             f"OpenFOAM: {s['openfoam']}",
             f"Status: {s['status']} after {s['iterations']} "
             f"{'iterations' if s['steady'] else 'time steps'} "
             f"(epsilon = {s['epsilon']:.4g}, resTol = {s['resTol']:g}, F = {s['F']:.6g})"]
    if s['linearSolverIterations'] is not None:
        lines.append(f"Linear solver iterations in total: {s['linearSolverIterations']}")
    lines.append("Heat rates into the domain [W/m]:")
    for k, v in s['heatRates'].items():
        lines.append(f"    {k:12s} {v: .8g}")
    lines.append(f"    {'sum':12s} {s['heatRateSum']: .8g}")
    lines.append(f"T min / max = {s['Tmin']:.6g} / {s['Tmax']:.6g} K")
    if s['scarborough']:
        lines.append(f"Scarborough criterion min / max = {s['scarborough'][0]:.5g} / "
                     f"{s['scarborough'][1]:.5g}")
    for k, p in enumerate(s['probes']):
        lines.append(f"Probe {k+1} ({p['point'][0]:g}, {p['point'][1]:g}): "
                     f"T = {p['T']:.6g} K (OpenFOAM cellPoint), "
                     f"{p['T_bilinear']:.6g} K (bilinear between nodes)")
    mi = s['meshInfo']
    lines.append(f"Mesh: {mi['nx']} x {mi['ny']} cells, dx = {mi['dx_min']:.4g}..{mi['dx_max']:.4g}, "
                 f"dy = {mi['dy_min']:.4g}..{mi['dy_max']:.4g}, max adjacent size ratio "
                 f"{mi['max_ratio_x']:.3f} (x), {mi['max_ratio_y']:.3f} (y)")
    return '\n'.join(lines) + '\n'


def _order(r):
    return (not r.steady, r.mesh != 'coarse', -r.info['deltaT'], r.sim)


def process_case(n, runs_root, results_root, data_dir):
    case = cd.get_case(n)
    outdir = os.path.join(results_root, f"Case_{n:02d}")
    os.makedirs(outdir, exist_ok=True)
    runs, errors = [], []
    for jf in sorted(glob.glob(os.path.join(runs_root, f"Case_{n:02d}", '*', 't2foam.json'))):
        rd = os.path.dirname(jf)
        try:
            runs.append(RunData(rd))
        except Exception as e:  # noqa: BLE001
            errors.append((os.path.basename(rd), str(e)))
    runs.sort(key=_order)

    refs = reference_sets(data_dir)
    run_items = []
    for r in runs:
        rdir = os.path.join(outdir, r.sim)
        figs = plots.run_plots(r, os.path.join(rdir, 'figures'))
        s = r.summary()
        with open(os.path.join(rdir, 'summary.json'), 'w') as f:
            json.dump(s, f, indent=1)
        with open(os.path.join(rdir, 'summary.txt'), 'w') as f:
            f.write(summary_text(s))
        rr = []
        for ref in matching_references(r, refs):
            files = extract_reference(n, ref, os.path.join(outdir, 'reference'))
            if files:
                rr.append(dict(ref, files=files))
        run_items.append({'run': r, 'summary': s, 'figs': figs, 'refs': rr})

    # Case-level figures
    cdir = os.path.join(outdir, 'comparison')
    os.makedirs(cdir, exist_ok=True)
    comp = {}
    if runs:
        comp['schematic'] = plots.case_schematic(case, runs[0].L, runs[0].H,
                                                 os.path.join(cdir, f'Case_{n}_schematic.png'))
        # Mesh study: steady runs with the same scheme and settings
        steady = [r for r in runs if r.steady]
        groups = {}
        for r in steady:
            groups.setdefault((r.info['scheme'], r.info['settings']), []).append(r)
        comp['mesh'] = []
        for (scheme, settings), rs in groups.items():
            if len({r.mesh for r in rs}) > 1:
                comp['mesh'].append({'runs': [r.sim for r in rs], 'fig': plots.profile_comparison(
                    rs, os.path.join(cdir, f'Case_{n}_profiles_{scheme}_{settings}.png'))})
        # Time step study: unsteady runs on each mesh, with the same scheme
        unsteady = [r for r in runs if not r.steady]
        comp['time'] = []
        for mesh in ('coarse', 'fine'):
            for scheme in sorted({r.info['scheme'] for r in unsteady}):
                rs = [r for r in unsteady if r.mesh == mesh and r.info['scheme'] == scheme]
                if not rs:
                    continue
                st = [r for r in steady if r.mesh == mesh and r.info['scheme'] == scheme
                      and r.status == 'converged']
                comp['time'].append({'runs': [r.sim for r in rs], 'steady': [r.sim for r in st],
                                     'fig': plots.probe_comparison(
                                         rs, st, os.path.join(cdir, f'Case_{n}_probes_{mesh}_{scheme}.png'))})

    htmlReport.write_case_page(outdir, case, run_items, comp, errors)
    return n, len(runs), errors


def process(cases, runs_root, results_root, data_dir, jobs=1):
    os.makedirs(results_root, exist_ok=True)
    print(f"\nPost-processing {len(cases)} case(s)")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max(1, jobs)) as ex:
        futs = {ex.submit(process_case, n, runs_root, results_root, data_dir): n for n in cases}
        for fut in concurrent.futures.as_completed(futs):
            n = futs[fut]
            try:
                _, nruns, errors = fut.result()
                print(f"  Case {n:2d}: {nruns} run(s) post-processed"
                      + (f", {len(errors)} without results" if errors else ''))
                for m, e in errors:
                    print(f"     {m}: {e}")
            except Exception:  # noqa: BLE001
                print(f"  Case {n:2d}: post-processing FAILED")
                traceback.print_exc()
    htmlReport.write_index(results_root)
