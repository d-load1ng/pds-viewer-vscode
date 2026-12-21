[Features](#features) | [Install](#install) | [Usage](#usage) | [Settings](#settings)

![Phobos open in PDS Viewer](docs/screenshot.png)

*HRSC_MOS_ND5_STE_90N_000W, a Mars Express HRSC map of Phobos from ESA's
Planetary Science Archive ([doi:10.57780/esa-ha3k5kq](https://doi.org/10.57780/esa-ha3k5kq)).
Credit: ESA, T. Roatsch, D. Tirsch.
[CC BY-NC 3.0 IGO](https://creativecommons.org/licenses/by-nc/3.0/igo/); contrast
stretched by PDS Viewer.*

## **PDS3 and PDS4**

NASA's [Planetary Data System](https://pds.nasa.gov/) (PDS) keeps, for the
long term, the data returned by NASA's planetary missions. ESA's
[Planetary Science Archive](https://psa.esa.int/) (PSA) holds the science and
engineering data of ESA's Solar System missions. Both archive their data as
products that follow the PDS standards: the data, and a label with the
metadata that describes it.

- **PDS3**, the earlier standard, writes labels in the Object Description
  Language (ODL). The Phobos map above, from Mars Express, is a PDS3 product.
- **PDS4**, the current standard, writes labels in XML (`.xml` or `.lblx`).
  New PDS data must use it, and ESA uses it for ExoMars, BepiColombo and its
  newer missions.

## **Why PDS Viewer**

Code that reads a product depends on its label: which objects it declares, how
each array is stored, which values mean missing, how an image is oriented.
Without a viewer in the editor, checking that means leaving VS Code for a
notebook or another tool.

PDS Viewer opens the product in a VS Code tab, one right-click away from your
code. It shows what the product is, its files and the objects inside them, the
image, the whole label and the first rows of each table. It reads the product
on your machine with [pdr](https://github.com/MillionConcepts/pdr), the
Planetary Data Reader by Million Concepts, which reads PDS3 and PDS4 products.

## **Features**

- **Product**\
  Mission, spacecraft, instrument, target, times, level and ID, as the label
  states them.
- **Files**\
  The label and each data file, with the objects inside and which of them are
  shown.
- **Image**\
  Opens whole, with Fit, 1:1, zoom at the pointer and pan. A cube gets a tab
  per band, up to six.
- **Honest preview**\
  Black and white are the 2nd and 98th percentile of the valid pixels. Values
  the label marks as special or out of range are left out and shown as a
  checkerboard. The image is oriented as the label declares, and every step is
  written under it.
- **Label**\
  The whole label as a tree you can filter.
- **Tables**\
  The first 15 rows of each table.

## **Install**

1. Install PDS Viewer from the Extensions view (search "PDS Viewer"), or from
   a terminal:

   ```bash
   code --install-extension nicola-maria-dangelo.pds-viewer
   ```

2. Install Python 3.10 or newer, then pdr and the packages it needs here:

   ```bash
   pip install pdr pillow astropy
   ```

3. Check that Python finds them (`python` instead of `python3` on Windows):

   ```bash
   python3 -c "import pdr, PIL, astropy; print(pdr.__version__)"
   ```

   If this fails, or pdr is in another environment (a venv or conda), set
   `pdsViewer.pythonPath` to that environment's Python.

PDS Viewer needs VS Code 1.85 or newer.

## **Usage**

Right-click a product in the Explorer and choose **Open in PDS Viewer**: the
`.LBL` or `.IMG` of a PDS3 product, or the `.xml` or `.lblx` label of a PDS4
product. The command is also in the Command Palette, and it's a button in the
title bar of a `.LBL` or `.lblx` label open as text.

The tab shows the product and its files at the top, then the image, then the
Label, Tables and Notes tabs. For which file to open in a downloaded bundle,
and what to do when a product does not open, see
[Usage and troubleshooting](docs/USAGE.md).

## **Settings**

| Setting | Default | |
|---|---|---|
| `pdsViewer.pythonPath` | `python3` (`python` on Windows) | Python with pdr installed |
| `pdsViewer.timeoutSeconds` | `120` | Seconds to wait for a product |

In a folder you have not trusted, a pythonPath from the folder's own settings
is ignored.

## **How it works**

pdr reads each product in a short-lived Python process on your machine; the
extension makes no network requests. Built with TypeScript, Python and plain
JavaScript. Tested with pytest on synthetic products, and checked on real
BepiColombo MCAM and Mars Express HRSC products: MCAM previews match the
archive's own browse images.

## **Status**

0.1.0 is the first public release.

## **More**

[Usage and troubleshooting](docs/USAGE.md) | [Development](docs/DEVELOPING.md)

Reading by [pdr](https://github.com/MillionConcepts/pdr) (Million Concepts),
which includes pds4_tools (PDS Small Bodies Node). Code: MIT license.
