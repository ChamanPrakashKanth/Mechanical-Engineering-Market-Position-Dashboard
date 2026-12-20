"""Educational shaft, spacer and split retaining ring in mm. Requires cadquery>=2.7."""
from itertools import combinations
from math import isclose, pi
from pathlib import Path
import sys

import cadquery as cq

SHAFT_R, SHOULDER_R, GROOVE_R = 10.0, 13.0, 9.0
SPACER_IN, SPACER_OUT, RING_OUT = 10.1, 14.0, 12.4
SHOULDER, GROOVE_START, GROOVE_END, SHAFT_END = 6.0, 26.0, 28.0, 34.0
SPACER_T, RING_T, RING_ARC = 19.5, 1.5, 320.0
FILE = Path(__file__).with_suffix(".step")


def cylinder(radius, lo, hi, angle=360.0):
    return cq.Solid.makeCylinder(radius, hi - lo, cq.Vector(0, 0, lo), angleDegrees=angle)


def make():
    if not (0 < GROOVE_R < SHAFT_R < SPACER_IN < RING_OUT < SPACER_OUT
            and SHAFT_R < SHOULDER_R and 0 < SHOULDER < GROOVE_START < GROOVE_END < SHAFT_END
            and 0 < RING_T <= GROOVE_END - GROOVE_START
            and 0 < SPACER_T <= GROOVE_START - SHOULDER and 0 < RING_ARC < 360):
        raise ValueError("Invalid geometry for a spacer between an integral shoulder and a split ring")
    shaft = cylinder(SHOULDER_R, 0, SHOULDER).fuse(
        cylinder(SHAFT_R, SHOULDER, GROOVE_START),
        cylinder(GROOVE_R, GROOVE_START, GROOVE_END),
        cylinder(SHAFT_R, GROOVE_END, SHAFT_END),
    ).clean()
    hi = SHOULDER + SPACER_T
    spacer = cylinder(SPACER_OUT, SHOULDER, hi).cut(cylinder(SPACER_IN, SHOULDER, hi))
    ring = cylinder(RING_OUT, GROOVE_START, GROOVE_START + RING_T, RING_ARC).cut(
        cylinder(GROOVE_R, GROOVE_START, GROOVE_START + RING_T)
    )
    return cq.Compound.makeCompound([shaft, spacer, ring])


def verify():
    solids = cq.importers.importStep(str(FILE)).solids().vals()
    if len(solids) != 3 or not all(s.isValid() for s in solids):
        raise ValueError("STEP must contain three valid solids")
    shaft, spacer, ring = sorted(solids, key=lambda s: s.BoundingBox().zmin)

    def near(actual, expected):
        if not isclose(actual, expected, rel_tol=0, abs_tol=1e-6):
            raise ValueError(f"Expected {expected}, got {actual}")

    solids = [shaft, spacer, ring]
    for s, (lo, hi, radius) in zip(solids, (
        (0, SHAFT_END, SHOULDER_R),
        (SHOULDER, SHOULDER + SPACER_T, SPACER_OUT),
        (GROOVE_START, GROOVE_START + RING_T, RING_OUT),
    )):
        b = s.BoundingBox()
        near(b.zmin, lo)
        near(b.zmax, hi)
        near(b.xmax, radius)
    shaft_zones = [(0, SHOULDER, SHOULDER_R), (SHOULDER, GROOVE_START, SHAFT_R),
                   (GROOVE_START, GROOVE_END, GROOVE_R), (GROOVE_END, SHAFT_END, SHAFT_R)]
    for lo, hi, rad in shaft_zones:
        near(shaft.intersect(cylinder(2 * SHOULDER_R, lo, hi)).Volume(), pi * rad**2 * (hi - lo))
    near(spacer.Volume(), pi * (SPACER_OUT**2 - SPACER_IN**2) * SPACER_T)
    near(ring.Volume(), (RING_ARC / 360) * pi * (RING_OUT**2 - GROOVE_R**2) * RING_T)

    for a, b in combinations(solids, 2):
        near(a.intersect(b).Volume(), 0)

    # A second pose pushes the ring to the outboard wall and the spacer up to it.
    # Rigid axial translation only, not installation or elastic deformation.
    pose_gap = ring.BoundingBox().zmin - spacer.BoundingBox().zmax
    ring_travel = GROOVE_END - ring.BoundingBox().zmax
    axial_play = pose_gap + ring_travel
    for a, b in combinations([shaft, spacer.translate((0, 0, axial_play)),
                              ring.translate((0, 0, ring_travel))], 2):
        near(a.intersect(b).Volume(), 0)
    near(axial_play, GROOVE_END - SHOULDER - SPACER_T - RING_T)
    print(f"Three valid solids; gap in saved pose {pose_gap:.2f} mm; "
          f"ring travel {ring_travel:.2f} mm; total spacer play {axial_play:.2f} mm; no volume overlap")


if __name__ == "__main__":
    if "--verify" not in sys.argv:
        cq.exporters.export(make(), str(FILE), exportType="STEP")
    verify()
