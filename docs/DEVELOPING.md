# Developing PDS Viewer

How the extension is put together, and how to build, test and package it.
For using it, see [USAGE.md](USAGE.md).

## How it is built

The extension is a thin shell around a Python process. When you open a product,
the extension runs `python/pds_bridge.py` with the file path, and the bridge
prints one JSON document describing the product. The extension renders it.

Everything specific to PDS lives in Python, under `python/pds_reader`, split by
responsibility: `labels.py` reads facts out of a label, `summary.py` describes
a product the same way in both standards, `structure.py` lists its files and
the objects inside them, `imaging.py` turns an array into an honest preview,
and `products.py` turns what `pdr` returned into what the viewer draws. The
fields of the JSON are listed at the top of `python/pds_bridge.py`.

The TypeScript side is split the same way: `extension.ts` registers the editor
and its command, `editor.ts` fills a tab, `bridge.ts` owns the Python process
and `webview.ts` builds the page shell. The page itself is in `media`:
`viewer.js` lays out the result, `files.js` draws the Files section,
`image.js` the image section with `picture.js` for zoom and pan, and
`panels.js` the Label, Tables and Notes tabs.

The rule behind the split is that no module knows how the next one works. The
editor does not know Python is involved, the bridge does not know what a label
is, and the reader does not know it is being called from an editor. Improving
how a product is read never touches the extension, and changing the interface
never touches the reader.

Each product is read by its own short-lived process, stopped when its tab
closes. There is no server to manage, and the bridge can be run by hand while
debugging:

    python python/pds_bridge.py path/to/product.xml

There is also a diagnostic tool for when a preview looks wrong and you want to
know whether the problem is the rendering or the data:

    python tools/inspect_product.py path/to/product.xml

It prints the shape, the percentile ladder and the most repeated pixel values,
which is how an undeclared fill value gives itself away.

## Working on it

    git clone https://github.com/d-load1ng/pds-viewer-vscode
    cd pds-viewer-vscode
    npm install

Open the folder in VS Code and press F5. A second window starts with the
extension loaded, and you can open a product there. After changing the Python
or the page, reload that window; after changing `package.json`, close it and
press F5 again, because the manifest is only read at startup.

Keep the products you try it on in a `samples/` folder at the repo root: git
and the package both leave it out.

To run the tests, with pytest installed in the same Python as pdr:

    python -m pytest tests
    npm run compile

The Python tests build small PDS3 and PDS4 products from scratch and check what
the bridge makes of them. Continuous integration runs them on Linux, macOS and
Windows against Python 3.10 and 3.12.

To build an installable package, with Node 20 or newer:

    npx @vscode/vsce package

To try a build in VS Code, install it from the Extensions panel with "Install
from VSIX" in the menu at its top, which puts it in the profile you are in.
From the command line, name the profile, as in
`code --profile Work --install-extension pds-viewer-X.Y.Z.vsix`; without
`--profile` it goes to the Default profile.
