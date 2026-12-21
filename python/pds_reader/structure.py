"""The files a product is made of, and the objects inside each.

PDS4 lists files and their objects in File_Area; PDS3 points at each
object, from the top of the label or from inside another object, and pdr
says which file it found it in. Pointers to documentation are left out:
they are not the product's data, and the Label tab shows them. Files are
looked up by base name next to the label only.
"""

import os
import re

from .labels import walk

# to_jsonable turns a repeated element into "Axis_Array", "Axis_Array (2)", ...
REPEAT = re.compile(r"^(.*) \(\d+\)$")

# PDS3 pointers to documentation, not data: a description, a catalog file,
# a format file (^DESCRIPTION, ^MEX_POINTING_DESC, ^DATA_SET_MAP_PROJECTION_CATALOG).
DOCUMENTATION = re.compile(r"(^|_)(DESCRIPTION|DESC|CATALOG)$|^STRUCTURE$")


def product_files(label_path, standard, metadata, keys, file_mapping, statuses):
    """The label first, then each data file with its objects.

    keys: pdr's object names. file_mapping: pdr's object to path (PDS3).
    statuses: object or file name to what the page says about it.
    A file is {name, role, bytes, status, objects}, bytes None if absent;
    an object is {name, kind, size, type, offset, status}.
    """
    folder = os.path.dirname(os.path.abspath(label_path))
    label_name = os.path.basename(label_path)
    if standard == "PDS4":
        groups = pds4_groups(metadata, keys)
    else:
        groups = pds3_groups(metadata, keys, file_mapping, label_name)

    files = [file_entry(folder, label_name, "label", statuses)]
    for file_name, objects in groups:
        for obj in objects:
            obj["status"] = statuses.get(obj["name"], "")
        if file_name == label_name:
            # A PDS3 label attached to its data: one file holds both.
            files[0]["role"] = "label and data"
            files[0]["objects"] = objects
        else:
            entry = file_entry(folder, file_name, "data", statuses)
            entry["objects"] = objects
            files.append(entry)
    return files


def file_entry(folder, name, role, statuses):
    path = os.path.join(folder, name)
    size = os.path.getsize(path) if os.path.isfile(path) else None
    return {"name": name, "role": role, "bytes": size, "status": statuses.get(name, ""), "objects": []}


def pds4_groups(metadata, keys):
    """(file name, objects) for each File_Area of the product."""
    product = next((value for value in metadata.values() if isinstance(value, dict)), {})
    groups = []
    for area_key, area in product.items():
        if not base_name(area_key).startswith("File_Area") or not isinstance(area, dict):
            continue
        file_name = (area.get("File") or {}).get("file_name")
        if not isinstance(file_name, str):
            continue
        objects = [pds4_object(base_name(key), item, keys)
                   for key, item in area.items()
                   if base_name(key) != "File" and isinstance(item, dict)]
        groups.append((os.path.basename(file_name), objects))
    return groups


def pds4_object(kind, item, keys):
    axes = sorted((as_int(axis.get("sequence_number")) or 0, str(axis.get("elements")), axis.get("axis_name"))
                  for axis in repeats(item, "Axis_Array"))
    if axes:
        size = " x ".join(elements for _, elements, _ in axes)
        names = [name for _, _, name in axes if isinstance(name, str)]
        if len(names) == len(axes):
            size += f" ({', '.join(names)})"
    elif item.get("records") is not None:
        size = f"{item['records']} rows"
    else:
        size = ""
    element = item.get("Element_Array")
    data_type = element.get("data_type", "") if isinstance(element, dict) else ""
    data_type = data_type or str(item.get("encoding_standard_id", ""))  # Encoded_Image: JPEG, PNG
    return {"name": pdr_name(item, kind, keys), "kind": kind, "size": size,
            "type": data_type, "offset": as_int(item.get("offset"))}


def pdr_name(item, kind, keys):
    """pdr's name for an object: local_identifier or name, spaces as underscores."""
    written = [item.get(field) for field in ("local_identifier", "name") if isinstance(item.get(field), str)]
    for value in written:
        for candidate in (value, value.replace(" ", "_")):
            if candidate in keys:
                return candidate
    return written[0] if written else kind


def pds3_groups(metadata, keys, file_mapping, label_name):
    """(file name, objects), grouped by the file each pointer leads to."""
    groups = {}
    for key in keys:
        if key.upper() == "LABEL" or DOCUMENTATION.search(key.upper()):
            continue
        path = file_mapping.get(key) or pointer_file(find(metadata, f"^{key}")) or label_name
        description = find(metadata, key)
        obj = pds3_object(key, description if isinstance(description, dict) else {})
        groups.setdefault(os.path.basename(str(path)), []).append(obj)
    return list(groups.items())


def pds3_object(key, description):
    if "LINES" in description and "LINE_SAMPLES" in description:
        size = f"{description['LINES']} x {description['LINE_SAMPLES']} (lines, samples)"
        bands = as_int(description.get("BANDS"))
        if bands and bands > 1:
            size += f", {bands} bands"
    elif "ROWS" in description:
        size = f"{description['ROWS']} rows"
    elif as_int(description.get("BYTES")):
        size = f"{as_int(description['BYTES']):,} bytes"  # a header
    else:
        size = ""
    if "SAMPLE_TYPE" in description:
        bits = description.get("SAMPLE_BITS")
        data_type = f"{description['SAMPLE_TYPE']}, {bits} bits" if bits else str(description["SAMPLE_TYPE"])
    else:
        data_type = str(description.get("HEADER_TYPE") or description.get("INTERCHANGE_FORMAT", ""))
    return {"name": key, "kind": "", "size": size, "type": data_type, "offset": None}


def find(metadata, name):
    """The first value of name in the label: at the top level, else inside an object."""
    return walk(metadata, lambda node: node.get(name))


def pointer_file(pointer):
    """The file a PDS3 pointer names: "FILE.IMG" or ("FILE.IMG", record)."""
    if isinstance(pointer, str):
        return pointer
    if isinstance(pointer, (list, tuple)) and pointer and isinstance(pointer[0], str):
        return pointer[0]
    return None


def repeats(node, name):
    """Every value of a repeated element: name, "name (2)", ..."""
    return [value for key, value in node.items() if base_name(key) == name and isinstance(value, dict)]


def base_name(key):
    match = REPEAT.match(str(key))
    return match.group(1) if match else str(key)


def as_int(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None
