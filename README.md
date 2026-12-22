# Omarchy Telegram Theme

**A Telegram Desktop theme that syncs live with your active Omarchy Linux theme.**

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

Works with light and dark Omarchy themes, including Tokyo Night, Catppuccin,
Kanagawa, Everforest, user overlays and cloned themes.

## Screenshots

<p align="center">
  <a href="assets/screenshots/telegram-tokyo-night.webp"><img src="assets/screenshots/telegram-tokyo-night.webp" alt="Telegram Desktop using the Tokyo Night Omarchy theme" width="32%"></a>
  <a href="assets/screenshots/telegram-kanagawa.webp"><img src="assets/screenshots/telegram-kanagawa.webp" alt="Telegram Desktop using the Kanagawa Omarchy theme" width="32%"></a>
  <a href="assets/screenshots/telegram-rose-pine.webp"><img src="assets/screenshots/telegram-rose-pine.webp" alt="Telegram Desktop using the Rose Pine Omarchy theme" width="32%"></a>
</p>

<p align="center"><sub>Tokyo Night · Kanagawa · Rose Pine — avatars, chat names and message text blurred for privacy.</sub></p>

## Installation

**Requirements**

- Omarchy 4.x with a working `theme-set` hook directory
- Native Telegram Desktop (pacman `telegram-desktop`)
- Python 3.11 or newer
- Optional: ImageMagick (`magick` or `convert`) or `ffmpeg` for the wallpaper
  background modes. Without either, the generator falls back to a solid colour.

Flatpak Telegram runs in a sandbox and may not be allowed to read the generated
file; native Telegram is the supported installation.

### 1. Clone the repository

Clone it anywhere you like. The installer copies what it needs into your XDG
user directories, so the checkout can be removed afterwards.

HTTPS:

```bash
git clone https://github.com/fervflow/omarchy-telegram-theme.git
cd omarchy-telegram-theme
```

SSH:

```bash
git clone git@github.com:fervflow/omarchy-telegram-theme.git
cd omarchy-telegram-theme
```

### 2. Run the installer

```bash
./install.sh
```

On a terminal this opens a menu where you can:

- **Install / reconfigure** — choose the chat background mode and whether to
  install the automatic `theme-set` hook, then review and apply.
- **Uninstall** — remove the integration, optionally with its generated theme,
  settings and cache.

When you run it again, your current choices are preselected and only what
changed is applied. Re-running with the same choices writes nothing.

### 3. Import the theme in Telegram once

Telegram keeps custom themes in its encrypted storage, so this step cannot be
scripted or done by the installer.

1. Focus the Settings screen and type **`loadcolors`** (the most reliable path),
   or use **Settings → Chat Settings → Create new theme → “Import existing
   theme”**.
2. Choose:

   ```
   ~/.local/state/omarchy-telegram/Omarchy.tdesktop-palette
   ```

   In the file picker, <kbd>Ctrl</kbd>+<kbd>L</kbd> opens a path field and
   <kbd>Ctrl</kbd>+<kbd>H</kbd> shows hidden folders.
3. Click **“Keep changes”** before the 16-second countdown reverts the preview.
4. Turn **Auto-night mode off** (Settings → Chat Settings). Telegram otherwise
   replaces custom themes with its stock night theme.

Do *not* use the theme editor's “Save theme”: that uploads a cloud theme
instead of keeping the local file.

Verify that Telegram is watching the generated file (with Telegram running):

```bash
omarchy-telegram-theme --verify
# OK: Telegram (pid 12345) is watching ... (inode 1024497)
```

## Usage

```bash
omarchy theme set tokyo-day     # Telegram follows, live
omarchy theme set catppuccin   # and back
```

The Telegram import is the only manual step. From then on every Omarchy theme
switch updates a running Telegram.

## Reconfiguring and updating

- **Reconfigure or change options:** run `./install.sh` again and choose
  *Install / reconfigure* (shown as *Reconfigure / update* once installed).
  Existing choices are preselected and only changed files/settings are written.
