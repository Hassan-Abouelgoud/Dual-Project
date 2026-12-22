import numpy as np
import pytest


def make_image(h=120, w=160):
    """Black BGR image."""
    return np.zeros((h, w, 3), dtype=np.uint8)


@pytest.fixture
def blank():
    return make_image()


@pytest.fixture
def blue_red_image():
    """Synthetic frame: blue square at x/y 20-49, red square at x 100-129, y 60-89."""
    img = make_image()
    img[20:50, 20:50] = (255, 0, 0)      # BGR blue
    img[60:90, 100:130] = (0, 0, 255)    # BGR red
    return img
