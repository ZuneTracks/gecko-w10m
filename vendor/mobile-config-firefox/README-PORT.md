# mobile-config-firefox, vendored

Source: https://gitlab.postmarketos.org/postmarketOS/mobile-config-firefox
(mirror https://github.com/hamed7ir is not involved; this is the upstream
postmarketOS project), commit f344755, MPL-2.0 (see LICENSE).

What is used: `modules/`, `themes/`, `policies.json` and
`mobile-config-autoconfig.js` (with one change: the chrome.manifest is found
under the engine's directory in the package instead of /usr/lib). The prefs
from `mobile-config-prefs.js` are folded into tools/build-appx.sh, which also
stages these files: the autoconfig script at the package root, the modules and
themes under `mobile-config-firefox/`, and policies.json under
`browser/distribution/`.

## The mobile breakpoint

Every `@media (max-width: 700px)` in `themes/` is `1200px` here. Upstream runs
on postmarketOS phones whose browser window is a few hundred CSS pixels wide;
this one draws at 2.666667 device pixels per CSS pixel, so its window is 540
CSS pixels in portrait and **839 in landscape**. Past 700, all of the mobile
chrome switched itself off the moment the phone was turned on its side --
the address bar went back to the top, the tab menu came back, the whole
desktop layout. 1200 is above anything this display can produce either way up.

## Popup notifications

The theme makes every panel the width of the screen and, for doorhangers
(`.popup-notification-panel`: microphone and camera prompts, add-on installs
and the note after them), pulls them up by `-100vh` and stretches them to the
screen's height.
On postmarketOS the Wayland compositor then puts the popup where it fits.
Here Gecko places popups itself, against the screen, and the result was a
prompt cut down to the room right of its icon in the address bar, running a
few pixels past the right edge (where the Allow button is), pinned to the top
of the screen, with a transparent area over the page that swallowed taps.

Two port changes undo that:

- `themes/shared/chrome/popups.css`, at the end of the mobile block:
  doorhangers get no `-100vh` offset, no minimum height, paint containment
  only and no input-region margin, so Gecko flips them to sit right above the
  bar, as tall as their content.
- In the engine (`nsMenuPopupFrame.cpp`, `FlipFromAttribute`, under
  GECKO_W10M): an arrow panel flipped "both" -- panel.js's default -- slides
  along the screen instead of being shrunk to the space beside its anchor.
  It is done there rather than by setting `flip="slide"` from the autoconfig
  script because some panels (form validation, date and colour pickers) are
  put in and opened in one go, before any script could change them.

Menus need nothing here: the theme's `max-content` block sizes behave as
`auto` in Gecko, so a list with no room for all its items is already shrunk
and scrolls. What it needs is the right room. The engine is told the area
the status bar, navigation bar and keyboard leave free as the screen's
available area (HeadlessScreenHelper, under GECKO_W10M); with the whole
display there, a list near the bottom "fitted" into the part under the
navigation bar and was cut off.

## Touch layout

`themes/release/chrome/w10m-touch.css` is the port's own sheet, imported last
from `themes/release/main.css` and only in the browser window. It is on by
default and switched off with `mcf.touchUI.enabled` (about:mobile, "Touch-sized
interface"), which leaves the upstream look.

- Toolbar buttons, the address bar's row and tabs are 48 CSS pixels tall,
  with 24px icons; so are the rows of the app menu, the tab list, the address
  bar's suggestions and the context menus.
- One body size, 15px (the `ui.font.*` prefs in tools/build-appx.sh set Segoe
  UI at 15 too), and 20px for panel headers. The address bar's 9pt is gone.
- Square corners, no shadows, and the phone's accent colour (CSS
  `AccentColor`; #1BA1E2 where it isn't supported) for focus, selection, the
  open tab, the loading throbber and section headers.
- The suggestions and panels are moved to clear the taller bars (98px instead
  of 82px under the suggestions, `100vh - 98px` for panels).
- The open tab is at most half the strip wide (it filled it); several tabs
  share the strip and shrink, and the new-tab button stays at the right.
  The width is set on `.tabbrowser-tab` itself: `tabmenu.css` (shared and
  release) sets `--tab-min-width-pref` to the whole strip from later user
  sheets, and Firefox's min-width built from it beat the max-width.
- The tab counter is a bigger square badge; the tab list has a 48px close
  button on every row and loses the duplicate-tab, containers, "this window"
  and Firefox View entries.
- The app menu also hides accounts, profiles, new (AI/classic) windows, tab
  groups, chats, print, full screen and referrals, unless
  `mcf.appmenu.showAllEntries`. The context menu hides new window, split
  view, AI chat and visual search, send to device, set as desktop background,
  print and picture-in-picture, unless `mcf.contextmenu.showAllEntries` (new,
  also in about:mobile). Context menus are as wide as the screen.

`boot.sys.mjs` sets `mcf.tabs.alwaysShowCloseButton` to true here (it matters
when the tab strip shows more than the open tab).

Settings (about:preferences), from the same file: the Mozilla account card,
referrals, "send data to Mozilla", Get help / Share ideas and the support
link are hidden, and `browser.preferences.moreFromMozilla` is false. The
Nightly name and Firefox logos are replaced at packaging time in omni.ja by
`tools/rebrand-omni.py`.
