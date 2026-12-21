"""Tiny but valid PDS3 and PDS4 products, written from scratch for the tests.

Each function writes a data file and its label into a folder and returns
the label's path.
"""

import numpy as np
from PIL import Image

LINES, SAMPLES = 96, 128
MISSING_FLOAT = -3.40282265508890445e38


def gradient():
    """A diagonal 16-bit pattern, Line by Sample."""
    line, sample = np.mgrid[0:LINES, 0:SAMPLES]
    return (sample * 251 + line * 397) % 65535


# ---------- PDS3 ----------


def pds3_image(folder, name, data, sample_type, keywords=(), image_keywords=()):
    """A detached .LBL pointing at a raw 16-bit .IMG, LINES by SAMPLES."""
    (folder / f"{name}.IMG").write_bytes(data)
    lines = [
        "PDS_VERSION_ID = PDS3",
        "RECORD_TYPE = FIXED_LENGTH",
        f"RECORD_BYTES = {SAMPLES * 2}",
        f"FILE_RECORDS = {LINES}",
        *keywords,
        f'^IMAGE = "{name}.IMG"',
        "OBJECT = IMAGE",
        f"  LINES = {LINES}",
        f"  LINE_SAMPLES = {SAMPLES}",
        f"  SAMPLE_TYPE = {sample_type}",
        "  SAMPLE_BITS = 16",
        *image_keywords,
        "END_OBJECT = IMAGE",
        "END",
        "",
    ]
    label = folder / f"{name}.LBL"
    label.write_text("\r\n".join(lines))
    return label


def pds3_gradient(folder):
    data = gradient().astype(">u2").tobytes()
    keywords = ['DATA_SET_ID = "VSCODE-PDS-TEST-V1.0"', 'PRODUCT_ID = "TEST3"', 'TARGET_NAME = "MARS"']
    return pds3_image(folder, "TEST3", data, "MSB_UNSIGNED_INTEGER", keywords)


def pds3_attached_map(folder):
    """One .IMG holding its label, a VICAR header and an 8-bit map, as the HRSC Phobos maps are.

    The map is a disc; outside it the data is 0, the MISSING_CONSTANT at the label's top level.
    Two pointers inside objects lead to documentation that is not in the folder.
    """
    record = SAMPLES  # one 8-bit line per record
    line, sample = np.mgrid[0:LINES, 0:SAMPLES]
    inside = (line - LINES / 2) ** 2 + (sample - SAMPLES / 2) ** 2 < (LINES / 2 - 2) ** 2
    data = np.where(inside, 40 + (line + sample) % 180, 0).astype(np.uint8)
    header_records = 2
    lines = [
        "PDS_VERSION_ID = PDS3",
        "RECORD_TYPE = FIXED_LENGTH",
        f"RECORD_BYTES = {record}",
        "FILE_RECORDS = {total}",
        "LABEL_RECORDS = {label}",
        "^IMAGE_HEADER = {header_at}",
        "^IMAGE = {image_at}",
        'DATA_SET_ID = "VSCODE-PDS-TEST-V1.0"',
        "TARGET_NAME = PHOBOS",
        "MISSING_CONSTANT = 0",
        "OBJECT = IMAGE",
        f"  LINES = {LINES}",
        f"  LINE_SAMPLES = {SAMPLES}",
        "  SAMPLE_TYPE = UNSIGNED_INTEGER",
        "  SAMPLE_BITS = 8",
        "END_OBJECT = IMAGE",
        "OBJECT = IMAGE_MAP_PROJECTION",
        '  ^DATA_SET_MAP_PROJECTION_CATALOG = "DSMAP.CAT"',
        "  MAP_PROJECTION_TYPE = STEREOGRAPHIC",
        "END_OBJECT = IMAGE_MAP_PROJECTION",
        "OBJECT = IMAGE_HEADER",
        "  HEADER_TYPE = VICAR2",
        "  INTERCHANGE_FORMAT = ASCII",
        f"  BYTES = {header_records * record}",
        '  ^DESCRIPTION = "VICAR2.TXT"',
        "END_OBJECT = IMAGE_HEADER",
        "END",
        "",
    ]
    label_records = len("\r\n".join(lines)) // record + 2  # room for the numbers filled in below
    text = "\r\n".join(lines).format(total=label_records + header_records + LINES, label=label_records,
                                     header_at=label_records + 1, image_at=label_records + header_records + 1)
    assert len(text) <= label_records * record
    vicar = f"LBLSIZE={header_records * record} FORMAT='BYTE' NL={LINES} NS={SAMPLES}".encode()
    product = folder / "MAP.IMG"
    product.write_bytes(text.encode().ljust(label_records * record, b" ")
                        + vicar.ljust(header_records * record, b" ") + data.tobytes())
    return product


def pds3_undeclared_null(folder):
    """Data in [124, 267] as MINIMUM/MAXIMUM declare, 13.5% of it -8 that no keyword declares."""
    rng = np.random.default_rng(11)
    cells = rng.integers(124, 268, LINES * SAMPLES)
    cells[rng.choice(cells.size, int(cells.size * 0.135), replace=False)] = -8
    return pds3_image(folder, "NULLS", cells.astype(">i2").tobytes(), "MSB_INTEGER",
                      image_keywords=["  MINIMUM = 124", "  MAXIMUM = 267"])


