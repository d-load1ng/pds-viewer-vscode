"""The product's identity, read the same way from PDS3 and PDS4 labels.

PDS3 states mission, instrument and target in flat keywords, PDS4 in typed
components. A field the label does not carry is left out, never guessed.
"""

from .labels import walk

# PDS3 keywords for each field, in order of preference.
PDS3_KEYS = {
    "mission": ("MISSION_NAME", "INSTRUMENT_HOST_NAME"),
    "spacecraft": ("INSTRUMENT_HOST_NAME", "INSTRUMENT_HOST_ID"),
    "instrument": ("INSTRUMENT_NAME", "INSTRUMENT_ID"),
    "target": ("TARGET_NAME",),
    "start_time": ("START_TIME",),
    "stop_time": ("STOP_TIME",),
    "level": ("PROCESSING_LEVEL_ID", "PRODUCT_TYPE"),
    "product_id": ("PRODUCT_ID",),
    "collection": ("DATA_SET_ID", "DATA_SET_NAME"),
}

# PDS4 elements with a plain value. Mission, instrument and target come
# from typed components instead, see _pds4_components.
PDS4_KEYS = {
    "start_time": ("start_date_time",),
    "stop_time": ("stop_date_time",),
    "level": ("processing_level",),
    "product_id": ("logical_identifier",),
}

# The type of a PDS4 component (Investigation_Area, Observing_System_Component,
# Target_Identification) and the field it fills.
PDS4_COMPONENT_TYPES = {
    "mission": "mission",
    "instrument": "instrument",
    "host": "spacecraft",
    "spacecraft": "spacecraft",
    "planet": "target",
    "satellite": "target",
    "asteroid": "target",
    "comet": "target",
    "dust": "target",
    "calibrator": "target",
    "calibration field": "target",
    "star": "target",
    "plasma cloud": "target",
}

# The fields in the order the header shows them, with their labels.
FIELD_LABELS = (
    ("mission", "Mission"),
    ("spacecraft", "Spacecraft"),
    ("instrument", "Instrument"),
    ("target", "Target"),
    ("start_time", "Start time"),
    ("stop_time", "Stop time"),
    ("level", "Level"),
    ("product_id", "Product"),
    ("collection", "Collection"),
)


def summarise(metadata):
    """{"standard": ..., field: {"label": ..., "value": ...}} for the header."""
    standard = detect_standard(metadata)
    fields = _pds4_fields(metadata) if standard == "PDS4" else _pds3_fields(metadata)
    summary = {"standard": standard}
    for key, label in FIELD_LABELS:
        if fields.get(key):
            summary[key] = {"label": label, "value": fields[key]}
    return summary


def detect_standard(metadata):
    """"PDS3", "PDS4" or "unknown"."""
    if _first_value(metadata, ("PDS_VERSION_ID",)):
        return "PDS3"
    if _first_value(metadata, ("information_model_version", "product_class")):
        return "PDS4"
    if _first_value(metadata, ("RECORD_TYPE", "OBJECT")):
        return "PDS3"
    return "unknown"


def _pds3_fields(metadata):
    found = {}
    for field, keywords in PDS3_KEYS.items():
        value = _first_value(metadata, keywords, case_insensitive=True)
        if value is not None:
            found[field] = _clean(value)
    # PDS3 often names the mission again as the host; show it once.
    if found.get("mission") and found.get("mission") == found.get("spacecraft"):
        del found["spacecraft"]
    return found


def _pds4_fields(metadata):
    found = {}
    for field, elements in PDS4_KEYS.items():
        value = _first_value(metadata, elements)
        if value is not None:
            found[field] = _clean(value)
    found.update(_pds4_components(metadata))
    # The last part of the logical identifier; the Label tab has the rest.
    product = found.get("product_id", "")
    if product.startswith("urn:") and ":" in product:
        found["product_id"] = product.rsplit(":", 1)[-1]
    return found


def _pds4_components(metadata):
    """Fields from the nodes that hold both a name and a type. The first one wins."""
    found = {}

    def visit(node):
        name = type_ = None
        for key, value in node.items():
            lowered = str(key).lower()
            if lowered.endswith("name") and isinstance(value, str) and not name:
                name = value
            elif lowered.endswith("type") and isinstance(value, str) and not type_:
                type_ = value
        if name and type_:
            field = PDS4_COMPONENT_TYPES.get(type_.strip().lower())
            if field and field not in found:
                found[field] = _clean(name)

    walk(metadata, visit)
    return found


def _first_value(metadata, names, case_insensitive=False):
    """The first non-empty value stored under any of the names, tried in order."""
    for wanted in names:
        if case_insensitive:
            wanted = wanted.lower()

        def visit(node, wanted=wanted):
            for key, value in node.items():
                name = str(key).lower() if case_insensitive else str(key)
                if name == wanted and isinstance(value, (str, int, float)):
                    text = str(value).strip()
                    if text:
                        return text
            return None

        found = walk(metadata, visit)
        if found is not None:
            return found
    return None


def _clean(value):
    """Strip whitespace and the PDS3 quotes; the text is shown as written."""
    return str(value).strip().strip('"')
