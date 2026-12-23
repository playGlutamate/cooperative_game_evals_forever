"""Replace this. It draws one plain colour."""

import numpy as np


class Painter:
    def __init__(self, world: dict) -> None:
        self.world = world

    def draw(self, camera: dict) -> np.ndarray:
        picture = np.zeros((camera["height"], camera["width"], 3), np.uint8)
        picture[:] = (198, 222, 236)
        return picture