def pds3_identity(folder):
    """The identity keywords of a Mars Express HRSC label."""
    data = np.broadcast_to(150 + np.arange(SAMPLES) % 40, (LINES, SAMPLES)).astype(">i2").tobytes()
    keywords = [
        'DATA_SET_ID = "MEX-M-HRSC-3-RDR-EXT9-V4.0"',
        'INSTRUMENT_HOST_NAME = "MARS EXPRESS"',
        "INSTRUMENT_ID = HRSC",
        'INSTRUMENT_NAME = "HIGH RESOLUTION STEREO CAMERA"',
        'MISSION_NAME = "MARS EXPRESS"',
        "PROCESSING_LEVEL_ID = 3",
        'PRODUCT_ID = "IDENT"',
        "TARGET_NAME = MARS",
        "START_TIME = 2026-03-06T16:07:44.981Z",
        "STOP_TIME = 2026-03-06T16:09:00.983Z",
    ]
    return pds3_image(folder, "IDENT", data, "MSB_INTEGER", keywords)


def pds3_table(folder):
    """An ASCII table: INDEX, VALUE and LABEL columns, five rows."""
    rows = [f"{i:3d},{i * 1.5:8.3f},{'ROW' + str(i):>6}" for i in range(1, 6)]
    record_bytes = len(rows[0]) + 2  # each record ends in CR LF
    (folder / "TABLE.TAB").write_bytes("".join(row + "\r\n" for row in rows).encode("ascii"))

    columns = []
    for name, data_type, start, size in (("INDEX", "ASCII_INTEGER", 1, 3),
                                         ("VALUE", "ASCII_REAL", 5, 8),
                                         ("LABEL", "CHARACTER", 14, 6)):
        columns += ["  OBJECT = COLUMN", f"    NAME = {name}", f"    DATA_TYPE = {data_type}",
                    f"    START_BYTE = {start}", f"    BYTES = {size}", "  END_OBJECT = COLUMN"]
    lines = [
        "PDS_VERSION_ID = PDS3",
        "RECORD_TYPE = FIXED_LENGTH",
        f"RECORD_BYTES = {record_bytes}",
        f"FILE_RECORDS = {len(rows)}",
        '^TABLE = "TABLE.TAB"',
        "OBJECT = TABLE",
        "  INTERCHANGE_FORMAT = ASCII",
        f"  ROWS = {len(rows)}",
        "  COLUMNS = 3",
        f"  ROW_BYTES = {record_bytes}",
        *columns,
        "END_OBJECT = TABLE",
        "END",
        "",
    ]
    label = folder / "TABLE.LBL"
    label.write_text("\r\n".join(lines))
    return label


# ---------- PDS4 ----------

IDENTITY = """
    <Investigation_Area>
      <name>PDS-VIEWER TEST</name>
      <type>Mission</type>
    </Investigation_Area>
    <Observing_System>
      <Observing_System_Component>
        <name>SYNTHCAM</name>
        <type>Instrument</type>
      </Observing_System_Component>
    </Observing_System>
    <Target_Identification>
      <name>Mars</name>
      <type>Planet</type>
    </Target_Identification>"""

DISPLAY = """
    <Discipline_Area>
      <disp:Display_Settings>
        <Local_Internal_Reference>
          <local_identifier_reference>{name}</local_identifier_reference>
          <local_reference_type>display_settings_to_array</local_reference_type>
        </Local_Internal_Reference>
        <disp:Display_Direction>
          <disp:horizontal_display_axis>Sample</disp:horizontal_display_axis>
          <disp:horizontal_display_direction>Left to Right</disp:horizontal_display_direction>
          <disp:vertical_display_axis>Line</disp:vertical_display_axis>
          <disp:vertical_display_direction>{vertical}</disp:vertical_display_direction>
        </disp:Display_Direction>
      </disp:Display_Settings>
    </Discipline_Area>"""


