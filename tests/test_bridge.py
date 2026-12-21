"""End to end: write a tiny product, run the bridge on it, check its JSON.

Run from the repository root:  python -m pytest tests
"""

import base64
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import synthetic as make
from synthetic import LINES, SAMPLES

BRIDGE = Path(__file__).resolve().parents[1] / "python" / "pds_bridge.py"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

sys.path.insert(0, str(BRIDGE.parent))  # pds_reader, for the tests that call it directly
from pds_reader.imaging import axis_map, decimate, orient, stored_axes  # noqa: E402


def read(label):
    """Run the bridge on a product and return its JSON, which must say ok."""
    proc = subprocess.run([sys.executable, str(BRIDGE), str(label)],
                          capture_output=True, text=True, timeout=120)
    assert proc.stdout, proc.stderr
    result = json.loads(proc.stdout)
    assert result["ok"], result.get("error")
    return result


def preview(image):
    """The preview of an image entry, as a Pillow image."""
    return Image.open(io.BytesIO(base64.b64decode(image["png_base64"])))


def pixels(image):
    """The gray values of a preview, without its alpha."""
    return np.asarray(preview(image).convert("L"))


def alpha(image):
    """The alpha of a preview: 0 where a pixel was left out of the stretch."""
    return np.asarray(preview(image).getchannel("A"))


def marker(image):
    """Where the brightest preview pixel sits, as (row, column)."""
    preview = pixels(image)
    row, column = np.unravel_index(int(preview.argmax()), preview.shape)
    return int(row), int(column)


def assert_plain_image(result):
    image = result["images"][0]
    assert image["shape"] == [LINES, SAMPLES]
    assert base64.b64decode(image["png_base64"])[:8] == PNG_SIGNATURE
    assert (alpha(image) == 255).all()  # nothing left out, nothing transparent
    assert isinstance(result["metadata"], dict) and result["metadata"]


def test_pds3_image(tmp_path):
    assert_plain_image(read(make.pds3_gradient(tmp_path)))


def test_pds4_image(tmp_path):
    assert_plain_image(read(make.pds4_gradient(tmp_path)))


def test_float_missing_constant_is_read_from_the_label(tmp_path):
    result = read(make.pds4_float_missing(tmp_path))
    image = result["images"][0]
    low, high = image["stretch"]
    assert 0.0 < low < high < 1.0
    assert 0.3 < image["excluded_fraction"] < 0.5
    # The 1e30 safety net alone would also pass the checks above.
    assert len(image["specials"]) == 1 and image["specials"][0] < -1e38


def test_undeclared_null_outside_minimum_maximum(tmp_path):
    image = read(make.pds3_undeclared_null(tmp_path))["images"][0]
    low, high = image["stretch"]
    assert low >= 124 and high <= 267
    assert 0.10 < image["excluded_fraction"] < 0.17


def test_excluded_pixels_are_transparent(tmp_path):
    image = read(make.pds3_undeclared_null(tmp_path))["images"][0]
    assert set(np.unique(alpha(image))) <= {0, 255}
    assert (alpha(image) == 0).mean() == pytest.approx(image["excluded_fraction"])


def test_integer_missing_constant(tmp_path):
    image = read(make.pds4_integer_missing(tmp_path))["images"][0]
    assert image["stretch"][0] >= 100
    assert 0.25 < image["excluded_fraction"] < 0.35


def test_bottom_to_top_is_flipped(tmp_path):
    image = read(make.pds4_bottom_to_top(tmp_path))["images"][0]
    assert "flipped vertically" in image["orientation"]
    preview = pixels(image)
    assert preview[-1].mean() > 200  # the bright first row is now at the bottom
    assert preview[0].mean() < 60


def test_sample_before_line_is_transposed(tmp_path):
    image = read(make.pds4_sample_before_line(tmp_path))["images"][0]
    assert "transposed" in image["orientation"]
    assert pixels(image).shape == (LINES, SAMPLES)
    assert marker(image) == (2, SAMPLES - 3)


def test_each_cube_band_is_oriented_with_its_own_axes(tmp_path):
    images = read(make.pds4_cube(tmp_path))["images"]
    assert len(images) == 3
    assert pixels(images[1]).shape == (LINES, SAMPLES)
    assert marker(images[1]) == (2, SAMPLES - 3)


def test_pds3_identity_is_shown_as_written(tmp_path):
    summary = read(make.pds3_identity(tmp_path))["summary"]
    assert summary["standard"] == "PDS3"
    assert summary["mission"]["value"] == "MARS EXPRESS"
    assert summary["instrument"]["value"] == "HIGH RESOLUTION STEREO CAMERA"
    assert summary["target"]["value"] == "MARS"
    assert summary["level"]["value"] == "3"
    assert "spacecraft" not in summary  # same as the mission, shown once


def test_pds4_identity_from_typed_components(tmp_path):
    summary = read(make.pds4_gradient(tmp_path))["summary"]
    assert summary["standard"] == "PDS4"
    assert summary["mission"]["value"] == "PDS-VIEWER TEST"
    assert summary["instrument"]["value"] == "SYNTHCAM"
    assert summary["target"]["value"] == "Mars"
    assert summary["start_time"]["value"] == "2026-01-01T00:00:00Z"


