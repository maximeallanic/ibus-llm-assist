# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.3] - 2026-12-07

### Fixed

- A Greek sentence ending with the question mark (the semicolon, or U+037E) and a Tibetan one ending with the shad
  were never taken for finished, so they were neither corrected nor used as context for a completion.

## [0.2.2] - 2026-12-06

### Fixed

- `uninstall.sh` stopped after removing the engine when no IBus daemon was running (`ibus restart` failed): the local
  server and the settings were not removed. Found in the same clean-container run.

## [0.2.1] - 2026-12-06

### Fixed

- `uninstall.sh`, run from the copy the one-line installer unpacked in `~/.cache/ibus-llm-assist`, now removes that copy
  too: nothing of the installation stays behind (found by installing and uninstalling in a clean Debian container).

## [0.2.0] - 2026-12-06

### Added

- `pause-on-battery` (on by default): while UPower says the computer runs on its battery, no suggestion is asked for
  (the model is not woken at every pause); corrections of finished sentences go on. A suggestion in the air goes
  when the battery starts, and the switch takes effect at once.
- `prose-fields-only` (off by default): the engine works only in a field that says it holds prose (spell-check,
  sentence capitalisation, word completion or multi-line input hints), so a search box never reaches the model.
  Stock GTK 4 does not say it for a GtkTextView, hence the default; the new `patches/gtk4/textview-Say-that-a-GtkTextView-holds-prose.patch` does.
- Fields whose purpose is digits, a number, a phone number, a URL, an e-mail address, a name, a date or a time are
  left alone, as password, PIN, terminal and private fields already were: a card number or an address is not sent to
  the model.
- A request bound: the text looked at on each keystroke is the last 4096 characters before the cursor, and a request
  is never larger than 4096 bytes of UTF-8 (a byte bound, valid in every script), so a long document or a sentence
  without end cannot overflow the server's context.
- Thai, Lao and Khmer, which write no full stop, end a sentence at the space after a letter of the script.
- A correction keeps its structure: no word added or dropped, no symbol, emoji, list marker or line break removed,
  and every number keeps its value, in any script (三 does not become 二, ١٥٠٠ does not become ١٥٠١). Canonically
  equivalent texts (é composed or decomposed) compare equal, and the correction is retyped in the form the person wrote.
- A suggestion is cut at its first line break and refused when it holds invisible control characters (a joiner or a
  right-to-left mark is kept, because the scripts that need them do).

### Changed

- A short sentence gets the same latitude in every script: a correction may always change one grapheme, then up to
  30 % rounded up.
- The sentences typed are forgotten when a field loses the focus.

### Fixed

- A server on this machine is reached directly: the system proxy could carry what is typed away from the machine.
- The GNOME Shell patch for layout variants is merged into GNOME Shell main (merge request 4488, 2026-11-23): it is
  needed only until your distribution ships a Shell that has it.

## [0.1.1] - 2026-10-20

First published release: 0.1.0 was tagged but never released, because its engine failed on IBus older than 1.5.33
(Ubuntu 24.04 among others) and CI stopped the release.

### Added

- IBus engine that suggests the rest of the sentence after a pause (Ctrl+Tab accepts, Escape dismisses) and corrects
  each finished sentence in place (Ctrl+Z restores it), with a language model server.
- One engine per keyboard layout of the person, keeping its keys, dead keys and Compose sequences;
  `ibus-llm-assist enable`, `disable` and `status`.
- Language-neutral text handling: sentence and word boundaries from Pango, a rephrasing guard counted in graphemes,
  a correction token budget derived from the UTF-8 length, prompts that name no language. Ctrl+Z also works by key
  position on layouts whose letters are not Latin.
- Suggestions and Corrections switches in the keyboard menu; GSettings schema
  `io.github.maximeallanic.IBusLlmAssist` (pause, endpoint, server kind, model); optional API key file.
- llama.cpp native mode (default) and an experimental OpenAI-compatible mode.
- Installer with a one-line bootstrap (pinned release, sha256 checked), package installation for Debian/Ubuntu,
  Fedora, Arch and openSUSE, a manifest of installed files, and an optional local server: llama.cpp b11714 and
  Gemma 4 E2B q4_0, pinned and checked by sha256, as a systemd user unit on 127.0.0.1. `uninstall.sh` and `verify.sh`.
- English and French messages.
- Optional GNOME Shell 51 and GTK 4.24 patches for layouts with a variant and translucent suggestions in GtkTextView.
- End-to-end run in a nested GNOME Shell, model bench in four languages, CI.

### Fixed (since the 0.1.0 tag)

- The engine runs on IBus 1.5.26 and later. It used `IBus.AttrType.HINT`, which IBus added in 1.5.33, and raised an
  error at every suggestion on older versions, so none showed. There it now marks the suggestion with the grey colour
  that stood for a prediction before 1.5.33. Ghost text needs IBus 1.5.33 and GNOME Shell 51; with older versions the
  suggestion is ordinary underlined pre-edit text (docs/compatibility.md).
- The Suggestions and Corrections switches of the keyboard menu were sent with no icon, an invalid D-Bus message on
  Ubuntu 24.04.
- The documentation claimed "IBus 1.5"; it now gives the tested minimum and the look per IBus and GNOME version.

## [0.1.0] - 2026-10-20

Tagged, not released (see 0.1.1).

[Unreleased]: https://github.com/maximeallanic/ibus-llm-assist/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/maximeallanic/ibus-llm-assist/releases/tag/v0.1.1
[0.1.0]: https://github.com/maximeallanic/ibus-llm-assist/tree/v0.1.0
