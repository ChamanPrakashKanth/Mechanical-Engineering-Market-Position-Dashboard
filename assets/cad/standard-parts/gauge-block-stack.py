"""Nominal educational gauge block stack; dimensions in mm, not calibration artifacts."""
from pathlib import Path
from math import isclose
import argparse
import cadquery as cq

FACE_X, FACE_Y = 30.0, 9.0
LENGTHS = (20.0, 5.0, 1.3)

def blocks():
    z = 0.0
    parts = []
    for length in LENGTHS:
        parts.append(cq.Workplane("XY", origin=(0,0,z))
                     .box(FACE_X,FACE_Y,length,centered=(True,True,False)).val())
        z += length
    return parts

def export(path):
    cq.exporters.export(cq.Compound.makeCompound(blocks()),str(path))

def verify(path):
    def near(a,b):
        assert isclose(a,b,abs_tol=1e-6,rel_tol=0),(a,b)
    solids = sorted(cq.importers.importStep(str(path)).solids().vals(),
                    key=lambda s:s.BoundingBox().zmin)
    assert len(solids)==3 and all(s.isValid() for s in solids)
    z=0.
    for solid,length in zip(solids,LENGTHS):
        bb=solid.BoundingBox()
        near(bb.xlen,FACE_X); near(bb.ylen,FACE_Y); near(bb.zlen,length)
        near(bb.zmin,z); near(bb.zmax,z+length)
        near(bb.xmin,-FACE_X/2); near(bb.ymin,-FACE_Y/2)
        near(solid.Volume(),FACE_X*FACE_Y*length)
        z+=length
    for i,a in enumerate(solids):
        for b in solids[i+1:]:
            near(a.intersect(b).Volume(),0)
    for a,b in zip(solids,solids[1:]):
        near(a.distance(b),0)
        near(a.distance(b.translate((0,0,.01))),.01)
        near(a.intersect(b.translate((0,0,-.01))).Volume(),FACE_X*FACE_Y*.01)
    near(solids[-1].BoundingBox().zmax-solids[0].BoundingBox().zmin,26.3)
    print("Three valid STEP solids; nominal 26.300 mm stack; aligned faces, zero overlap, and both contact boundaries verified.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args()
    path=Path(__file__).with_suffix(".step")
    if not args.verify_only: export(path)
    verify(path)
