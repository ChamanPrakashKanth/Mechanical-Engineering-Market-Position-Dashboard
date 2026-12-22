"""Educational keyed shaft and hub layout, millimetres; not supplier-rated geometry."""
import argparse
from itertools import combinations
from math import isclose
from pathlib import Path
import cadquery as cq

SHAFT_RADIUS = 10.0
BORE_RADIUS = 10.05
HUB_RADIUS = 22.0
KEY_WIDTH = 6.0
KEY_HEIGHT = 6.0
SLOT_WIDTH = 6.2
SHAFT_FLOOR = 6.5
HUB_ROOF = 12.8


def cylinder(radius, z, length):
    return cq.Solid.makeCylinder(radius, length, (0, 0, z), (0, 0, 1))


def box(width, base, top, z, length):
    return cq.Solid.makeBox(width, top - base, length, (-width / 2, base, z))


def export(path):
    shaft = cylinder(SHAFT_RADIUS, 0, 60).cut(box(SLOT_WIDTH, SHAFT_FLOOR, 12, 10, 32))
    hub = cylinder(HUB_RADIUS, 11, 30).cut(cylinder(BORE_RADIUS, 10, 32)).cut(
        box(SLOT_WIDTH, 8, HUB_ROOF, 10, 32))
    key = box(KEY_WIDTH, SHAFT_FLOOR, SHAFT_FLOOR + KEY_HEIGHT, 14, 24)
    cq.exporters.export(cq.Compound.makeCompound([shaft, hub, key]), str(path))


def verify(path):
    def close(actual, expected):
        assert isclose(actual, expected, abs_tol=1e-5, rel_tol=0), (actual, expected)
    solids = sorted(cq.importers.importStep(str(path)).solids().vals(),
                    key=lambda shape: shape.BoundingBox().zlen, reverse=True)
    assert len(solids) == 3 and all(s.isValid() for s in solids)
    shaft, hub, key = solids
    for solid, x, z in ((shaft, 20, 60), (hub, 44, 30), (key, 6, 24)):
        close(solid.BoundingBox().xlen, x)
        close(solid.BoundingBox().zlen, z)
    close(key.BoundingBox().ylen, 6)
    close(key.Volume(), 6 * 6 * 24)
    close(key.BoundingBox().ymin, 6.5)
    close(key.BoundingBox().ymax, 12.5)
    for a, b in combinations(solids, 2):
        close(a.intersect(b).Volume(), 0)
    # Gauge the bore away from its open keyway using the actual re-imported body.
    close(hub.intersect(cylinder(BORE_RADIUS, 12, 28)).Volume(), 0)
    assert hub.intersect(cylinder(BORE_RADIUS + 0.01, 12, 28)).Volume() > 1
    # Nominal translations are interference checks, not in-service motions.
    top = HUB_ROOF - SHAFT_FLOOR - KEY_HEIGHT
    side = (SLOT_WIDTH - KEY_WIDTH) / 2
    close(top, 0.3)
    close(side, 0.1)
    for offset in (-side, side):
        shifted = key.translate((offset, 0, 0))
        close(shifted.intersect(shaft).Volume(), 0)
        close(shifted.intersect(hub).Volume(), 0)
    assert key.translate((side + 0.01, 0, 0)).intersect(hub).Volume() > 0.1
    close(key.translate((0, top, 0)).intersect(hub).Volume(), 0)
    assert key.translate((0, top + 0.01, 0)).intersect(hub).Volume() > 1
    assert key.translate((0, -0.01, 0)).intersect(shaft).Volume() > 1
    print("3 valid STEP solids; journal, bore, key and clearance stops verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).with_suffix(".step")
    if not args.verify_only:
        export(target)
    verify(target)
