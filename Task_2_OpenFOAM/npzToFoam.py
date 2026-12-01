#!/usr/bin/env python3
"""
npzToFoam.py - convert the mesh and velocity field of an MTF073 Task 2 case
to an OpenFOAM case: constant/polyMesh and 0.orig/U.

The mesh (meshes.zip: meshes/Case_N_<mesh>.npz, arrays pointX and pointY)
and the velocity in the nodes (velocityData.zip: velocityData/Case_N_<mesh>.npz,
arrays u and v) are the same as those imported by the course Python code.

The OpenFOAM mesh gets one cell in the z direction (thickness given by
--thickness). The cells are the control volumes of the course code, so the
internal nodes are the cell centres and the boundary nodes are the boundary
face centres. The velocity in the internal nodes is written to the cells,
and the velocity in the boundary nodes to the boundary faces.

The boundary faces are put in patches according to the velocity in the
boundary nodes:
    inlet           velocity into the domain
    outlet          velocity out of the domain
    south (y = 0), east (x = L), north (y = H), west (x = 0)
                    walls (zero velocity)
    frontAndBack    empty (makes the case 2D)

Usage:
    ./npzToFoam.py 16 coarse caseDir
    ./npzToFoam.py 16 fine caseDir --thickness 0.1
"""
import argparse
import io
import os
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_THICKNESS = 0.1
PATCH_ORDER = ('inlet', 'outlet', 'south', 'east', 'north', 'west')


# ---------------------------------------------------------------------------
# Reading the course data
# ---------------------------------------------------------------------------
def _load(zip_path, member):
    with zipfile.ZipFile(zip_path) as z:
        return np.load(io.BytesIO(z.read(member)))


def load_case(case, mesh, data_dir=HERE):
    """Return x (nx+1), y (ny+1) point coordinates and u, v (nx+2, ny+2) in
    the nodes, for case number 'case' and mesh 'coarse' or 'fine'."""
    name = f"Case_{case}_{mesh}.npz"
    m = _load(os.path.join(data_dir, 'meshes.zip'), 'meshes/' + name)
    vel = _load(os.path.join(data_dir, 'velocityData.zip'), 'velocityData/' + name)
    pointX, pointY = m['pointX'], m['pointY']
    x = np.asarray(pointX[:, 0], dtype=float)
    y = np.asarray(pointY[0, :], dtype=float)
    if not (np.allclose(pointX, x[:, None]) and np.allclose(pointY, y[None, :])):
        raise ValueError(f"{name}: the mesh is not rectilinear")
    u, v = np.asarray(vel['u'], dtype=float), np.asarray(vel['v'], dtype=float)
    if u.shape != (len(x) + 1, len(y) + 1):
        raise ValueError(f"{name}: velocity and mesh sizes do not match")
    return x, y, u, v


def mesh_info(x, y):
    """Some cell-size information about the mesh, as a dict."""
    info = {}
    for name, c in (('x', x), ('y', y)):
        d = np.diff(c)
        ratio = np.maximum(d[1:] / d[:-1], d[:-1] / d[1:])
        info['n' + name] = len(d)
        info['d' + name + '_min'] = float(d.min())
        info['d' + name + '_max'] = float(d.max())
        info['max_ratio_' + name] = float(ratio.max())
    return info


# ---------------------------------------------------------------------------
# Writing the OpenFOAM files
# ---------------------------------------------------------------------------
def _header(foam_class, obj, location, note=None):
    s = ("/*--------------------------------*- C++ -*----------------------------------*\\\n"
         "  Written by npzToFoam.py (MTF073 Task 2 OpenFOAM cases)\n"
         "\\*---------------------------------------------------------------------------*/\n"
         "FoamFile\n{\n    version     2.0;\n    format      ascii;\n"
         f"    class       {foam_class};\n")
    if note:
        s += f'    note        "{note}";\n'
    s += f'    location    "{location}";\n    object      {obj};\n}}\n\n'
    return s


def _kind(un):
    """Patch kind from the velocity component along the outward normal."""
    if un < 0:
        return 'inlet'
    if un > 0:
        return 'outlet'
    return None


