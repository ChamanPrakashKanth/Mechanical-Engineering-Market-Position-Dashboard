"""Educational fixed/floating bearing cutaway proxy (mm), not a supplier model."""
import argparse
from itertools import combinations
from math import isclose, pi
from pathlib import Path

import cadquery as cq

SPAN = 120.0
ALPHA_PER_K = 12e-6
RISE_K = 80.0
SLEEVE_HALF_WIDTH = 6.0
FLOAT_HALF_POCKET = 6.5


def cylinder(radius, start, stop):
    return cq.Solid.makeCylinder(radius, stop - start, (start, 0, 0), (1, 0, 0))


def sleeve(center):
    a, b = center - SLEEVE_HALF_WIDTH, center + SLEEVE_HALF_WIDTH
    return cylinder(17.95, a, b).cut(cylinder(10.05, a - 1, b + 1))


def housing(center, half_pocket):
    block = cq.Solid.makeBox(18, 46, 46, (center - 9, -23, -23))
    return block.cut(cylinder(14, center - 10, center + 10)).cut(
        cylinder(18, center - half_pocket, center + half_pocket)
    )


def export(path):
    solids = [
        cylinder(10, -15, 135), sleeve(0), housing(0, 6),
        sleeve(SPAN), housing(SPAN, FLOAT_HALF_POCKET),
    ]
    cq.exporters.export(cq.Compound.makeCompound(solids), str(path))


def verify(path):
    def close(actual, expected):
        assert isclose(actual, expected, rel_tol=0, abs_tol=1e-5), (actual, expected)

    solids = sorted(cq.importers.importStep(str(path)).solids().vals(),
                    key=lambda solid: solid.BoundingBox().xmin)
    assert len(solids) == 5 and all(solid.isValid() for solid in solids)
    shaft, fixed_housing, fixed_ring, float_housing, float_ring = solids
    close(shaft.BoundingBox().xlen, 150)
    close(shaft.BoundingBox().ylen, 20)
    close(float_ring.Center().x - fixed_ring.Center().x, 120)
    for ring in (fixed_ring, float_ring):
        close(ring.BoundingBox().xlen, 12)
        close(ring.BoundingBox().zlen, 35.90)
        close(ring.Volume(), pi * (17.95**2 - 10.05**2) * 12)
    for part, pocket_width in ((fixed_housing, 12), (float_housing, 13)):
        close(part.BoundingBox().xlen, 18)
        close(part.Volume(), 18 * 46**2 - pi * (14**2 * 18 + (18**2 - 14**2) * pocket_width))

    travel = FLOAT_HALF_POCKET - SLEEVE_HALF_WIDTH
    growth = ALPHA_PER_K * SPAN * RISE_K
    close(travel, 0.5)
    close(growth, 0.1152)
    close(travel - growth, 0.3848)
    for a, b in combinations(solids, 2):
        close(a.intersect(b).Volume(), 0)
    for offset in (growth, travel, -travel):
        close(float_ring.translate((offset, 0, 0)).intersect(float_housing).Volume(), 0)
    assert float_ring.translate((travel + 0.01, 0, 0)).intersect(float_housing).Volume() > 1
    print("5 valid STEP solids; cold, warm and stops verified; 0.3848 mm nominal travel remains.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Check the existing exported STEP")
    args = parser.parse_args()
    path = Path(__file__).with_suffix(".step")
    if not args.verify_only:
        export(path)
    verify(path)
