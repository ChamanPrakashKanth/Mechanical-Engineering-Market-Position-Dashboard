"""Civilian concentric sleeve and shaft clearance demonstrator, mm, not a specified bearing fit."""
from pathlib import Path
from math import pi, isclose
import argparse
import cadquery as cq

HOUSING_R, HOUSING_BORE_R, HOUSING_L = 18.0, 10.05, 16.0
SLEEVE_R, SLEEVE_BORE_R, FLANGE_R, FLANGE_T = 10.0, 6.1, 14.0, 3.0
SHAFT_R, SHAFT_Z, SHAFT_L = 6.0, -4.0, 27.0

def cylinder(r, z, length):
    return cq.Solid.makeCylinder(r, length, (0, 0, z), (0, 0, 1))

def assembly():
    housing = cylinder(HOUSING_R, 0, HOUSING_L).cut(cylinder(HOUSING_BORE_R, -1, HOUSING_L + 2))
    sleeve = cylinder(SLEEVE_R, 0, HOUSING_L).fuse(cylinder(FLANGE_R, HOUSING_L, FLANGE_T))
    sleeve = sleeve.cut(cylinder(SLEEVE_BORE_R, -1, HOUSING_L + FLANGE_T + 2))
    shaft = cylinder(SHAFT_R, SHAFT_Z, SHAFT_L)
    return housing, sleeve, shaft

def export(path):
    cq.exporters.export(cq.Compound.makeCompound(list(assembly())), str(path))

def verify(path):
    def near(a, b):
        assert isclose(a, b, abs_tol=1e-5, rel_tol=0), (a, b)
    solids = cq.importers.importStep(str(path)).solids().vals()
    assert len(solids) == 3 and all(s.isValid() for s in solids)
    housing, sleeve, shaft = sorted(solids, key=lambda s: s.BoundingBox().xlen, reverse=True)
    for solid, diameter, length in [(housing, 36, 16), (sleeve, 28, 19), (shaft, 12, 27)]:
        near(solid.BoundingBox().xlen, diameter)
        near(solid.BoundingBox().ylen, diameter)
        near(solid.BoundingBox().zlen, length)
    near(housing.Volume(), pi * (18**2 - 10.05**2) * 16)
    near(sleeve.Volume(), pi * ((10**2 - 6.1**2)*16 + (14**2 - 6.1**2)*3))
    near(shaft.Volume(), pi * 6**2 * 27)
    near(housing.intersect(cylinder(10.05, 1, 14)).Volume(), 0)
    assert housing.intersect(cylinder(10.06, 1, 14)).Volume() > 0
    near(sleeve.intersect(cylinder(6.1, 0, 19)).Volume(), 0)
    assert sleeve.intersect(cylinder(6.11, 0, 19)).Volume() > 0
    for i, s in enumerate(solids):
        for t in solids[i+1:]:
            near(s.intersect(t).Volume(), 0)
    # Test translation without rotation; shaft follows the sleeve's centre.
    for sign in (-1, 1):
        sl = sleeve.translate((sign*.049, 0, 0))
        sh = shaft.translate((sign*.148, 0, 0))
        near(housing.intersect(sl).Volume(), 0)
        near(sl.intersect(sh).Volume(), 0)
        near(housing.intersect(sh).Volume(), 0)
        assert housing.intersect(sleeve.translate((sign*.051, 0, 0))).Volume() > 0
        assert sl.intersect(shaft.translate((sign*.150, 0, 0))).Volume() > 0 # relative .101
    near((20.10-20.00)/2, .05)
    near((12.20-12.00)/2, .10)
    near(.05+.10, .15)
    print("Three valid STEP solids; both clearance boundaries and combined 0.148 mm offset verified.")
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    path = Path(__file__).with_suffix('.step')
    if not args.verify_only:
        export(path)
    verify(path)
