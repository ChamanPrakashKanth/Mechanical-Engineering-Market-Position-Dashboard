"""Educational packaging/textile mechanism: nominal eccentric disk and flat follower, mm."""
from pathlib import Path
from math import pi, sin, cos, radians, isclose, sqrt
import argparse
import cadquery as cq

R, E, BORE, THICKNESS = 20., 4., 8., 10.
FACE_WIDTH, FACE_HEIGHT = 20., 6.
ANGLE = 90.

def height(deg):
    return R + E*sin(radians(deg))

def cam(deg):
    theta=radians(deg)
    disk=cq.Workplane("XY").center(E*cos(theta),E*sin(theta)).circle(R).extrude(THICKNESS).val()
    bore=cq.Workplane("XY").circle(BORE/2).extrude(THICKNESS).val()
    return disk.cut(bore)

def follower(deg,dy=0):
    return (cq.Workplane("XY",origin=(0,height(deg)+dy,0))
            .box(FACE_WIDTH,FACE_HEIGHT,THICKNESS,centered=(True,False,False)).val())

def export(path):
    cq.exporters.export(cq.Compound.makeCompound([cam(ANGLE),follower(ANGLE)]),str(path))

def verify(path):
    def near(a,b,tol=1e-6):
        assert isclose(a,b,abs_tol=tol,rel_tol=0),(a,b)
    solids=cq.importers.importStep(str(path)).solids().vals()
    assert len(solids)==2 and all(s.isValid() for s in solids)
    disk,pad=sorted(solids,key=lambda s:s.Volume(),reverse=True)
    b=disk.BoundingBox()
    near(b.xlen,2*R);near(b.ylen,2*R);near(b.zlen,THICKNESS)
    near((b.xmin+b.xmax)/2,0);near((b.ymin+b.ymax)/2,E)
    near(disk.Volume(),pi*(R**2-(BORE/2)**2)*THICKNESS)
    near(disk.distance(cq.Vertex.makeVertex(0,0,5)),BORE/2)
    b=pad.BoundingBox()
    near(b.xlen,FACE_WIDTH);near(b.ylen,FACE_HEIGHT);near(b.zlen,THICKNESS)
    near(b.ymin,24);near(pad.Volume(),FACE_WIDTH*FACE_HEIGHT*THICKNESS)
    near(disk.distance(pad),0);near(disk.intersect(pad).Volume(),0)
    near(disk.distance(pad.translate((0,.01,0))),.01)
    assert disk.intersect(pad.translate((0,-.01,0))).Volume()>0
    for theta,y in [(0,20),(30,22),(90,24),(180,20),(270,16),(360,20)]:
        d,f=cam(theta),follower(theta)
        near(f.BoundingBox().ymin,y);near(d.BoundingBox().ymax,y)
        near(d.distance(f),0);near(d.intersect(f).Volume(),0)
        assert abs(E*cos(radians(theta)))<FACE_WIDTH/2
    near(height(90)-height(270),8)
    print("Two valid STEP solids, 90-degree pose, 24 mm tangent height, 8 mm stroke; six angular cases and contact boundaries verified.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args();path=Path(__file__).with_suffix(".step")
    if not a.verify_only:export(path)
    verify(path)