def write_case(case_dir, x, y, u, v, thickness=DEFAULT_THICKNESS):
    """Write constant/polyMesh and 0.orig/U. Returns {patch: nFaces}."""
    nx, ny = len(x) - 1, len(y) - 1

    def pt(i, j, k):
        return i + (nx + 1) * (j + (ny + 1) * k)

    def cell(i, j):
        return i + nx * j

    faces, owner, neighbour = [], [], []
    # Internal faces, upper-triangular order (sorted by owner, then neighbour).
    # Point order gives (right-hand rule) a normal from owner to neighbour.
    for j in range(ny):
        for i in range(nx):
            if i < nx - 1:  # east face of cell (i,j), normal +x
                faces.append((pt(i+1, j, 0), pt(i+1, j+1, 0), pt(i+1, j+1, 1), pt(i+1, j, 1)))
                owner.append(cell(i, j))
                neighbour.append(cell(i+1, j))
            if j < ny - 1:  # north face of cell (i,j), normal +y
                faces.append((pt(i, j+1, 0), pt(i, j+1, 1), pt(i+1, j+1, 1), pt(i+1, j+1, 0)))
                owner.append(cell(i, j))
                neighbour.append(cell(i, j+1))
    n_internal = len(faces)

    # Boundary faces (normals out of the domain), with the boundary node
    # (I, J) at the face centre, sorted into patches by the velocity there.
    groups = {name: [] for name in PATCH_ORDER}
    for j in range(ny):
        f = (pt(0, j, 0), pt(0, j, 1), pt(0, j+1, 1), pt(0, j+1, 0))
        groups[_kind(-u[0, j+1]) or 'west'].append((f, cell(0, j), (0, j+1)))
        f = (pt(nx, j, 0), pt(nx, j+1, 0), pt(nx, j+1, 1), pt(nx, j, 1))
        groups[_kind(u[nx+1, j+1]) or 'east'].append((f, cell(nx-1, j), (nx+1, j+1)))
    for i in range(nx):
        f = (pt(i, 0, 0), pt(i+1, 0, 0), pt(i+1, 0, 1), pt(i, 0, 1))
        groups[_kind(-v[i+1, 0]) or 'south'].append((f, cell(i, 0), (i+1, 0)))
        f = (pt(i, ny, 0), pt(i, ny, 1), pt(i+1, ny, 1), pt(i+1, ny, 0))
        groups[_kind(v[i+1, ny+1]) or 'north'].append((f, cell(i, ny-1), (i+1, ny+1)))

    patches = []  # (name, type, nFaces, startFace)
    for name in PATCH_ORDER:
        patches.append((name, 'patch', len(groups[name]), len(faces)))
        for f, o, _ in groups[name]:
            faces.append(f)
            owner.append(o)
    back = [((pt(i, j, 0), pt(i, j+1, 0), pt(i+1, j+1, 0), pt(i+1, j, 0)), cell(i, j))
            for j in range(ny) for i in range(nx)]
    front = [((pt(i, j, 1), pt(i+1, j, 1), pt(i+1, j+1, 1), pt(i, j+1, 1)), cell(i, j))
             for j in range(ny) for i in range(nx)]
    patches.append(('frontAndBack', 'empty', 2 * nx * ny, len(faces)))
    for f, o in back + front:
        faces.append(f)
        owner.append(o)

    points = [(xx, yy, zz) for zz in (0.0, thickness) for yy in y for xx in x]

    # constant/polyMesh
    mesh_dir = os.path.join(case_dir, 'constant', 'polyMesh')
    os.makedirs(mesh_dir, exist_ok=True)
    note = (f"nPoints:{len(points)}  nCells:{nx*ny}  "
            f"nFaces:{len(faces)}  nInternalFaces:{n_internal}")

    def write(name, foam_class, items, with_note=False):
        with open(os.path.join(mesh_dir, name), 'w') as fh:
            fh.write(_header(foam_class, name, 'constant/polyMesh',
                             note if with_note else None))
            fh.write(f"{len(items)}\n(\n")
            fh.write("\n".join(items))
            fh.write("\n)\n")

    write('points', 'vectorField', [f"({float(a)!r} {float(b)!r} {float(c)!r})" for a, b, c in points])
    write('faces', 'faceList', ["4({} {} {} {})".format(*f) for f in faces])
    write('owner', 'labelList', [str(c) for c in owner], with_note=True)
    write('neighbour', 'labelList', [str(c) for c in neighbour], with_note=True)
    write('boundary', 'polyBoundaryMesh',
          [f"    {name}\n    {{\n        type            {kind};\n"
           + ("        inGroups        1(empty);\n" if kind == 'empty' else "")
           + f"        nFaces          {n};\n        startFace       {start};\n    }}"
           for name, kind, n, start in patches])

    # 0.orig/U
    def vec(I, J):
        return f"({float(u[I, J])!r} {float(v[I, J])!r} 0)"

    def vlist(items):
        return f"nonuniform List<vector>\n{len(items)}\n(\n" + "\n".join(items) + "\n)"

    zero_dir = os.path.join(case_dir, '0.orig')
    os.makedirs(zero_dir, exist_ok=True)
    with open(os.path.join(zero_dir, 'U'), 'w') as fh:
        fh.write(_header('volVectorField', 'U', '0'))
        fh.write("dimensions      [0 1 -1 0 0 0 0];\n\n")
        fh.write("internalField   " + vlist([vec(i+1, j+1) for j in range(ny) for i in range(nx)])
                 + ";\n\nboundaryField\n{\n")
        for name in PATCH_ORDER:
            fh.write(f"    {name}\n    {{\n        type            fixedValue;\n"
                     f"        value           {vlist([vec(*IJ) for _, _, IJ in groups[name]])};\n    }}\n")
        fh.write("    frontAndBack\n    {\n        type            empty;\n    }\n}\n")

    return {name: len(groups[name]) for name in PATCH_ORDER}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('case', type=int, help="case number (1-25)")
    p.add_argument('mesh', choices=('coarse', 'fine'), help="mesh")
    p.add_argument('caseDir', help="OpenFOAM case directory")
    p.add_argument('--thickness', type=float, default=DEFAULT_THICKNESS,
                   help=f"mesh thickness in z (default {DEFAULT_THICKNESS})")
    p.add_argument('--data', default=HERE,
                   help="directory with meshes.zip and velocityData.zip (default: next to this script)")
    a = p.parse_args()
    x, y, u, v = load_case(a.case, a.mesh, a.data)
    n = write_case(a.caseDir, x, y, u, v, a.thickness)
    print(f"Wrote constant/polyMesh and 0.orig/U in {a.caseDir}: "
          f"{len(x)-1} x {len(y)-1} cells, L = {x[-1]:.4g}, H = {y[-1]:.4g}")
    print("Boundary faces: " + ", ".join(f"{k} {v}" for k, v in n.items()))


if __name__ == '__main__':
    main()