def test_browse_image_is_marked_as_browse(tmp_path):
    images = read(make.pds4_browse(tmp_path))["images"]
    assert images and images[0]["kind"] == "browse"
    assert images[0]["shape"] == [30, 40]
    assert base64.b64decode(images[0]["png_base64"])[:8] == PNG_SIGNATURE


def test_pds3_table(tmp_path):
    table = read(make.pds3_table(tmp_path))["tables"][0]
    assert table["n_rows"] == 5
    assert table["columns"] == ["INDEX", "VALUE", "LABEL"]
    assert table["head"][0][2].strip() == "ROW1"


# ---------- where a preview pixel comes from ----------

def stored_index(axis, k):
    """The stored index of preview row or column k, as the page computes it."""
    return axis["first"] + axis["step"] * k


@pytest.mark.parametrize("display", [
    None,
    {"vertical_display_direction": "Bottom to Top"},
    {"horizontal_display_direction": "Right to Left", "vertical_display_direction": "Bottom to Top"},
    {"horizontal_display_axis": "Sample", "vertical_display_axis": "Line",
     "vertical_display_direction": "Bottom to Top"},
])
@pytest.mark.parametrize("shape", [(7, 11), (9001, 5)])
def test_axis_maps_point_at_the_stored_pixel(display, shape):
    """Every preview pixel holds the stored pixel its two axis maps name.

    The stored values encode their own indices, and the plane goes through
    the same steps as a product's plane: orient, then decimate.
    """
    names = ("Sample", "Line") if display and "horizontal_display_axis" in display else ("Line", "Sample")
    height, width = shape
    plane = np.arange(height * width).reshape(shape)  # value = row * width + column
    rows, columns = stored_axes(plane, names)
    shown, rows, columns, _ = orient(plane, rows, columns, display)
    shown, rows, columns, _ = decimate(shown, rows, columns)
    row_map, column_map = axis_map(rows), axis_map(columns)

    for r in range(shown.shape[0]):
        for c in range(shown.shape[1]):
            stored = {row_map["axis"]: stored_index(row_map, r), column_map["axis"]: stored_index(column_map, c)}
            assert shown[r, c] == stored[names[0]] * width + stored[names[1]]


def test_flipped_image_maps_its_rows_back(tmp_path):
    image = read(make.pds4_bottom_to_top(tmp_path))["images"][0]
    assert image["rows"] == {"axis": "Line", "first": LINES - 1, "step": -1}
    assert image["columns"] == {"axis": "Sample", "first": 0, "step": 1}


def test_transposed_image_maps_the_marker_to_its_stored_place(tmp_path):
    image = read(make.pds4_sample_before_line(tmp_path))["images"][0]
    row, column = marker(image)
    assert image["rows"]["axis"] == "Line" and image["columns"]["axis"] == "Sample"
    # The marker is stored at Sample SAMPLES-3, Line 2.
    assert stored_index(image["rows"], row) == 2
    assert stored_index(image["columns"], column) == SAMPLES - 3


def test_pds3_image_axes_are_line_and_sample(tmp_path):
    image = read(make.pds3_gradient(tmp_path))["images"][0]
    assert image["rows"] == {"axis": "Line", "first": 0, "step": 1}
    assert image["columns"] == {"axis": "Sample", "first": 0, "step": 1}


# ---------- what the stretch left out ----------

def test_stretch_reports_its_percentiles_and_declared_constants(tmp_path):
    image = read(make.pds4_integer_missing(tmp_path))["images"][0]
    assert image["percentiles"] == [2.0, 98.0]
    assert image["specials"] == [-32768.0]
    assert image["declared_range"] is None


def test_flat_image_says_white_was_set_above_black(tmp_path):
    flat = read(make.pds4_bottom_to_top(tmp_path))["images"][0]  # all 1000 but a marker row
    assert flat["flat"] is True and flat["stretch"] == [1000.0, 1001.0]
    assert read(make.pds4_gradient(tmp_path))["images"][0]["flat"] is False


def test_declared_range_is_reported_when_used(tmp_path):
    image = read(make.pds3_undeclared_null(tmp_path))["images"][0]
    assert image["declared_range"] == [124.0, 267.0]
    assert image["specials"] == []


def test_object_whose_data_is_missing_is_named(tmp_path):
    label = make.pds4_gradient(tmp_path)
    (tmp_path / "gradient.dat").unlink()
    result = read(label)
    assert result["unreadable"] == ["gradient"]
    assert result["images"] == []


# ---------- the files a product is made of ----------

def test_pds4_files_list_the_label_then_the_data_with_its_objects(tmp_path):
    files = read(make.pds4_gradient(tmp_path))["files"]
    assert [(f["name"], f["role"]) for f in files] == [("gradient.xml", "label"), ("gradient.dat", "data")]
    assert files[1]["bytes"] == LINES * SAMPLES * 2
    assert files[1]["objects"] == [{
        "name": "gradient", "kind": "Array_2D_Image", "size": f"{LINES} x {SAMPLES} (Line, Sample)",
        "type": "UnsignedMSB2", "offset": 0, "status": "shown below",
    }]


