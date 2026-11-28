#!/usr/bin/env python3
"""
t3foam.py - set up, run and post-process the MTF073 Task 3 cases in OpenFOAM.

Cases 1-5, 6-10, 11-20 and 21-25 have the same flow, so only cases 1, 6, 11
and 21 are computed. Any other case number runs the case with the same flow.

Each case and mesh gets its own OpenFOAM case directory,
    runs/Case_XX/<mesh>/
copied from baseCase/ and modified for the case. The post-processing
results (figures, summaries, an HTML page per case) are written to
    results/Case_XX/
and results/index.html links to all of them.

Examples:
    ./t3foam.py 11                         # set up, run and post-process case 11
    ./t3foam.py all -j 8                   # cases 1, 6, 11 and 21, 8 runs in parallel
    ./t3foam.py 11 --setup-only            # only set up (run ./Allrun in each directory)
    ./t3foam.py 11 --no-post               # set up and run, but no post-processing
    ./t3foam.py 11 --post-only             # only post-process existing runs
    ./t3foam.py 11 --meshes coarse         # only the coarse mesh
    ./t3foam.py 11 --settings optimal      # efficient OpenFOAM settings
    ./t3foam.py --clean 11                 # remove runs/Case_11 and results/Case_11
    ./t3foam.py --clean all                # remove runs/ and results/ completely

OpenFOAM must be available, either by sourcing its etc/bashrc before
running this script, or with the --foam option.
"""
import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import caseDefinitions as cd  # noqa: E402
import npzToFoam  # noqa: E402

BASECASE = os.path.join(HERE, 'baseCase')
DEFAULT_MESHES = 'coarse,fine'
SOLVER = 'simpleFoam'


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------
def parse_case_list(tokens):
    """Case numbers -> the computed cases (1, 6, 11, 21) with the same flow."""
    cases = []
    for tok in tokens:
        for part in tok.split(','):
            part = part.strip()
            if not part:
                continue
            if part == 'all':
                cases.extend(range(1, 26))
            elif re.fullmatch(r'\d+-\d+', part):
                a, b = map(int, part.split('-'))
                cases.extend(range(a, b + 1))
            elif part.isdigit():
                cases.append(int(part))
            else:
                raise SystemExit(f"Cannot interpret case number '{part}'")
    out = []
    for c in cases:
        try:
            m = cd.flow_case(c)
        except KeyError:
            raise SystemExit(f"Case {c} does not exist (valid: 1-25)")
        if m != c and len(tokens) == 1 and tokens[0] != 'all':
            print(f"Case {c} has the same flow as case {m}, so case {m} is used.")
        if m not in out:
            out.append(m)
    return out


def get_args():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('cases', nargs='*', help="case numbers: e.g. 5, 1-5, 3,7,9, all")
    g = p.add_mutually_exclusive_group()
    g.add_argument('--setup-only', action='store_true', help="only set up the cases")
    g.add_argument('--no-post', action='store_true', help="set up and run, no post-processing")
    g.add_argument('--post-only', action='store_true', help="only post-process existing runs")
    g.add_argument('--clean', action='store_true',
                   help="remove everything generated for the given cases ('all' = everything)")
    p.add_argument('--meshes', default=DEFAULT_MESHES,
                   help=f"comma-separated meshes, coarse and/or fine (default: {DEFAULT_MESHES})")
    p.add_argument('--settings', choices=['course', 'optimal'], default='course',
                   help="numerical settings (default: course = Gauss-Seidel as in the Python code)")
    p.add_argument('--resTol', type=float, default=1e-3, help="convergence tolerance (default 1e-3)")
    p.add_argument('--nLinSolIter_uv', type=int, default=3,
                   help="linear solver iterations for u/v per SIMPLE iteration, course "
                        "settings; each is two Gauss-Seidel sweeps (default 3)")
    p.add_argument('--nLinSolIter_pp', type=int, default=30,
                   help="linear solver iterations for p per SIMPLE iteration, course "
                        "settings; each is two Gauss-Seidel sweeps (default 30)")
    p.add_argument('--alphaUV', type=float, default=0.7, help="under-relaxation of u, v (default 0.7)")
    p.add_argument('--alphaP', type=float, default=0.5, help="under-relaxation of p (default 0.5)")
    p.add_argument('--maxIter', type=int, default=5000,
                   help="max number of SIMPLE iterations (default 5000)")
    p.add_argument('-j', '--jobs', type=int, default=1, help="number of parallel runs")
    p.add_argument('--foam', default=None,
                   help="OpenFOAM installation to source, e.g. /OpenFOAM/OpenFOAM-v2606")
    p.add_argument('--force', action='store_true',
                   help="overwrite existing run directories without asking")
    p.add_argument('--runs', default=os.path.join(HERE, 'runs'), help="run directory root")
    p.add_argument('--results', default=os.path.join(HERE, 'results'), help="results root")
    p.add_argument('--data', default=HERE,
                   help="directory with meshes.zip, velocityData.zip and the reference zips")
    a = p.parse_args()
    if not a.cases:
        p.error("give at least one case number (or 'all')")
    return a


