"""Preview entries for what a product holds: images, tables and browse images."""

import os

import numpy as np
from PIL import Image

from .imaging import PERCENTILES, axis_map, decimate, orient, png_base64, stored_axes, stretch_to_uint8
from .labels import walk

MAX_BANDS = 6  # bands of a cube that get a preview
MAX_TABLE_ROWS = 15  # rows shown of a table
BROWSE_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".bmp")
DTYPE_KINDS = {"i": "signed integer", "u": "unsigned integer", "f": "float", "c": "complex"}


def describe_dtype(dtype):
    """A numpy dtype in words: >i2 becomes '16-bit signed integer, big-endian'.

    The byte order is named only when it is not this machine's own.
    """
    if dtype.kind == "b":
        return "boolean"
    if dtype.kind not in DTYPE_KINDS:
        return str(dtype)
    text = f"{dtype.itemsize * 8}-bit {DTYPE_KINDS[dtype.kind]}"
    if not dtype.isnative:
        text += ", big-endian" if dtype.byteorder == ">" else ", little-endian"
    return text


def image_entries(name, array, hints, warnings):
    """One entry for a 2D array, or one per band of a 3D cube."""
    entries = []
    for label, plane, axes in _planes(name, array, hints.axis_orders.get(name), warnings):
        try:
            entries.append(_image_entry(label, plane, array, axes, hints))
        except Exception as exc:
            warnings.append(f"{label}: preview failed ({exc})")
    return entries


def _planes(name, array, axis_order, warnings):
    """(label, plane, plane_axes) for each 2D plane worth a preview.

    plane_axes is None when the label's axis order does not fit the array,
    and the plane is then shown as stored.
    """
    known = axis_order if axis_order and len(axis_order) == array.ndim else None
    if array.ndim == 2:
        return [(name, array, known)]

    # The band axis is the shortest one, when it is short enough to be bands.
    band_axis = int(np.argmin(array.shape)) if min(array.shape) <= 16 else 0
    cube = np.moveaxis(array, band_axis, 0)
    plane_axes = [axis for i, axis in enumerate(known) if i != band_axis] if known else None
    count = cube.shape[0]
    if count > MAX_BANDS:
        warnings.append(f"{name}: {count} bands, previewing the first {MAX_BANDS}.")
    # Bands are counted from 1, as PDS labels count them.
    return [(f"{name} [band {i + 1}]", cube[i], plane_axes) for i in range(min(count, MAX_BANDS))]


def _image_entry(label, plane, source, axis_order, hints):
    rows, columns = stored_axes(plane, axis_order)
    plane, rows, columns, notes = orient(plane, rows, columns, hints.display)
    small, rows, columns, was_decimated = decimate(plane, rows, columns)
    stretch = stretch_to_uint8(small, hints.specials, hints.declared_range)
    return {
        "name": label,
        "kind": "array",  # stretched here; browse entries come as published
        "shape": [int(size) for size in source.shape],
        "dtype": describe_dtype(source.dtype),
        "dtype_raw": str(source.dtype),
        "stretch": [stretch.low, stretch.high],
        "percentiles": list(PERCENTILES),
        "flat": stretch.flat,
        "specials": list(hints.specials),
        "declared_range": list(hints.declared_range) if stretch.range_used else None,
        "excluded_fraction": stretch.excluded,
        "orientation": ", ".join(notes),
        "downsampled": bool(was_decimated),
        "rows": axis_map(rows),
        "columns": axis_map(columns),
        "png_base64": png_base64(stretch.pixels),
    }


def table_entry(name, frame):
    """The first rows of a table object."""
    return {
        "name": name,
        "n_rows": int(len(frame)),
        "columns": [str(column) for column in frame.columns],
        "head": frame.head(MAX_TABLE_ROWS).astype(str).values.tolist(),
    }


def browse_entries(label_path, metadata, warnings):
    """Entries for the JPEG or PNG files a browse label points at.

    Each file is looked up next to the label by its base name only, so
    nothing outside that folder is ever read.
    """
    folder = os.path.dirname(os.path.abspath(label_path))
    entries = []
    for file_name in _browse_file_names(metadata):
        path = os.path.join(folder, os.path.basename(file_name))
        if not os.path.isfile(path):
            warnings.append(f"browse image {file_name} is referenced but not present")
            continue
        try:
            with Image.open(path) as image:
                image.load()
                width, height = image.size
                encoded = png_base64(np.asarray(image.convert("RGB")))
        except Exception as exc:
            warnings.append(f"browse image {file_name}: could not open ({exc})")
            continue
        entries.append({
            "name": f"{file_name} (browse)",
            "kind": "browse",
            "shape": [height, width],
            "dtype": "browse",
            "stretch": [0.0, 255.0],
            "excluded_fraction": 0.0,
            "orientation": "",
            "downsampled": False,
            "png_base64": encoded,
        })
    return entries


def _browse_file_names(metadata):
    found = set()

    def visit(node):
        for key, value in node.items():
            if (str(key).endswith("file_name") and isinstance(value, str)
                    and value.lower().endswith(BROWSE_SUFFIXES)):
                found.add(value)

    walk(metadata, visit)
    return sorted(found)
