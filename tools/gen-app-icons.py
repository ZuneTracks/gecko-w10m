#!/usr/bin/env python3
"""Renders the appx visual assets from Assets/source/uniweb-glyph.svg.

Every asset is the white glyph on a transparent background, centred, with the
glyph's drawn height a fixed share of the asset's height, so the tile takes the
phone's accent colour (VisualElements BackgroundColor="transparent").

Rendering goes through headless Microsoft Edge, which every Windows machine
that builds this has; nothing to install. Run from anywhere:

    python tools/gen-app-icons.py
"""
import base64
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "app", "GeckoW10m", "Assets")
GLYPH = os.path.join(ASSETS, "source", "uniweb-glyph.svg")

# The glyph's drawn extent inside the SVG's 100x100 viewBox: the globe's outer
# circle (r=33, stroke 4) spans y = 15..85.
GLYPH_EXTENT = 70.0
# Share of the asset's height the glyph takes.
GLYPH_SHARE = 0.63

# (base name, width, height) at scale-100.
ASSETS_100 = [
    ("StoreLogo", 50, 50),
    ("Square44x44Logo", 44, 44),
    ("Square71x71Logo", 71, 71),
    ("Square150x150Logo", 150, 150),
    ("Square310x310Logo", 310, 310),
    ("Wide310x150Logo", 310, 150),
    ("SplashScreen", 620, 300),
]
# Scales a W10M phone asks for (100 is the unqualified file).
SCALES = [100, 140, 200, 240, 400]
# The app list icon also comes in fixed target sizes.
TARGET_SIZES = [16, 24, 32, 48, 256]

EDGE_CANDIDATES = [
    os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
    os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
]


def edge():
    for path in EDGE_CANDIDATES:
        if os.path.isfile(path):
            return path
    sys.exit("Microsoft Edge not found")


def render(svg_b64, width, height, out, tmp):
    # The SVG square is sized so that its glyph covers GLYPH_SHARE of the height.
    side = height * GLYPH_SHARE * 100.0 / GLYPH_EXTENT
    html = (
        "<!doctype html><html><head><style>"
        "html,body{margin:0;padding:0;background:transparent;overflow:hidden}"
        f"body{{width:{width}px;height:{height}px;position:relative}}"
        f"img{{position:absolute;width:{side:.3f}px;height:{side:.3f}px;"
        f"left:{(width - side) / 2:.3f}px;top:{(height - side) / 2:.3f}px}}"
        "</style></head><body>"
        f"<img src='data:image/svg+xml;base64,{svg_b64}'></body></html>"
    )
    page = os.path.join(tmp, "icon.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(html)
    if os.path.exists(out):
        os.remove(out)
    subprocess.run(
        [
            edge(),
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


def main():
    with open(GLYPH, "rb") as f:
        svg_b64 = base64.b64encode(f.read()).decode("ascii")
    jobs = []
    for name, w, h in ASSETS_100:
        for scale in SCALES:
            suffix = "" if scale == 100 else f".scale-{scale}"
            jobs.append((f"{name}{suffix}.png", round(w * scale / 100), round(h * scale / 100)))
    for size in TARGET_SIZES:
        jobs.append((f"Square44x44Logo.targetsize-{size}.png", size, size))
        jobs.append((f"Square44x44Logo.targetsize-{size}_altform-unplated.png", size, size))
    with tempfile.TemporaryDirectory() as tmp:
        for filename, w, h in jobs:
            render(svg_b64, w, h, os.path.join(ASSETS, filename), tmp)
            print(f"{filename} {w}x{h}")


if __name__ == "__main__":
    main()
