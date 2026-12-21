# Using PDS Viewer

This is the practical guide: which file to open, what you are looking at, and
what to do when something goes wrong. For what the extension is, see the
[README](../README.md); for how it is built, [DEVELOPING.md](DEVELOPING.md).

## Which file do I open

This is the question that catches people out, because the two standards work
the opposite way round.

For a PDS3 product, open either half. The label is the `.LBL` file and the data
is the `.IMG`, and either one works, because `pdr` finds the other by itself.
Older products sometimes put the label inside the `.IMG` file instead of
alongside it, and that works too.

For a PDS4 product, open the label, never the data. The label is the `.xml` or
`.lblx` file. Opening the `.dat`, `.img` or `.fits` on its own cannot work: it
is a plain sequence of bytes, and everything about its shape, its data type and
its byte order lives in the label next to it.

A bundle downloaded from the ESA Planetary Science Archive contains three kinds
of label, and only one of them holds data:

- The product labels, usually named `.lblx`, under directories such as
  `data_raw`, `data_calibrated`, `data_derived` or `browse`. These are the ones
  to open.
- `bundle_*.xml`, which describes the bundle as a whole.
- `collection_*.xml`, which lists what a collection contains.

The last two are catalogues. Opening one is harmless and the viewer will show
its label, but there is no image in it.

To list the product labels in a directory you downloaded:

    grep -rl "Product_Observational" --include="*.lblx" --include="*.xml" .

To open a product, right click it in the Explorer and choose "Open in PDS
Viewer". With a label already open as text, the same command is a button at the
top right of the editor and in the Command Palette. Double clicking opens the
text editor instead, because the viewer is deliberately not the default: it
would otherwise take over every `.xml` file in your workspace.

If you want it to be the default for one kind of file, add this to your
`settings.json` and adjust the pattern:

    "workbench.editorAssociations": { "*.lblx": "pdsViewer.viewer" }

## Reading the display

### The header

Everything here comes from the label. The badge says which standard the product
follows, and the fields beside it say what the product is: mission, spacecraft,
instrument, target, when it was taken, what processing level it is, and its
identifier.

The two standards phrase these differently. A Mars Express product states them
as flat keywords such as `MISSION_NAME` and `INSTRUMENT_ID`. A BepiColombo
product nests the same facts inside `Investigation_Area` and `Observing_System`
and tells the components apart by a type field. You should not have to care
which, so the extension reads both and shows the answers in the same place.

A missing field means the label does not declare it. Nothing here is inferred,
because a wrong instrument name would be worse than a blank one. Values are
shown exactly as the label writes them, so PDS3 names usually appear in
capitals: that is what the archive says, and the viewer does not rewrite it.

Under the fields, Files shows how the product is put together: the label, then
each data file with its size on disk, and inside it each object the label
declares, with its type, its size, its data type and, for PDS4, the byte where
it starts. Next to each object the page says what it did with it: shown below,
in the Tables tab, or could not be read. A data file the label names but the
folder does not hold is marked missing, which is the usual reason a product
shows no image. Pointers to documentation, such as a description or a catalog
file, are not part of the product's data, so Files leaves them out and the
Label tab shows them. The reader that read the files, with its version, is
named at the top right of the section.

### The image

The image opens whole and is never enlarged to fill the space. Fit brings it
back to that, 1:1 shows one screen pixel per data pixel, and the - and +
buttons zoom in steps. Hold Ctrl (Cmd on a Mac) and turn the wheel to zoom at
the pointer, and drag to move around. From 100% up you see real pixels rather
than a smoothed version, because smoothing invents detail that is not in the
array. A product with several image objects, such as the bands of a cube, gets
one tab each.

The lines below it are the important part. They say:

- which data value became black and which became white, and that these are
  the 2nd and 98th percentile of the valid pixels
- which special values the label declares, and, when it was used, the minimum
  and maximum it declares; these are left out of that calculation
- what fraction of pixels was left out; those pixels are transparent, so a
  checkerboard shows through them
- whether the image was flipped or transposed, and that this was done to match
  what the label asks for
