"""Procedural task symbols in local metres. No text, texture IDs or private labels."""
import numpy as np


class Shape:
    def __init__(self):
        self.v = []

    def face(self, points, color):
        a = np.asarray(points)
        for j in range(1, len(points) - 1):
            tri = a[[0, j, j + 1]]
            n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            d = np.linalg.norm(n)
            if d < 1e-9:
                continue
            for p in tri:
                self.v.append((*p, *(n / d), *color))

    def lathe(self, profile, color, sides=16, segments=None):
        angles = np.linspace(0, np.pi * 2, sides + 1)
        radial = np.stack([np.cos(angles), np.zeros_like(angles), np.sin(angles)], axis=1)
        rings = [r * radial + [0, h, 0] for r, h in profile]
        for a, b in zip(rings, rings[1:]):
            for j in range(sides) if segments is None else segments:
                self.face([a[j], a[j + 1], b[j + 1], b[j]], color)

    def rim(self, r, w, h, y, color, n=24, segments=None):
        self.lathe([(r, y), (r, y + h), (r - w, y + h), (r - w, y), (r, y)], color, n, segments)

    def box(self, dims, color):
        b = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * dims
        for ix in [
            [0, 1, 3, 2],
            [4, 5, 7, 6],
            [0, 4, 5, 1],
            [2, 3, 7, 6],
            [0, 2, 6, 4],
            [1, 3, 7, 5],
        ]:
            self.face(b[ix], color)

    def mesh(self):
        return np.asarray(self.v, dtype="f4")


def place(mesh, center, scale, basis=None):
    out = mesh.copy()
    if basis is not None:
        out[:, :3] = mesh[:, :3] @ basis
        out[:, 3:6] = mesh[:, 3:6] @ basis
    out[:, :3] *= scale
    out[:, :3] += center
    return out
