#!/usr/bin/env python3
"""Extend the RE3 STL from 3 m to 6 m and 12 m.

The source mesh is in millimetres and its extrusion axis is local Z.  Its
vertices occur only near Z=0, Z=1500, and Z=3000. Move the centre details
to the new midpoint and the far end to the new length; the long connecting
faces span the extra length. Run this script after replacing the source STL.
"""

import math
from pathlib import Path
import struct


MESH_DIR = Path(__file__).resolve().parents[1] / "meshes"
SOURCE = MESH_DIR / "Profil_RE3_3m.stl"
TRIANGLE = struct.Struct("<12fH")


def lengthen_z(z, length_mm):
    if -1 <= z <= 50:
        return z
    if 1400 <= z <= 1600:
        return z + (length_mm - 3000) / 2
    if 2950 <= z <= 3050:
        return z + length_mm - 3000
    raise ValueError(f"Unexpected source Z coordinate: {z}")


def normal(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    cross = (
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    )
    magnitude = math.sqrt(sum(value * value for value in cross))
    return tuple(value / magnitude for value in cross) if magnitude else (0, 0, 0)


def make_profile(data, count, length_mm):
    target = MESH_DIR / f"Profil_RE3_{length_mm // 1000}m.stl"
    output = bytearray(
        f"RE3 {length_mm // 1000} m profile, extended from 3 m STL".encode().ljust(80, b" ")
    )
    output.extend(struct.pack("<I", count))
    for offset in range(84, len(data), TRIANGLE.size):
        triangle = TRIANGLE.unpack_from(data, offset)
        vertices = [
            (triangle[i], triangle[i + 1], lengthen_z(triangle[i + 2], length_mm))
            for i in (3, 6, 9)
        ]
        output.extend(TRIANGLE.pack(*normal(*vertices), *vertices[0],
                                    *vertices[1], *vertices[2], triangle[12]))

    target.write_bytes(output)
    print(f"Wrote {target}: {count} triangles, {length_mm} mm long")


def main():
    data = SOURCE.read_bytes()
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + count * TRIANGLE.size:
        raise ValueError("Source is not a valid binary STL")

    for length_mm in (6000, 12000):
        make_profile(data, count, length_mm)


if __name__ == "__main__":
    main()
