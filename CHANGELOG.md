# Changelog

## 0.1.0

First public release.

- Opens PDS3 and PDS4 products with "Open in PDS Viewer", read with pdr.
- Shows what the product is, its files with the objects inside each, the
  image, the label as a tree you can filter, and the first rows of each
  table.
- The image opens whole: Fit, 1:1, zoom at the pointer and pan.
- Values the label marks as special or out of range are left out of the
  stretch, and the page says so under the image.
- Orients each image as its label declares.
- Works in folders VS Code does not trust; a pythonPath set in such a folder
  is ignored.
