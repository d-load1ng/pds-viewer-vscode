#!/usr/bin/env python3
"""Pixel statistics for each image in a PDS product.

    python tools/inspect_product.py <label or data file>

Use it when a preview looks wrong, to tell a bad stretch from data that is
really like that. The most repeated values expose fill values the label
does not declare: real data is spread out, a fill value repeats thousands
of times.
"""

import sys

import numpy as np
import pdr


def declared(data, key):
    """A numeric label keyword, or None."""
    try:
        value = data.metaget(key, default=None)
    except Exception:
        return None
    return value if isinstance(value, (int, float)) else None


def describe(name, array, data):
    print(f"\n=== {name} ===")
    print(f"shape {array.shape}  dtype {array.dtype}")

    flat = np.asarray(array).ravel()
    finite = flat[np.isfinite(flat)]
    if finite.size == 0:
        print("no finite pixels")
        return

    print("\npercentiles")
    for p in (0, 0.5, 1, 2, 50, 98, 99, 99.5, 100):
        print(f"  {p:6.1f}%  {np.percentile(finite, p):14.4f}")

    # A value at least three times as frequent as the next one is flagged.
    # Comparing neighbours rather than using a fixed share avoids false
    # alarms on narrow integer ranges, where every value is common.
    values, counts = np.unique(finite, return_counts=True)
    order = np.argsort(-counts)[:6]
    print("\nmost repeated values")
    for rank, i in enumerate(order):
        share = counts[i] / finite.size
        flag = ""
        if rank + 1 < len(order):
            following = counts[order[rank + 1]]
            if following > 0 and counts[i] >= 3 * following:
                flag = "  <-- sentinel: far more frequent than any other value"
        print(f"  {values[i]:14.4f}  {counts[i]:10d}  {share:7.2%}{flag}")

    low = declared(data, "MINIMUM")
    high = declared(data, "MAXIMUM")
    if low is not None or high is not None:
        print("\nagainst the label's own statistics")
        if low is not None:
            print(f"  MINIMUM {low:g}   pixels below it: {(finite < low).mean():.2%}")
        if high is not None:
            print(f"  MAXIMUM {high:g}   pixels above it: {(finite > high).mean():.2%}")


def main():
    if len(sys.argv) != 2:
        print(__doc__.strip())
        sys.exit(1)

    data = pdr.read(sys.argv[1])
    found = False
    for key in data.keys():
        try:
            obj = data[key]
        except Exception as exc:
            print(f"{key}: could not load ({exc})")
            continue
        if isinstance(obj, np.ndarray) and obj.ndim in (2, 3):
            describe(key, obj, data)
            found = True
    if not found:
        print("No 2D/3D image objects in this product. Objects:", list(data.keys()))


if __name__ == "__main__":
    main()
