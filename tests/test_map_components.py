import matplotlib.pyplot as plt
import pytest
from pyproj import Transformer

from scripts.map_components import (
    draw_scale_bar,
    geographic_north_vector,
)


def test_geographic_north_differs_from_utm_grid_north():
    forward = Transformer.from_crs(4326, 32641, always_xy=True)
    inverse = Transformer.from_crs(32641, 4326, always_xy=True)
    x, y = forward.transform(66.55, 66.8)

    dx, dy = geographic_north_vector(x, y, inverse=inverse, forward=forward)

    assert dx < 0
    assert dy > 0
    assert abs(dx / dy) > 0.01


def test_geographic_north_rejects_nonpositive_latitude_step():
    forward = Transformer.from_crs(4326, 32641, always_xy=True)
    inverse = Transformer.from_crs(32641, 4326, always_xy=True)
    x, y = forward.transform(66.55, 66.8)

    with pytest.raises(ValueError, match="lat_step"):
        geographic_north_vector(x, y, inverse=inverse, forward=forward, lat_step=0)


def test_scale_bar_preserves_metric_length_and_label():
    fig, ax = plt.subplots()
    try:
        draw_scale_bar(ax, x=100, y=200, length_m=2000)

        main_bar = ax.lines[0]
        assert main_bar.get_xdata().tolist() == [100, 2100]
        assert main_bar.get_ydata().tolist() == [200, 200]
        assert ax.texts[0].get_text() == "2 км"
    finally:
        plt.close(fig)
