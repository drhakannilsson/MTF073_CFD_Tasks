# MTF073 Task 2 in OpenFOAM

This folder sets up, runs and post-processes the 25 cases of Task 2 (2D convection-diffusion
with a given velocity field) in OpenFOAM, so that the results can be compared with your own
Python code.

All cases are created from a **single base case** (`baseCase/`), which the script
`t2foam.py` copies and modifies for each case number and simulation. The post-processing
produces the figures and numbers asked for in the Task 2 report template, in the same
style as the course Python code. You can browse them in a web browser.

## Requirements

- OpenFOAM-v2606 from openfoam.com (ESI-OpenCFD), installed as in
  [01_Install_OpenFOAM-v2606_WSL.md](../01_Install_OpenFOAM-v2606_WSL.md). The versions
  from openfoam.org (OpenFOAM-12, 13, …) are **not** supported.
- A C++ compiler, which OpenFOAM uses to compile the case-specific code at run time
  (this is normally available wherever OpenFOAM is installed).
- Python 3 with NumPy and Matplotlib.
- The files `meshes.zip` and `velocityData.zip`, and the reference results
  `Task_2_Reference_results_*.zip`, which are included in this folder.

## Quick start

See [Task_2_02_all_cases.md](../Task_2_02_all_cases.md) for a step-by-step description.

```bash
./t2foam.py 5                                  # set up, run and post-process case 5
```
OpenFOAM must be activated in the terminal (automatic with the installation in
[01_Install_OpenFOAM-v2606_WSL.md](../01_Install_OpenFOAM-v2606_WSL.md)), or given with
`--foam /path/to/OpenFOAM-vXXXX`.
Then open `results/index.html` (or `results/Case_05/index.html`) in a web browser.

## Usage

```bash
./t2foam.py 5                        # one case
./t2foam.py 1-5 12 21-23 -j 8        # lists and ranges, 8 runs in parallel
./t2foam.py all -j 12                # all 25 cases (about 4 minutes on 12 cores)
./t2foam.py 7 --setup-only           # only set up the OpenFOAM cases
./t2foam.py 7 --no-post              # set up and run, but no post-processing
./t2foam.py 7 --post-only            # post-process existing runs again
./t2foam.py 7 --sims coarse_dt1,coarse_dt0.5,coarse_dt0.25   # time step study
./t2foam.py 7 --sims coarse_dt0.05 --scheme central           # central scheme
./t2foam.py 7 --settings optimal     # efficient OpenFOAM settings instead of the course settings
./t2foam.py 7 --resTol 1e-5 --nLinSolIter 5
./t2foam.py --clean 7                # remove runs/Case_07 and results/Case_07
./t2foam.py --clean all              # remove everything generated (same as ./Allclean)
./t2foam.py -h                       # all options
```

Existing run directories are overwritten after you confirm, or without asking if you
give `--force`.

### Simulations

| Name | Simulation |
|---|---|
| `coarse_steady`, `fine_steady` | steady, on the coarse or fine mesh of the case |
| `coarse_dt1`, `fine_dt0.5`, … | unsteady, with the given time step, until `--endTime` (default 100 s) |

The default is `coarse_steady,fine_steady,coarse_dt1`, which corresponds to the reference
results, and covers the validation, the mesh study and the time evolution. With
`--scheme central`, the directory names get the suffix `_central`.

`npzToFoam.py` converts the mesh and velocity field of a case to OpenFOAM on its own:
```bash
./npzToFoam.py 5 coarse myCase       # writes myCase/constant/polyMesh and myCase/0.orig/U
```
The boundary faces are put in patches according to the velocity in the boundary nodes:
`inlet` (velocity into the domain), `outlet` (velocity out of the domain), and the walls
`south` (y = 0), `east` (x = L), `north` (y = H) and `west` (x = 0), plus `frontAndBack`
(`empty`, which makes the case 2D). The mesh is 0.1 m thick, as in Task 1.
All heat rates are divided by the thickness, so they are per unit depth.

## Generated files

