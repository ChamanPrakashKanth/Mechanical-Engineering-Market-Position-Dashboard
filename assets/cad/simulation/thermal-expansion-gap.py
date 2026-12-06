"""Editable cold geometry in millimetres; requires the cadquery-ocp package.

Run with no arguments to export the companion STEP and check it on re-import.
This model does not encode material properties, constraints or stress results.
"""
from math import isclose
from pathlib import Path
import sys

from OCP.BRep import BRep_Builder
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Compound

BAR_LENGTH = 1000.0
BAR_SIDE = 10.0
STOP_SIDE = 20.0
GAP = 0.50


def read_step(path):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError("Could not import STEP")
    return reader.OneShape()


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return box.Get()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def verify(path):
    shape = read_step(path)
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    solids = []
    while explorer.More():
        solids.append(explorer.Current())
        explorer.Next()
    solids.sort(key=lambda item: bounds(item)[0])
    if len(solids) != 2 or not all(BRepCheck_Analyzer(s).IsValid() for s in solids):
        raise ValueError("Expected two valid STEP solids")

    def near(a, b):
        if not isclose(a, b, rel_tol=0, abs_tol=1e-6):
            raise ValueError(f"Expected {b}; read {a}")

    bar, stop = solids
    for solid, expected, expected_volume in (
        (bar, (0, -BAR_SIDE/2, -BAR_SIDE/2, BAR_LENGTH, BAR_SIDE/2, BAR_SIDE/2),
         BAR_LENGTH * BAR_SIDE**2),
        (stop, (BAR_LENGTH+GAP, -STOP_SIDE/2, -STOP_SIDE/2,
                BAR_LENGTH+GAP+STOP_SIDE, STOP_SIDE/2, STOP_SIDE/2), STOP_SIDE**3),
    ):
        for a, b in zip(bounds(solid), expected):
            near(a, b)
        near(volume(solid), expected_volume)
    gap = BRepExtrema_DistShapeShape(bar, stop)
    if not gap.IsDone():
        raise ValueError("Could not measure solid separation")
    near(gap.Value(), GAP)
    print(f"STEP import: two valid solids; {volume(bar):g} / {volume(stop):g} mm³; gap {gap.Value():.2f} mm")


def export(path):
    if min(BAR_LENGTH, BAR_SIDE, STOP_SIDE, GAP) <= 0 or STOP_SIDE < BAR_SIDE:
        raise ValueError("Use positive dimensions and a stop at least as wide as the bar")
    shapes = (
        BRepPrimAPI_MakeBox(gp_Pnt(0, -BAR_SIDE/2, -BAR_SIDE/2),
                           BAR_LENGTH, BAR_SIDE, BAR_SIDE).Shape(),
        BRepPrimAPI_MakeBox(gp_Pnt(BAR_LENGTH+GAP, -STOP_SIDE/2, -STOP_SIDE/2),
                           STOP_SIDE, STOP_SIDE, STOP_SIDE).Shape(),
    )
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for shape in shapes:
        builder.Add(compound, shape)
    writer = STEPControl_Writer()
    if writer.Transfer(compound, STEPControl_AsIs) != IFSelect_RetDone:
        raise ValueError("Could not transfer geometry")
    if writer.Write(str(path)) != IFSelect_RetDone:
        raise ValueError("Could not write STEP")
    path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    step = Path(__file__).with_suffix(".step")
    if sys.argv[1:] != ["--verify"]:
        export(step)
    verify(step)