# ---------------------------------------------------------------------------
# Case setup
# ---------------------------------------------------------------------------
def mesh_list(args):
    meshes = [m.strip() for m in args.meshes.split(',') if m.strip()]
    for m in meshes:
        if m not in ('coarse', 'fine'):
            raise SystemExit(f"Unknown mesh '{m}' (use coarse and/or fine)")
    return meshes


def fmt(v):
    return repr(float(v))


def substitute(path, subs):
    with open(path) as f:
        s = f.read()
    for k, v in subs.items():
        s = s.replace(f'@@{k}@@', str(v))
    left = re.findall(r'@@\w+@@', s)
    if left:
        raise RuntimeError(f"{path}: unreplaced placeholders {left}")
    with open(path, 'w') as f:
        f.write(s)


def setup_run(n, mesh, args):
    case = cd.get_case(n)
    run_dir = os.path.join(args.runs, f"Case_{n:02d}", mesh)
    if os.path.exists(run_dir):
        shutil.rmtree(run_dir)
    shutil.copytree(BASECASE, run_dir)
    x, y = npzToFoam.load_mesh(n, mesh, args.data)
    patches = npzToFoam.write_case(run_dir, x, y, case)
    L, H = float(x[-1]), float(y[-1])

    sysd = os.path.join(run_dir, 'system')
    os.rename(os.path.join(sysd, f'fvSolution.{args.settings}'), os.path.join(sysd, 'fvSolution'))
    for other in ('course', 'optimal'):
        f = os.path.join(sysd, f'fvSolution.{other}')
        if os.path.exists(f):
            os.remove(f)

    ux, uy = case['inlet'][3]
    desc = '\n'.join(f"//   {k}: {v}" for k, v in cd.describe(case))
    subs = {
        'CASEID': n, 'L': fmt(L), 'H': fmt(H),
        'RESTOL': f"{args.resTol:g}", 'NLINSOLITERUV': args.nLinSolIter_uv,
        'NLINSOLITERPP': args.nLinSolIter_pp, 'ALPHAUV': f"{args.alphaUV:g}",
        'ALPHAP': f"{args.alphaP:g}", 'MAXITER': args.maxIter, 'DESCRIPTION': desc,
        'RHO': fmt(case['rho']), 'MU': fmt(case['mu']),
        'UINLET': f"({ux:g} {uy:g} 0)",
        'CASENAME': f"case {n} (same flow as cases {case['same'][0]}-{case['same'][-1]}), "
                    f"{mesh} mesh, {args.settings} settings",
    }
    for root, _, files in os.walk(run_dir):
        if 'polyMesh' in root:
            continue
        for f in files:
            substitute(os.path.join(root, f), subs)

    info = {'case': n, 'mesh': mesh, 'settings': args.settings, 'resTol': args.resTol,
            'nLinSolIter_uv': args.nLinSolIter_uv, 'nLinSolIter_pp': args.nLinSolIter_pp,
            'alphaUV': args.alphaUV, 'alphaP': args.alphaP, 'maxIter': args.maxIter,
            'patches': [p for p in npzToFoam.PATCH_ORDER if patches[p] > 0],
            'meshInfo': npzToFoam.mesh_info(x, y),
            'pointX': list(map(float, x)), 'pointY': list(map(float, y))}
    with open(os.path.join(run_dir, 't3foam.json'), 'w') as f:
        json.dump(info, f, indent=1)
    return run_dir


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------
def foam_prefix(args):
    if args.foam:
        bashrc = os.path.join(args.foam, 'etc', 'bashrc')
        if not os.path.isfile(bashrc):
            raise SystemExit(f"Cannot find {bashrc}")
        return f'. "{bashrc}" > /dev/null 2>&1; '
    if not os.environ.get('WM_PROJECT_DIR'):
        raise SystemExit("OpenFOAM is not activated in this terminal. Check with foamVersion "
                         "(see 01_Install_OpenFOAM-v2606_WSL.md), or use "
                         "--foam /path/to/OpenFOAM-vXXXX")
    return ''


