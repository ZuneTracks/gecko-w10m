#!/usr/bin/env python3
"""Renders the UniWeb PNGs that replace Gecko's own branding images.

Gecko keeps window icons and About logos in omni.ja under
chrome/browser/content/branding/. tools/rebrand-omni.py swaps them for the PNGs
this writes to app/GeckoW10m/branding/png/. They are committed, so packaging
does not need Edge; rerun this only when the artwork changes:

    python tools/gen-branding-icons.py

Every image is the Metro tile (Assets/source/uniweb-tile.svg: the white glyph
on #1BA1E2), so it reads on both the light Settings page and the dark About
dialog.
"""
import base64
import importlib.util
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILE = os.path.join(ROOT, "app", "GeckoW10m", "Assets", "source", "uniweb-tile.svg")
OUT = os.path.join(ROOT, "app", "GeckoW10m", "branding", "png")

# Same names and sizes as the files they replace.
SQUARES = [
    ("icon16.png", 16),
    ("icon32.png", 32),
    ("icon48.png", 48),
    ("icon64.png", 64),
    ("icon128.png", 128),
    ("about-logo.png", 192),
    ("about-logo@2x.png", 384),
    ("about-logo-private.png", 192),
    ("about-logo-private@2x.png", 384),
]
# about.png is 300x236: the tile centred on the tile colour.
WIDE = [("about.png", 300, 236)]
TILE_COLOUR = "#1BA1E2"


def load_edge():
    spec = importlib.util.spec_from_file_location(
        "gen_app_icons", os.path.join(ROOT, "tools", "gen-app-icons.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.edge()


def shoot(edge, html, width, height, out, tmp):
    page = os.path.join(tmp, "icon.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(html)
    if os.path.exists(out):
        os.remove(out)
    subprocess.run(
        [
            edge,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            "--default-background-color=00000000",
            f"--user-data-dir={os.path.join(tmp, 'profile')}",
            f"--window-size={width},{height}",
            f"--screenshot={out}",
            "file:///" + page.replace("\\", "/"),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if not os.path.isfile(out):
        sys.exit(f"Edge did not write {out}")


def page(svg_b64, width, height, background):
    side = min(width, height)
    return (
        "<!doctype html><html><head><style>"
        f"html,body{{margin:0;padding:0;overflow:hidden;background:{background}}}"
        f"body{{width:{width}px;height:{height}px;position:relative}}"
        f"img{{position:absolute;width:{side}px;height:{side}px;"
        f"left:{(width - side) / 2}px;top:{(height - side) / 2}px}}"
        "</style></head><body>"
        f"<img src='data:image/svg+xml;base64,{svg_b64}'></body></html>"
    )


def main():
    edge = load_edge()
    with open(TILE, "rb") as f:
        svg_b64 = base64.b64encode(f.read()).decode("ascii")
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, size in SQUARES:
            shoot(edge, page(svg_b64, size, size, "transparent"), size, size,
                  os.path.join(OUT, name), tmp)
            print(f"{name} {size}x{size}")
        for name, w, h in WIDE:
            shoot(edge, page(svg_b64, w, h, TILE_COLOUR), w, h,
                  os.path.join(OUT, name), tmp)
            print(f"{name} {w}x{h}")


if __name__ == "__main__":
    main()
