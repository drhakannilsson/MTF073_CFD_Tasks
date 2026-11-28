#!/usr/bin/env python3
"""
t2foam.py - set up, run and post-process the MTF073 Task 2 cases in OpenFOAM.

Each case number (1-25) and simulation gets its own OpenFOAM case directory,
    runs/Case_XX/<simulation>/
copied from baseCase/ and modified for the case. The post-processing
results (figures, summaries, an HTML page per case) are written to
    results/Case_XX/
and results/index.html links to all of them.

Examples:
    ./t2foam.py 5                          # set up, run and post-process case 5
    ./t2foam.py 1-5 12 21-23 -j 8          # several cases, 8 runs in parallel
    ./t2foam.py all -j 12                  # all 25 cases
    ./t2foam.py 7 --setup-only             # only set up (run ./Allrun in each directory)
    ./t2foam.py 7 --no-post                # set up and run, but no post-processing
    ./t2foam.py 7 --post-only              # only post-process existing runs
    ./t2foam.py 7 --sims coarse_dt1,coarse_dt0.5,coarse_dt0.25   # time step study
    ./t2foam.py 7 --sims coarse_dt0.05 --scheme central          # central scheme
    ./t2foam.py 7 --settings optimal       # efficient OpenFOAM settings
    ./t2foam.py --clean 7                  # remove runs/Case_07 and results/Case_07
    ./t2foam.py --clean all                # remove runs/ and results/ completely

Simulation names:
    <mesh>_steady       steady, on the mesh 'coarse' or 'fine'
    <mesh>_dt<deltaT>   unsteady with time step deltaT, until --endTime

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
DEFAULT_SIMS = 'coarse_steady,fine_steady,coarse_dt1'
SOLVER = 'scalarTransportFoam'
DIV_SCHEMES = {'upwind': 'upwind', 'central': 'linear'}


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------
def parse_case_list(tokens):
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
        if c not in cd.CASES:
            raise SystemExit(f"Case {c} does not exist (valid: 1-25)")
        if c not in out:
            out.append(c)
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
    p.add_argument('--sims', default=DEFAULT_SIMS,
                   help=f"comma-separated simulation names (default: {DEFAULT_SIMS})")
    p.add_argument('--scheme', choices=list(DIV_SCHEMES), default='upwind',
                   help="convection scheme (default: upwind)")
    p.add_argument('--settings', choices=['course', 'optimal'], default='course',
                   help="numerical settings (default: course = Gauss-Seidel as in the Python code)")
    p.add_argument('--resTol', type=float, default=1e-3, help="convergence tolerance (default 1e-3)")
    p.add_argument('--nLinSolIter', type=int, default=1,
                   help="linear solver iterations per iteration, course settings, as in the "
                        "course code: each is two Gauss-Seidel sweeps (default 1)")
    p.add_argument('--maxIter', type=int, default=10000,
                   help="max number of iterations, steady (default 10000)")
    p.add_argument('--endTime', type=float, default=100.0,
                   help="end time [s], unsteady (default 100)")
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
# Simulations
# ---------------------------------------------------------------------------
def parse_sim(name):
    """'coarse_steady' -> ('coarse', None), 'fine_dt0.5' -> ('fine', 0.5)."""
    m = re.fullmatch(r'(coarse|fine)_(steady|dt([0-9.eE+-]+))', name)
    if not m:
        raise SystemExit(f"Unknown simulation '{name}' (use e.g. coarse_steady or coarse_dt1)")
    return m.group(1), (None if m.group(2) == 'steady' else float(m.group(3)))


def sim_list(args):
    sims = [s.strip() for s in args.sims.split(',') if s.strip()]
    for s in sims:
        parse_sim(s)
    return sims


def run_dirname(sim, args):
    return sim if args.scheme == 'upwind' else f"{sim}_{args.scheme}"


# ---------------------------------------------------------------------------
# Case setup
# ---------------------------------------------------------------------------
def fmt(v):
    return repr(float(v))


def t_boundary_entries(case, H):
    out = [f"""    inlet
    {{
        type            fixedValue;
        value           uniform {fmt(case['T_in'])};
    }}
    outlet
    {{
        type            zeroGradient;
    }}"""]
    for w in cd.WALLS:
        bc = case['bc'].get(w)
        if bc is None:
            out.append(f"""    {w}
    {{
        type            zeroGradient;
    }}""")
        elif bc[0] == 'q':
            out.append(f"""    {w}
    {{
        // Heat flux into the domain q_in = {bc[1]:g} W/m2, i.e. k dT/dn = q_in
        // (n points out of the domain): gradient q_in/k
        type            fixedGradient;
        gradient        uniform #eval{{ {fmt(bc[1])}/{fmt(case['k'])} }};
    }}""")
        elif len(bc) == 3:
            cond = '>=' if bc[2] == 'upper' else '<='
            out.append(f"""    {w}
    {{
        // T = {bc[1]:g} where y/H {cond} 0.5 (valueFraction 1), dT/dn = 0 elsewhere
        // (valueFraction 0)
        type            uniformMixed;
        uniformValue    constant {fmt(bc[1])};
        uniformGradient constant 0;
        uniformValueFraction
        {{
            type        expression;
            variables   ("H = {fmt(H)}");
            expression  #{{ (pos().y()/H {cond} 0.5) ? 1 : 0 #}};
        }}
        value           uniform {fmt(bc[1])};
    }}""")
        else:
            out.append(f"""    {w}
    {{
        type            fixedValue;
        value           uniform {fmt(bc[1])};
    }}""")
    return '\n'.join(out)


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


def setup_run(n, sim, args):
    case = cd.get_case(n)
    mesh, deltaT = parse_sim(sim)
    run_dir = os.path.join(args.runs, f"Case_{n:02d}", run_dirname(sim, args))
    if os.path.exists(run_dir):
        shutil.rmtree(run_dir)
    shutil.copytree(BASECASE, run_dir)
    x, y, u, v = npzToFoam.load_case(n, mesh, args.data)
    patches = npzToFoam.write_case(run_dir, x, y, u, v)
    L, H = float(x[-1]), float(y[-1])

    steady = deltaT is None
    sysd = os.path.join(run_dir, 'system')
    keep = 'optimal' if args.settings == 'optimal' else (
        'course.steady' if steady else 'course.unsteady')
    os.rename(os.path.join(sysd, f'fvSolution.{keep}'), os.path.join(sysd, 'fvSolution'))
    for other in ('course.steady', 'course.unsteady', 'optimal'):
        f = os.path.join(sysd, f'fvSolution.{other}')
        if os.path.exists(f):
            os.remove(f)

    if steady:
        dt, end, nsteps = 1.0, args.maxIter, args.maxIter
        write_interval = args.maxIter
    else:
        dt, end = deltaT, args.endTime
        nsteps = int(round(end / dt))
        write_interval = max(1, nsteps // 20)

    zmid = 0.5 * npzToFoam.DEFAULT_THICKNESS
    desc = '\n'.join(f"//   {k}: {v}" for k, v in cd.describe(case))
    scheme_name = {'upwind': 'upwind', 'central': 'central (linear interpolation)'}[args.scheme]
    subs = {
        'CASEID': n, 'L': fmt(L), 'H': fmt(H),
        'RESTOL': f"{args.resTol:g}", 'NLINSOLITER': args.nLinSolIter,
        'MAXITER': args.maxIter, 'DELTAT': f"{dt:g}", 'ENDTIME': f"{end:g}",
        'WRITEINTERVAL': write_interval, 'DESCRIPTION': desc,
        'RHO': fmt(case['rho']), 'K': fmt(case['k']), 'CP': fmt(case['cp']),
        'TBOUNDARY': t_boundary_entries(case, H),
        'DDTSCHEME': 'steadyState' if steady else 'Euler',
        'DIVSCHEME': DIV_SCHEMES[args.scheme], 'SCHEMENAME': scheme_name,
        'PROBELOCATIONS': '\n'.join(f"        ({fmt(fx*L)} {fmt(fy*H)} {fmt(zmid)})"
                                    for fx, fy in case['probes']),
        'CASENAME': f"case {n}, {sim}, {args.scheme}, {args.settings} settings",
    }
    for root, _, files in os.walk(run_dir):
        if 'polyMesh' in root:
            continue
        for f in files:
            if f == 'U':
                continue
            substitute(os.path.join(root, f), subs)

    info = {'case': n, 'sim': run_dirname(sim, args), 'mesh': mesh, 'steady': steady,
            'deltaT': dt, 'endTime': end, 'scheme': args.scheme, 'settings': args.settings,
            'resTol': args.resTol, 'nLinSolIter': args.nLinSolIter, 'maxIter': args.maxIter,
            'patches': [p for p in npzToFoam.PATCH_ORDER if patches[p] > 0],
            'meshInfo': npzToFoam.mesh_info(x, y),
            'pointX': list(map(float, x)), 'pointY': list(map(float, y))}
    with open(os.path.join(run_dir, 't2foam.json'), 'w') as f:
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
    with open(os.path.join(run_dir, 't2foam.json')) as f:
        steady = json.load(f)['steady']
    if not steady:
        return 'finished'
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
        from t2post import htmlReport
        htmlReport.write_index(args.results)


# ---------------------------------------------------------------------------
def main():
    args = get_args()
    if args.clean:
        clean(args)
        return
    cases = parse_case_list(args.cases)
    sims = sim_list(args)
    args.runs = os.path.abspath(args.runs)
    args.results = os.path.abspath(args.results)

    run_dirs = [os.path.join(args.runs, f"Case_{n:02d}", run_dirname(s, args))
                for n in cases for s in sims]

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
            for s in sims:
                d = setup_run(n, s, args)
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

    from t2post import postProcess
    postProcess.process(cases, args.runs, args.results, args.data, jobs=args.jobs)
    print(f"\nResults: {os.path.join(args.results, 'index.html')}")


if __name__ == '__main__':
    main()
