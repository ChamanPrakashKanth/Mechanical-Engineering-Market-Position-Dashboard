"""Educational machine-foot and slotted shim stack in mm. Requires cadquery-ocp."""
from itertools import combinations
from math import isclose
from pathlib import Path
import sys

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Pnt

WIDTH, DEPTH, BASE, FOOT = 30., 30., 8., 6.
SLOT, SLOT_DEPTH = 10., 20.
GAP, SHIMS = .40, (.20, .10)
FILE = Path(__file__).with_suffix('.step')


def box(x, y, z, dx, dy, dz):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), dx, dy, dz).Shape()


def shim(z, t):
    blank = box(0, 0, z, WIDTH, DEPTH, t)
    tool = box((WIDTH-SLOT)/2, -1, z-1, SLOT, SLOT_DEPTH+1, t+2)
    cut = BRepAlgoAPI_Cut(blank, tool)
    if not cut.IsDone():
        raise ValueError('Slot cut failed')
    return cut.Shape()


def export():
    if not (0 < SLOT < WIDTH and 0 < SLOT_DEPTH < DEPTH
            and all(t > 0 for t in SHIMS) and 0 < sum(SHIMS) < GAP):
        raise ValueError('Dimensions must leave a positive residual gap')
    assembly = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(assembly)
    builder.Add(assembly, box(0, 0, 0, WIDTH, DEPTH, BASE))
    z = BASE
    for t in SHIMS:
        builder.Add(assembly, shim(z, t))
        z += t
    builder.Add(assembly, box(0, 0, BASE+GAP, WIDTH, DEPTH, FOOT))
    writer = STEPControl_Writer()
    if writer.Transfer(assembly, STEPControl_AsIs) != IFSelect_RetDone or writer.Write(str(FILE)) != IFSelect_RetDone:
        raise ValueError('STEP write failed')


def bounds(shape):
    bounds_ = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, bounds_, False, False)
    return bounds_.Get()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def near(value, target):
    if not isclose(value, target, rel_tol=0, abs_tol=1e-6):
        raise ValueError(f'Expected {target}, got {value}')


def verify():
    reader = STEPControl_Reader()
    if reader.ReadFile(str(FILE)) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError('STEP import failed')
    solids = []
    explorer = TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    while explorer.More():
        s = explorer.Current()
        if not BRepCheck_Analyzer(s).IsValid():
            raise ValueError('Invalid solid after STEP import')
        solids.append(s)
        explorer.Next()
    if len(solids) != len(SHIMS)+2:
        raise ValueError('Unexpected solid count')
    solids.sort(key=lambda s: bounds(s)[2])
    aabb = [bounds(s) for s in solids]
    for b in aabb:
        for i, target in enumerate((0., 0., WIDTH, DEPTH)):
            near(b[(0,1,3,4)[i]], target)
    area = WIDTH*DEPTH - SLOT*SLOT_DEPTH
    near(aabb[-1][2]-aabb[0][5], GAP)
    near(aabb[-1][2]-aabb[-2][5], GAP-sum(SHIMS))
    near(aabb[0][2], 0.)
    near(aabb[0][5], BASE)
    near(aabb[-1][5]-aabb[-1][2], FOOT)
    for i,t in enumerate(SHIMS,1):
        near(aabb[i][2], aabb[i-1][5])
        near(aabb[i][5]-aabb[i][2], t)
        near(volume(solids[i]), area*t)
    for x,y in combinations(solids,2):
        op = BRepAlgoAPI_Common(x,y)
        if not op.IsDone():
            raise ValueError('Overlap check failed')
        near(volume(op.Shape()), 0.)
    print(f'{len(solids)} valid solids; residual gap {aabb[-1][2]-aabb[-2][5]:.3f} mm; zero volume overlap')


if __name__ == '__main__':
    if '--verify' not in sys.argv:
        export()
    verify()
