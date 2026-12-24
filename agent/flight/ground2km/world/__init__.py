"""Tokyo Station survey and offline ground world."""
import cv2, numpy as np
from .paths import CACHE, X0, Z0, L


class Map:
    """One metre per cell. Arrays use [floor(z-Z0),floor(x-X0)]."""

    def __init__(self):
        with np.load(CACHE / "survey.npz") as m:
            self.road, self.walk = m["road"], m["walk"]
            self.terrain, self.roof = m["terrain"], m["roof"]
        self.map = cv2.imread(str(CACHE / "map.png"))

    def surface(self, x, z):
        return self.terrain[
            np.clip(np.floor(np.asarray(z) - Z0).astype(int), 0, L - 1),
            np.clip(np.floor(np.asarray(x) - X0).astype(int), 0, L - 1),
        ]

    def top(self, x, z, r=0):
        i, j = x - X0, z - Z0
        if i + r < 0 or i - r >= L or j + r < 0 or j - r >= L:
            return float("inf")
        return float(
            self.roof[
                max(0, int(j - r)) : min(L, int(j + r) + 1),
                max(0, int(i - r)) : min(L, int(i + r) + 1),
            ].max()
        )


def __getattr__(name):
    if name == "World":
        from .render import World

        return World
    raise AttributeError(name)
