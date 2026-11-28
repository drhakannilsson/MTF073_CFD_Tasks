# Run all Task 3 cases in OpenFOAM

The folder `Task_3_OpenFOAM` contains scripts that set up, run and post-process the Task 3 cases in OpenFOAM. Cases 1–5, 6–10, 11–20 and 21–25 have the same flow, so only cases 1, 6, 11 and 21 are computed. All cases are created from a single base case, set up in the same way as the case in [Task_3_01_OpenFOAM_tutorial.md](Task_3_01_OpenFOAM_tutorial.md). The results are shown as figures and numbers in the same order as in the Task 3 report template, so that you can compare them with the results of your own Python code.

The scripts are described in detail in [Task_3_OpenFOAM/README.md](Task_3_OpenFOAM/README.md). Below are the steps to get started.

## Step 1: Get the files

Download the files of the course project as described in [README.md](README.md#get-the-files), if you have not already done so. If you downloaded them earlier, get the latest version with `git pull` in `~/MTF073_CFD_Tasks`. The scripts for Task 3 are in `~/MTF073_CFD_Tasks/Task_3_OpenFOAM`.

## Step 2: Install the Python packages

In the **Ubuntu** terminal, install NumPy and Matplotlib, which are used for the post-processing, if you have not already done so for Task 1 or 2:

```
sudo apt install -y python3-numpy python3-matplotlib
```

## Step 3: Run a case

In the **Ubuntu** terminal, first make sure that OpenFOAM is sourced (activated):

```
foamVersion
```

This should print `OpenFOAM-v2606`. It is automatic with the installation in [01_Install_OpenFOAM-v2606_WSL.md](01_Install_OpenFOAM-v2606_WSL.md).

Then set up, run and post-process your case, here case 16:

```
cd ~/MTF073_CFD_Tasks/Task_3_OpenFOAM
./t3foam.py 16
```

The script tells you that case 16 has the same flow as case 11, and runs case 11, on the coarse and the fine mesh. This takes a while, since each simulation first compiles some code.

Run all four cases with:

```
./t3foam.py all
```

Show all options with:

```
./t3foam.py -h
```

## Step 4: Look at the results

In Windows File Explorer, go to `MTF073_CFD_Tasks\Task_3_OpenFOAM\results` in your Ubuntu home directory (see [01_Install_OpenFOAM-v2606_WSL.md](01_Install_OpenFOAM-v2606_WSL.md#find-your-linux-files-in-windows)), and double-click `index.html`. It opens in your web browser, with a table of all post-processed cases. Click on a case, e.g. *Case 11*, to see its results. The case page has links at the top: *All cases* goes back to the table, and the others go to each section of the results (*1 Case*, *3 Validation*, *4.1 Results & 5 Convergence* and *6 Mesh study*). The section numbers are those of the Task 3 report template. If the page is already open in your web browser, reload it (F5) to see new results.

The hybrid scheme and TDMA are not available in OpenFOAM. The OpenFOAM results are therefore computed with the upwind scheme and Gauss-Seidel, and compared with reference results from the course Python code with the same settings (`scheme = 'FOU_CD'` and `linSol_pp = 'GS'`). These settings are used only to make the comparison as direct as possible. They are not recommendations: in the course code, hybrid and TDMA are the default. The velocity validation plots compare with the velocity field that is used in Task 2, which is computed with the hybrid scheme. This shows the effect of the scheme.

The OpenFOAM cases are in `Task_3_OpenFOAM/runs`, with one directory per case and mesh. Each of them has a `.foam` file, e.g. `runs/Case_11/coarse/coarse.foam`. Open it in ParaView as described in [02_Install_ParaView_Windows.md](02_Install_ParaView_Windows.md).

## Clean up

In the **Ubuntu** terminal, remove everything that was generated:

```
cd ~/MTF073_CFD_Tasks/Task_3_OpenFOAM
./Allclean
```

---

© 2026 Håkan Nilsson. Licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
