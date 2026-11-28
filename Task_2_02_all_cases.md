# Run all Task 2 cases in OpenFOAM

The folder `Task_2_OpenFOAM` contains scripts that set up, run and post-process the 25 cases of Task 2 in OpenFOAM. All cases are created from a single base case, set up in the same way as the case in [Task_2_01_OpenFOAM_tutorial.md](Task_2_01_OpenFOAM_tutorial.md). The results are shown as figures and numbers in the same order as in the Task 2 report template, so that you can compare them with the results of your own Python code.

The scripts are described in detail in [Task_2_OpenFOAM/README.md](Task_2_OpenFOAM/README.md). Below are the steps to get started.

## Step 1: Get the files

Download the files of the course project as described in [README.md](README.md#get-the-files), if you have not already done so. If you downloaded them earlier, get the latest version with `git pull` in `~/MTF073_CFD_Tasks`. The scripts for Task 2 are in `~/MTF073_CFD_Tasks/Task_2_OpenFOAM`.

## Step 2: Install the Python packages

In the **Ubuntu** terminal, install NumPy and Matplotlib, which are used for the post-processing, if you have not already done so for Task 1:

```
sudo apt install -y python3-numpy python3-matplotlib
```

## Step 3: Run a case

In the **Ubuntu** terminal, first make sure that OpenFOAM is sourced (activated):

```
foamVersion
```

This should print `OpenFOAM-v2606`. It is automatic with the installation in [01_Install_OpenFOAM-v2606_WSL.md](01_Install_OpenFOAM-v2606_WSL.md).

Then set up, run and post-process case 5:

```
cd ~/MTF073_CFD_Tasks/Task_2_OpenFOAM
./t2foam.py 5
```

The case is run steady on the coarse and the fine mesh, and unsteady on the coarse mesh. This takes a while, since each simulation first compiles some code.

Run your own case by changing the number. Show all options with:

```
./t2foam.py -h
```

## Step 4: Look at the results

In Windows File Explorer, go to `MTF073_CFD_Tasks\Task_2_OpenFOAM\results` in your Ubuntu home directory (see [01_Install_OpenFOAM-v2606_WSL.md](01_Install_OpenFOAM-v2606_WSL.md#find-your-linux-files-in-windows)), and double-click `index.html`. It opens in your web browser, with a table of all post-processed cases. Click on a case, e.g. *Case 5*, to see its results. The case page has links at the top: *All cases* goes back to the table, and the others go to each section of the results (*1 Case*, *3 Validation*, *4–5 Results & convergence*, *6 Mesh study* and *7 Time step study*). The section numbers are those of the Task 2 report template. When you run more cases, they are added to the table. If the page is already open in your web browser, reload it (F5) to see the new results.

The OpenFOAM results are computed with the upwind scheme, since the hybrid scheme is not available in OpenFOAM. The reference results are also computed with the upwind scheme and Gauss-Seidel.

The OpenFOAM cases are in `Task_2_OpenFOAM/runs`, with one directory per case and simulation. Each of them has a `.foam` file, e.g. `runs/Case_05/coarse_steady/coarse_steady.foam`. Open it in ParaView as described in [02_Install_ParaView_Windows.md](02_Install_ParaView_Windows.md).

## Step 5: Time step study and central scheme

Run case 5 unsteady with three time steps:

```
./t2foam.py 5 --sims coarse_dt1,coarse_dt0.5,coarse_dt0.25
```

The simulation `coarse_dt1` was already run in Step 3, so the script asks if it may overwrite it. Answer `y` and press Enter.

The results are shown in *7 Time step study* of the case page. Run it with the central scheme, which needs a small time step (Δt = 0.05 s works for all cases on the coarse mesh):

```
./t2foam.py 5 --sims coarse_dt0.05 --scheme central
```

## Clean up

In the **Ubuntu** terminal, remove everything that was generated:

```
cd ~/MTF073_CFD_Tasks/Task_2_OpenFOAM
./Allclean
```

---

© 2026 Håkan Nilsson. Licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
