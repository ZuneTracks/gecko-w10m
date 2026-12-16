#!/usr/bin/env python3
"""Rebrands the staged omni.ja archives from Nightly/Firefox to UniWeb.

The engine is built with Mozilla's Nightly branding (browser/branding/nightly),
so the UI says "Nightly" and shows the Firefox logo. Rebuilding with a custom
branding directory means a full engine rebuild; instead the packager rewrites
the few branding entries in the built archives:

  browser/omni.ja  localization/en-US/branding/brand.ftl    names (Fluent)
                   chrome/en-US/locale/branding/brand.properties  names (legacy)
                   chrome/browser/content/branding/*          icons, logos, About
                   chrome/browser/skin/.../sidebar/firefox.svg  Settings "About"
                   chrome/browser/skin/.../window-firefox.svg   window icon
                   defaults/preferences/firefox-branding.js  no nightly.mozilla.org
                   .../preferences/preferences.ftl  the port's "About" line
  omni.ja          localization/en-US/toolkit/branding/brandings.ftl
                   Firefox Home / Suggest / View / Labs -> UniWeb ...

-vendor-short-name stays "Mozilla": it is used only where Mozilla really is
meant (the About credits, "data sent to Mozilla"). Real Mozilla products
(Monitor, VPN, Relay, ...) keep their names. The user agent is not touched.

Every other entry is copied unchanged with its original compression, so the
result is still a valid omni.ja. Usage:

    python tools/rebrand-omni.py <stage dir>
"""
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRANDING = os.path.join(ROOT, "app", "GeckoW10m", "branding")
TILE = os.path.join(ROOT, "app", "GeckoW10m", "Assets", "source", "uniweb-tile.svg")
NAME = "UniWeb"

BRAND_FTL = f"""\
-brand-shorter-name = {NAME}
-brand-short-name = {NAME}
-brand-shortcut-name = {NAME}
-brand-full-name = {NAME}
-brand-product-name = {NAME}
-vendor-short-name = Mozilla
trademarkInfo = {{ " " }}
"""

BRAND_PROPERTIES = f"""\
brandShorterName={NAME}
brandShortName={NAME}
brandFullName={NAME}
"""

TOOLKIT_RENAMES = {
    "-firefox-suggest-brand-name": f"{NAME} Suggest",
    "-firefox-home-brand-name": f"{NAME} Home",
    "-firefoxview-brand-name": f"{NAME} View",
    "-firefoxlabs-brand-name": f"{NAME} Labs",
}


def read(path):
    with open(path, "rb") as f:
        return f.read()


def mono_svg(width, height):
    svg = read(os.path.join(BRANDING, "uniweb-mono.svg")).decode("utf-8")
    return svg.replace("<svg ", f'<svg width="{width}" height="{height}" ', 1).encode("utf-8")


def browser_replacements():
    content = "chrome/browser/content/branding/"
    skin = "chrome/browser/skin/classic/browser/"
    out = {
        "localization/en-US/branding/brand.ftl": BRAND_FTL.encode("utf-8"),
        "chrome/en-US/locale/branding/brand.properties": BRAND_PROPERTIES.encode("utf-8"),
        content + "about-logo.svg": read(TILE),
        content + "about-wordmark.svg": read(os.path.join(BRANDING, "uniweb-wordmark.svg")),
        content + "firefox-wordmark.svg": read(os.path.join(BRANDING, "uniweb-wordmark.svg")),
        content + "aboutDialog.css": read(os.path.join(BRANDING, "aboutDialog.css")),
        skin + "sidebar/firefox.svg": mono_svg(26, 26),
        skin + "window-firefox.svg": mono_svg(16, 16),
    }
    png_dir = os.path.join(BRANDING, "png")
    for name in os.listdir(png_dir):
        out[content + name] = read(os.path.join(png_dir, name))
    return out


PORT_DESCRIPTION = (
    "    .description = { -brand-short-name } runs Gecko, Mozilla's open-source "
    "browser engine, on Windows 10 Mobile.")


def browser_rewrite(name, data):
    if name == "localization/en-US/browser/preferences/preferences.ftl":
        text = data.decode("utf-8")
        text, n = re.subn(r"^(gecko-port-heading =\n    \.label = .*\n)    \.description = .*$",
                          lambda m: m.group(1) + PORT_DESCRIPTION, text, flags=re.M)
        if n != 1:
            sys.exit(f"rebrand-omni: gecko-port-heading not found in {name}")
        return text.encode("utf-8")
    if name != "defaults/preferences/firefox-branding.js":
        return None
    text = data.decode("utf-8")
    text, n = re.subn(r'"https://nightly\.mozilla\.org/?"', '""', text)
    if n == 0:
        sys.exit(f"rebrand-omni: no nightly.mozilla.org URLs in {name}")
    return text.encode("utf-8")


def toolkit_rewrite(name, data):
    if name != "localization/en-US/toolkit/branding/brandings.ftl":
        return None
    text = data.decode("utf-8")
    for key, value in TOOLKIT_RENAMES.items():
        text, n = re.subn(rf"^{re.escape(key)} = .*$", f"{key} = {value}", text, flags=re.M)
        if n != 1:
            sys.exit(f"rebrand-omni: {key} not found in {name}")
    return text.encode("utf-8")


def rewrite(path, replacements, transform=None, expected=()):
    tmp = path + ".rebrand"
    pending = set(replacements) | set(expected)
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, "w") as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename in replacements:
                data = replacements[info.filename]
                pending.discard(info.filename)
            elif transform:
                new = transform(info.filename, data)
                if new is not None:
                    data = new
                    pending.discard(info.filename)
            dst.writestr(info, data, compress_type=info.compress_type)
    if pending:
        os.remove(tmp)
        sys.exit(f"rebrand-omni: not in {path}: {sorted(pending)}")
    os.replace(tmp, path)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    stage = sys.argv[1]
    browser = browser_replacements()
    rewrite(os.path.join(stage, "browser", "omni.ja"), browser, browser_rewrite,
            expected=["defaults/preferences/firefox-branding.js",
                      "localization/en-US/browser/preferences/preferences.ftl"])
    print(f"browser/omni.ja: {len(browser)} branding entries replaced")
    rewrite(os.path.join(stage, "omni.ja"), {}, toolkit_rewrite,
            expected=["localization/en-US/toolkit/branding/brandings.ftl"])
    print(f"omni.ja: {', '.join(TOOLKIT_RENAMES.values())}")


if __name__ == "__main__":
    main()
