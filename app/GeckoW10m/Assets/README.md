# Tile / splash assets

The appx visual assets referenced by `Package.appxmanifest`. They are all
generated from `source/uniweb-glyph.svg` (a white glyph on a transparent
background) by:

    python tools/gen-app-icons.py

which renders through headless Microsoft Edge. Every tile, list icon, store
logo and splash image is written at scales 100 (unsuffixed), 140, 200, 240 and
400, plus `Square44x44Logo.targetsize-{16,24,32,48,256}` and their
`_altform-unplated` variants. The glyph fills about 63% of each image's height
with even padding. The tiles are transparent and the manifest's
`BackgroundColor="transparent"`, so the phone draws them on its accent color;
the splash screen sits on Metro cyan `#1BA1E2`.

`source/uniweb-tile.svg` is the same glyph on solid `#1BA1E2`, for places that
need an opaque icon (the Store listing, for example).

To change the artwork, replace `source/uniweb-glyph.svg` (100x100 viewBox) and
rerun the script. If the new glyph's drawn extent differs from the current one,
adjust `GLYPH_EXTENT` in the script. Only the top-level PNGs are packaged.
