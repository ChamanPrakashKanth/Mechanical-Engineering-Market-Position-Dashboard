"""Export and re-import an ideal sine bar demonstration (millimetres).
Requires cadquery-ocp. Change ANGLE_DEG or SPACING, then run this file.
Use --verify path.step to validate an existing export against these parameters.
"""
from math import asin, cos, degrees, isclose, pi, radians, sin
from pathlib import Path
import sys

from OCP.BRep import BRep_Builder
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Compound

SPACING = 100.0
ANGLE_DEG = 30.0
RADIUS, WIDTH, THICKNESS, OVERHANG, BLOCK_WIDTH = 5.0, 20.0, 8.0, 10.0, 16.0


def setup():
    if not 0 < ANGLE_DEG <= 45 or SPACING <= 2 * BLOCK_WIDTH:
        raise ValueError("Use 0 < angle <= 45 degrees and spacing > 32 mm")
    theta = radians(ANGLE_DEG)
    return theta, SPACING * cos(theta), SPACING * sin(theta)


def box(x, y, z, length, width, height):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), length, width, height).Shape()


def export(path):
    theta, run, rise = setup()
    transform = gp_Trsf()
    transform.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, -1, 0)), theta)
    transform.SetTranslationPart(gp_Vec(0, 0, RADIUS))
    blank = box(-OVERHANG, -WIDTH/2, RADIUS, SPACING+2*OVERHANG, WIDTH, THICKNESS)
    bar = BRepBuilderAPI_Transform(blank, transform, True).Shape()
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    builder.Add(compound, bar)
    for x, z in ((0, RADIUS), (run, rise+RADIUS)):
        roller = BRepPrimAPI_MakeCylinder(
            gp_Ax2(gp_Pnt(x, -WIDTH/2, z), gp_Dir(0, 1, 0)), RADIUS, WIDTH
        ).Shape()
        builder.Add(compound, roller)
    builder.Add(compound, box(run-BLOCK_WIDTH/2, -WIDTH/2, 0, BLOCK_WIDTH, WIDTH, rise))
    writer = STEPControl_Writer()
    if (writer.Transfer(compound, STEPControl_AsIs) != IFSelect_RetDone
            or writer.Write(str(path)) != IFSelect_RetDone):
        raise ValueError("STEP export failed")


def verify(path):
    theta, run, rise = setup()
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError("STEP import failed")
    exp = TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    bodies = []
    while exp.More():
        shape = exp.Current()
        if not BRepCheck_Analyzer(shape).IsValid():
            raise ValueError("Invalid STEP solid")
        props, bounds = GProp_GProps(), Bnd_Box()
        BRepGProp.VolumeProperties_s(shape, props)
        BRepBndLib.AddOptimal_s(shape, bounds, False, False)
        p = props.CentreOfMass()
        bodies.append((props.Mass(), p.X(), p.Y(), p.Z(), bounds.Get()))
        exp.Next()

    def near(value, expected):
        if not isclose(value, expected, abs_tol=1e-6, rel_tol=0):
            raise ValueError(f"Expected {expected}, read {value}")

    if len(bodies) != 4:
        raise ValueError(f"Expected four solids, read {len(bodies)}")
    roller_v = pi * RADIUS**2 * WIDTH
    rollers = sorted((b for b in bodies if abs(b[0]-roller_v) < 1e-6 and
                     abs(b[4][5]-b[4][2]-2*RADIUS) < 1e-6), key=lambda b: b[1])
    rest = [b for b in bodies if b not in rollers]
    if len(rollers) != 2:
        raise ValueError("Expected two equal rollers")
    low, high = rollers
    for r, x, z in ((low, 0, RADIUS), (high, run, rise+RADIUS)):
        for value, expected in zip(r[1:], (x, 0, z)):
            near(value, expected)
        for value, expected in zip(r[4], (x-RADIUS,-WIDTH/2,z-RADIUS,x+RADIUS,WIDTH/2,z+RADIUS)):
            near(value, expected)
    expected_bar_v = (SPACING+2*OVERHANG)*WIDTH*THICKNESS
    bar = min(rest, key=lambda b: abs(b[0]-expected_bar_v))
    block = next(b for b in rest if b is not bar)
    bar_z = RADIUS + THICKNESS/2
    for value, expected in zip(bar[:4], (expected_bar_v, run/2-bar_z*sin(theta),
                                        0, RADIUS+rise/2+bar_z*cos(theta))):
        near(value, expected)
    near(block[0], BLOCK_WIDTH*WIDTH*rise)
    for value, expected in zip(block[4], (run-BLOCK_WIDTH/2,-WIDTH/2,0,
                                       run+BLOCK_WIDTH/2,WIDTH/2,rise)):
        near(value, expected)
    measured_rise = high[3]-low[3]
    measured_spacing = ((high[1]-low[1])**2+measured_rise**2)**0.5
    near(measured_spacing, SPACING)
    measured_angle = degrees(asin(measured_rise/measured_spacing))
    near(measured_angle, ANGLE_DEG)
    print(f"STEP import: 4 valid solids; spacing {measured_spacing:.3f} mm; "
          f"lift {measured_rise:.3f} mm; setup angle {measured_angle:.3f} degrees")


if __name__ == "__main__":
    output = Path(__file__).with_suffix(".step")
    if len(sys.argv) == 3 and sys.argv[1] == "--verify":
        verify(Path(sys.argv[2]))
    elif len(sys.argv) == 1:
        export(output)
        verify(output)
    else:
        raise SystemExit("Use no arguments or --verify path.step")
