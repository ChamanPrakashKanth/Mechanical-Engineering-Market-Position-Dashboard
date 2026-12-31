"""Educational recessed head and counterbored plate, nominal metric geometry."""
from pathlib import Path
from math import pi, isclose
import argparse
import cadquery as cq

L, W, T = 36., 24., 8.
HOLE, RECESS, DEPTH = 6.6, 12.8, 5.5
SHANK, HEAD, HEIGHT, LENGTH = 6., 12., 5., 10.
SEAT = T - DEPTH

def plate():
    blank = cq.Workplane("XY").box(L, W, T, centered=(True, True, False)).val()
    hole = cq.Workplane("XY").circle(HOLE/2).extrude(T).val()
    cb = cq.Workplane("XY", origin=(0,0,SEAT)).circle(RECESS/2).extrude(DEPTH).val()
    return blank.cut(hole.fuse(cb))

def proxy():
    stem = cq.Workplane("XY", origin=(0,0,SEAT-LENGTH)).circle(SHANK/2).extrude(LENGTH).val()
    cap = cq.Workplane("XY", origin=(0,0,SEAT)).circle(HEAD/2).extrude(HEIGHT).val()
    return stem.fuse(cap)

def export(path):
    cq.exporters.export(cq.Compound.makeCompound([plate(),proxy()]),str(path))

def verify(path):
    def near(a,b,tol=1e-6):
        assert isclose(a,b,rel_tol=0,abs_tol=tol),(a,b)
    solids=cq.importers.importStep(str(path)).solids().vals()
    assert len(solids)==2 and all(s.isValid() for s in solids)
    slab,fastener=sorted(solids,key=lambda s:s.Volume(),reverse=True)
    bb=slab.BoundingBox()
    near(bb.xlen,L);near(bb.ylen,W);near(bb.zlen,T);near(bb.zmin,0)
    near(slab.Volume(),L*W*T-pi*((HOLE/2)**2*SEAT+(RECESS/2)**2*DEPTH))
    near(slab.distance(cq.Vertex.makeVertex(0,0,1)),HOLE/2)
    near(slab.distance(cq.Vertex.makeVertex(RECESS/2,0,7)),0)
    near(slab.distance(cq.Vertex.makeVertex(RECESS/2-.1,0,7)),.1)
    bb=fastener.BoundingBox()
    near(bb.xlen,HEAD);near(bb.ylen,HEAD);near(bb.zmin,SEAT-LENGTH);near(bb.zmax,SEAT+HEIGHT)
    near(fastener.Volume(),pi*((SHANK/2)**2*LENGTH+(HEAD/2)**2*HEIGHT))
    near(T-bb.zmax,.5)
    near(slab.distance(fastener),0);near(slab.intersect(fastener).Volume(),0)
    near(slab.distance(fastener.translate((0,0,.01))),.01)
    assert slab.intersect(fastener.translate((0,0,-.01))).Volume()>0
    # Both diametral gaps matter, but the shank governs lateral travel.
    near((HOLE-SHANK)/2,.3);near((RECESS-HEAD)/2,.4)
    near(slab.intersect(fastener.translate((.299,0,0))).Volume(),0)
    assert slab.intersect(fastener.translate((.301,0,0))).Volume()>0
    near((DEPTH-.1)-(HEIGHT+.1),.3)
    print("Two valid STEP solids; seated head 0.50 mm recessed; 0.30 mm shank and 0.40 mm head radial clearance; contact and offset boundaries verified.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args=parser.parse_args()
    path=Path(__file__).with_suffix(".step")
    if not args.verify_only:export(path)
    verify(path)
