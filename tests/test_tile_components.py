from scripts.map_components import web_mercator_pixels


def test_web_mercator_origin_is_center_of_zoom_one():
    x, y = web_mercator_pixels(0, 0, 1)
    assert x == 256
    assert y == 256
