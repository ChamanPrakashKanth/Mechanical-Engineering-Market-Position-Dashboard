"""Nominal civilian classroom fixture: three equal pads and one lower pad."""
import argparse
from itertools import combinations
from math import isclose, pi
from pathlib import Path

import cadquery as cq

BASE_L, BASE_W, BASE_T = 60., 40., 5.
PLATE_L, PLATE_W, PLATE_T = 52., 32., 4.
R, H, GAP = 3., 8., .30
SUPPORTS = ((-20., -12., H), (20., -12., H), (0., 12., H), (16., 12., H-GAP))
PLANE = BASE_T + H


def box(l, w, h, z):
    return cq.Workplane("XY", origin=(0, 0, z)).box(l, w, h, centered=(True, True, False)).val()


def pad(x, y, h):
    return cq.Workplane("XY", origin=(x, y, BASE_T)).circle(R).extrude(h).val()


def export(path):
    parts = [box(BASE_L, BASE_W, BASE_T, 0)]
    parts.extend(pad(*p) for p in SUPPORTS)
    parts.append(box(PLATE_L, PLATE_W, PLATE_T, PLANE))
    cq.exporters.export(cq.Compound.makeCompound(parts), str(path))


def verify(path):
    def near(a, b, tol=1e-6):
        assert isclose(a, b, rel_tol=0, abs_tol=tol), (a, b)

    solids = cq.importers.importStep(str(path)).solids().vals()
    assert len(solids) == 6 and all(s.isValid() for s in solids)
    base, plate, *pads = sorted(solids, key=lambda s: s.Volume(), reverse=True)
    for s, l, w, t, z in [(base, BASE_L, BASE_W, BASE_T, 0),
                           (plate, PLATE_L, PLATE_W, PLATE_T, PLANE)]:
        b = s.BoundingBox()
        near(b.xlen, l); near(b.ylen, w); near(b.zlen, t); near(b.zmin, z)
        near(s.Volume(), l*w*t)
    for x, y, height in SUPPORTS:
        matches = [s for s in pads if abs(s.Center().x-x)<1e-6 and abs(s.Center().y-y)<1e-6]
        assert len(matches) == 1
        s = matches[0]; b = s.BoundingBox()
        near(b.xlen, 2*R); near(b.ylen, 2*R); near(b.zmin, BASE_T)
        near(b.zmax, BASE_T+height); near(s.Volume(), pi*R*R*height)
        near(base.distance(s), 0)
        near(plate.distance(s), H-height)
        if height == H:
            near(plate.translate((0,0,.01)).distance(s), .01)
            assert plate.translate((0,0,-.01)).intersect(s).Volume()>0
        else:
            # Independently check the contact boundary by moving the fourth pad.
            near(plate.distance(s.translate((0,0,GAP-.01))), .01)
            near(plate.intersect(s.translate((0,0,GAP))).Volume(), 0)
            near(plate.intersect(s.translate((0,0,GAP+.01))).Volume(), pi*R*R*.01)
    for a,b in combinations(solids,2):
        near(a.intersect(b).Volume(),0)
    # Three noncollinear equal-height pad centres identify the horizontal plane.
    ax,ay,_=SUPPORTS[0]; bx,by,_=SUPPORTS[1]; cx,cy,_=SUPPORTS[2]
    near(abs((bx-ax)*(cy-ay)-(by-ay)*(cx-ax))/2,480.)
    near(PLANE-(BASE_T+SUPPORTS[3][2]),GAP)
    print("Six valid STEP solids, three nominal contacts, fourth gap 0.30 mm, zero overlap; offset boundary verified.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    path=Path(__file__).with_suffix(".step")
    if not args.verify_only:
        export(path)
    verify(path)