def check_foam(args):
    out = subprocess.run(['bash', '-c', foam_prefix(args) +
                          f'echo "$WM_PROJECT_VERSION"; command -v {SOLVER}'],
                         capture_output=True, text=True).stdout.split()
    if len(out) < 2:
        raise SystemExit(f"{SOLVER} not found - is OpenFOAM properly sourced?")
    version = out[0]
    if not version.startswith('v'):
        print(f"WARNING: OpenFOAM-{version} is not an ESI-OpenCFD version (vYYMM). "
              "These cases are made for OpenFOAM-v2606 and may not work.")
    return version


def run_case(run_dir, args):
    t0 = time.time()
    p = subprocess.run(['bash', '-c', foam_prefix(args) + './Allrun'], cwd=run_dir,
                       capture_output=True, text=True)
    return run_dir, run_status(run_dir), time.time() - t0, p.stdout + p.stderr


def run_status(run_dir):
    log = os.path.join(run_dir, f'log.{SOLVER}')
    if not os.path.isfile(log):
        return 'not run'
    with open(log, errors='replace') as f:
        txt = f.read()
    if 'FOAM FATAL' in txt or not re.search(r'^End\s*$', txt, re.M):
        return 'FAILED'
    if 'courseResiduals: diverged' in txt:
        return 'DIVERGED'
    return 'converged' if 'courseResiduals: converged' in txt else 'NOT converged (maxIter)'


# ---------------------------------------------------------------------------
# Clean
# ---------------------------------------------------------------------------
def clean(args):
    if args.cases == ['all']:
        for d in (args.runs, args.results):
            if os.path.isdir(d):
                print(f"Removing {d}")
                shutil.rmtree(d)
        return
    for n in parse_case_list(args.cases):
        for d in (os.path.join(args.runs, f"Case_{n:02d}"),
                  os.path.join(args.results, f"Case_{n:02d}")):
            if os.path.isdir(d):
                print(f"Removing {d}")
                shutil.rmtree(d)
    if os.path.isdir(args.results):
        from t3post import htmlReport
        htmlReport.write_index(args.results)


# ---------------------------------------------------------------------------
def main():
    args = get_args()
    if args.clean:
        clean(args)
        return
    cases = parse_case_list(args.cases)
    meshes = mesh_list(args)
    args.runs = os.path.abspath(args.runs)
    args.results = os.path.abspath(args.results)

    run_dirs = [os.path.join(args.runs, f"Case_{n:02d}", m) for n in cases for m in meshes]

    if not args.post_only:
        # Check OpenFOAM before anything is set up (existing runs are overwritten)
        version = None if args.setup_only else check_foam(args)
        existing = [d for d in run_dirs if os.path.exists(d)]
        if existing and not args.force:
            print(f"{len(existing)} run directories already exist and will be overwritten, e.g.\n"
                  f"  {existing[0]}")
            if not sys.stdin.isatty() or input("Continue? [y/N] ").strip().lower() != 'y':
                raise SystemExit("Aborted (use --force to overwrite without asking)")
        for n in cases:
            for m in meshes:
                d = setup_run(n, m, args)
                print(f"Set up {os.path.relpath(d, HERE)}")
        if args.setup_only:
            print("\nSetup done. Run a case with ./Allrun in its directory "
                  "(with OpenFOAM sourced),\nor rerun this script without --setup-only.")
            return

        print(f"\nRunning {len(run_dirs)} simulation(s) with OpenFOAM-{version}, "
              f"{args.jobs} in parallel.\n"
              "This takes a while, since each simulation first compiles some code.")
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
            futures = [ex.submit(run_case, d, args) for d in run_dirs]
            for fut in concurrent.futures.as_completed(futures):
                d, status, dt, out = fut.result()
                print(f"  {os.path.relpath(d, args.runs):32s} {status:26s} {dt:6.1f} s")
                if status in ('FAILED', 'not run'):
                    print("    -> see the log.* files in that directory")
        if args.no_post:
            return

    from t3post import postProcess
    postProcess.process(cases, args.runs, args.results, args.data, jobs=args.jobs)
    print(f"\nResults: {os.path.join(args.results, 'index.html')}")


if __name__ == '__main__':
    main()
