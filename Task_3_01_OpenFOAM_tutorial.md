# Setting up a Task 3 case in OpenFOAM

This tutorial shows, step by step, how to set up, run and post-process a 2D steady, incompressible, laminar flow case like those of Task 3 in OpenFOAM. Everything is done with OpenFOAM dictionaries, utilities and function objects.

You are assumed to have done [Task_2_01_OpenFOAM_tutorial.md](Task_2_01_OpenFOAM_tutorial.md). Things that are explained there are not explained again.

The tutorial is for OpenFOAM-v2606, installed as in [01_Install_OpenFOAM-v2606_WSL.md](01_Install_OpenFOAM-v2606_WSL.md).

**The finished case.** The case that you set up in this tutorial is also available, finished, in the directory `Task_3_OpenFOAM/Task3` of the course project. If something doesn't work, you can run it or compare your files with it (see [The finished case](#the-finished-case) at the end).

1. [The tutorial case](#1-the-tutorial-case)
2. [Create the case](#2-create-the-case)
3. [Mesh](#3-mesh)
4. [Velocity and pressure: initial values and boundary conditions](#4-velocity-and-pressure-initial-values-and-boundary-conditions)
5. [Viscosity and laminar flow](#5-viscosity-and-laminar-flow)
6. [Discretization](#6-discretization)
7. [Linear solvers and the SIMPLE algorithm](#7-linear-solvers-and-the-simple-algorithm)
8. [Course residuals](#8-course-residuals)
9. [Iterations, monitoring and results](#9-iterations-monitoring-and-results)
10. [Run the case](#10-run-the-case)
11. [Look at the results](#11-look-at-the-results)
12. [Set up the other cases](#12-set-up-the-other-cases)
13. [Common errors](#13-common-errors)


## 1. The tutorial case

Task 3 computes the velocity and pressure fields that are used in Task 2. Cases 1–5, 6–10, 11–20 and 21–25 have the same flow, since they differ only in the temperature boundary conditions of Task 2. There are therefore only four different flows, computed by cases 1, 6, 11 and 21.

The tutorial case is case 11, on the coarse mesh. It computes the velocity field of cases 11–20, which you used in [Task_2_01_OpenFOAM_tutorial.md](Task_2_01_OpenFOAM_tutorial.md).

| | Tutorial case (case 11) |
|---|---|
| Domain | L = 3, H = 2 |
| Inlet D (north, 1.4 < x < 1.6) | velocity 1 m/s into the domain, U = (0, −1) |
| Outlet B (west, 0 < y < 0.15) | p = 0 |
| Outlet C (east, 0 < y < 0.15) | p = 0 |
| Walls | no slip |
| Fluid properties | ρ = 1, μ = 0.003 |

**The equations and the solver.** The cases are governed by the steady, incompressible, laminar Navier-Stokes equations

    div(ρu) = 0
    div(ρuu) = div(μ grad u) − ∂p/∂x
    div(ρvu) = div(μ grad v) − ∂p/∂y

The standard OpenFOAM solver `simpleFoam` solves them with the SIMPLE algorithm on a collocated mesh, as the course code. It solves the equations divided by ρ, with the kinematic viscosity ν = μ/ρ and the kinematic pressure p/ρ. With ρ = 1, p/ρ is the same as p. `simpleFoam` is normally used for turbulent flow, but runs laminar flow when the turbulence model is switched off (Section 5).

If you are interested, the code of `simpleFoam` is in `$FOAM_SOLVERS/incompressible/simpleFoam`. The momentum equation is set up in `UEqn.H`, and the pressure equation in `pEqn.H`.

**Differences from your Python code.**
- The hybrid scheme and TDMA are not available in OpenFOAM. OpenFOAM has many other, and better, schemes and linear solvers. The OpenFOAM cases therefore use the upwind scheme and Gauss-Seidel. These are chosen only to have settings that are as similar as possible to those in your Python code, so that the results can be compared with your code run with `scheme = 'FOU_CD'` and `linSol_pp = 'GS'`. They are not recommendations: in your code, hybrid and TDMA are the default.
- OpenFOAM solves an equation for the pressure itself, not for a pressure correction p'. The face fluxes are computed with OpenFOAM's own form of the Rhie & Chow interpolation. The converged solution is the same kind of solution, but the convergence history differs.


## 2. Create the case

Copy the `pitzDaily` tutorial of `simpleFoam` to a case directory named `Task3`, go there, remove the files that are not used, and create the directory `0.orig` for the initial values and boundary conditions:
```sh
cp -r $FOAM_TUTORIALS/incompressible/simpleFoam/pitzDaily $FOAM_RUN/Task3
cd $FOAM_RUN/Task3
rm -r 0 system/blockMeshDict system/streamlines
mkdir 0.orig
```
In the next sections, you create or replace the files of the case one at a time. Use `nano` (save with Ctrl+O and Enter, exit with Ctrl+X).


## 3. Mesh

The commands below assume that the course project is cloned to `~/MTF073_CFD_Tasks`. If you have not done so yet, do it as described in [README.md](README.md#get-the-files).

Convert the coarse mesh of case 11 with the script `npzToFoam.py` of the course project:
```sh
~/MTF073_CFD_Tasks/Task_3_OpenFOAM/npzToFoam.py 11 coarse .
checkMesh
```
`npzToFoam.py` writes the mesh in `constant/polyMesh`. `checkMesh` should end with `Mesh OK.`

- **Patches.** As required in the task, the inlet and the outlets are set by their positions (Fig. 1 of the Task 2 description), not from the velocity field of Task 2. The boundary faces are put in the patches `inlet` (inlet D), `outlet` (outlets B and C), and the walls `south` (y = 0), `east` (x = L), `north` (y = H) and `west` (x = 0). See the patches and their number of faces in `constant/polyMesh/boundary`.
- **Cells and nodes.** As in Task 2, the cells are the control volumes of the course code, and the mesh is 0.1 m thick in z, with the front and back faces in the patch `frontAndBack` of type `empty`.


## 4. Velocity and pressure: initial values and boundary conditions

Create the file `0.orig/U`:
```cpp
FoamFile { version 2.0; format ascii; class volVectorField; object U; }

dimensions      [0 1 -1 0 0 0 0];
internalField   uniform (0 0 0);

boundaryField
{
    inlet
    {
        type            fixedValue;
        value           uniform (0 -1 0);
    }
    outlet
    {
        type            zeroGradient;
    }
    "(south|east|north|west)"
    {
        type            noSlip;
    }
    frontAndBack
    {
        type            empty;
    }
}
```
Create the file `0.orig/p`:
```cpp
FoamFile { version 2.0; format ascii; class volScalarField; object p; }

dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0;

boundaryField
{
    outlet
    {
        type            fixedValue;
        value           uniform 0;
    }
    "(inlet|south|east|north|west)"
    {
        type            zeroGradient;
    }
    frontAndBack
    {
        type            empty;
    }
}
```
- **Initial values.** U = 0 and p = 0 in the whole domain, as in the course code.
- **Inlet.** The velocity is given (`fixedValue`): 1 m/s into the domain, i.e. U = (0, −1, 0) at the north boundary.
- **Walls.** `noSlip` gives U = 0.
- **Outlets.** The pressure is given (`fixedValue`, p = 0). The velocity has zero gradient: the boundary value is the value in the adjacent cell. The flux through the outlet faces is computed by the pressure equation, as in the course code.
- **Pressure at the inlet and walls.** `zeroGradient`: the boundary value is the value in the adjacent cell. The course code instead extrapolates it linearly from the two adjacent nodes. It is only used for the pressure gradient in the cells next to the boundary.
- **Dimensions.** The pressure is the kinematic pressure p/ρ, with the unit m²/s².
- **No inflow at the outlets.** As in your Python code, the outlet conditions are made for flow out of the domain.


## 5. Viscosity and laminar flow

Replace the content of `constant/transportProperties` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object transportProperties; }

transportModel  Newtonian;

rho             1;
mu              0.003;

nu              #eval{ $mu/$rho };
```
Replace the content of `constant/turbulenceProperties` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object turbulenceProperties; }

simulationType  laminar;
```
- **`nu`** is the kinematic viscosity ν = μ/ρ, used by `simpleFoam`. `rho` and `mu` are only there to compute it.
- **`simulationType laminar`** switches off the turbulence model. The viscous stress is then the laminar one.


## 6. Discretization

Replace the content of `system/fvSchemes` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object fvSchemes; }

ddtSchemes
{
    default         steadyState;
}
gradSchemes
{
    default         Gauss linear;
}
divSchemes
{
    default         none;
    div(phi,U)      bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes
{
    default         Gauss linear orthogonal;
}
interpolationSchemes
{
    default         linear;
}
snGradSchemes
{
    default         orthogonal;
}
```
- **`steadyState`**: each "time step" is one SIMPLE iteration.
- **`Gauss linear`** for the gradient: the pressure gradient in the momentum equations uses linearly interpolated face values of the pressure, as in the course code.
- **`bounded Gauss upwind`**: the upwind scheme for convection. `bounded` removes the continuity error from the central coefficient a_P. With ΔF = F_e − F_w + F_n − F_s, a_P = Σ a_nb + ΔF without `bounded`. `bounded` subtracts ΔF·u_P (and ΔF·v_P), which gives a_P = Σ a_nb, as in the course code.
- **`div((nuEff*dev2(T(grad(U)))))`** is a part of the laminar viscous stress that the course equations do not have. It is zero for a velocity field that fulfils continuity.
- **`Gauss linear orthogonal`**: diffusion with the face gradient (T_N − T_P)/|d|, as in Tasks 1 and 2.


## 7. Linear solvers and the SIMPLE algorithm

Replace the content of `system/fvSolution` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object fvSolution; }

solvers
{
    p
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         1;
        tolerance       0;
        relTol          0;
        minIter         60;
        maxIter         60;
    }
    U
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         1;
        tolerance       0;
        relTol          0;
        minIter         6;
        maxIter         6;
    }
}

SIMPLE
{
    nNonOrthogonalCorrectors 0;
}

relaxationFactors
{
    equations
    {
        U               0.7;
    }
    fields
    {
        p               0.5;
    }
}
```
- **Linear solvers.** As in the course code, each SIMPLE iteration does a fixed number of Gauss-Seidel sweeps: `nLinSolIter_pp` = 30 for the pressure and `nLinSolIter_uv` = 3 for the velocity. The course code sweeps in two directions in each linear solver iteration, so OpenFOAM does 60 and 6 sweeps.
- **`relaxationFactors`.** `equations { U 0.7; }` is the implicit under-relaxation of the momentum equations (`alphaUV`), and `fields { p 0.5; }` the explicit under-relaxation of the pressure (`alphaP`), as in the course code.
- **`SIMPLE`** contains the settings of the SIMPLE algorithm. `nNonOrthogonalCorrectors 0` is used because the mesh is orthogonal.


## 8. Course residuals

As described in the task, the residuals of the u and v momentum equations are

    ε_u = Σ_cells |a_P u_P − (a_E u_E + a_W u_W + a_N u_N + a_S u_S + S_u)| / F_uv

and similarly ε_v, where F_uv is the larger of the two sums before solving any equation. The continuity residual is

    ε_c = Σ_cells |F_e − F_w + F_n − F_s| / F_c

where F_c is the same sum before solving any equation. As in the earlier tasks, they are computed by a function object of type `coded`, which OpenFOAM compiles the first time the case is run.

Create the file `system/courseResiduals`:
```cpp
courseResiduals
{
    type            coded;
    libs            (utilityFunctionObjects);
    name            courseResiduals;
    resTol          1e-3;

    codeInclude
    #{
        #include "fvCFD.H"
    #};
    codeOptions
    #{
        -I$(LIB_SRC)/finiteVolume/lnInclude \
        -I$(LIB_SRC)/meshTools/lnInclude
    #};
    codeLibs
    #{
        -lfiniteVolume \
        -lmeshTools
    #};
    codeData
    #{
        scalar resTol_;
        scalar Fuv_ = -1;
        scalar Fc_ = -1;

        // Sums of |aP uP - (sum anb unb + Su)| for the u and v momentum
        // equations, for the latest U, p and phi, with the discretized
        // momentum equation of simpleFoam (laminar)
        vector momentumResiduals() const
        {
            const volVectorField& U = mesh().lookupObject<volVectorField>("U");
            const volScalarField& p = mesh().lookupObject<volScalarField>("p");
            const surfaceScalarField& phi =
                mesh().lookupObject<surfaceScalarField>("phi");
            const dimensionedScalar nu
            (
                "nu", dimViscosity,
                mesh().lookupObject<IOdictionary>("transportProperties")
            );
            const volTensorField tau
            (
                "(nuEff*dev2(T(grad(U))))", nu*dev2(T(fvc::grad(U)))
            );
            fvVectorMatrix UEqn
            (
                fvm::div(phi, U) - fvm::laplacian(nu, U) - fvc::div(tau)
             ==
              - fvc::grad(p)
            );
            const vectorField r(UEqn.residual());
            return vector(sum(mag(r.component(0))), sum(mag(r.component(1))), 0);
        }

        // Sum of |sum of the face fluxes out of each cell|
        scalar continuityResidual() const
        {
            const surfaceScalarField& phi =
                mesh().lookupObject<surfaceScalarField>("phi");
            return sum(mag(fvc::surfaceIntegrate(phi)().primitiveField()*mesh().V()));
        }
    #};
    codeRead
    #{
        resTol_ = dict.get<scalar>("resTol");

        // Before the first iteration: normalization factors
        if (Fuv_ < 0)
        {
            const vector r = momentumResiduals();
            Fuv_ = max(r.x(), r.y());
            Fc_ = continuityResidual();
            Info<< "courseResiduals: F_uv = " << Fuv_ << " F_c = " << Fc_ << nl;
        }
    #};
    codeExecute
    #{
        const vector r = momentumResiduals()/Fuv_;
        const scalar c = continuityResidual()/Fc_;
        Info<< "courseResiduals: resU = " << r.x() << " resV = " << r.y()
            << " resCon = " << c << nl;

        if (max(max(r.x(), r.y()), c) < resTol_)
        {
            const_cast<Time&>(mesh().time()).writeAndEnd();
        }
    #};
}
```
- **`momentumResiduals()`** sets up the discretized momentum equation for the latest velocity, pressure and face fluxes `phi`, in the same way as `simpleFoam`, and computes the two sums with the matrix residual `UEqn.residual()`.
- **`continuityResidual()`** computes the sum of the face fluxes out of each cell, and sums the absolute values.
- **`codeRead`** is executed once, before the first iteration. It computes the normalization factors from the initial fields.
- **`codeExecute`** is executed after each SIMPLE iteration. It writes the residuals to the log, and stops the simulation when all of them are below `resTol`, writing the results of the last iteration.


## 9. Iterations, monitoring and results

Replace the content of `system/controlDict` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }

application     simpleFoam;

thickness       0.1;            // mesh thickness in z

startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         5000;           // maximum number of SIMPLE iterations
deltaT          1;              // one "time step" = one SIMPLE iteration

writeControl    timeStep;
writeInterval   5000;           // write only at the end
purgeWrite      0;
writeFormat     ascii;
writePrecision  12;
writeCompression off;
timeFormat      general;
timePrecision   8;
runTimeModifiable false;

functions
{
    #include "courseResiduals"
    flowInlet
    {
        type            surfaceFieldValue;
        libs            (fieldFunctionObjects);
        executeControl  writeTime;
        writeControl    writeTime;
        regionType      patch;
        name            inlet;
        operation       sum;
        fields          (phi);
        writeFields     false;
        scaleFactor     #eval{1/$thickness};   // per unit depth
    }
    flowOutlet      { $flowInlet; name outlet; }
    centreline
    {
        type            sets;
        libs            (sampling);
        executeControl  writeTime;
        writeControl    writeTime;
        interpolationScheme cellPoint;
        setFormat       raw;
        fields          (U p);
        sets
        {
            horizontal
            {
                type    face;
                axis    x;
                start   (0 1 #eval{0.5*$thickness});
                end     (3 1 #eval{0.5*$thickness});
            }
        }
    }
}
```
- **`thickness`** is the mesh thickness in z. As in Task 1, `#eval{0.5*$thickness}` puts the centreline in the middle of the mesh in z, and `scaleFactor #eval{1/$thickness}` divides the flow rates by the thickness, to get them per unit depth.
- **Iterations.** `deltaT 1` and `endTime 5000` give at most 5000 SIMPLE iterations. The results are written at the end, either when `courseResiduals` stops the run or after the last iteration.
- **`functions`**, executed after each iteration:
  - `#include "courseResiduals"` includes the file of Section 8.
  - `flowInlet` and `flowOutlet` sum the face fluxes `phi` through the inlet and the outlets at the end, i.e. the volume flow per unit depth (m²/s). `phi` is positive out of the domain.
  - `centreline` writes U and p along the horizontal line y = H/2 at the end, at each crossed face, for comparison with the course code.


## 10. Run the case

Create the file `Allrun`:
```sh
#!/bin/sh
cd "${0%/*}" || exit                                # Run from this directory
. ${WM_PROJECT_DIR:?}/bin/tools/RunFunctions        # Tutorial run functions

restore0Dir
runApplication checkMesh
runApplication $(getApplication)
```
Create the file `Allclean`:
```sh
#!/bin/sh
cd "${0%/*}" || exit                                # Run from this directory
. ${WM_PROJECT_DIR:?}/bin/tools/CleanFunctions      # Tutorial clean functions

cleanTimeDirectories
cleanPostProcessing
cleanAuxiliary
rm -rf 0
```
Make them executable:
```sh
chmod +x Allrun Allclean
```
Run the case. The first time, it takes some additional time, since the code in `system/courseResiduals` is compiled:
```sh
./Allrun
```
Check the convergence:
```sh
grep "courseResiduals:" log.simpleFoam
```
The first line gives the normalization factors, `F_uv = 0.02556` and `F_c = 0.02`. F_c is the inflow, 0.02 m³/s through the 0.1 m thick mesh, since the only fluxes before the first iteration are those through the inlet. All residuals should go below 0.001 after 240 iterations, and the last time directory is then written. The continuity residual converges slowest. To run the case again, first remove all results with `./Allclean`.

Also have a look at the lines of the linear solvers, e.g. `grep "Solving for p" log.simpleFoam | tail -1`. `No Iterations 60` is the number of sweeps.


## 11. Look at the results

**Flow through the inlet and outlets.** Print the volume flows:
```sh
grep 'sum(' log.simpleFoam
```
You should get approximately:
```
    sum(inlet) of phi = -0.2
    sum(outlet) of phi = 0.1998
```
0.2 m²/s flows in through the inlet, and 0.1998 m²/s out through the outlets. The difference is the global continuity error, about 0.001 of the inflow, which is the convergence criterion.

**Centreline.** `postProcessing/centreline/240/horizontal_p_U.xy` contains x, p, u, v and w along y = H/2. The velocity v has its minimum, about −0.84 m/s, below the inlet at x = 1.5. Plot u and v against x and compare with the velocity validation plot of your Python code, run with the upwind scheme (`FOU_CD`).

**ParaView.** Create an empty file that tells ParaView that this is an OpenFOAM case:
```sh
touch Task3.foam
```
Open `Task3.foam` in ParaView, as in [02_Install_ParaView_Windows.md](02_Install_ParaView_Windows.md), and click *Apply*. Go to the last time.
- **Velocity.** Colour by `U`, and choose the component *X* or *Y* in the drop-down list next to it. Tick *Create cell-to-point filtered data* in *Properties* and click *Apply*, to get smooth colours.
- **Velocity vectors.** Use the filter *Glyph* with *Orientation Array* `U` and *Scale Array* `U`.
- **Pressure.** Colour by `p`. The highest pressure is where the inlet jet hits the south wall.


## 12. Set up the other cases

Copy the tutorial case and remove the results and the mesh in the copy, here for case 1:
```sh
cp -r $FOAM_RUN/Task3 $FOAM_RUN/Task3_Case_01
cd $FOAM_RUN/Task3_Case_01
./Allclean
rm -r constant/polyMesh
~/MTF073_CFD_Tasks/Task_3_OpenFOAM/npzToFoam.py 1 coarse .
```
Use `fine` instead of `coarse` for the fine mesh. `npzToFoam.py` puts the inlet and outlets of the case in the patches `inlet` and `outlet`. Change the following, and run `./Allrun`:

| Case (same flow as) | Inlet velocity in `0.orig/U` | `mu` in `constant/transportProperties` | x of `end` of `centreline` in `system/controlDict` |
|---|---|---|---|
| 1 (1–5) | `uniform (1 0 0)` (inlet A, west) | 0.002 | 2 |
| 6 (6–10) | `uniform (1 0 0)` (inlet A, west) | 0.001 | 3 |
| 11 (11–20) | `uniform (0 -1 0)` (inlet D, north) | 0.003 | 3 |
| 21 (21–25) | `uniform (0 -1 0)` (inlet D, north) | 0.003 | 3 |

Case 1 has L = 2, the others L = 3. All have H = 2. The cases need between 240 and 1000 iterations on the coarse mesh.


## 13. Common errors

| Message or symptom | Cause and fix |
|---|---|
| `Cannot find patchField entry for inlet` (or another patch) | `0.orig/U` or `0.orig/p` has no entry for that patch. All patches in `constant/polyMesh/boundary` need an entry. |
| `Entry 'div((nuEff*dev2(T(grad(U)))))' not found in dictionary "system/fvSchemes/divSchemes"` | The second entry of `divSchemes` in `system/fvSchemes` is missing. |
| `cannot find file ".../0/nut"` | `constant/turbulenceProperties` still has the turbulence model of pitzDaily. Replace its content as in Section 5. |
| The residuals grow, or `Floating point exception` | The iterations diverge. Check the boundary conditions and the relaxation factors. |
| `simpleFoam already run on ...` | `Allrun` does not run an application if its log file exists. Run `./Allclean` first. |


## The finished case

The finished case of this tutorial is in `Task_3_OpenFOAM/Task3` of the course project. Copy it to your run directory, with another name than your own case:
```sh
cp -r ~/MTF073_CFD_Tasks/Task_3_OpenFOAM/Task3 $FOAM_RUN/Task3_finished
```
Run it as in Section 10, with `./Allrun` in `$FOAM_RUN/Task3_finished`. To find a mistake in your own case, compare a file with the same file in the finished case, e.g.:
```sh
diff $FOAM_RUN/Task3/0.orig/U $FOAM_RUN/Task3_finished/0.orig/U
```
`diff` prints the lines that differ, and nothing if the files are the same.


## Next

Now you can continue with [Task_3_02_all_cases.md](Task_3_02_all_cases.md), which runs all cases with ready-made scripts.

---

© 2026 Håkan Nilsson. Licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
