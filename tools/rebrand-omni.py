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
                   .../preferences/config/about-firefox.mjs  maintainer row,
                                                  UniWeb's version
                   .../browser/aboutDialog.js  UniWeb's version
                   .../locale/browser/appstrings.properties  error messages
                   .../browser/default-bookmarks.html  no Firefox folder
  omni.ja          localization/en-US/toolkit/branding/brandings.ftl
                   Firefox Home / Suggest / View / Labs -> UniWeb ...
                   .../locale/en-US/global/appstrings.properties  errors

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

ABOUT_MJS = "chrome/browser/content/browser/preferences/config/about-firefox.mjs"
MAINTAINER_URL = "https://github.com/ZuneTracks/gecko-w10m"
BLUESKY_URL = "https://bsky.app/profile/ndtech.dev"

# The engine's own error messages (file not found, connection failure, ...)
# name Firefox literally rather than through the brand.
APPSTRINGS_BROWSER = "chrome/en-US/locale/browser/appstrings.properties"
APPSTRINGS_TOOLKIT = "chrome/en-US/locale/en-US/global/appstrings.properties"
DEFAULT_BOOKMARKS = "chrome/browser/content/browser/default-bookmarks.html"
ABOUT_DIALOG_JS = "chrome/browser/content/browser/aboutDialog.js"
UNIWEB_VERSION_JS = ('Services.prefs.getStringPref("gecko.port.version", '
                     'AppConstants.MOZ_APP_VERSION_DISPLAY)')


def appstrings(data, name):
    text = data.decode("utf-8")
    text, n = re.subn(r"\bFirefox\b", NAME, text)
    if n == 0:
        sys.exit(f"rebrand-omni: no Firefox in {name}")
    return text.encode("utf-8")

PORT_FTL_EDITS = {
    "gecko-port-version": (
        "gecko-port-version =\n"
        "    .label = Gecko engine { $version }\n"
        "    .description = The Firefox engine { -brand-short-name } is built on.\n"),
    "gecko-default-browser": (
        "gecko-port-maintainer =\n"
        "    .label = Improved and maintained by ZuneTracks\n"
        "    .description = { -brand-short-name } is forked from Computershik's "
        "gecko-w10m project.\n"),
    "gecko-port-author": (
        "gecko-port-author =\n"
        "    .label = Original port by Computershik\n"
        "    .description = Porting, building and debugging on the device.\n"),
    "gecko-port-4pda": (
        "gecko-port-bluesky =\n"
        "    .label = ZuneTracks on Bluesky\n"),
    "gecko-port-donate": (
        "gecko-port-support =\n"
        "    .label = Support { -brand-short-name }\n"
        "    .description = Support development with an in-app purchase from "
        "the Microsoft Store.\n"),
}


def replace_ftl_message(text, key, body, name):
    text, n = re.subn(rf"^{re.escape(key)} =\n(?:    .*\n)*", lambda m: body, text, flags=re.M)
    if n != 1:
        sys.exit(f"rebrand-omni: {key} not found in {name}")
    return text


def mjs_item(text, setting_id, name):
    """The `{ id: ..., ... },` block of one item in the port's box group."""
    m = re.search(rf'^          \{{\n            id: "{setting_id}",\n(?: {{12}}.*\n)*?          \}},\n',
                  text, flags=re.M)
    if not m:
        sys.exit(f"rebrand-omni: item {setting_id} not found in {name}")
    return m


def sub_once(text, old, new, name):
    if text.count(old) != 1:
        sys.exit(f"rebrand-omni: {old!r} not found once in {name}")
    return text.replace(old, new)


