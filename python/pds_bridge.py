#!/usr/bin/env python3
"""Read one PDS product and print it as one JSON document.

    python pds_bridge.py <label or data file>

The extension runs this once per product. On success the JSON holds:
    ok          true
    file        the path given
    reader      "pdr <version>"
    summary     the standard, and a label and value for each identity field
    images      one preview each, with how it was made from the data
    tables      the first rows of each table
    metadata    the whole label as nested dicts
    files       the label, then each data file with the objects inside it
    unreadable  the objects whose data could not be read
    warnings    notes for the Notes tab
A problem the user can fix prints {"ok": false, "error", "hint"} with exit
code 0, so stdout always holds exactly one JSON document.
"""

import contextlib
import io
import json
import os
import sys

# pds_reader sits next to this file. Adding the folder explicitly keeps the
# import working when Python leaves it out of the path (PYTHONSAFEPATH).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def fail(error, hint=None):
    """Print a handled failure and stop."""
    print(json.dumps({"ok": False, "error": str(error), "hint": hint}))
    sys.exit(0)


try:
    import numpy as np
    import pandas as pd
    import pdr

    from pds_reader import labels, products, structure, summary
except ImportError as exc:
    fail(
        f"missing Python dependency: {exc}",
        "Install the bridge requirements into the configured interpreter: "
        "pip install pdr pillow astropy",
    )


def main():
    if len(sys.argv) != 2:
        fail("usage: pds_bridge.py <product path>")
    path = sys.argv[1]

    # pdr prints while it reads. That output goes to the Notes tab, so that
    # stdout carries the JSON and nothing else.
    chatter = io.StringIO()
    warnings = []

    data, keys = open_product(path, chatter)
    metadata = read_label(data, warnings)
    hints = labels.read_hints(metadata)

    images, tables, unreadable = [], [], []
    for key in keys:
        obj = load_object(data, key, chatter, warnings, unreadable)
        if isinstance(obj, np.ndarray) and obj.ndim in (2, 3):
            images += products.image_entries(key, obj, hints, warnings)
        elif isinstance(obj, pd.DataFrame):
            tables.append(products.table_entry(key, obj))

    # A browse product holds a rendered JPEG or PNG, which pdr does not load.
    if not images:
        images = products.browse_entries(path, metadata, warnings)

    noise = chatter.getvalue().strip()
    if noise:
        warnings.append(noise[:labels.MAX_STR])

    label_path = getattr(data, "labelname", None) or path
    files = structure.product_files(
        label_path, getattr(data, "standard", ""), metadata, keys,
        dict(getattr(data, "file_mapping", {}) or {}), object_statuses(images, tables, unreadable),
    )

    print(json.dumps({
        "ok": True,
        "file": path,
        "reader": f"pdr {getattr(pdr, '__version__', '?')}",
        "summary": summary.summarise(metadata),
        "images": images,
        "tables": tables,
        "metadata": metadata,
        "files": files,
        "unreadable": unreadable,
        "warnings": warnings,
    }))


def object_statuses(images, tables, unreadable):
    """Object or file name to what the page says about it next to its name."""
    statuses = {}
    for image in images:
        # "cube [band 2]" belongs to "cube"; "x.jpg (browse)" to the file x.jpg
        name = image["name"].split(" [band ")[0]
        statuses[name[:-len(" (browse)")] if name.endswith(" (browse)") else name] = "shown below"
    for table in tables:
        statuses[table["name"]] = "in the Tables tab"
    for name in unreadable:
        statuses[name] = "could not be read"
    return statuses


def open_product(path, chatter):
    try:
        with contextlib.redirect_stdout(chatter):
            data = pdr.read(path)
            return data, list(data.keys())
    except Exception as exc:
        fail(f"pdr could not read this product: {exc}")


def read_label(data, warnings):
    """The label as plain dicts. A label that will not convert costs a note."""
    try:
        label = getattr(data, "metadata", None)
        if label is None:
            return {}
        converted = labels.to_jsonable(label)
        return converted if isinstance(converted, dict) else {"label": converted}
    except Exception as exc:
        warnings.append(f"label serialisation failed ({exc})")
        return {}


def load_object(data, key, chatter, warnings, unreadable):
    """Load one object. pdr reads lazily, so this is where the file is decoded.

    An object that fails is named in unreadable and its error in warnings.
    """
    try:
        with contextlib.redirect_stdout(chatter):
            return data[key]
    except ImportError as exc:
        # pdr imports some readers only when needed, astropy for FITS files.
        module = getattr(exc, "name", None) or "a required package"
        fail(
            f"reading '{key}' needs the {module} package, which pdr loads on demand",
            f"Install it into the configured interpreter: pip install {module}",
        )
    except Exception as exc:
        unreadable.append(key)
        warnings.append(f"{key}: could not load ({exc})")
        return None


if __name__ == "__main__":
    main()
