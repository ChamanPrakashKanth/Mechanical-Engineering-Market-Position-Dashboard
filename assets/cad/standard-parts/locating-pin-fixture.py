"""Editable teaching fixture, dimensions in mm. Requires cadquery-ocp.
Run without arguments to export STEP, or pass --verify to check the saved file.
"""
from math import asin, isclose, pi, sqrt
from pathlib import Path
import sys

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

PITCH, MISMATCH, PIN_R, HOLE_R, HALF_WEB = 40., .35, 5., 5.1, 1.
PLATE_Z, PLATE_H, PIN_H, ROW = 2., 5., 9., 34.
FILE = Path(__file__).with_suffix('.step')


def box(x, y, z, dx, dy, dz):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), dx, dy, dz).Shape()


def cyl(x, y, z, radius, height):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), radius, height).Shape()


def cut(a, b):
    op = BRepAlgoAPI_Cut(a, b)
    if not op.IsDone():
        raise ValueError('Cut failed')
    return op.Shape()


def parts(row, relief):
    plate = box(-10, row-12, PLATE_Z, PITCH+MISMATCH+20, 24, PLATE_H)
    for x in (0, PITCH+MISMATCH):
        plate = cut(plate, cyl(x, row, 0, HOLE_R, PIN_H+1))
    second = cyl(PITCH, row, 0, PIN_R, PIN_H)
    if relief:
        # Preserve the two round lobes in Y; relieve the sides along pin pitch X.
        op = BRepAlgoAPI_Common(second, box(PITCH-HALF_WEB, row-PIN_R-1, -1,
                                           2*HALF_WEB, 2*PIN_R+2, PIN_H+2))
        if not op.IsDone():
            raise ValueError('Relief failed')
        second = op.Shape()
    return cyl(0, row, 0, PIN_R, PIN_H), second, plate


def export():
    assembly = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(assembly)
    for shape in (*parts(0, False), *parts(ROW, True)):
        builder.Add(assembly, shape)
    writer = STEPControl_Writer()
    if writer.Transfer(assembly, STEPControl_AsIs) != IFSelect_RetDone or writer.Write(str(FILE)) != IFSelect_RetDone:
        raise ValueError('STEP export failed')


def bounds(shape):
    box_ = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box_, False, False)
    return box_.Get()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def near(a, b):
    if not isclose(a, b, rel_tol=0, abs_tol=1e-6):
        raise ValueError(f'Expected {b}, got {a}')


def overlap(a, b):
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        raise ValueError('Overlap check failed')
    return volume(op.Shape())


def verify():
    reader = STEPControl_Reader()
    if reader.ReadFile(str(FILE)) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError('STEP import failed')
    items = []
    it = TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    while it.More():
        s = it.Current()
        if not BRepCheck_Analyzer(s).IsValid():
            raise ValueError('Invalid solid after STEP import')
        items.append(s)
        it.Next()
    if len(items) != 6:
        raise ValueError('Expected six solids')
    for row, relief in ((0., False), (ROW, True)):
        group = [s for s in items if abs((bounds(s)[1]+bounds(s)[4])/2-row) < 1e-6]
        if len(group) != 3:
            raise ValueError('Expected two pins and one coupon per row')
        plate, primary, secondary = sorted(group, key=lambda s: bounds(s)[0])
        for shape, want in [
            (plate, (-10,row-12,PLATE_Z,PITCH+MISMATCH+10,row+12,PLATE_Z+PLATE_H)),
            (primary, (-PIN_R,row-PIN_R,0,PIN_R,row+PIN_R,PIN_H)),
            (secondary, (PITCH-(HALF_WEB if relief else PIN_R),row-PIN_R,0,
                         PITCH+(HALF_WEB if relief else PIN_R),row+PIN_R,PIN_H)),
        ]:
            for observed, expected in zip(bounds(shape), want):
                near(observed, expected)
        near(volume(plate), ((PITCH+MISMATCH+20)*24-2*pi*HOLE_R**2)*PLATE_H)
        near(volume(primary), pi*PIN_R**2*PIN_H)
        secondary_area = (2*(HALF_WEB*sqrt(PIN_R**2-HALF_WEB**2)+PIN_R**2*asin(HALF_WEB/PIN_R))
                          if relief else pi*PIN_R**2)
        near(volume(secondary), secondary_area*PIN_H)
        near(overlap(primary, plate), 0)
        near(overlap(primary, secondary), 0)
        interference = overlap(secondary, plate)
        if relief:
            near(interference, 0)
        elif interference <= 1e-6:
            raise ValueError('Expected visible interference in round-pin counterexample')
        print(f"{'Relieved' if relief else 'Round'} secondary pin overlap: {interference:.3f} mm³")
    # Largest distance from offset hole center to clipped circular profile.
    gap = HOLE_R - sqrt(PIN_R**2+2*MISMATCH*HALF_WEB+MISMATCH**2)
    if not (MISMATCH > 2*(HOLE_R-PIN_R) and gap > 0):
        raise ValueError('Parameters no longer demonstrate a failed round fit and clearing relieved fit')
    print(f'Six valid solids, {MISMATCH:.2f} mm spacing mismatch, relieved minimum gap {gap:.3f} mm.')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        export()
    elif sys.argv[1:] != ['--verify']:
        raise SystemExit('Use no arguments or --verify')
    verify()
