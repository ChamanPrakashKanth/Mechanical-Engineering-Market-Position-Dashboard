"""Educational civilian slotted mounting plate and pin, millimetres; no load rating."""
from pathlib import Path
from math import pi, isclose
import argparse
import cadquery as cq

L, W, T = 60.0, 30.0, 6.0
HALF_PITCH = 10.0
SLOT_R, SHANK_R = 4.3, 4.0
WASHER_R, WASHER_BORE, WASHER_T = 8.0, 4.1, 1.6

def cyl(r,z,length,x=0,y=0):
    return cq.Solid.makeCylinder(r,length,(x,y,z),(0,0,1))

def assembly():
    slot=cq.Solid.makeBox(2*HALF_PITCH,2*SLOT_R,T+2,(-HALF_PITCH,-SLOT_R,-1))
    for x in (-HALF_PITCH,HALF_PITCH):
        slot=slot.fuse(cyl(SLOT_R,-1,T+2,x))
    plate=cq.Solid.makeBox(L,W,T,(-L/2,-W/2,0)).cut(slot)
    washer=cyl(WASHER_R,T,WASHER_T).cut(cyl(WASHER_BORE,T-1,WASHER_T+2))
    pin=cyl(SHANK_R,-2,T+WASHER_T+2).fuse(cyl(6,T+WASHER_T,4))
    return plate,washer,pin

def export(path):
    cq.exporters.export(cq.Compound.makeCompound(list(assembly())),str(path))

def verify(path):
    def near(a,b):
        assert isclose(a,b,abs_tol=1e-5,rel_tol=0),(a,b)
    solids=cq.importers.importStep(str(path)).solids().vals()
    assert len(solids)==3 and all(s.isValid() for s in solids)
    plate=max(solids,key=lambda s:s.BoundingBox().xlen)
    washer=min(solids,key=lambda s:s.BoundingBox().zlen)
    pin=next(s for s in solids if s is not plate and s is not washer)
    for v,e in zip((plate.BoundingBox().xlen,plate.BoundingBox().ylen,plate.BoundingBox().zlen),(60,30,6)):near(v,e)
    near(plate.Volume(),(60*30-(20*8.6+pi*4.3**2))*6)
    near(washer.BoundingBox().xlen,16);near(washer.BoundingBox().zlen,1.6)
    near(washer.intersect(cyl(4.1,6,1.6)).Volume(),0)
    assert washer.intersect(cyl(4.11,6,1.6)).Volume()>0
    near(pin.intersect(cyl(4,-2,9.6)).Volume(),pi*4**2*9.6)
    near(pin.intersect(cyl(4.01,-2,9.6)).Volume(),pi*4**2*9.6)
    near(pin.BoundingBox().zmax,11.6)
    for i,s in enumerate(solids):
        for t in solids[i+1:]:near(s.intersect(t).Volume(),0)
    # Move the pin and washer as a rigid pair; center remains at y=0 for axial travel.
    for x in (-10.29,10.29):
        near(plate.intersect(pin.translate((x,0,0))).Volume(),0)
        near(plate.intersect(washer.translate((x,0,0))).Volume(),0)
    for x in (-10.31,10.31):
        assert plate.intersect(pin.translate((x,0,0))).Volume()>0
    for y in (-0.29,0.29):near(plate.intersect(pin.translate((0,y,0))).Volume(),0)
    for y in (-0.31,0.31):assert plate.intersect(pin.translate((0,y,0))).Volume()>0
    near(2*HALF_PITCH+2*(SLOT_R-SHANK_R),20.6)
    near(SLOT_R-SHANK_R,0.3)
    print("Three valid STEP solids; 28.60 mm overall slot, Ø8 shank, 20.60 mm centered travel, ±0.30 mm transverse allowance verified.")

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    path=Path(__file__).with_suffix('.step')
    if not args.verify_only:export(path)
    verify(path)
