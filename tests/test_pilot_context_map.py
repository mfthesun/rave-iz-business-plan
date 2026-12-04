import csv
import importlib
import json
import math
from pathlib import Path
import socket

import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
import numpy as np
from PIL import Image
from pyproj import Transformer


ROOT = Path(__file__).resolve().parents[1]
POINTS = ROOT / "data/geo/pilot_context/points.csv"
METADATA = ROOT / "outputs/maps/pilot_context_map.json"
REQUIRED_POINTS = {
    "salekhard",
    "salekhard_airport",
    "labytnangi",
    "labytnangi_station",
    "harp",
    "plateau",
    "gdk_30_victory",
    "seven_lbt",
    "priuralye",
}


def read_points():
    with POINTS.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_required_points_have_valid_coordinates_and_sources():
    points = {row["object_id"]: row for row in read_points()}
    assert set(points) == REQUIRED_POINTS
    for object_id, row in points.items():
        lon, lat = float(row["lon"]), float(row["lat"])
        assert math.isfinite(lon) and -180 <= lon <= 180, object_id
        assert math.isfinite(lat) and -90 <= lat <= 90, object_id
        assert row["source_url"].startswith("https://"), object_id
        assert row["accessed_at"] == "2026-12-04", object_id
        assert row["status"] in {"confirmed", "recalculated"}, object_id
        assert row["scope"] in {"regional", "local"}, object_id


def test_metadata_has_crs_date_bounds_and_limitations():
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    assert metadata["input_crs"] == "EPSG:4326"
    assert metadata["metric_crs"] == "EPSG:32641"
    assert metadata["date"] == "2026-12-04"
    assert metadata["limitations"]
    assert metadata["sources"]
    assert set(metadata["bounds"]) == {"regional", "local"}
    for bounds in metadata["bounds"].values():
        assert bounds["west"] < bounds["east"]
        assert bounds["south"] < bounds["north"]


def test_points_fall_inside_their_map_bounds():
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    forward = Transformer.from_crs(4326, 32641, always_xy=True)
    for row in read_points():
        bounds = metadata["bounds"][row["scope"]]
        x, y = forward.transform(float(row["lon"]), float(row["lat"]))
        assert bounds["west"] <= x <= bounds["east"], row["object_id"]
        assert bounds["south"] <= y <= bounds["north"], row["object_id"]


def test_offline_build_is_network_free_deterministic_and_nonempty(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("network access during offline map build")

    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setattr(socket.socket, "connect", no_network)
    module = importlib.import_module("scripts.build_pilot_context_map")
    images = []
    metadata_documents = []
    for index in range(2):
        output = tmp_path / f"pilot_{index}.png"
        module.main(["--offline", "--output", str(output)])
        with Image.open(output) as image:
            assert image.width >= 2400 and image.height >= 1350
            pixels = np.asarray(image.convert("RGB"))
            assert len(np.unique(pixels.reshape(-1, 3), axis=0)) > 100
            assert float(pixels.std()) > 5
        images.append(output.read_bytes())
        metadata_documents.append(output.with_suffix(".json").read_bytes())
    assert images[0] == images[1]
    assert metadata_documents[0] == metadata_documents[1]


def rendered_text_boxes(tmp_path, monkeypatch):
    captured = []
    original = plt.Figure.savefig

    def savefig(figure, *args, **kwargs):
        captured.append(figure)
        return original(figure, *args, **kwargs)

    monkeypatch.setattr(plt.Figure, "savefig", savefig)
    module = importlib.import_module("scripts.build_pilot_context_map")
    module.main(["--offline", "--output", str(tmp_path / "layout.png")])
    canvas = FigureCanvasAgg(captured[0])
    canvas.draw()
    renderer = canvas.get_renderer()
    result = []
    for ax in captured[0].axes:
        frame = ax.get_window_extent(renderer)
        for text in ax.texts:
            if text.get_visible() and text.get_text().strip():
                result.append((frame, text.get_text(), text.get_window_extent(renderer)))
    return result


def test_map_text_stays_inside_frames_with_margin(tmp_path, monkeypatch):
    violations = []
    for frame, label, box in rendered_text_boxes(tmp_path, monkeypatch):
        margin = 2
        if (
            box.x0 < frame.x0 + margin
            or box.y0 < frame.y0 + margin
            or box.x1 > frame.x1 - margin
            or box.y1 > frame.y1 - margin
        ):
            violations.append((label, tuple(box.bounds), tuple(frame.bounds)))
    assert not violations


def test_map_texts_do_not_overlap(tmp_path, monkeypatch):
    overlaps = []
    boxes_by_frame = {}
    for frame, label, box in rendered_text_boxes(tmp_path, monkeypatch):
        boxes_by_frame.setdefault(tuple(frame.bounds), []).append((label, box))
    for boxes in boxes_by_frame.values():
        for index, (first_label, first) in enumerate(boxes):
            for second_label, second in boxes[index + 1:]:
                width = min(first.x1, second.x1) - max(first.x0, second.x0)
                height = min(first.y1, second.y1) - max(first.y0, second.y0)
                if width > 1 and height > 1:
                    overlaps.append((first_label, second_label, width * height))
    assert not overlaps


def test_legend_does_not_cover_map_content(tmp_path, monkeypatch):
    captured = []
    original = plt.Figure.savefig

    def savefig(figure, *args, **kwargs):
        captured.append(figure)
        return original(figure, *args, **kwargs)

    monkeypatch.setattr(plt.Figure, "savefig", savefig)
    module = importlib.import_module("scripts.build_pilot_context_map")
    module.main(["--offline", "--output", str(tmp_path / "legend.png")])
    canvas = FigureCanvasAgg(captured[0])
    canvas.draw()
    renderer = canvas.get_renderer()
    figure = captured[0]
    figure_frame = figure.get_window_extent(renderer)
    legend = figure.legends[0] if figure.legends else figure.axes[0].get_legend()
    legend_frame = legend.get_window_extent(renderer)
    assert legend_frame.x0 >= figure_frame.x0
    assert legend_frame.y0 >= figure_frame.y0
    assert legend_frame.x1 <= figure_frame.x1
    assert legend_frame.y1 <= figure_frame.y1
    overlaps = []
    content = []
    for ax in figure.axes:
        content += [(f"line:{index}", line.get_window_extent(renderer)) for index, line in enumerate(ax.lines)]
        content += [(f"text:{text.get_text()}", text.get_window_extent(renderer)) for text in ax.texts]
    for label, box in content:
        width = min(legend_frame.x1, box.x1) - max(legend_frame.x0, box.x0)
        height = min(legend_frame.y1, box.y1) - max(legend_frame.y0, box.y0)
        if width > 1 and height > 1:
            overlaps.append((label, width * height))
    assert not overlaps