```
runs/Case_05/coarse_steady/       complete OpenFOAM case (logs, results, Allrun, Allclean)
runs/Case_05/fine_steady/         ...
results/index.html                overview of all post-processed cases
results/Case_05/index.html        all results of case 5, ordered as the report sections
results/Case_05/<sim>/figures/    figures of each simulation
results/Case_05/<sim>/summary.txt, summary.json   key numbers of each simulation
results/Case_05/comparison/       case sketch, mesh study and time step study figures
results/Case_05/reference/        reference figures from the course Python code
```

Everything is generated inside `runs/` and `results/`. `./Allclean` removes both.

### What is shown, by report section

| Report section | Results |
|---|---|
| 1 Case description | table and sketch of the domain and boundary conditions, velocity vectors |
| 3 Validation | OpenFOAM next to each matching reference result: temperature, wall-normal heat flux, probe values over time, residuals, Scarborough criterion, velocity, mesh |
| 4.1 Temperature and heat flow | temperature, wall-normal heat flux, diffusive heat flux vectors, heat rates through each patch and from the continuity error |
| 4.3 Scarborough criterion | Σ\|a_nb\|/\|a_P\| from the OpenFOAM matrix |
| 5 Convergence | normalized residual, monitored temperatures, heat rates vs iteration or time |
| 6 Mesh study | mesh table, centreline profiles, values at the probes, extrema and heat rates on both meshes |
| 7 Time step study | monitored temperatures vs time for all time steps, with the steady values |

## How the cases are set up in OpenFOAM

Look at the files of a run directory, e.g. `runs/Case_05/coarse_steady/`, together with
this description. A case can be rerun by hand with `./Allclean; ./Allrun` in that
directory.

**Solver.** All cases use the standard solver `scalarTransportFoam`, which solves
`ddt(T) + div(phi,T) - laplacian(DT,T) = 0` with a given velocity field `U` and the face
fluxes `phi` from U linearly interpolated to the faces. This is the course equation
divided by ρ, with DT = k/(ρc_p) (`constant/transportProperties`). The time derivative is
either switched off (`steadyState`, each "time step" is one iteration) or fully implicit
(`Euler`).

**Parameters.** `system/caseParameters` contains L, H, resTol, nLinSolIter, maxIter,
deltaT and endTime, and a description of the case.

The cases are set up in the same way as in
[Task_2_01_OpenFOAM_tutorial.md](../Task_2_01_OpenFOAM_tutorial.md):

**Boundary conditions** (`0.orig/T`; `0/T` is created from it by `./Allrun`):
- Inlet and walls with T given: `fixedValue`.
- Outlets and walls with dT/dn = 0: `zeroGradient`.
- Walls with a heat flux q_in into the domain: `fixedGradient` with the gradient q_in/k.
- T given on half of a wall (cases 9 and 10): `uniformMixed`, with an expression for the
  value fraction (1 where T is given, 0 where dT/dn = 0).

**Discretization** (`system/fvSchemes`): `bounded Gauss upwind` (or `bounded Gauss linear`
for the central scheme) for convection. `bounded` removes the continuity error from the discretized
equation, as required in the task. Face fluxes from a linear interpolation of the given
nodal velocity to the faces do not fulfil continuity. `Gauss linear
orthogonal` for diffusion.

**Numerical settings.**
- `--settings course` (default) mimics the course code. The course code sweeps in two
  directions in each of its `nLinSolIter` linear solver iterations, so OpenFOAM does
  2·nLinSolIter Gauss-Seidel sweeps (`smoothSolver` with the `GaussSeidel` smoother).
  - Steady: 2·nLinSolIter sweeps per iteration, until ε < resTol.
  - Unsteady: in each time step, blocks of 2·nLinSolIter sweeps until ε < resTol. With
    `norm none`, the linear solver uses the non-normalized residual, so its tolerance
    is resTol·F. It is set by `courseResiduals` before the first time step. With `log 2`,
    the linear solver prints its residual after each block, which gives ε after each
    iteration for the residual plot.

  With the default nLinSolIter = 1, as in the course code, OpenFOAM needs the same number of
  iterations as the course code, e.g. 128 (coarse, steady), 399 (fine, steady) and about 510
  in total (coarse, Δt = 1 s) for case 18.
