"""Facts read from a PDS label, given as the nested dicts made by to_jsonable."""

from collections import namedtuple

MAX_STR = 4000  # characters kept of a long label value
MAX_LIST = 200  # items kept of a long label list
MAX_DEPTH = 14  # guard against malformed or cyclic labels

DISPLAY_FIELDS = (
    "horizontal_display_axis",
    "horizontal_display_direction",
    "vertical_display_axis",
    "vertical_display_direction",
)

# What the label says about how to read its pixels.
Hints = namedtuple("Hints", "specials declared_range axis_orders display")


def read_hints(metadata):
    return Hints(
        specials=special_constants(metadata),
        declared_range=declared_range(metadata),
        axis_orders=axis_orders(metadata),
        display=display_settings(metadata),
    )


def to_jsonable(obj, depth=0):
    """Convert label metadata for json.dumps. Unknown types become text."""
    if depth > MAX_DEPTH:
        return str(obj)
    if obj is None or isinstance(obj, (bool, int, float)):
        return obj
    if isinstance(obj, str):
        return obj if len(obj) <= MAX_STR else obj[:MAX_STR] + " ...[truncated]"
    if isinstance(obj, bytes):
        return f"<{len(obj)} bytes>"
    if hasattr(obj, "items"):
        return _mapping_to_jsonable(obj, depth)
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(value, depth + 1) for value in list(obj)[:MAX_LIST]]

    # numpy scalars have .item(); dates and quantities fall back to text
    item = getattr(obj, "item", None)
    if callable(item):
        try:
            return to_jsonable(item(), depth + 1)
        except Exception:
            pass
    return str(obj)


def _mapping_to_jsonable(mapping, depth):
    # A PDS3 object can repeat a key. Repeats become "KEY (2)", "KEY (3)"
    # instead of overwriting each other.
    out = {}
    try:
        for key, value in mapping.items():
            name = base = str(key)
            suffix = 2
            while name in out:
                name = f"{base} ({suffix})"
                suffix += 1
            out[name] = to_jsonable(value, depth + 1)
    except Exception as exc:
        return f"<unreadable mapping: {exc}>"
    return out


def walk(node, visit, depth=0):
    """Call visit(d) on every dict in the tree; stop at the first result that is not None."""
    if depth > MAX_DEPTH:
        return None
    if isinstance(node, dict):
        found = visit(node)
        if found is not None:
            return found
        children = node.values()
    elif isinstance(node, list):
        children = node
    else:
        return None
    for child in children:
        found = walk(child, visit, depth + 1)
        if found is not None:
            return found
    return None


def special_constants(metadata):
    """Values the label declares as missing, invalid or saturated, sorted.

    PDS4 lists them under Special_Constants, PDS3 as MISSING_CONSTANT,
    NULL, CORE_NULL and similar keywords. All of these names contain
    "constant", "null" or "saturation".
    """
    found = set()

    def visit(node):
        for key, value in node.items():
            name = str(key).lower()
            if any(word in name for word in ("constant", "null", "saturation")):
                number = _number(value)
                if number is not None:
                    found.add(number)

    walk(metadata, visit)
    return sorted(found)


def declared_range(metadata):
    """(MINIMUM, MAXIMUM) declared together in one object, or None.

    PDS3 image objects give these statistics over valid pixels only, so a
    value outside them is one the producer did not count as data.
    """

    def visit(node):
        upper = {str(key).upper(): value for key, value in node.items()}
        low = _number(upper.get("MINIMUM"))
        high = _number(upper.get("MAXIMUM"))
        if low is not None and high is not None and low < high:
            return (low, high)
        return None

    return walk(metadata, visit)


def axis_orders(metadata):
    """Axis names in storage order for each array, e.g. {"image": ["Line", "Sample"]}.

    PDS4 names them in Axis_Array, in any order (CaSSIS stores Sample first).
    pdr reads a one-band PDS3 image as LINES by LINE_SAMPLES.
    """
    orders = {}
    for key, value in metadata.items():
        if isinstance(value, dict) and "LINES" in value and "LINE_SAMPLES" in value:
            if _number(value.get("BANDS", 1)) in (None, 1.0):
                orders[str(key)] = ["Line", "Sample"]

    def visit(node):
        axes = []
        for key, value in node.items():
            if str(key).startswith("Axis_Array") and isinstance(value, dict):
                name = value.get("axis_name")
                sequence = _number(value.get("sequence_number"))
                if isinstance(name, str) and sequence is not None and sequence.is_integer():
                    axes.append((int(sequence), name))
        if len(axes) >= 2:
            order = [name for _, name in sorted(axes)]
            for field in ("local_identifier", "name"):
                identifier = node.get(field)
                if isinstance(identifier, str):
                    orders[identifier.replace(" ", "_")] = order

    walk(metadata, visit)
    return orders


def display_settings(metadata):
    """The disp:Display_Direction fields present in the label, or None."""
    found = {}

    def visit(node):
        for key, value in node.items():
            if isinstance(value, str):
                lowered = str(key).lower()
                for field in DISPLAY_FIELDS:
                    if lowered.endswith(field) and field not in found:
                        found[field] = value

    walk(metadata, visit)
    return found or None


def _number(value):
    """A label value as a float, or None.

    pdr gives PDS4 values as element text ("-32768") and PDS3 values as
    numbers. Booleans are ints in Python, so they are refused.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None