- **Update after `git pull`:** run `./install.sh` again. Your settings are
  preserved.

## Uninstall

Run `./install.sh` and choose *Uninstall*, or use the standalone script:

```bash
./uninstall.sh            # remove hook + command, keep theme file and settings
./uninstall.sh --purge    # also remove generated theme, settings and cache
```

Select another theme in Telegram before `--purge`, otherwise Telegram keeps
pointing at a file that no longer exists (harmless, but the colours stick).

## Installer options

| Option | Effect |
| --- | --- |
| `--background MODE` | `blur` (default), `image`, `solid` or `keep` |
| `--hook` | install or keep the `theme-set` hook |
| `--no-hook` | remove our `theme-set` hook if installed |
| `--yes`, `-y` | no prompts; apply flags and current/default choices |
| `-h`, `--help` | show usage |

- On a terminal with no option flags, `./install.sh` opens the interactive
  menu. It uses `gum` when available and plain numbered prompts otherwise.
- Passing `--background`, `--hook` or `--no-hook` skips prompts and changes only
  what you asked for; unspecified options keep their current value (fresh
  installs default to `blur` and the hook enabled).
- When stdin is not a terminal, prompts are skipped automatically.

```bash
./install.sh --background solid                  # change background only
./install.sh --background image --no-hook        # set both options
./install.sh --yes                               # accept current/default choices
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
- **Small and auditable**: one self-contained stdlib command, one small hook,
  two vendored palette templates.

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

## Troubleshooting and notes

- **`--verify` says “not watching”:** the import went through Telegram's editor
  or a cloud theme. Re-import with `loadcolors`; the file picker path is
  `~/.local/state/omarchy-telegram/Omarchy.tdesktop-palette`.
- **`--verify` says Telegram is not running:** the watcher cannot be checked
  while Telegram is closed. Open Telegram and run `--verify` again; if you have
  never imported the theme, follow step 3 above.
- **Auto-night mode:** turn it off in Settings → Chat Settings, or Telegram
  replaces the custom theme with its stock night theme.
- **Picking another theme inside Telegram** detaches the file watcher; import
  the generated file again to resume syncing. `--verify` tells you where you
  stand.
- **Background-only changes:** Omarchy has no hook for `omarchy theme bg next`,
  so a wallpaper change that is not part of a theme switch reaches Telegram on
  the next theme set or with `omarchy-telegram-theme --refresh`.
- **Chat themes:** per-chat cloud themes in Telegram override message colours
  inside those chats. That is Telegram behaviour, not a mapping bug.
- **Flatpak Telegram** runs in a sandbox and may not be allowed to read the
  generated file. Native Telegram is the supported installation.
- **The file is rewritten in place**, so its inode never changes and Telegram's
  watcher survives every update. A `rename()` would leave the watch on a
  deleted inode.
- **Telegram updates** may add palette keys. Unknown keys are ignored; the
  remaining palette stays valid.
- Theme switching takes roughly 0.6 s longer the first time a new wallpaper is
  rendered (0.3 s without blur); cached afterwards.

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

## Development

```bash
python3 tests/run.py -v
```

The tests use only `unittest`, temporary XDG directories and the vendored
palettes. They cover palette validity, contrast in light and dark themes,
idempotent writes, all four background modes, wallpaper/renderer fallback,
deterministic ZIP output, config round-tripping and installer idempotence.

Layout:

```
bin/omarchy-telegram-theme        the generator
share/base-day.tdesktop-theme     Telegram's light palette (vendored)
share/base-night.tdesktop-theme   Telegram's dark palette (vendored)
hooks/theme-set.d/50-telegram-theme
install.sh, uninstall.sh
tests/run.py
```

## License

GPL-3.0-or-later. The vendored palette templates come from
[telegramdesktop/tdesktop](https://github.com/telegramdesktop/tdesktop) v7.3.2
and are GPL-3.0-or-later; see `NOTICE.md`.
