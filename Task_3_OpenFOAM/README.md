# MTF073 Task 3 in OpenFOAM

This folder sets up, runs and post-processes the Task 3 cases (2D steady, incompressible,
laminar flow) in OpenFOAM, so that the results can be compared with your own Python code.
Cases 1–5, 6–10, 11–20 and 21–25 have the same flow (they differ only in the temperature
boundary conditions of Task 2), so only cases 1, 6, 11 and 21 are computed.

All cases are created from a **single base case** (`baseCase/`), which the script
`t3foam.py` copies and modifies for each case and mesh. The post-processing produces the
figures and numbers asked for in the Task 3 report template, in the same style as the
course Python code. You can browse them in a web browser.

## Requirements

- OpenFOAM-v2606 from openfoam.com (ESI-OpenCFD), installed as in
  [01_Install_OpenFOAM-v2606_WSL.md](../01_Install_OpenFOAM-v2606_WSL.md). The versions
  from openfoam.org (OpenFOAM-12, 13, …) are **not** supported.
- A C++ compiler, which OpenFOAM uses to compile the case-specific code at run time
  (this is normally available wherever OpenFOAM is installed).
- Python 3 with NumPy and Matplotlib.
- The files `meshes.zip` and `velocityData.zip`, and the reference results
  `Task_3_Reference_results*.zip`, which are included in this folder.

## Quick start

See [Task_3_02_all_cases.md](../Task_3_02_all_cases.md) for a step-by-step description.

```bash
./t3foam.py 11                                 # set up, run and post-process case 11
```
OpenFOAM must be activated in the terminal (automatic with the installation in
[01_Install_OpenFOAM-v2606_WSL.md](../01_Install_OpenFOAM-v2606_WSL.md)), or given with
`--foam /path/to/OpenFOAM-vXXXX`.
Then open `results/index.html` (or `results/Case_11/index.html`) in a web browser.

## Usage

```bash
./t3foam.py 16                       # case 16 has the same flow as case 11: runs case 11
./t3foam.py all -j 8                 # cases 1, 6, 11 and 21, 8 runs in parallel (about 1 minute)
./t3foam.py 11 --setup-only          # only set up the OpenFOAM cases
./t3foam.py 11 --no-post             # set up and run, but no post-processing
./t3foam.py 11 --post-only           # post-process existing runs again
./t3foam.py 11 --meshes coarse       # only the coarse mesh
./t3foam.py 11 --settings optimal    # efficient OpenFOAM settings instead of the course settings
./t3foam.py 11 --alphaUV 0.5 --alphaP 0.3 --nLinSolIter_pp 10
./t3foam.py --clean 11               # remove runs/Case_11 and results/Case_11
./t3foam.py --clean all              # remove everything generated (same as ./Allclean)
./t3foam.py -h                       # all options
```

Existing run directories are overwritten after you confirm, or without asking if you
give `--force`.

`npzToFoam.py` converts the mesh of a case to OpenFOAM on its own:
```bash
./npzToFoam.py 11 coarse myCase      # writes myCase/constant/polyMesh
```
As required in the task, the inlet and outlets are set by their positions (see
`caseDefinitions.py`), not from the reference velocity. The boundary faces are put in the
patches `inlet`, `outlet`, and the walls `south` (y = 0), `east` (x = L), `north` (y = H)
and `west` (x = 0), plus `frontAndBack` (`empty`, which makes the case 2D). The mesh is
0.1 m thick, as in Task 1. All flow rates are divided by the thickness, so they are per unit depth.

## Generated files

```
runs/Case_11/coarse/              complete OpenFOAM case (logs, results, Allrun, Allclean)
runs/Case_11/fine/                ...
results/index.html                overview of all post-processed cases
results/Case_11/index.html        all results of case 11, ordered as the report sections
results/Case_11/<mesh>/figures/   figures of each run
results/Case_11/<mesh>/summary.txt, summary.json   key numbers of each run
results/Case_11/comparison/       case sketch and mesh study figures
results/Case_11/reference/        reference figures from the course Python code
```

Everything is generated inside `runs/` and `results/`. `./Allclean` removes both.

### What is shown, by report section

| Report section | Results |
|---|---|
| 1 Case description | table and sketch of the domain and boundary conditions |
| 3 Validation | OpenFOAM next to each reference result: velocity along the horizontal centreline, u, v and p contours, velocity vectors, residuals, mesh; difference from the reference velocity field |
| 4.1 Velocity and pressure | velocity vectors, u, v and p contours, flow through the inlet and outlets, global continuity error |
| 5.1 Normalized residuals | resU, resV and resCon vs iteration |
| 6 Mesh study | mesh table, u, v and p along y = H/2 on both meshes, iterations, maximum pressure and flow split |

## How the cases are set up in OpenFOAM

Look at the files of a run directory, e.g. `runs/Case_11/coarse/`, together with this
description. A case can be rerun by hand with `./Allclean; ./Allrun` in that directory.

**Solver.** All cases use the standard solver `simpleFoam` with
`simulationType laminar` (`constant/turbulenceProperties`). It solves the steady,
incompressible Navier-Stokes equations with the SIMPLE algorithm on a collocated mesh,
with the kinematic viscosity ν = μ/ρ (`constant/transportProperties`) and the kinematic
pressure p/ρ (the same as p with ρ = 1).

**Parameters.** `system/caseParameters` contains L, H, resTol, nLinSolIter_uv,
nLinSolIter_pp, alphaUV, alphaP and maxIter, and a description of the case.

