# Omarchy Telegram Theme

Keep the native **Telegram Desktop** app on Linux in step with the active
[Omarchy](https://omarchy.org/) colour theme, without restarting Telegram and
without touching its `tdata` database.

Telegram Desktop has no API for reading a desktop palette. It does, however,
watch a custom theme file applied from disk and re-apply it whenever that file
changes. This project regenerates one stable theme file from Omarchy's staged
`colors.toml` on every `omarchy theme set`, so a running Telegram recolours
itself within a second and a fresh launch reads the same file.

```
~/.local/state/omarchy/current/theme/colors.toml
        │
        ├── omarchy theme set ──> ~/.config/omarchy/hooks/theme-set.d/50-telegram-theme
        │
        └──> ~/.local/state/omarchy-telegram/Omarchy.tdesktop-palette  <── Telegram's file watcher
```

## Features

- **Full palette sync**, not just light/dark: window chrome, chat list, sidebar,
  menus, dialogs, bubbles, links, selection, unread counters, calls, media
  viewer and the eight peer colours.
- **Enforced readability**: every semantic text/background pair is measured and
  the nearest sufficient colour substituted when a theme would put light text
  on a light badge, dark timestamps on a mid-tone bubble, and so on. Muted
  counts keep one text colour on both badge fills, so the muted fill fades
  toward the row behind it, with a guaranteed perceptual gap (ΔE ≥ 15) from
  the accent so muted and non-muted badges stay distinguishable.
- **Live updates** in a running Telegram (the theme file is rewritten in place
  and Telegram's file watcher applies it).
- **Four chat background modes**: blurred wallpaper (default), wallpaper as-is,
  a solid theme-coloured background, or leave Telegram's own background alone.
- **Light and dark Omarchy themes** both supported, including user overlays and
  cloned themes (it reads the staged palette, not the theme source).
- **No sudo, no network, no external packages** — Python 3.11+ standard library
  only. `magick`/`ffmpeg` are optional and only used for wallpaper backgrounds.
- **Small and auditable**: one self-contained stdlib command, one five-line
  hook, two vendored palette templates.

## Requirements

- Omarchy 4.x with a working `theme-set` hook directory
- Native Telegram Desktop (pacman `telegram-desktop`)
- Python 3.11 or newer
- Optional: ImageMagick (`magick` or `convert`) or `ffmpeg`, for the wallpaper
  background modes. Without either, the generator falls back to a solid colour.

Flatpak Telegram runs in a sandbox and may not be allowed to read the generated
file; native Telegram is the supported installation.

## Install

```bash
git clone <this-repo> ~/Projects/omarchy-telegram-theme
cd ~/Projects/omarchy-telegram-theme
./install.sh
```

Options:

```bash
./install.sh --background solid     # blur (default), image, solid, keep
./install.sh --no-hook              # command only, no theme-set hook
```

The installer copies the command to `~/.local/bin`, the palette templates to
`~/.local/share/omarchy-telegram`, installs the hook through
`omarchy hook install theme-set`, writes `~/.config/omarchy-telegram/config.json`
if it does not exist, and generates the first theme file.

## One-time activation in Telegram

Telegram keeps custom themes in its encrypted storage, so this step cannot be
scripted or done by the installer.

1. Focus the Settings screen and type **`loadcolors`** (the most reliable path),
   or use **Settings → Chat Settings → Create new theme → “Import existing
   theme”**. Do *not* use the theme editor's “Save theme”: that uploads a cloud
   theme instead of keeping the local file.
2. Choose:

   ```
   ~/.local/state/omarchy-telegram/Omarchy.tdesktop-palette
   ```

   In the file picker, <kbd>Ctrl</kbd>+<kbd>L</kbd> opens a path field and
   <kbd>Ctrl</kbd>+<kbd>H</kbd> shows hidden folders.
3. Click **“Keep changes”** before the 16-second countdown reverts the preview.
4. Turn **Auto-night mode off** (Settings → Chat Settings). Telegram otherwise
   replaces custom themes with its stock night theme.

Verify that Telegram is actually watching the file:

```bash
omarchy-telegram-theme --verify
# OK: Telegram (pid 12345) is watching ... (inode 1024497)
```

`--status` shows the same information. If it says "not watching", the import
went through Telegram's editor or a cloud theme: re-import with `loadcolors`.

That is the only manual step. From then on:

```bash
omarchy theme set tokyo-day     # Telegram follows, live
omarchy theme set catppuccin   # and back
```

## Commands

```bash
omarchy-telegram-theme                        # regenerate from the active theme
omarchy-telegram-theme --status               # theme, background mode, file, renderer
omarchy-telegram-theme --background keep      # switch background mode and regenerate
omarchy-telegram-theme --background blur      # blurred wallpaper (default)
omarchy-telegram-theme --background image     # unblurred wallpaper
omarchy-telegram-theme --background solid     # solid theme background colour
omarchy-telegram-theme --verify               # does Telegram watch the file?
omarchy-telegram-theme --audit                # contrast table for the current theme
omarchy-telegram-theme --refresh              # force a rewrite (see notes)
omarchy-telegram-theme --stdout               # print the generated palette
omarchy-telegram-theme --verbose              # report low-contrast pairs
```

Background modes:

| Mode | Chat background |
| --- | --- |
| `blur` (default) | Current Omarchy wallpaper, cropped to 1280×1280 and blurred |
| `image` | Same crop, no blur |
| `solid` | Solid `background` colour from `colors.toml` |
| `keep` | Nothing: Telegram keeps whatever wallpaper you chose |

Rendered wallpapers are cached in `~/.cache/omarchy-telegram/`, keyed by file
path, mtime and size, so switching back to a wallpaper is instant.

## How the mapping works

The generator starts from Telegram's own day/night palette so every key exists
and obscure dialogs cannot fall back to stock blue. It then:

1. takes `background`, `foreground`, `accent`, `muted`, `selection` and the ANSI
   colours from the active `colors.toml`;
2. applies explicit rules for the surfaces, text, bubbles, buttons, links,
   counters, calls and media chrome that matter;
3. maps every remaining key by luminance against the base palette's own
   landmarks (background → hover → ripple → subtext → text), keeping overlays
   such as shadows and scrollbars absolute;
4. measures every semantic text/background pair (4.5:1 for body text, 3–3.5:1
   for metadata and icons), composites translucent surfaces before measuring,
   and substitutes the perceptually nearest colour that reaches the target
   (CIELAB ΔE). Shared foregrounds — the normal and muted unread badges use
   one text colour — are solved together rather than oscillating between
   black and white, and the muted fill is the most faded colour that still
   reads, at least ΔE 15 away from the accent.

`--verbose` names the keys that were adjusted. `--audit` prints every pair and
its final ratio, and exits non-zero if any pair is still under target.

## Notes and limitations

- **Background-only changes:** Omarchy has no hook for `omarchy theme bg next`,
  so a wallpaper change that is not part of a theme switch reaches Telegram on
  the next theme set or with `omarchy-telegram-theme --refresh`.
- **Chat themes:** per-chat cloud themes in Telegram override message colours
  inside those chats. That is Telegram behaviour, not a mapping bug.
- **Picking another theme inside Telegram** detaches the file watcher; import
  the generated file again to resume syncing. `--verify` tells you where you
  stand.
- **The file is rewritten in place**, so its inode never changes and Telegram's
  watcher survives every update. A `rename()` would leave the watch on a
  deleted inode.
- **Telegram updates** may add palette keys. Unknown keys are ignored; the
  remaining palette stays valid.
- Theme switching takes roughly 0.6 s longer the first time a new wallpaper is
  rendered (0.3 s without blur); cached afterwards.

## Uninstall

```bash
./uninstall.sh            # remove hook + command, keep theme file and settings
./uninstall.sh --purge    # also remove generated theme, settings and cache
```

Select another theme in Telegram before `--purge`, otherwise Telegram keeps
pointing at a file that no longer exists (harmless, but the colours stick).

## Development

```bash
python3 tests/run.py -v
```

The tests use only `unittest`, temporary XDG directories and the vendored
palettes. They cover palette validity, contrast in light and dark themes,
idempotent writes, all four background modes, wallpaper/renderer fallback,
deterministic ZIP output and config round-tripping.

Layout:

```
bin/omarchy-telegram-theme        the generator
share/base-day.tdesktop-theme     Telegram's light palette (vendored)
share/base-night.tdesktop-theme   Telegram's dark palette (vendored)
hooks/theme-set.d/50-telegram-theme
install.sh, uninstall.sh
tests/run.py
```

## Licence

GPL-3.0-or-later. The vendored palette templates come from
[telegramdesktop/tdesktop](https://github.com/telegramdesktop/tdesktop) v7.3.2
and are GPL-3.0-or-later; see `NOTICE.md`.
