"""
postProcess.py - post-process all runs of the given cases:

    results/Case_XX/<mesh>/figures/*.png      figures for each run
    results/Case_XX/<mesh>/summary.json       key numbers for each run
    results/Case_XX/<mesh>/summary.txt        the same, human readable
    results/Case_XX/comparison/*.png          case sketch and mesh study
    results/Case_XX/reference/<set>/*.png     reference results (course Python code)
    results/Case_XX/index.html                everything for the case, by report section
    results/index.html                        overview of all cases

Reference results are taken from the files Task_3_Reference_results*.zip in
the data directory. The part of the file name after
"Task_3_Reference_results_" tells the momentum scheme and the pressure
correction solver, e.g. Task_3_Reference_results_upwind_GS.zip. A file
without it (Task_3_Reference_results.zip) is taken as hybrid with TDMA.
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
from t3post import htmlReport, plots  # noqa: E402
from t3post.foamReader import RunData  # noqa: E402


def reference_sets(data_dir):
    """All reference zips: list of dicts with scheme, solver, label and path."""
    out = []
    for p in sorted(glob.glob(os.path.join(data_dir, 'Task_3_Reference_results*.zip'))):
        m = re.fullmatch(r'Task_3_Reference_results(?:_(\w+?))?\.zip', os.path.basename(p))
        if not m:
            continue
        rest = (m.group(1) or 'hybrid_TDMA').split('_')
        out.append({'scheme': rest[0], 'solver': ' '.join(rest[1:]),
                    'label': '_'.join(rest), 'path': p})
    return out


def extract_reference(n, mesh, ref, outdir):
    """Extract the figures of case n and mesh. Returns {key: relative path}."""
    files = {}
    d = os.path.join(outdir, ref['label'])
    with zipfile.ZipFile(ref['path']) as z:
        for member in z.namelist():
            m = re.search(rf'(?:^|/)Case_{n}_{mesh}_(\w+)\.png$', member)
            if m:
                os.makedirs(d, exist_ok=True)
                fn = os.path.basename(member)
                with open(os.path.join(d, fn), 'wb') as f:
                    f.write(z.read(member))
                files[m.group(1)] = f"reference/{ref['label']}/{fn}"
    return files


def summary_text(s):
    lines = [f"Case {s['case']}, {s['mesh']} mesh, {s['settings']} settings",
             f"OpenFOAM: {s['openfoam']}",
             f"Status: {s['status']} after {s['iterations']} SIMPLE iterations "
             f"(resTol = {s['resTol']:g})",
             f"Final residuals: resU = {s['resU']:.4g}, resV = {s['resV']:.4g}, "
             f"resCon = {s['resCon']:.4g} (F_uv = {s['F_uv']:.6g}, F_c = {s['F_c']:.6g})",
             f"Global continuity error (net outflow/inflow) = {s['globalContinuityError']:.4g}",
             f"Inflow = {s['inflow']:.6g} m2/s"]
    for w, q in s['outflow'].items():
        lines.append(f"Outflow {w:5s} = {q:.6g} m2/s ({100*q/s['inflow']:.2f} %)")
    lines.append(f"p min / max = {s['pMin']:.6g} / {s['pMax']:.6g} Pa")
    if 'diffRef' in s:
        d = s['diffRef']
        lines.append(f"Difference from the reference velocity (velocityData.zip): "
                     f"u max {d['u_max']:.4g}, rms {d['u_rms']:.4g}; "
                     f"v max {d['v_max']:.4g}, rms {d['v_rms']:.4g} m/s")
    mi = s['meshInfo']
    lines.append(f"Mesh: {mi['nx']} x {mi['ny']} cells, dx = {mi['dx_min']:.4g}..{mi['dx_max']:.4g}, "
                 f"dy = {mi['dy_min']:.4g}..{mi['dy_max']:.4g}, max adjacent size ratio "
                 f"{mi['max_ratio_x']:.3f} (x), {mi['max_ratio_y']:.3f} (y)")
    return '\n'.join(lines) + '\n'


def process_case(n, runs_root, results_root, data_dir):
    case = cd.get_case(n)
    outdir = os.path.join(results_root, f"Case_{n:02d}")
    os.makedirs(outdir, exist_ok=True)
    runs, errors = [], []
    for jf in sorted(glob.glob(os.path.join(runs_root, f"Case_{n:02d}", '*', 't3foam.json'))):
        rd = os.path.dirname(jf)
        try:
            runs.append(RunData(rd, data_dir))
        except Exception as e:  # noqa: BLE001
            errors.append((os.path.basename(rd), str(e)))
    runs.sort(key=lambda r: r.mesh != 'coarse')

    refs = reference_sets(data_dir)
    run_items = []
    for r in runs:
        rdir = os.path.join(outdir, r.mesh)
        figs = plots.run_plots(r, os.path.join(rdir, 'figures'))
        s = r.summary()
        with open(os.path.join(rdir, 'summary.json'), 'w') as f:
            json.dump(s, f, indent=1)
        with open(os.path.join(rdir, 'summary.txt'), 'w') as f:
            f.write(summary_text(s))
        rr = []
        for ref in sorted(refs, key=lambda x: x['scheme'] != 'upwind'):
            files = extract_reference(n, r.mesh, ref, os.path.join(outdir, 'reference'))
            if files:
                rr.append(dict(ref, files=files))
        run_items.append({'run': r, 'summary': s, 'figs': figs, 'refs': rr})

    cdir = os.path.join(outdir, 'comparison')
    os.makedirs(cdir, exist_ok=True)
    comp = {}
    if runs:
        comp['schematic'] = plots.case_schematic(case, runs[0].L, runs[0].H,
                                                 os.path.join(cdir, f'Case_{n}_schematic.png'))
        if len(runs) > 1:
            comp['profiles'] = plots.profile_comparison(
                runs, os.path.join(cdir, f'Case_{n}_profiles.png'))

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
