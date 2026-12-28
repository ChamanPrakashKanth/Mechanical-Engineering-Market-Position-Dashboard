"""Civilian cylindrical inspection fixture, nominal geometry in mm, not a rated fixture."""
from pathlib import Path
from math import sqrt, pi, isclose
import argparse
import cadquery as cq

WIDTH, HEIGHT, LENGTH, APEX = 50., 30., 40., 10.
DIAMETER, ROD_LENGTH = 20., 50.

def centre_height(diameter):
    return APEX + diameter / sqrt(2)

def block():
    # The two planar faces meet at a 90 degree included angle.
    w, h, g = WIDTH/2, HEIGHT, HEIGHT-APEX
    return cq.Workplane("XY").polyline([(-w,0),(w,0),(w,h),(g,h),(0,APEX),(-g,h),(-w,h)]).close().extrude(LENGTH).val()

def rod(diameter=DIAMETER, dy=0):
    return (cq.Workplane("XY", origin=(0,centre_height(diameter)+dy,(LENGTH-ROD_LENGTH)/2))
            .circle(diameter/2).extrude(ROD_LENGTH).val())

def export(path):
    cq.exporters.export(cq.Compound.makeCompound([block(),rod()]),str(path))

def verify(path):
    def near(a,b):
        assert isclose(a,b,abs_tol=1e-5,rel_tol=0),(a,b)
    solids=cq.importers.importStep(str(path)).solids().vals()
    assert len(solids)==2 and all(s.isValid() for s in solids)
    fixture, cylinder=sorted(solids,key=lambda s:s.BoundingBox().xlen,reverse=True)
    b=fixture.BoundingBox()
    near(b.xlen,WIDTH);near(b.ylen,HEIGHT);near(b.zlen,LENGTH)
    near(fixture.Volume(),(WIDTH*HEIGHT-(HEIGHT-APEX)**2)*LENGTH)
    b=cylinder.BoundingBox()
    near(b.xlen,DIAMETER);near(b.ylen,DIAMETER);near(b.zlen,ROD_LENGTH)
    near((b.ymin+b.ymax)/2,centre_height(DIAMETER))
    near(b.zmin,-5);near(b.zmax,45)
    near(cylinder.Volume(),pi*(DIAMETER/2)**2*ROD_LENGTH)
    near(fixture.intersect(cylinder).Volume(),0)
    near(fixture.distance(cylinder),0)
    # Both individual contact points lie on the imported block surface.
    a=DIAMETER/(2*sqrt(2))
    for x in [-a,a]:
        p=cq.Vertex.makeVertex(x,APEX+a,LENGTH/2)
        near(fixture.distance(p),0);near(cylinder.distance(p),0)
    up=cylinder.translate((0,.01,0));down=cylinder.translate((0,-.01,0))
    near(fixture.intersect(up).Volume(),0)
    near(fixture.distance(up),.01/sqrt(2))
    assert fixture.intersect(down).Volume()>0
    larger=rod(20.2)
    near((larger.BoundingBox().ymin+larger.BoundingBox().ymax)/2-centre_height(20),.2/sqrt(2))
    near(fixture.intersect(larger).Volume(),0)
    near(fixture.distance(larger),0)
    print(f"Two valid STEP solids; centre above apex {centre_height(20)-APEX:.6f} mm; diameter +0.20 mm shifts centre +{.2/sqrt(2):.6f} mm; both planar contacts verified.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args()
    path=Path(__file__).with_suffix(".step")
    if not args.verify_only:export(path)
    verify(path)