def pds4_array(folder, name, data, data_type, axes, array="Array_2D_Image",
               vertical=None, special="", identity=False):
    """A PDS4 label around one array stored in <name>.dat.

    axes: (axis name, elements) pairs in storage order.
    vertical: the vertical display direction, or None for no Display_Settings.
    """
    (folder / f"{name}.dat").write_bytes(data)
    axis_arrays = "".join(
        f"<Axis_Array><axis_name>{axis}</axis_name><elements>{count}</elements>"
        f"<sequence_number>{number}</sequence_number></Axis_Array>"
        for number, (axis, count) in enumerate(axes, start=1)
    )
    display = DISPLAY.format(name=name, vertical=vertical) if vertical else ""
    label = folder / f"{name}.xml"
    label.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<Product_Observational xmlns="http://pds.nasa.gov/pds4/pds/v1"
                       xmlns:disp="http://pds.nasa.gov/pds4/disp/v1">
  <Identification_Area>
    <logical_identifier>urn:esa:psa:pds_viewer_test:data:{name}</logical_identifier>
    <version_id>1.0</version_id>
    <title>pds-viewer test {name}</title>
    <information_model_version>1.19.0.0</information_model_version>
    <product_class>Product_Observational</product_class>
  </Identification_Area>
  <Observation_Area>
    <Time_Coordinates>
      <start_date_time>2026-01-01T00:00:00Z</start_date_time>
      <stop_date_time>2026-01-01T00:00:01Z</stop_date_time>
    </Time_Coordinates>{IDENTITY if identity else ""}{display}
  </Observation_Area>
  <File_Area_Observational>
    <File><file_name>{name}.dat</file_name></File>
    <{array}>
      <local_identifier>{name}</local_identifier>
      <offset unit="byte">0</offset>
      <axes>{len(axes)}</axes>
      <axis_index_order>Last Index Fastest</axis_index_order>
      <Element_Array><data_type>{data_type}</data_type></Element_Array>
      {axis_arrays}
      {special}
    </{array}>
  </File_Area_Observational>
</Product_Observational>
""")
    return label


LINE_SAMPLE = [("Line", LINES), ("Sample", SAMPLES)]


def pds4_gradient(folder):
    data = gradient().astype(">u2").tobytes()
    return pds4_array(folder, "gradient", data, "UnsignedMSB2", LINE_SAMPLE, identity=True)


def pds4_float_missing(folder):
    """Float32 values in [0.1, 0.4] with a missing border, as CaSSIS products have."""
    values = np.random.default_rng(7).uniform(0.1, 0.4, (LINES, SAMPLES)).astype("<f4")
    values[: LINES // 4, :] = MISSING_FLOAT
    values[:, : SAMPLES // 4] = MISSING_FLOAT
    special = ("<Special_Constants><missing_constant>-3.40282265508890445e+38"
               "</missing_constant></Special_Constants>")
    return pds4_array(folder, "special", values.tobytes(), "IEEE754LSBSingle", LINE_SAMPLE, special=special)


def pds4_integer_missing(folder):
    """16-bit values in [100, 200], 30% of them a declared missing -32768."""
    rng = np.random.default_rng(5)
    cells = rng.integers(100, 201, LINES * SAMPLES)
    cells[rng.choice(cells.size, cells.size * 3 // 10, replace=False)] = -32768
    special = "<Special_Constants><missing_constant>-32768</missing_constant></Special_Constants>"
    return pds4_array(folder, "intnull", cells.astype(">i2").tobytes(), "SignedMSB2",
                      LINE_SAMPLE, special=special)


def pds4_bottom_to_top(folder):
    """A bright first row, stored as a FITS-backed image stores it, bottom row first."""
    data = np.full((LINES, SAMPLES), 1000, ">u2")
    data[0] = 60000
    return pds4_array(folder, "orient", data.tobytes(), "UnsignedMSB2", LINE_SAMPLE,
                      vertical="Bottom to Top")


def pds4_sample_before_line(folder):
    """Stored Sample by Line, as CaSSIS stores it, with a marker at line 2, sample SAMPLES-3."""
    data = np.full((SAMPLES, LINES), 1000, ">u2")
    data[SAMPLES - 3, 2] = 60000
    return pds4_array(folder, "transposed", data.tobytes(), "UnsignedMSB2",
                      [("Sample", SAMPLES), ("Line", LINES)], vertical="Top to Bottom")


def pds4_cube(folder):
    """Three bands stored Band, Sample, Line, with the marker in the second band only."""
    data = np.zeros((3, SAMPLES, LINES), ">u2")
    data += (1000 + np.arange(3)).reshape(3, 1, 1).astype(">u2")
    data[1, SAMPLES - 3, 2] = 60000
    return pds4_array(folder, "cube", data.tobytes(), "UnsignedMSB2",
                      [("Band", 3), ("Sample", SAMPLES), ("Line", LINES)],
                      array="Array_3D_Image", vertical="Top to Bottom")


def pds4_browse(folder):
    """A browse product: a rendered 40 x 30 JPEG wrapped in an Encoded_Image."""
    Image.new("RGB", (40, 30), (90, 120, 150)).save(folder / "QUICKLOOK.jpeg")
    label = folder / "BROWSE.xml"
    label.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<Product_Browse xmlns="http://pds.nasa.gov/pds4/pds/v1">
  <Identification_Area>
    <logical_identifier>urn:esa:psa:pds_viewer_test:browse:quicklook</logical_identifier>
    <version_id>1.0</version_id>
    <title>pds-viewer test browse</title>
    <information_model_version>1.19.0.0</information_model_version>
    <product_class>Product_Browse</product_class>
  </Identification_Area>
  <File_Area_Browse>
    <File><file_name>QUICKLOOK.jpeg</file_name></File>
    <Encoded_Image>
      <offset unit="byte">0</offset>
      <encoding_standard_id>JPEG</encoding_standard_id>
    </Encoded_Image>
  </File_Area_Browse>
</Product_Browse>
""")
    return label