- whether the preview was downsampled, which happens above 4096 pixels on a
  side

Read that line before trusting what you see. If it says a third of the frame
was excluded, the image is mostly fill and the interesting part is small.

### The panels

Label shows the whole label as a tree. The filter box at the top hides rows
that do not match and opens whatever is left, so you can find a keyword without
knowing where it sits. Arrays longer than six values are collapsed to a count;
click to expand. This keeps long arrays, such as footprint coordinates, from
burying everything else.

Tables appears when the product contains table objects, and shows the first
rows of each with its column names and total row count.

Notes appears when the reader has something to tell you: why an object could
not be read, and anything `pdr` reported while opening the file. What was left
out of the stretch is stated under the image instead.

## Folders you have not trusted

VS Code opens a folder it has not been told to trust in Restricted Mode. A
freshly downloaded archive folder is a typical case, so the viewer works there
too: products open and display as usual.

One thing changes. A `pdsViewer.pythonPath` set in the folder's own settings is
ignored until you trust the folder, and the one from your user settings is used
instead. Otherwise a folder you downloaded could point the viewer at any
program on your machine. If you need a particular interpreter, set it in your
user settings, which apply everywhere.

## When something does not work

### Open in PDS Viewer is not in the menu

Check the file extension first. The viewer offers itself for `.lbl`, `.img`,
`.xml` and `.lblx`, in either case. A `.fits`, a `.dat` or a `.jpeg` will not
show it, and that is correct: those are data files, not labels.

If the extension is a supported one, check that the extension is installed in
the profile you are using. Installing from the command line puts it in the
Default profile unless you name another one, as in
`code --profile Work --install-extension pds-viewer-X.Y.Z.vsix`. From the
Extensions panel, "Install from VSIX" in its menu installs into the profile you
are in.

After installing, quit VS Code completely and start it again. Reloading the
window is not enough: the list of editors an extension provides is read at
startup.

### The page says the interpreter was not found

The extension runs `python3` on macOS and Linux, or `python` on Windows, and
whichever it finds must have `pdr`, `pillow` and `astropy` installed. If yours
lives in a virtual environment or a specific installation, set
`pdsViewer.pythonPath` in Settings to its full path.

To check which Python will be used and whether it is the right one:

    which python3
    python3 -c "import pdr, PIL, astropy; print(pdr.__version__)"

### The page names a missing package

`pdr` imports some readers only when it needs them, so a product can fail on a
package that other products never require. `astropy` is the usual one, needed
for PDS4 products whose data file is FITS. Install what the message names into
the interpreter the extension is using.

### It says the product could not be read

Take VS Code out of the picture and run the bridge directly. It prints one JSON
document and its error message is the same one the page shows:

    python python/pds_bridge.py path/to/product.xml

If that fails too, the problem is in reading the product, not in the extension.
Check that the data file the label refers to is actually next to it: archive
downloads sometimes omit ancillary files, and a label pointing at a missing
image cannot be read.

### The image looks wrong

Run the diagnostic tool:

    python tools/inspect_product.py path/to/product.xml

It prints the shape and data type, the percentile ladder, and the most repeated
pixel values. A fill value that the label never declares gives itself away
there: real measurements are spread out, while a fill value appears thousands
of times on one exact number. If you find one, that is worth reporting, because
the extension can be taught to exclude it.

If the image is upside down or rotated, look at what the note under the image
says and compare it with the `Display_Settings` section in the Label panel. The
extension follows the label. If the label is wrong, or absent, the picture is
shown as stored.

### It takes a long time to open

Large products are genuinely slow to read. The default limit is 120 seconds;
raise `pdsViewer.timeoutSeconds` if you work with big frames. The preview
itself is decimated above 4096 pixels on a side, so the wait is in reading and
decoding the file rather than in drawing it.

## Settings

`pdsViewer.pythonPath` sets the interpreter to run the bridge with. Leave it
empty to use `python3`, or `python` on Windows. In a folder you have not
trusted, only the value from your user settings is used.

`pdsViewer.timeoutSeconds` sets how long to wait for a product to be read. The
default is 120.