def test_pds3_files_follow_the_pointers(tmp_path):
    files = read(make.pds3_gradient(tmp_path))["files"]
    assert [f["name"] for f in files] == ["TEST3.LBL", "TEST3.IMG"]
    image = files[1]["objects"][0]
    assert image["name"] == "IMAGE" and image["size"] == f"{LINES} x {SAMPLES} (lines, samples)"
    assert image["type"] == "MSB_UNSIGNED_INTEGER, 16 bits" and image["status"] == "shown below"


def test_a_table_is_marked_as_in_the_tables_tab(tmp_path):
    table = read(make.pds3_table(tmp_path))["files"][1]["objects"][0]
    assert (table["name"], table["size"], table["status"]) == ("TABLE", "5 rows", "in the Tables tab")


def test_a_cube_is_described_in_storage_order(tmp_path):
    cube = read(make.pds4_cube(tmp_path))["files"][1]["objects"][0]
    assert cube["size"] == f"3 x {SAMPLES} x {LINES} (Band, Sample, Line)"
    assert cube["status"] == "shown below"


def test_a_missing_data_file_is_marked(tmp_path):
    label = make.pds4_gradient(tmp_path)
    (tmp_path / "gradient.dat").unlink()
    data_file = read(label)["files"][1]
    assert data_file["bytes"] is None
    assert data_file["objects"][0]["status"] == "could not be read"


def test_attached_map_with_a_header_and_documentation_pointers(tmp_path):
    """One file holds the label, the header and the map; pointers to documentation are not objects."""
    result = read(make.pds3_attached_map(tmp_path))
    files = result["files"]
    assert [(f["name"], f["role"]) for f in files] == [("MAP.IMG", "label and data")]
    assert [(o["name"], o["size"], o["type"], o["status"]) for o in files[0]["objects"]] == [
        ("IMAGE_HEADER", f"{2 * SAMPLES} bytes", "VICAR2", ""),
        ("IMAGE", f"{LINES} x {SAMPLES} (lines, samples)", "UNSIGNED_INTEGER, 8 bits", "shown below"),
    ]
    # MISSING_CONSTANT = 0 at the label's top level: exactly the outside of the map is transparent.
    image = result["images"][0]
    assert image["specials"] == [0.0]
    line, sample = np.mgrid[0:LINES, 0:SAMPLES]
    outside = (line - LINES / 2) ** 2 + (sample - SAMPLES / 2) ** 2 >= (LINES / 2 - 2) ** 2
    assert ((alpha(image) == 0) == outside).all()


def test_pointers_inside_objects_lead_to_their_files(tmp_path):
    """A combined label points at each file from inside a FILE object."""
    from pds_reader.structure import product_files

    metadata = {"FILE": {"^IMAGE": "PART.IMG", "IMAGE": {"LINES": 2, "LINE_SAMPLES": 3},
                         "IMAGE_MAP_PROJECTION": {"^DATA_SET_MAP_PROJECTION_CATALOG": "DSMAP.CAT"}}}
    files = product_files(str(tmp_path / "COMBINED.LBL"), "PDS3", metadata,
                          ["LABEL", "IMAGE", "DATA_SET_MAP_PROJECTION_CATALOG"], {}, {})
    assert [(f["name"], f["role"]) for f in files] == [("COMBINED.LBL", "label"), ("PART.IMG", "data")]
    assert [(o["name"], o["size"]) for o in files[1]["objects"]] == [("IMAGE", "2 x 3 (lines, samples)")]


def test_attached_label_and_repeated_elements(tmp_path):
    """A PDS3 label inside its data file, and a PDS4 file area with two headers."""
    from pds_reader.structure import product_files

    (tmp_path / "ATTACHED.IMG").write_bytes(b"x" * 100)
    pds3 = product_files(str(tmp_path / "ATTACHED.IMG"), "PDS3",
                         {"^IMAGE": 3, "IMAGE": {"LINES": 2, "LINE_SAMPLES": 4}},
                         ["LABEL", "IMAGE"], {}, {"IMAGE": "shown below"})
    assert [f["role"] for f in pds3] == ["label and data"]
    assert pds3[0]["objects"][0]["status"] == "shown below"

    metadata = {"Product_Observational": {"File_Area_Observational": {
        "File": {"file_name": "x.fits"},
        "Header": {"name": "FITS primary header", "offset": "0"},
        "Header (2)": {"name": "FITS extension header", "offset": "2880"},
    }}}
    pds4 = product_files(str(tmp_path / "x.xml"), "PDS4", metadata,
                         ["FITS_primary_header", "FITS_extension_header"], {}, {})
    assert [(o["name"], o["kind"], o["offset"]) for o in pds4[1]["objects"]] == [
        ("FITS_primary_header", "Header", 0), ("FITS_extension_header", "Header", 2880)]
    assert pds4[1]["bytes"] is None  # x.fits is not there
