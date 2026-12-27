"""Civilian shaft shoulder and relieved spacer: nominal millimetres, not a rated joint."""
from pathlib import Path
from math import pi, isclose
import argparse
import cadquery as cq

# Meridional profiles: (radius, axial position). The transition is conical, not a fillet.
SHAFT_PROFILE = [(0,-8),(10,-8),(10,0),(7,0),(6,1),(6,20),(0,20)]
SPACER_PROFILE = [(7.3,0),(9,0),(9,10),(6.1,10),(6.1,1.2)]
UNRELIEVED_PROFILE = [(6.1,0),(9,0),(9,10),(6.1,10)]

def revolve(profile):
    return cq.Workplane("XZ").polyline(profile).close().revolve(360, (0,0), (0,1)).val()

def assembly():
    return revolve(SHAFT_PROFILE), revolve(SPACER_PROFILE)

def export(path):
    cq.exporters.export(cq.Compound.makeCompound(list(assembly())), str(path))

def verify(path):
    def near(a,b):
        assert isclose(a,b,abs_tol=1e-5,rel_tol=0),(a,b)
    solids=cq.importers.importStep(str(path)).solids().vals()
    assert len(solids)==2 and all(s.isValid() for s in solids)
    shaft,spacer=sorted(solids,key=lambda s:s.BoundingBox().xlen,reverse=True)
    for solid,dia,zmin,zmax in [(shaft,20,-8,20),(spacer,18,0,10)]:
        bb=solid.BoundingBox()
        near(bb.xlen,dia);near(bb.ylen,dia);near(bb.zmin,zmin);near(bb.zmax,zmax)
    # Independent volumes: cylindrical portions and conical frusta.
    near(shaft.Volume(),pi*(100*8+(49+42+36)/3+36*19))
    near(spacer.Volume(),pi*(81*10-1.2*(7.3**2+7.3*6.1+6.1**2)/3-6.1**2*8.8))
    # Actual imported solids meet on the shoulder plane without volumetric overlap.
    near(shaft.intersect(spacer).Volume(),0)
    near(shaft.distance(spacer),0)
    # An otherwise identical straight-bore control collides with the transition.
    # Integral of pi*((7-z)^2-6.1^2), z=0..0.9.
    expected=pi*((49-6.1**2)*.9-7*.9**2+.9**3/3)
    near(shaft.intersect(revolve(UNRELIEVED_PROFILE)).Volume(),expected)
    assert expected>0
    # Validate minimum radial gap at the cylindrical region without tilt.
    near(shaft.intersect(spacer.translate((.099,0,0))).Volume(),0)
    assert shaft.intersect(spacer.translate((.101,0,0))).Volume()>0
    print(f"Two valid STEP solids; seated clearance; straight-bore overlap {expected:.6f} mm³; 0.099/0.101 mm radial boundary.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args()
    path=Path(__file__).with_suffix(".step")
    if not args.verify_only:
        export(path)
    verify(path)
