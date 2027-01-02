"""Idealized civilian classroom plug-gauge comparison, units millimetres."""
import argparse
from itertools import combinations
from math import isclose, pi
from pathlib import Path

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface

BORES = ((-28., 0., 9.80), (0., 0., 10.10), (28., 0., 10.40))
PLUGS = ((-14., -30., 10.00), (14., -30., 10.30))
OD, THICKNESS, LENGTH = 20., 6., 12.


def ring(x, y, diameter):
    return cq.Workplane("XY", origin=(x, y, 0)).circle(OD/2).circle(diameter/2).extrude(THICKNESS).val()


def plug(x, y, diameter):
    return cq.Workplane("XY", origin=(x, y, 0)).circle(diameter/2).extrude(LENGTH).val()


def export(path):
    parts = [ring(*spec) for spec in BORES] + [plug(*spec) for spec in PLUGS]
    cq.exporters.export(cq.Compound.makeCompound(parts), str(path))


def verify(path):
    def near(a, b, tol=1e-6):
        assert isclose(a, b, rel_tol=0, abs_tol=tol), (a, b)

    solids = cq.importers.importStep(str(path)).solids().vals()
    assert len(solids) == 5 and all(s.isValid() for s in solids)
    def find(x, y):
        matches = [s for s in solids if abs(s.Center().x-x)<1e-6 and abs(s.Center().y-y)<1e-6]
        assert len(matches) == 1
        return matches[0]
    for a,b in combinations(solids,2):
        near(a.intersect(b).Volume(),0)
    outcomes = []
    for x,y,d in BORES:
        s = find(x,y)
        bb = s.BoundingBox()
        near(bb.xlen, OD); near(bb.ylen, OD); near(bb.zlen, THICKNESS); near(bb.zmin,0)
        near(s.Volume(), pi*(OD**2-d**2)*THICKNESS/4)
        diameters = sorted(2*BRepAdaptor_Surface(f.wrapped).Cylinder().Radius() for f in s.Faces() if f.geomType()=="CYLINDER")
        assert len(diameters)==2
        near(diameters[0], d); near(diameters[1], OD)
        row = []
        for px,py,pd in PLUGS:
            p = find(px,py)
            pb = p.BoundingBox()
            near(pb.xlen,pd); near(pb.ylen,pd); near(pb.zlen,LENGTH); near(pb.zmin,0)
            near(p.Volume(), pi*pd**2*LENGTH/4)
            # Translate the re-imported cylinder into the coaxial full-engagement pose.
            aligned = p.translate((x-px,y-py,-(LENGTH-THICKNESS)/2))
            overlap = s.intersect(aligned).Volume()
            expected = pi*max(pd**2-d**2,0)*THICKNESS/4
            near(overlap, expected)
            if pd < d:
                near(s.distance(aligned),(d-pd)/2)
            row.append(overlap < 1e-6)
        outcomes.append(row)
    assert outcomes == [[False,False],[True,False],[True,True]]
    print("Five valid STEP solids; six coaxial trials: blocked/blocked, passes/blocked, passes/passes.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    path=Path(__file__).with_suffix(".step")
    if not args.verify_only:
        export(path)
    verify(path)