- `--settings optimal` solves the linear system of each iteration or time step to machine
  accuracy with `PBiCGStab` (the matrix is not symmetric, because of convection). The
  equation is linear, so a steady case converges in a single iteration.

**Convergence monitoring** (`system/courseResiduals`, a coded function object that is
the same in all cases):
- Before the first iteration: F = Σ|a_P T_P − (Σ a_nb T_nb + S_u)| for the initial
  temperature, as in the course code. F is kept constant. It also computes the
  Scarborough criterion Σ|a_nb|/|a_P|, with only the neighbours inside the domain, as in
  the course code (field `scarborough`).
- After each iteration (time step): ε = Σ|a_P T_P − (Σ a_nb T_nb + S_u)|/F for the latest
  temperature; the heat rates into the domain through each patch (convection ρc_pT_b·(velocity
  into the domain) plus diffusion k dT/dn); the heat source from the omitted continuity error,
  ρc_pT_P·(net volume flux out of cell P); and their sum, which is zero for a converged
  steady solution. Steady: it stops the run when ε < resTol, or when the iterations
  diverge.
- It writes these to the log file and to `postProcessing/courseResiduals.dat`, and creates
  the fields `q = −k grad(T)` and `qWall = −k dT/dn` (at the boundary faces, out of the
  domain).

The standard function objects `probes` (monitored temperatures, interpolated with
`cellPoint`) and `solverInfo` (the linear solver residuals and number of sweeps) are also
used. They are written to `postProcessing/`.

**Reference results.** All files `Task_2_Reference_results_*.zip` in this folder are used.
The file name tells the mesh, steady or time step, and the convection scheme of the course
code, e.g. `Task_2_Reference_results_coarse_steady_upwind_GS.zip` or
`Task_2_Reference_results_coarse_deltaT_1_endTime_100_upwind_GS.zip`. Each simulation is
compared with all reference results for the same mesh and the same steady or time step.
The included references use the upwind scheme and Gauss-Seidel. References with another convection scheme (if you add any) are marked as such.

**Differences from the course Python code:**
- The hybrid scheme and TDMA are not available in OpenFOAM.
- OpenFOAM sweeps through the cells in the same order in both Gauss-Seidel sweeps of a
  linear solver iteration, while the course code changes direction.
- The probe values are interpolated by OpenFOAM (`cellPoint`), not exactly as in the
  course code. The final values are also given with bilinear interpolation between the
  nodes.

## Files

| File | Purpose |
|---|---|
| [`Task_2_01_OpenFOAM_tutorial.md`](../Task_2_01_OpenFOAM_tutorial.md) | how to set up such cases by hand in OpenFOAM, without the scripts |
| [`Task_2_02_all_cases.md`](../Task_2_02_all_cases.md) | step-by-step description of how to run all cases with the scripts in this folder |
| `t2foam.py` | main script: setup, run, post-process, clean |
| `caseDefinitions.py` | the 25 cases (fluid properties, inlet temperature, wall boundary conditions, monitoring points) |
| `npzToFoam.py` | conversion of the course mesh and velocity field to OpenFOAM |
| `baseCase/` | the base case. `@@NAME@@` placeholders are replaced by `t2foam.py` |
| `Task2/` | the finished case of `Task_2_01_OpenFOAM_tutorial.md` |
| `t2post/foamReader.py` | reads the OpenFOAM results into node arrays as in the course code |
| `t2post/plots.py` | figures |
| `t2post/postProcess.py` | post-processing of all runs of a case |
| `t2post/htmlReport.py` | HTML pages |
| `meshes.zip`, `velocityData.zip` | the meshes and velocity fields of the 25 cases |
| `Task_2_Reference_results_*.zip` | the reference results of the course Python code |
| `Allclean` | removes everything generated |

---

© 2026 Håkan Nilsson. Licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
