# Patches

The engine works on stock GNOME Shell 51 and GTK 4.24. Three small patches, shipped in [`patches/`](../patches), remove
the limits left. All are optional and independent. A distribution update brings back the stock package and its limit
until you rebuild. State of each upstream:

- the GNOME Shell patch is **merged** into GNOME Shell main (merge request 4488, 2026-11-23): a Shell newer than 51.0-4
  that has it needs no patch;
- the GTK pre-edit alpha patch is submitted to GTK (merge request 10532); I do not know its state;
- the GTK prose-hint patch is not submitted: it changes a default that other applications may see, which is for GTK to
  decide.

| Patch | Needed for | Without it |
|---|---|---|
| [`gnome-shell/status-keyboard-Read-the-layout-variant-of-IBus-engines.patch`](../patches/gnome-shell/status-keyboard-Read-the-layout-variant-of-IBus-engines.patch) | layouts with a variant (`us+intl`, `fr+bepo`, `de+neo`…) | GNOME Shell types with the plain layout (`us` instead of `us+intl`: no dead keys). The installer skips these layouts and `ibus-llm-assist status` says why |
| [`gtk4/textlayout-Apply-the-alpha-of-preedit-colors.patch`](../patches/gtk4/textlayout-Apply-the-alpha-of-preedit-colors.patch) | translucent ghost text in multi-line fields (GtkTextView) | the suggestion stays in italic at full opacity there; single-line fields are fine |
| [`gtk4/textview-Say-that-a-GtkTextView-holds-prose.patch`](../patches/gtk4/textview-Say-that-a-GtkTextView-holds-prose.patch) | the `prose-fields-only` setting in GTK 4 text views | with the setting on, the engine stays silent in every GtkTextView (it reports no hint); with it off (default) nothing changes |

## GNOME Shell: the layout variant of IBus engines

With an IBus input source, GNOME Shell applies the keymap the engine declares. `InputSource._getXkbId()`
(`js/ui/status/keyboard.js`) reads `engineDesc.variant`, a property `IBus.EngineDesc` does not have (it is
`layout_variant` in GJS), so the variant is always dropped. This affects every IBus engine that declares a variant.
The patch reads `layout_variant`. It is two lines and applies to GNOME Shell 51.0; the same code is on upstream main.

`ibus-llm-assist status` and `enable` detect whether the running Shell has the fix by reading its compiled
JavaScript, so a patched Shell is used as soon as it is installed.

## GTK 4: alpha of pre-edit colours in GtkTextView

GTK's Wayland input method styles a pre-edit segment from its CSS node (`preedit.prediction`) and passes a translucent
colour as a colour plus a separate alpha attribute. `GtkTextLayout` (used by GtkTextView) ignored the alpha
attributes, so translucent pre-edit text was drawn opaque. GtkText (single-line fields) lays the text out with Pango
directly and was not affected. The patch reads both alpha attributes. It applies to GTK 4.24.1.

## GTK 4: a text view says it holds prose

GtkTextView, GtkEntry and GtkSearchEntry all report purpose `FREE_FORM` and no input hint, so an input method cannot
tell a text editor from a search box. With `prose-fields-only` on, the engine works only in a field whose hints say
prose (spell-check, word completion, sentence capitalisation or multi-line): Chrome sends them from the
page's own attributes, and this patch makes a GtkTextView send `spellcheck` by default. GtkEntry and GtkSearchEntry keep
none. An application that sets `input-hints` replaces the default. Applies to GTK 4.24.1.

## Building

These are ordinary patches (`-p1`, DEP-3 headers). Rebuild the package of your distribution with the patch added, and
install it over the stock one. On Debian and Ubuntu (the way they were tested, GNOME Shell 51.0-2 and GTK
4.24.1+ds-1):

```sh
sudo apt-get build-dep gnome-shell          # or gtk4
apt-get source gnome-shell                  # needs deb-src lines in your APT sources
cd gnome-shell-51.0
cp /path/to/ibus-llm-assist/patches/gnome-shell/*.patch debian/patches/
echo status-keyboard-Read-the-layout-variant-of-IBus-engines.patch >> debian/patches/series
dch --local "+~llmassist" "Read the layout variant of IBus engines."
dpkg-buildpackage -b -us -uc
sudo apt install ../gnome-shell_*+~llmassist*.deb ../gnome-shell-common_*+~llmassist*.deb
```

For GTK 4, install every binary package the build produces that you already have (at least `libgtk-4-1`,
`libgtk-4-common`, `libgtk-4-bin`, `gir1.2-gtk-4.0`) so that their versions match. Log out and back in afterwards.

- **Fedora**: add the patch to the spec file's `Patch` lines (`fedpkg clone -a gnome-shell`, then
  `fedpkg local`). Untested.
- **Arch**: add it to the `PKGBUILD` of `gnome-shell` or `gtk4` (`pkgctl repo clone`), in `source` and `prepare()`,
  then `makepkg -si`. Untested.

A rebuilt package is replaced at the next update of the distribution's package; rebuild it then. The version suffix
used above (`+~llmassist1`) sorts above the stock version and below anything Debian appends to it (a rebuild `+b1`,
a stable update `+deb14u1`, a new revision), so updates still arrive.
