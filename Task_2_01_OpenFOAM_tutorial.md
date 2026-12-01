# Setting up a Task 2 case in OpenFOAM

This tutorial shows, step by step, how to set up, run and post-process a 2D convection-diffusion case like those of Task 2 in OpenFOAM: steady, unsteady, and with the upwind and central schemes. The hybrid scheme is not used, since it is not available in OpenFOAM. OpenFOAM has many other, and better, schemes. Everything is done with OpenFOAM dictionaries, utilities and function objects.

You are assumed to have done [Task_1_01_OpenFOAM_tutorial.md](Task_1_01_OpenFOAM_tutorial.md). Things that are explained there are not explained again.

The tutorial is for OpenFOAM-v2606, installed as in [01_Install_OpenFOAM-v2606_WSL.md](01_Install_OpenFOAM-v2606_WSL.md).

**The finished case.** The case that you set up in this tutorial is also available, finished, in the directory `Task_2_OpenFOAM/Task2` of the course project. If something doesn't work, you can run it or compare your files with it (see [The finished case](#the-finished-case) at the end).

1. [The tutorial case](#1-the-tutorial-case)
2. [Create the case](#2-create-the-case)
3. [Mesh and velocity](#3-mesh-and-velocity)
4. [Temperature initial value and boundary conditions](#4-temperature-initial-value-and-boundary-conditions)
5. [Diffusivity](#5-diffusivity)
6. [Discretization](#6-discretization)
7. [Linear solver](#7-linear-solver)
8. [Course residual](#8-course-residual)
9. [Iterations, monitoring and results](#9-iterations-monitoring-and-results)
10. [Run the case](#10-run-the-case)
11. [Look at the results](#11-look-at-the-results)
12. [Unsteady simulation](#12-unsteady-simulation)
13. [Central scheme](#13-central-scheme)
14. [Set up your own case](#14-set-up-your-own-case)
15. [Common errors](#15-common-errors)


## 1. The tutorial case

The 25 cases of Task 2 are built from a small number of building blocks:

| Building block | Variants in the 25 cases |
|---|---|
| Velocity field (given) | 4 variants: inlet at A or D, outlet at B and/or C |
| Inlet | T given |
| Outlet | dT/dn = 0 |
| Wall | T given, heat flux q_in given, dT/dn = 0, T given on half of the wall |
| Fluid properties | ρ = 1, k = 1, c_p = 500 or 200 |

The tutorial case is not one of the 25 cases. It uses the velocity field of cases 16–20 and other boundary conditions:

| | Tutorial case |
|---|---|
| Domain | L = 3, H = 2 |
| Velocity field | that of cases 16–20, coarse mesh: inlet at D, outlets at B and C |
| Inlet | T = 10 |
| Outlets | dT/dn = 0 |
| South wall (y = 0) | T = 0 |
| West wall (x = 0) | q_in = 100 W/m² (into the domain) |
| East and north walls | dT/dn = 0 |
| Fluid properties | ρ = 1, k = 1, c_p = 200 |
| Monitoring points | (0.1L, 0.1H), (0.9L, 0.1H), (0.1L, 0.9H) and (0.9L, 0.9H) |

Section 14 shows how to change the building blocks for your own case.

**The equation and the solver.** The cases are governed by the course equation

    ρ ∂T/∂t + ∂/∂x(ρuT) + ∂/∂y(ρvT) = ∂/∂x(Γ ∂T/∂x) + ∂/∂y(Γ ∂T/∂y),    Γ = k/c_p

with a given velocity field (u, v). The standard OpenFOAM solver `scalarTransportFoam` solves

    ddt(T) + div(phi, T) − laplacian(DT, T) = fvOptions(T)

for a scalar that is transported by a given velocity field U. `phi` is the volume flux through the cell faces, computed from U interpolated linearly to the faces, as in the course code. With ρ constant, this is the course equation divided by ρ, with DT = Γ/ρ = k/(ρc_p). The source term `fvOptions(T)` is not used. The cases can therefore be run with `scalarTransportFoam`, without changing the solver.

If you are interested, the top-level code of `scalarTransportFoam` is in `$FOAM_SOLVERS/basic/scalarTransportFoam/scalarTransportFoam.C`. The equation is written there as `fvm::ddt(T) + fvm::div(phi, T) - fvm::laplacian(DT, T) == fvOptions(T)`.

**Differences from your Python code.**
- The hybrid scheme is not available in OpenFOAM. The upwind and central schemes are, and many other, and better, schemes.
- TDMA is not available in OpenFOAM. Gauss-Seidel is, and many other, and better, linear solvers.


## 2. Create the case

Copy the `pitzDaily` tutorial of `scalarTransportFoam` to a case directory named `Task2`, go there, and remove the files that are not used:
```sh
cp -r $FOAM_TUTORIALS/basic/scalarTransportFoam/pitzDaily $FOAM_RUN/Task2
cd $FOAM_RUN/Task2
rm -r 0 system/blockMeshDict system/changeDictionaryDict
```
In the next sections, you create or replace the files of the case one at a time. Use `nano` (save with Ctrl+O and Enter, exit with Ctrl+X).


## 3. Mesh and velocity

The mesh and the velocity field are those of the course Python code. They are converted to OpenFOAM format by the script `npzToFoam.py` of the course project. It uses NumPy. Install it, if you have not already done so:
```sh
sudo apt install -y python3-numpy
```
The commands below assume that the course project is cloned to `~/MTF073_CFD_Tasks`. If you have not done so yet, do it as described in [README.md](README.md#get-the-files).
Convert the coarse mesh and the velocity field of case 16:
```sh
~/MTF073_CFD_Tasks/Task_2_OpenFOAM/npzToFoam.py 16 coarse .
checkMesh
```
`npzToFoam.py` writes the mesh in `constant/polyMesh`, and the velocity in `0.orig/U`. `checkMesh` should end with `Mesh OK.`

- **Cells and nodes.** The cells are the control volumes of the course code. OpenFOAM stores the temperature in the cell centres, which are the nodes of the course code. The boundary face centres are the boundary nodes.
- **2D.** The mesh is one cell thick in z (0.1 m, as in Task 1), with the front and back faces in the patch `frontAndBack` of type `empty`.
- **Velocity.** `0.orig/U` contains the given velocity in the cell centres (the internal nodes), and at the boundary faces (the boundary nodes). Have a look at the beginning of the file with `head -30 0.orig/U`.
- **Patches.** The boundary faces are put in patches according to the velocity in the boundary nodes, as in the course code: `inlet` (velocity into the domain), `outlet` (velocity out of the domain), and the walls `south` (y = 0), `east` (x = L), `north` (y = H) and `west` (x = 0), where the velocity is zero. See the patches and their number of faces in `constant/polyMesh/boundary`.


## 4. Temperature initial value and boundary conditions

Create the file `0.orig/T`:
```cpp
FoamFile { version 2.0; format ascii; class volScalarField; object T; }

dimensions      [0 0 0 1 0 0 0];
internalField   uniform 0;

boundaryField
{
    inlet
    {
        type            fixedValue;
        value           uniform 10;
    }
    outlet
    {
        type            zeroGradient;
    }
    south
    {
        type            fixedValue;
        value           uniform 0;
    }
    west
    {
        type            fixedGradient;
        gradient        uniform 100;    // q_in/k
    }
    "(east|north)"
    {
        type            zeroGradient;
    }
    frontAndBack
    {
        type            empty;
    }
}
```
- **Initial value.** `internalField uniform 0` starts from T = 0, as the course code.
- **Inlet and Dirichlet wall.** `fixedValue` gives T = `value`.
- **Outlet and Neumann walls.** `zeroGradient` gives dT/dn = 0.
- **Heat flux.** The heat flux into the domain is q_in = k dT/dn, where n points out of the domain. `fixedGradient` gives dT/dn = `gradient`, so the gradient is q_in/k. The boundary value is T_b = T_P + δ q_in/k, where T_P is the temperature in the adjacent cell and δ the distance between the cell centre and the face.


## 5. Diffusivity

Replace the content of `constant/transportProperties` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object transportProperties; }

rho             1;
k               1;
cp              200;

DT              #eval{ $k/($rho*$cp) };
```
- **DT** is the diffusivity in the equation solved by `scalarTransportFoam`, DT = k/(ρc_p) (see "The equation and the solver" in Section 1). `#eval{ ... }` computes the value when the file is read. `$k` is the value of the entry `k` in the same file.
- **rho**, **k** and **cp** are not used by `scalarTransportFoam`. They are only there to compute DT.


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
    div(phi,T)      bounded Gauss upwind;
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
- **`steadyState`** switches off the time derivative `ddt(T)`. Each "time step" is then one iteration.
- **`Gauss upwind`** is the upwind scheme for the convection term `div(phi,T)`.
- **`bounded`** ignores the continuity error, as in the course code. Without `bounded`, a_P = Σ a_nb + ΔF, where ΔF = F_e − F_w + F_n − F_s is the net face flux out of the cell, i.e. its continuity error. `bounded` subtracts ΔF·T_P, which gives a_P = Σ a_nb. The continuity error is due to the linear interpolation of the given velocity to the faces (`interpolationSchemes`, below), which does not give face fluxes that fulfil continuity. The velocity field was computed with a SIMPLE-type code, as in Task 3, where the face fluxes fulfil continuity since they are computed with Rhie & Chow interpolation and corrected with the pressure correction. Those face fluxes are not available here.
- **`Gauss linear orthogonal`** gives the diffusion term with the face gradient (T_N − T_P)/|d|, as in Task 1.
- **`interpolationSchemes`** interpolates the velocity linearly to the faces, using the distances to the two cell centres. This gives the face fluxes `phi`, as in the course code.


## 7. Linear solver

Replace the content of `system/fvSolution` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object fvSolution; }

solvers
{
    T
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         1;
        tolerance       0;
        relTol          0;
        minIter         2;
        maxIter         2;
        norm            none;
    }
}

SIMPLE
{
    nNonOrthogonalCorrectors 0;
}
```
- **Gauss-Seidel.** As in Task 1, each iteration does a fixed number of Gauss-Seidel sweeps. The course code sweeps in two directions in each linear solver iteration, so `nLinSolIter` = 1 corresponds to 2 sweeps (`minIter` and `maxIter`). OpenFOAM sweeps through the cells in the same order in both sweeps.
- **`norm none`** makes the linear solver use a residual that is not normalized, i.e. Σ|a_P T_P − (Σ a_nb T_nb + S_u)|, as the course residual. Here it only changes the residual printed in the log (`Initial residual`). It is needed for the unsteady simulation (Section 12).


## 8. Course residual

The course residual is

    ε = Σ_cells |a_P T_P − (a_E T_E + a_W T_W + a_N T_N + a_S T_S + S_u)| / F

where F is the same sum for the initial temperature, i.e. before the linear solver is applied the first time. As in Task 1, ε is computed by a function object of type `coded`, which OpenFOAM compiles the first time the case is run.

Create the file `system/courseResidual`:
```cpp
courseResidual
{
    type            coded;
    libs            (utilityFunctionObjects);
    name            courseResidual;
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
        scalar F_ = -1;

        // Sum of |aP TP - (sum anb Tnb + Su)| for the latest T,
        // with the discretized equation of scalarTransportFoam
        scalar residual() const
        {
            const volScalarField& T = mesh().lookupObject<volScalarField>("T");
            const surfaceScalarField& phi =
                mesh().lookupObject<surfaceScalarField>("phi");
            const dimensionedScalar DT
            (
                "DT", dimViscosity,
                mesh().lookupObject<IOdictionary>("transportProperties")
            );
            fvScalarMatrix TEqn
            (
                fvm::ddt(T) + fvm::div(phi, T) - fvm::laplacian(DT, T)
            );
            return sum(mag(TEqn.residual()));
        }
    #};
    codeRead
    #{
        resTol_ = dict.get<scalar>("resTol");

        // Before the first iteration: F = residual of the initial temperature
        if (F_ < 0)
        {
            F_ = residual();
            Info<< "courseResidual: F = " << F_ << nl;

            // Unsteady: each time step is solved until epsilon < resTol
            if (!mesh().steady())
            {
                const dictionary& TDict = mesh().solverDict("T");
                const_cast<dictionary&>(TDict).set("tolerance", resTol_*F_);
            }
        }
    #};
    codeExecute
    #{
        const scalar eps = residual()/F_;
        Info<< "courseResidual: epsilon = " << eps << nl;

        // Steady: stop when epsilon < resTol
        if (mesh().steady() && eps < resTol_)
        {
            const_cast<Time&>(mesh().time()).writeAndEnd();
        }
    #};
}
```
- **`residual()`** sets up the discretized equation for the latest temperature, in the same way as `scalarTransportFoam`, and computes the sum with the matrix residual `TEqn.residual()`.
- **`codeRead`** is executed once, before the first iteration. It computes F from the initial temperature. F is then kept constant.
- **`codeExecute`** is executed after each iteration. It writes `courseResidual: epsilon = …` to the log, and stops a steady simulation when ε < `resTol`, writing the results of the last iteration.
- The lines for an unsteady simulation are explained in Section 12.


## 9. Iterations, monitoring and results

Replace the content of `system/controlDict` with:
```cpp
FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }

application     scalarTransportFoam;

rho             1;
cp              200;
k               1;
thickness       0.1;            // mesh thickness in z

startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         10000;          // maximum number of iterations
deltaT          1;              // one "time step" = one iteration

writeControl    timeStep;
writeInterval   10000;          // write only at the end
purgeWrite      0;
writeFormat     ascii;
writePrecision  12;
writeCompression off;
timeFormat      general;
timePrecision   8;
runTimeModifiable false;

functions
{
    #include "courseResidual"
    probes
    {
        type            probes;
        libs            (sampling);
        fields          (T);
        interpolationScheme cellPoint;
        probeLocations
        (
            (0.3 0.2 #eval{0.5*$thickness})
            (2.7 0.2 #eval{0.5*$thickness})
            (0.3 1.8 #eval{0.5*$thickness})
            (2.7 1.8 #eval{0.5*$thickness})
        );
    }
    TminMax
    {
        type            fieldMinMax;
        libs            (fieldFunctionObjects);
        executeControl  writeTime;
        writeControl    writeTime;
        fields          (T);
        location        true;
    }
    gradT
    {
        type            grad;
        libs            (fieldFunctionObjects);
        executeControl  writeTime;
        writeControl    writeTime;
        field           T;
        result          gradT;
    }
    diffusionSouth
    {
        type            surfaceFieldValue;
        libs            (fieldFunctionObjects);
        executeControl  writeTime;
        writeControl    writeTime;
        regionType      patch;
        name            south;
        operation       areaNormalIntegrate;
        fields          (gradT);
        writeFields     false;
        scaleFactor     #eval{$k/$thickness};   // per unit depth
    }
    diffusionEast   { $diffusionSouth; name east;  }
    diffusionNorth  { $diffusionSouth; name north; }
    diffusionWest   { $diffusionSouth; name west;  }
    convectionInlet
    {
        type            surfaceFieldValue;
        libs            (fieldFunctionObjects);
        executeControl  writeTime;
        writeControl    writeTime;
        regionType      patch;
        name            inlet;
        operation       weightedSum;
        weightField     phi;
        fields          (T);
        writeFields     false;
        scaleFactor     #eval{-$rho*$cp/$thickness};   // per unit depth
    }
    convectionOutlet { $convectionInlet; name outlet; }
}
```
- **`rho`**, **`cp`** and **`k`** are used below as `$rho`, `$cp` and `$k`, to compute heat rates. **`thickness`** is the mesh thickness in z. As in Task 1, `#eval{0.5*$thickness}` puts the monitoring points in the middle of the mesh in z, and the heat rates are divided by the thickness, to get them per unit depth (W/m).
- **Iterations.** `deltaT 1` and `endTime 10000` give at most 10000 iterations. The results are written at the end, either when `courseResidual` stops the run or after the last iteration.
- **`functions`** are function objects, which are executed after each iteration:
  - `#include "courseResidual"` includes the file of Section 8.
  - `probes` writes the temperature at the monitoring points after each iteration. `interpolationScheme cellPoint` interpolates it from the surrounding cell centres and boundary faces. The points are in the middle of the mesh in z.
  - The others are only executed at the end (`executeControl writeTime`):
    - `TminMax` gives the minimum and maximum temperature, including the boundary values.
    - `gradT` computes ∇T.
    - `diffusionSouth`, … integrate k∇T·n over each wall, which is the heat rate into the domain by diffusion (n points out of the domain). `diffusionEast { $diffusionSouth; name east; }` copies all entries of `diffusionSouth`, except `name`.
    - `convectionInlet` and `convectionOutlet` sum φ_f T_f over the faces of the inlet and the outlet, where φ_f is the volume flux out of the domain through the face. Multiplied by −ρc_p, this is the heat rate into the domain by convection.


## 10. Run the case

Replace the content of `Allrun` with:
```sh
#!/bin/sh
cd "${0%/*}" || exit                                # Run from this directory
. ${WM_PROJECT_DIR:?}/bin/tools/RunFunctions        # Tutorial run functions

restore0Dir
runApplication checkMesh
runApplication $(getApplication)
```
Replace the content of `Allclean` with:
```sh
#!/bin/sh
cd "${0%/*}" || exit                                # Run from this directory
. ${WM_PROJECT_DIR:?}/bin/tools/CleanFunctions      # Tutorial clean functions

cleanTimeDirectories
cleanPostProcessing
cleanAuxiliary
rm -rf 0
```
`Allclean` removes the results and the log files. It keeps the mesh, `0.orig` and the compiled code in the directory `dynamicCode`.

Run the case. The first time, it takes some additional time, since the code in `system/courseResidual` is compiled:
```sh
./Allrun
```
Check the convergence:
```sh
grep epsilon log.scalarTransportFoam
```
ε should go below 0.001 after 390 iterations, and the last time directory is then written. To run the case again, first remove all results with `./Allclean`.


## 11. Look at the results

**Heat rates.** Print the heat rates into the domain:
```sh
grep 'areaNormalIntegrate(\|weightedSum(' log.scalarTransportFoam
```
You should get approximately:
```
    areaNormalIntegrate(south) of gradT = -304
    areaNormalIntegrate(east) of gradT = 0
    areaNormalIntegrate(north) of gradT = 0
    areaNormalIntegrate(west) of gradT = 185
    weightedSum(inlet) of T = 400
    weightedSum(outlet) of T = -260
```
The values are in W/m (per unit depth). The west wall gets q_in = 100 W/m² over its 1.85 m (the outlet at B takes the rest of the side). The heat rates do not sum up to zero, but to about 20 W/m. The reason is the continuity error of the linearly interpolated face fluxes, which `bounded` ignores, as in the course code (Section 6). It therefore acts as a heat source.

**Files.** All results are written to `postProcessing/`:

| File | Content |
|---|---|
| `probes/0/T` | T at the monitoring points, after each iteration |
| `TminMax/0/fieldMinMax.dat` | minimum and maximum T, and their locations |
| `diffusionSouth/0/surfaceFieldValue.dat`, … | heat rate by diffusion through each wall |
| `convectionInlet/0/surfaceFieldValue.dat`, … | heat rate by convection through the inlet and outlet |

**ParaView.** Create an empty file that tells ParaView that this is an OpenFOAM case:
```sh
touch Task2.foam
```
Open `Task2.foam` in ParaView, as in [02_Install_ParaView_Windows.md](02_Install_ParaView_Windows.md), and click *Apply*. Go to the last time.
- **Temperature.** Colour by `T`. Tick *Create cell-to-point filtered data* in *Properties* and click *Apply*, to get smooth colours.
- **Velocity vectors.** Use the filter *Glyph* with *Orientation Array* `U` and *Scale Array* `U`.


## 12. Unsteady simulation

Copy the case and remove the results in the copy:
```sh
cp -r $FOAM_RUN/Task2 $FOAM_RUN/Task2_unsteady
cd $FOAM_RUN/Task2_unsteady
./Allclean
```
In `system/fvSchemes`, switch on the time derivative with the fully implicit (Euler) scheme:
```cpp
ddtSchemes
{
    default         Euler;
}
```
In `system/controlDict`, run until t = 100 s, with Δt = 1 s, and write the results every 10 time steps:
```cpp
endTime         100;
deltaT          1;
writeInterval   10;
```
In `system/fvSolution`, replace the entries of `T` with:
```cpp
    T
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        nSweeps         2;
        tolerance       0;          // set to resTol*F by courseResidual
        relTol          0;
        maxIter         1000;
        norm            none;
    }
```
Run the case with `./Allrun`.

- **Convergence in each time step.** As in the course code, each time step is iterated until ε < `resTol`. Here, this is done by the linear solver: it does blocks of `nSweeps` = 2 sweeps (i.e. `nLinSolIter` = 1) until its residual is below `tolerance`. With `norm none`, its residual is Σ|a_P T_P − (Σ a_nb T_nb + S_u)|, so the tolerance must be `resTol`·F. F is only known when the simulation starts, so `courseResidual` sets the tolerance in `codeRead`, when it has computed F (the lines after `// Unsteady` in Section 8). The value 0 in the file is replaced.
- **Check it.** In the log, each time step has a line like
  ```
  smoothSolver:  Solving for T, Initial residual = 0.362014418453, Final residual = 0.000290692, No Iterations 64
  ```
  `Initial residual` of the first time step is F, `Final residual` is below 0.001·F, and `No Iterations` is the number of sweeps. `courseResidual: epsilon` after the time step is below 0.001.
- **Time evolution.** Plot the probe values in `postProcessing/probes/0/T` against time. At t = 100 s they are 10.8, 7.0, 37.6 and 7.7. The steady values (Section 10) are 11.8, 7.6, 40.3 and 9.1, so the solution is not yet steady.
- **ParaView.** `./Allclean` removed `Task2.foam` in the copy. Create a new one with `touch Task2_unsteady.foam`, and open it in ParaView. The results are written every 10 s. Use the play buttons to see how the temperature develops.


## 13. Central scheme

Copy the unsteady case and remove the results in the copy:
```sh
cp -r $FOAM_RUN/Task2_unsteady $FOAM_RUN/Task2_central
cd $FOAM_RUN/Task2_central
./Allclean
```
In `system/fvSchemes`, use the central scheme for convection, i.e. linear interpolation of T to the faces:
```cpp
    div(phi,T)      bounded Gauss linear;
```
Run with `./Allrun`, and check ε with `grep epsilon log.scalarTransportFoam`. It grows to huge values within a few time steps: the simulation diverges.

The central scheme gives a_E = D_e − f_x,e F_e, which is negative where the cell Peclet number F/D is large, i.e. almost everywhere in these cases. The equation system is then not diagonally dominant, and Gauss-Seidel diverges. The time term adds ρΔV/Δt to a_P, which makes the system more diagonally dominant for a smaller time step. In `system/controlDict`, set
```cpp
deltaT          0.2;
writeInterval   50;
```
and run again (`./Allclean` and `./Allrun`). Check ε again with `grep epsilon log.scalarTransportFoam`. Now it converges in each time step. Compare the probe values at t = 100 s with those of the upwind scheme. Other cases need a smaller time step. Δt = 0.05 s works for all 25 cases on the coarse mesh.

The central scheme also diverges in the steady case, since it diverges already with Δt = 1 s, and the steady case corresponds to a very long time step. In the course, the equation is discretized for an unsteady case, and the steady case is obtained with a very long time step. The time term then adds a_P^0 = ρΔV/Δt to a_P, and a_P^0 T_P^0 to the source, where T_P^0 is the value of the previous time step. A very long time step makes a_P^0 negligible, which brings the discretization back to the steady one. The equation system then also loses the stabilizing effect of the time term. The time term acts as a kind of under-relaxation: as for an under-relaxed equation, a_P is increased and the old value of T_P is added to the source, which limits how much T_P can change in each time step. In OpenFOAM, `steadyState` corresponds to an infinitely long time step.


## 14. Set up your own case

Copy the tutorial case and remove the results and the mesh in the copy, here for case 5:
```sh
cp -r $FOAM_RUN/Task2 $FOAM_RUN/Task2_Case_05
cd $FOAM_RUN/Task2_Case_05
./Allclean
rm -r constant/polyMesh 0.orig/U
~/MTF073_CFD_Tasks/Task_2_OpenFOAM/npzToFoam.py 5 coarse .
```
Use `fine` instead of `coarse` for the fine mesh. Change the building blocks to those of your case, and run `./Allrun`. The table shows which files to change.

| Building block | What to change |
|---|---|
| Inlet temperature | `value` of `inlet` in `0.orig/T` |
| Wall with T given | In `0.orig/T`: `type fixedValue; value uniform 10;` |
| Wall with heat flux q_in | In `0.orig/T`: `type fixedGradient; gradient uniform 100;` (q_in/k) |
| Wall with dT/dn = 0 | In `0.orig/T`: `type zeroGradient;` |
| Wall with T given on half of it (cases 9, 10) | In `0.orig/T`: the entry below |
| c_p | `cp` in `constant/transportProperties` and `system/controlDict` |
| Domain L, H | The monitoring points in `probes` in `system/controlDict`. L and H are printed by `npzToFoam.py`. |

Cases 9 and 10 have T = 10 on the upper (y/H ≥ 0.5) or lower (y/H ≤ 0.5) half of the west wall, and dT/dn = 0 on the other half. This is a mixed condition, which is T = `uniformValue` where `uniformValueFraction` is 1, and dT/dn = `uniformGradient` where it is 0. Here for case 9:
```cpp
    west
    {
        type            uniformMixed;
        uniformValue    constant 10;
        uniformGradient constant 0;
        uniformValueFraction
        {
            type        expression;
            variables   ("H = 2");
            expression  #{ (pos().y()/H >= 0.5) ? 1 : 0 #};
        }
        value           uniform 10;
    }
```
`pos().y()` is the y coordinate of the face centre. For case 10, use `<=` instead of `>=`.


## 15. Common errors

| Message or symptom | Cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'numpy'` | Install NumPy (Section 3). |
| `Cannot find patchField entry for inlet` (or another patch) | `0.orig/T` has no entry for that patch. All patches in `constant/polyMesh/boundary` need an entry. |
| ε grows to huge values, or `Floating point exception` | The iterations diverge. Check the convection scheme and, for the central scheme, use a smaller time step (Section 13). |
| Unsteady: `No Iterations 1000` in every time step | The tolerance was not set by `courseResidual`. Check `norm none` in `system/fvSolution` and `Euler` in `system/fvSchemes`. |
| `scalarTransportFoam already run on ...` | `Allrun` does not run an application if its log file exists. Run `./Allclean` first. |


## The finished case

The finished case of this tutorial is in `Task_2_OpenFOAM/Task2` of the course project. Copy it to your run directory, with another name than your own case:
```sh
cp -r ~/MTF073_CFD_Tasks/Task_2_OpenFOAM/Task2 $FOAM_RUN/Task2_finished
```
Run it as in Section 10, with `./Allrun` in `$FOAM_RUN/Task2_finished`. To find a mistake in your own case, compare a file with the same file in the finished case, e.g.:
```sh
diff $FOAM_RUN/Task2/0.orig/T $FOAM_RUN/Task2_finished/0.orig/T
```
`diff` prints the lines that differ, and nothing if the files are the same.


## Next

Now you can continue with [Task_2_02_all_cases.md](Task_2_02_all_cases.md), which runs all 25 cases with ready-made scripts.

---

© 2026 Håkan Nilsson. Licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
