"""From a data array to an 8-bit PNG preview: orient, decimate, stretch, encode.

The stored axes travel with the pixels, so every preview row and column
still knows the stored index it came from.
"""

import base64
import io
from collections import namedtuple

import numpy as np
from PIL import Image

MAX_PREVIEW_DIM = 4096  # longest side of a preview, in pixels
PERCENTILES = (2.0, 98.0)  # the percentiles of the valid pixels that become black and white

# A stored axis as the preview sees it: its name, and for each row (or
# column) of the preview the stored index it comes from, counted from 0.
Axis = namedtuple("Axis", "name index")
# flat: the two percentiles were equal, so white was set one above black.
Stretch = namedtuple("Stretch", "pixels low high excluded range_used flat")


def stored_axes(plane, names):
    """The plane's two axes as stored, rows then columns, before any change."""
    rows, columns = names or ("row", "column")
    return Axis(rows, np.arange(plane.shape[0])), Axis(columns, np.arange(plane.shape[1]))


def orient(plane, rows, columns, display):
    """Turn a 2D plane the way the label's Display_Settings ask.

    Returns (plane, rows, columns, notes): the axes move with the pixels,
    and the notes name each change for the page to report. Without
    Display_Settings the plane is left as stored.
    """
    notes = []
    if not display:
        return plane, rows, columns, notes

    horizontal = (display.get("horizontal_display_axis") or "").lower()
    vertical = (display.get("vertical_display_axis") or "").lower()
    if horizontal and vertical and [rows.name.lower(), columns.name.lower()] == [horizontal, vertical]:
        # The rows hold the horizontal axis: the stored picture lies on its side.
        plane, rows, columns = plane.T, columns, rows
        notes.append("transposed")

    if (display.get("vertical_display_direction") or "").lower() == "bottom to top":
        plane, rows = plane[::-1], rows._replace(index=rows.index[::-1])
        notes.append("flipped vertically")
    if (display.get("horizontal_display_direction") or "").lower() == "right to left":
        plane, columns = plane[:, ::-1], columns._replace(index=columns.index[::-1])
        notes.append("flipped horizontally")
    return plane, rows, columns, notes


def decimate(plane, rows, columns):
    """Keep every n-th pixel so that no side exceeds MAX_PREVIEW_DIM.

    Sampling rather than averaging, so every preview pixel is a real data
    value. Returns (plane, rows, columns, was_decimated).
    """
    height, width = plane.shape
    step = max(1, -(-max(height, width) // MAX_PREVIEW_DIM))  # ceiling division
    rows = rows._replace(index=rows.index[::step])
    columns = columns._replace(index=columns.index[::step])
    return plane[::step, ::step], rows, columns, step > 1


def axis_map(axis):
    """Where a preview axis comes from: preview pixel k is stored index first + step * k.

    Flips and decimation keep the indices evenly spaced, so two numbers
    describe the whole axis. The tests and the product check use it to
    prove the preview is oriented as the label says.
    """
    index = axis.index
    step = int(index[1] - index[0]) if len(index) > 1 else 1
    return {"axis": axis.name, "first": int(index[0]), "step": step}


def valid_for_stretch(values, specials, declared_range, float_source):
    """Mask of the pixels allowed to set the stretch, and whether the declared range was used.

    Left out: non-finite values, the declared special constants and, when
    the label declares MINIMUM and MAXIMUM, anything outside that range.
    """
    ok = np.isfinite(values)
    for constant in specials:
        if float_source:
            # A float32 constant parsed from the label's decimal text can
            # differ from the stored value in its last bit.
            ok &= ~np.isclose(values, constant, rtol=1e-6, atol=0.0)
        else:
            ok &= values != constant

    # Undeclared float sentinels sit at the edge of the float range.
    if float_source:
        ok &= np.abs(values) < 1e30

    range_used = False
    if declared_range is not None:
        low, high = declared_range
        in_range = (values >= low) & (values <= high)
        # Statistics that no longer describe most of the frame are stale,
        # and trusting them would blank the image.
        if in_range.mean() >= 0.05:
            ok &= in_range
            range_used = True
    return ok, range_used


def stretch_to_uint8(array, specials=(), declared_range=None):
    """Map an array onto 0-255 with a percentile stretch over the valid pixels.

    The pixels are gray and alpha: the ones left out of the stretch are
    transparent, so they can never be mistaken for dark or bright data.
    """
    float_source = np.asarray(array).dtype.kind == "f"
    values = np.asarray(array, dtype=np.float64)
    ok, range_used = valid_for_stretch(values, specials, declared_range, float_source)
    if not ok.any():
        return Stretch(np.zeros(values.shape + (2,), dtype=np.uint8), 0.0, 0.0, 1.0, range_used, False)

    low, high = np.percentile(values[ok], PERCENTILES)
    flat = bool(high <= low)
    if flat:
        high = low + 1.0

    scaled = np.clip((values - low) / (high - low), 0.0, 1.0)
    scaled[~np.isfinite(values)] = 0.0  # no place on the scale; transparent anyway
    gray = (scaled * 255.0).astype(np.uint8)
    alpha = np.where(ok, 255, 0).astype(np.uint8)
    return Stretch(np.dstack([gray, alpha]), float(low), float(high), float((~ok).mean()), range_used, flat)


def png_base64(pixels):
    """Encode 8-bit pixels (gray, gray and alpha, or RGB) as a base64 PNG."""
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")
