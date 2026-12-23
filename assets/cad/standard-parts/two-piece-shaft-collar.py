"""Rigid educational two-piece shaft collar, mm. No fasteners or load rating."""
import argparse
from itertools import combinations
from math import isclose
from pathlib import Path
import cadquery as cq

SHAFT_R = 10.0
BORE_R = 10.1
OUTER_R = 22.0
WIDTH = 12.0
SPLIT = 1.0
BOLT_X = 15.0
HOLE_R = 2.75
Z = 24.0

def cylinder(r, z, length):
    return cq.Solid.makeCylinder(r, length, (0, 0, z), (0, 0, 1))

def hole(x, r):
    return cq.Solid.makeCylinder(r, 60, (x, -30, Z + WIDTH/2), (0, 1, 0))

def export(path):
    shaft = cylinder(SHAFT_R, 0, 60)
    ring = cylinder(OUTER_R, Z, WIDTH).cut(cylinder(BORE_R, Z-1, WIDTH+2))
    for x in (-BOLT_X, BOLT_X):
        ring = ring.cut(hole(x, HOLE_R))
    halves = [ring.intersect(cq.Solid.makeBox(2*OUTER_R, OUTER_R-SPLIT/2, WIDTH,
                  (-OUTER_R, y, Z))) for y in (SPLIT/2, -OUTER_R)]
    cq.exporters.export(cq.Compound.makeCompound([shaft, *halves]), str(path))

def verify(path):
    def close(got, expected):
        assert isclose(got, expected, abs_tol=1e-5, rel_tol=0), (got, expected)
    solids = cq.importers.importStep(str(path)).solids().vals()
    assert len(solids) == 3 and all(s.isValid() for s in solids)
    shaft = max(solids, key=lambda s:s.BoundingBox().zlen)
    close(shaft.BoundingBox().xlen,20)
    close(shaft.BoundingBox().zlen,60)
    halves = sorted([s for s in solids if s is not shaft],key=lambda s:s.Center().y)
    lower, upper = halves
    close(lower.BoundingBox().ymin,-22)
    close(upper.BoundingBox().ymax,22)
    close(lower.BoundingBox().ymax,-0.5)
    close(upper.BoundingBox().ymin,0.5)
    close(upper.BoundingBox().ymin-lower.BoundingBox().ymax,1)
    for s in halves:
        close(s.BoundingBox().zlen,12)
        close(s.BoundingBox().zmin,24)
        close(s.intersect(cylinder(10.1, Z, WIDTH)).Volume(),0)
        assert s.intersect(cylinder(10.11, Z, WIDTH)).Volume()>1
        for x in (-15,15):
            close(s.intersect(hole(x,2.75)).Volume(),0)
            assert s.intersect(hole(x,2.76)).Volume()>0.1
    for a,b in combinations(solids,2):
        close(a.intersect(b).Volume(),0)
    # Rigid radial removal: each half lies on its own side of y=0.
    # Outward translation increases distance from the axis for every point.
    for shift in (0.5,5,10,25):
        close(lower.translate((0,-shift,0)).intersect(shaft).Volume(),0)
        close(upper.translate((0,shift,0)).intersect(shaft).Volume(),0)
    close(BORE_R-SHAFT_R,0.1)
    print("Three valid STEP solids; bore, split, bolt holes and radial removal checked.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only",action="store_true")
    args = parser.parse_args()
    target = Path(__file__).with_suffix(".step")
    if not args.verify_only:
        export(target)
    verify(target)
