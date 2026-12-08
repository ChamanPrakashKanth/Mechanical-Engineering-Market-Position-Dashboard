"""M8 teaching assembly, in mm. Install cadquery-ocp; run to export and check.
Use --verify to re-import the existing files without overwriting them.
"""
from itertools import combinations
from math import cos, sin, pi, sqrt, isclose
from pathlib import Path
import sys
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Compound

DIAMETER, LENGTH, HEX_AF, HEAD = 8., 25., 13., 5.3
NUT_BORE, NUT_HEIGHT = 8.1, 6.5  # Assembly proxy, not a tapped hole.
WASHER_ID, WASHER_OD, WASHER_HEIGHT = 8.4, 16., 1.6
PLATE_HOLE, PLATE_WIDTH, PLATE_HEIGHT = 9., 24., 6.
GRIP = 2 * PLATE_HEIGHT
NUT_BASE = GRIP + WASHER_HEIGHT
STACK = NUT_BASE + NUT_HEIGHT
HERE = Path(__file__).resolve().parent


def cylinder(d, z, h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), d/2, h).Shape()


def hex_prism(z, h):
    r = HEX_AF/sqrt(3)
    wire = BRepBuilderAPI_MakePolygon()
    for i in range(6):
        wire.Add(gp_Pnt(r*cos(i*pi/3), r*sin(i*pi/3), z))
    wire.Close()
    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, h)).Shape()


def parts():
    if not DIAMETER < min(NUT_BORE, WASHER_ID, PLATE_HOLE) or LENGTH <= STACK:
        raise ValueError("This simplified model needs radial clearance and positive stick-out")
    screw = BRepAlgoAPI_Fuse(hex_prism(-HEAD, HEAD), cylinder(DIAMETER, 0, LENGTH)).Shape()
    nut = BRepAlgoAPI_Cut(hex_prism(NUT_BASE, NUT_HEIGHT),
                         cylinder(NUT_BORE, NUT_BASE-1, NUT_HEIGHT+2)).Shape()
    washer = BRepAlgoAPI_Cut(cylinder(WASHER_OD, GRIP, WASHER_HEIGHT),
                            cylinder(WASHER_ID, GRIP-1, WASHER_HEIGHT+2)).Shape()
    plates = []
    for z in (0, PLATE_HEIGHT):
        blank = BRepPrimAPI_MakeBox(gp_Pnt(-PLATE_WIDTH/2, -PLATE_WIDTH/2, z),
                                   PLATE_WIDTH, PLATE_WIDTH, PLATE_HEIGHT).Shape()
        plates.append(BRepAlgoAPI_Cut(blank, cylinder(PLATE_HOLE, z-1, PLATE_HEIGHT+2)).Shape())
    return screw, nut, washer, *plates


def write(name, shape):
    writer = STEPControl_Writer()
    if (writer.Transfer(shape, STEPControl_AsIs) != IFSelect_RetDone or
            writer.Write(str(HERE / f"m8-{name}.step")) != IFSelect_RetDone):
        raise ValueError(f"Export failed: {name}")


def export():
    shapes = parts()
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for shape in shapes:
        builder.Add(compound, shape)
    write("joint", compound)
    for name, shape in zip(("screw", "nut", "washer"), shapes):
        write(name, shape)


def load(name):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(HERE / f"m8-{name}.step")) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError(f"Import failed: {name}")
    solids = []
    it = TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    while it.More():
        shape = it.Current()
        if not BRepCheck_Analyzer(shape).IsValid():
            raise ValueError(f"Invalid solid: {name}")
        solids.append(shape)
        it.Next()
    return solids


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def limits(s):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(s, b, False, False)
    return b.Get()


def near(actual, expected):
    if not isclose(actual, expected, rel_tol=0, abs_tol=1e-6):
        raise ValueError(f"Expected {expected}, got {actual}")


def verify():
    area = sqrt(3)/2 * HEX_AF**2
    disk = lambda d: pi * (d/2)**2
    specs = [
        ("screw", -HEAD, LENGTH, area*HEAD + disk(DIAMETER)*LENGTH, HEX_AF),
        ("lower plate", 0, PLATE_HEIGHT, (PLATE_WIDTH**2-disk(PLATE_HOLE))*PLATE_HEIGHT, PLATE_WIDTH),
        ("upper plate", PLATE_HEIGHT, GRIP, (PLATE_WIDTH**2-disk(PLATE_HOLE))*PLATE_HEIGHT, PLATE_WIDTH),
        ("washer", GRIP, NUT_BASE, (disk(WASHER_OD)-disk(WASHER_ID))*WASHER_HEIGHT, WASHER_OD),
        ("nut", NUT_BASE, STACK, (area-disk(NUT_BORE))*NUT_HEIGHT, HEX_AF),
    ]
    def check(shape, spec):
        _, z0, z1, vol, width = spec
        _, y0, actual_z0, _, y1, actual_z1 = limits(shape)
        for actual, expected in ((actual_z0, z0), (actual_z1, z1), (y1-y0, width), (volume(shape), vol)):
            near(actual, expected)

    solids = sorted(load("joint"), key=lambda s: limits(s)[2])
    if len(solids) != len(specs):
        raise ValueError("Expected five assembly solids")
    for shape, spec in zip(solids, specs):
        check(shape, spec)
    for left, right in combinations(solids, 2):
        common = BRepAlgoAPI_Common(left, right)
        if not common.IsDone():
            raise ValueError("Could not check assembly overlap")
        near(volume(common.Shape()), 0)
    for spec in (specs[0], specs[3], specs[4]):
        separate = load(spec[0])
        if len(separate) != 1:
            raise ValueError(f"Expected one solid for {spec[0]}")
        check(separate[0], spec)
    stickout = limits(solids[0])[5] - limits(solids[-1])[5]
    near(stickout, LENGTH-STACK)
    print(f"Four STEP files verified: five valid assembly solids, no volume overlap, {stickout:.2f} mm protrusion.")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        export()
    elif sys.argv[1:] != ["--verify"]:
        raise SystemExit("Use no arguments or --verify")
    verify()
