"""Educational coaxial machine flange pair in millimetres; no load or sealing rating."""
from pathlib import Path
from math import isclose
import argparse
import cadquery as cq

OUTER = 30.0
BORE = 6.0
PILOT = 10.0
POCKET = 10.1
HEIGHT = 8.0
PROJECTION = 3.0
DEPTH = 3.5
BOLT_RADIUS = 20.0
HOLE = 3.3

def cyl(r, z, length, x=0, y=0):
    return cq.Solid.makeCylinder(r, length, (x,y,z), (0,0,1))

def pair():
    male = cyl(OUTER, 0, HEIGHT).fuse(cyl(PILOT, HEIGHT, PROJECTION))
    female = cyl(OUTER, HEIGHT, HEIGHT).cut(cyl(POCKET, HEIGHT, DEPTH))
    for x,y in ((BOLT_RADIUS,0),(-BOLT_RADIUS,0),(0,BOLT_RADIUS),(0,-BOLT_RADIUS)):
        hole = cyl(HOLE, -1, 2*HEIGHT+2, x,y)
        male = male.cut(hole)
        female = female.cut(hole)
    bore = cyl(BORE, -1, 2*HEIGHT+2)
    return male.cut(bore), female.cut(bore)

def export(path):
    cq.exporters.export(cq.Compound.makeCompound(list(pair())), str(path))

def verify(path):
    def near(a,b):
        assert isclose(a,b,abs_tol=1e-5,rel_tol=0), (a,b)
    solids=sorted(cq.importers.importStep(str(path)).solids().vals(),key=lambda s:s.BoundingBox().zmin)
    assert len(solids)==2 and all(s.isValid() for s in solids)
    male,female=solids
    for f in solids:
        near(f.BoundingBox().xlen,60)
        near(f.BoundingBox().ylen,60)
        near(f.intersect(cyl(6,-1,18)).Volume(),0)
        assert f.intersect(cyl(6.01,-1,18)).Volume()>0
        for x,y in ((20,0),(-20,0),(0,20),(0,-20)):
            near(f.intersect(cyl(3.3,-1,18,x,y)).Volume(),0)
            assert f.intersect(cyl(3.31,-1,18,x,y)).Volume()>0
    near(male.BoundingBox().zmax,11)
    near(female.BoundingBox().zmin,8)
    near(female.BoundingBox().zmax,16)
    near(male.intersect(cyl(30,8,3)).Volume(),cyl(10,8,3).cut(cyl(6,8,3)).Volume())
    near(female.intersect(cyl(10.1,8,3.5)).Volume(),0)
    assert female.intersect(cyl(10.11,8,3.5)).Volume()>0
    assert female.intersect(cyl(10.1,11.5,0.01)).Volume()>0
    near(male.intersect(female).Volume(),0)
    near(male.intersect(female.translate((0.09,0,0))).Volume(),0)
    assert male.intersect(female.translate((0.11,0,0))).Volume()>0
    near(10.1-10,0.1)
    near(3.5-3,0.5)
    print("Two valid STEP solids; Ø60 envelope, Ø12 bore, Ø40 bolt circle, 0.10 mm radial clearance and 0.50 mm pocket-bottom gap verified.")

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    target=Path(__file__).with_suffix('.step')
    if not args.verify_only:
        export(target)
    verify(target)