The cases are set up in the same way as in
[Task_3_01_OpenFOAM_tutorial.md](../Task_3_01_OpenFOAM_tutorial.md):

**Boundary conditions** (`0.orig/U` and `0.orig/p`):
- Inlet: U = 1 m/s into the domain (`fixedValue`), zero pressure gradient.
- Outlets: p = 0 (`fixedValue`), zero velocity gradient. The flux through the outlet faces
  is computed by the pressure equation.
- Walls: no slip (`noSlip`), zero pressure gradient.
- Initial values U = 0 and p = 0.

**Discretization** (`system/fvSchemes`): `bounded Gauss upwind` for convection (`bounded`
removes the continuity error from the central coefficient, as in the course code),
`Gauss linear orthogonal` for diffusion, and `Gauss linear` for the pressure gradient.

**Numerical settings.**
- `--settings course` (default) mimics the course code. The course code sweeps in two
  directions in each of its linear solver iterations, so OpenFOAM does
  2·nLinSolIter_pp = 60 Gauss-Seidel sweeps for the pressure and 2·nLinSolIter_uv = 6
  for the velocity in each SIMPLE iteration. The under-relaxation factors are
  alphaUV = 0.7 (implicit, momentum) and alphaP = 0.5 (explicit, pressure). The
  iterations stop when resU, resV and resCon are all below resTol. OpenFOAM needs 3–4 %
  more iterations than the course code with the upwind scheme and Gauss-Seidel (e.g. 240
  instead of about 232 for case 11 on the coarse mesh).
- `--settings optimal` solves the pressure equation with the algebraic multigrid solver
  `GAMG` to a relative tolerance of 0.01 in each SIMPLE iteration. The cases then converge
  in 60–110 SIMPLE iterations on the coarse mesh and 190–350 on the fine mesh, instead of
  240–1000 and 400–1500.

**Convergence monitoring** (`system/courseResiduals`, a coded function object that is the
same in all cases):
- Before the first iteration: F_uv = max(Σ|r_u|, Σ|r_v|), where r_u and r_v are the
  residuals a_P u_P − (Σ a_nb u_nb + S_u) of the momentum equations for the initial
  fields, and F_c = Σ_cells |F_e − F_w + F_n − F_s| for the initial face fluxes, which is
  the inflow.
- After each SIMPLE iteration: resU, resV and resCon for the latest U, p and face fluxes;
  the global continuity error (net outflow divided by inflow); and the volume flow through
  the inlet and through the outlet on each side.
- It writes these to the log file and to `postProcessing/courseResiduals.dat`, and stops
  the run when all residuals are below resTol.

The standard function object `solverInfo` (OpenFOAM's own residuals and number of linear
solver iterations) is also used.

**Reference results.** All files `Task_3_Reference_results*.zip` in this folder are used.
The part of the file name after `Task_3_Reference_results_` tells the momentum scheme and
the pressure correction solver of the course code. The included reference,
`Task_3_Reference_results_upwind_GS.zip`, is computed with the upwind scheme and
Gauss-Seidel (`scheme = 'FOU_CD'`, `linSol_pp = 'GS'`). These settings are used only to be
as similar as possible to the OpenFOAM settings, since the hybrid scheme and TDMA are not
available in OpenFOAM. They are not recommendations: in the course code, hybrid and TDMA
are the default. References with another scheme than upwind are marked as such. The
reference velocity in `velocityData.zip` (the velocity field used in Task 2) is computed
with the hybrid scheme, also in the velocity validation figures of the upwind reference.
The difference shows the effect of the scheme.

**Differences from the course Python code:**
- The hybrid scheme and TDMA are not available in OpenFOAM, so upwind and Gauss-Seidel are
  used, only to have settings as similar as possible to those of the reference.
- OpenFOAM solves an equation for the pressure itself, not for a pressure correction, and
  computes the face fluxes with its own form of the Rhie & Chow interpolation.
- The pressure at the walls and the inlet is the value in the adjacent cell (zero
  gradient). The course code extrapolates it linearly from the two adjacent nodes.
- The laminar viscous stress in OpenFOAM includes the term −div(ν dev2((∇U)ᵀ)), which is
  zero for a velocity field that fulfils continuity, and is not in the course equations.

## Files

| File | Purpose |
|---|---|
| [`Task_3_01_OpenFOAM_tutorial.md`](../Task_3_01_OpenFOAM_tutorial.md) | how to set up such cases by hand in OpenFOAM, without the scripts |
| [`Task_3_02_all_cases.md`](../Task_3_02_all_cases.md) | step-by-step description of how to run all cases with the scripts in this folder |
| `t3foam.py` | main script: setup, run, post-process, clean |
| `caseDefinitions.py` | the cases (fluid properties, inlet and outlet positions) |
| `npzToFoam.py` | conversion of the course mesh to OpenFOAM, with the patches set by position |
| `baseCase/` | the base case. `@@NAME@@` placeholders are replaced by `t3foam.py` |
| `Task3/` | the finished case of `Task_3_01_OpenFOAM_tutorial.md` |
| `t3post/foamReader.py` | reads the OpenFOAM results into node arrays as in the course code |
| `t3post/plots.py` | figures |
| `t3post/postProcess.py` | post-processing of all runs of a case |
| `t3post/htmlReport.py` | HTML pages |
| `meshes.zip` | the meshes of the 25 cases (the same as in Task 2) |
| `velocityData.zip` | the velocity fields of the course code (hybrid), used for validation |
| `Task_3_Reference_results*.zip` | the reference results of the course Python code |
| `Allclean` | removes everything generated |

---

© 2026 Håkan Nilsson. Licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