def rewrite_about_mjs(text, name):
    # The version at the top of About is UniWeb's (gecko.port.version, from
    # app/GeckoW10m/version.txt), and the port's version row becomes the
    # engine's. The user agent keeps Firefox's.
    text = sub_once(
        text, "let version = AppConstants.MOZ_APP_VERSION_DISPLAY;",
        f"let version = {UNIWEB_VERSION_JS};", name)
    text = sub_once(
        text, 'version: Services.prefs.getStringPref("gecko.port.version", "?"),',
        "version: AppConstants.MOZ_APP_VERSION_DISPLAY,", name)
    # Windows 10 Mobile has no default-browser setting, so the port's "Make
    # this the default browser" row (ms-settings:defaultapps) becomes the
    # maintainer's, followed by the maintainer's Bluesky (was 4pda).
    blue = mjs_item(text, "geckoPort4pda", name).group(0)
    text = text.replace(blue, "")
    blue = blue.replace('l10nId: "gecko-port-4pda"', 'l10nId: "gecko-port-bluesky"')
    blue = re.sub(r'href: "[^"]*"', f'href: "{BLUESKY_URL}"', blue)
    maint = mjs_item(text, "geckoDefaultBrowser", name).group(0)
    new_maint = maint.replace('l10nId: "gecko-default-browser"', 'l10nId: "gecko-port-maintainer"')
    new_maint = new_maint.replace('href: "ms-settings:defaultapps"', f'href: "{MAINTAINER_URL}"')
    if new_maint.count(MAINTAINER_URL) != 1 or "gecko-port-maintainer" not in new_maint:
        sys.exit(f"rebrand-omni: unexpected geckoDefaultBrowser item in {name}")
    text = text.replace(maint, new_maint + blue)
    # No Telegram channel, and no CIS-only donations.
    for gone in ("geckoPortTelegram", "geckoPortDonateAbroad"):
        text = text.replace(mjs_item(text, gone, name).group(0), "")
    # Donations become a Microsoft Store in-app purchase, which the shell
    # runs (client/StoreBridge.cpp) when asked over the bridge.
    donate = mjs_item(text, "geckoPortDonate", name).group(0)
    support = ('          {\n'
               '            id: "geckoPortDonate",\n'
               '            l10nId: "gecko-port-support",\n'
               '            control: "moz-box-button",\n'
               '          },\n')
    text = text.replace(donate, support)
    text = sub_once(
        text, 'Preferences.addSetting({ id: "geckoPortDonate" });',
        'Preferences.addSetting({\n'
        '  id: "geckoPortDonate",\n'
        '  onUserClick: () =>\n'
        '    Services.obs.notifyObservers(null, "gecko-w10m-bridge",\n'
        '      JSON.stringify({ id: 0, op: "store.support" })),\n'
        '});', name)
    return text


def browser_rewrite(name, data):
    if name == ABOUT_MJS:
        return rewrite_about_mjs(data.decode("utf-8"), name).encode("utf-8")
    if name == ABOUT_DIALOG_JS:
        # The About dialog's "version" line is UniWeb's too.
        return sub_once(data.decode("utf-8"),
                        "version: AppConstants.MOZ_APP_VERSION_DISPLAY,",
                        f"version: {UNIWEB_VERSION_JS},", name).encode("utf-8")
    if name == APPSTRINGS_BROWSER:
        return appstrings(data, name)
    if name == DEFAULT_BOOKMARKS:
        # A fresh profile's bookmarks without the "Mozilla Firefox" folder of
        # Firefox support links; the Bookmarks menu starts empty.
        text = data.decode("utf-8")
        text, n = re.subn(r"\n<dl><p>\n.*?\n</dl>\n", "\n<dl><p>\n</dl>\n", text, flags=re.S)
        if n != 1 or "default-bookmarks-firefox-heading" in text:
            sys.exit(f"rebrand-omni: unexpected layout in {name}")
        return text.encode("utf-8")
    if name == "localization/en-US/browser/preferences/preferences.ftl":
        text = data.decode("utf-8")
        text, n = re.subn(r"^(gecko-port-heading =\n    \.label = .*\n)    \.description = .*$",
                          lambda m: m.group(1) + PORT_DESCRIPTION, text, flags=re.M)
        if n != 1:
            sys.exit(f"rebrand-omni: gecko-port-heading not found in {name}")
        for key, body in PORT_FTL_EDITS.items():
            text = replace_ftl_message(text, key, body, name)
        return text.encode("utf-8")
    if name != "defaults/preferences/firefox-branding.js":
        return None
    text = data.decode("utf-8")
    text, n = re.subn(r'"https://nightly\.mozilla\.org/?"', '""', text)
    if n == 0:
        sys.exit(f"rebrand-omni: no nightly.mozilla.org URLs in {name}")
    return text.encode("utf-8")


def toolkit_rewrite(name, data):
    if name == APPSTRINGS_TOOLKIT:
        return appstrings(data, name)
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
            expected=["defaults/preferences/firefox-branding.js", ABOUT_MJS,
                      ABOUT_DIALOG_JS,
                      APPSTRINGS_BROWSER, DEFAULT_BOOKMARKS,
                      "localization/en-US/browser/preferences/preferences.ftl"])
    print(f"browser/omni.ja: {len(browser)} branding entries replaced")
    rewrite(os.path.join(stage, "omni.ja"), {}, toolkit_rewrite,
            expected=["localization/en-US/toolkit/branding/brandings.ftl",
                      APPSTRINGS_TOOLKIT])
    print(f"omni.ja: {', '.join(TOOLKIT_RENAMES.values())}")


if __name__ == "__main__":
    main()
