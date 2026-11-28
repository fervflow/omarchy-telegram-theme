#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Install the Omarchy -> Telegram Desktop theme sync for the current user.
#
# No sudo, no network, no changes outside $HOME's XDG directories.

set -euo pipefail

readonly PROG="install.sh"
readonly BIN_NAME="omarchy-telegram-theme"
readonly HOOK_NAME="50-telegram-theme"

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
bin_dir="${XDG_BIN_HOME:-$HOME/.local/bin}"
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-telegram"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy-telegram"
hook_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/hooks/theme-set.d"
background=""
install_hook=1

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Installs the generator, palette templates and the theme-set hook.

Options:
  --background MODE  blur (default), image, solid or keep
  --no-hook          install the command but not the theme-set hook
  -h, --help         show this help

After installing, import the generated theme in Telegram once:
  Settings > Chat Settings > Create new theme > Import existing theme
EOF
}

say() { printf '%s\n' "$*"; }
warn() { printf '%s: %s\n' "$PROG" "$*" >&2; }
die() { warn "$*"; exit 1; }

while (( $# )); do
  case $1 in
    --background)
      (( $# >= 2 )) || die "--background needs a value"
      background=$2
      shift 2
      ;;
    --background=*)
      background=${1#*=}
      shift
      ;;
    --no-hook)
      install_hook=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "unknown option: $1 (try --help)"
      ;;
  esac
done

case ${background:-blur} in
  blur|image|solid|keep) ;;
  *) die "--background must be blur, image, solid or keep" ;;
esac

[[ $EUID -ne 0 ]] || die "run this as your user, not with sudo"

command -v python3 >/dev/null 2>&1 || die "python3 is required"
python3 - <<'EOF' || die "Python 3.11 or newer is required (for tomllib)"
import sys
sys.exit(0 if sys.version_info >= (3, 11) else 1)
EOF

say "Installing $BIN_NAME"

install -d "$bin_dir" "$data_dir" "$config_dir"
install -Dm755 "$here/bin/$BIN_NAME" "$bin_dir/$BIN_NAME"
install -Dm644 "$here/share/base-day.tdesktop-theme" "$data_dir/base-day.tdesktop-theme"
install -Dm644 "$here/share/base-night.tdesktop-theme" "$data_dir/base-night.tdesktop-theme"

if (( install_hook )); then
  if command -v omarchy >/dev/null 2>&1; then
    omarchy hook install theme-set "$here/hooks/theme-set.d/$HOOK_NAME"
  else
    warn "omarchy command not found; installing the hook directly"
    install -Dm755 "$here/hooks/theme-set.d/$HOOK_NAME" "$hook_dir/$HOOK_NAME"
  fi
fi

if [[ ! -f $config_dir/config.json ]]; then
  printf '{\n  "background": "%s"\n}\n' "${background:-blur}" >"$config_dir/config.json"
fi

args=(--quiet)
[[ -n $background ]] && args+=(--background "$background")
if ! "$bin_dir/$BIN_NAME" "${args[@]}"; then
  warn "could not generate the theme file yet; it will be created by the first theme change"
fi

# Warnings that only matter for the default blur/image modes.
if [[ ${background:-blur} == blur || ${background:-blur} == image ]]; then
  if ! command -v magick >/dev/null 2>&1 && ! command -v convert >/dev/null 2>&1 \
     && ! command -v ffmpeg >/dev/null 2>&1; then
    warn "neither magick nor ffmpeg found; backgrounds will fall back to a solid colour"
  fi
fi
if ! command -v Telegram >/dev/null 2>&1; then
  if command -v flatpak >/dev/null 2>&1 \
     && flatpak list --app --columns=application 2>/dev/null | grep -qx 'org.telegram.desktop'; then
    warn "Telegram is installed as a Flatpak; it may not be allowed to read the generated file"
  else
    warn "Telegram Desktop was not found on PATH"
  fi
fi

theme_file="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-telegram/Omarchy.tdesktop-palette"

cat <<EOF

Installed. One-time activation in Telegram:

  1. Settings > Chat Settings > Create new theme > Import existing theme
     (or type  loadcolors  while the Settings screen is focused)
  2. Choose:  $theme_file
     In the file picker press Ctrl+L to paste the path, Ctrl+H to show hidden folders.
  3. Click "Keep changes" before the 16 second countdown ends.
  4. Turn Auto-night mode off, or Telegram will replace the theme at night.

After that, every \`omarchy theme set\` updates a running Telegram.
Confirm it: $bin_dir/$BIN_NAME --verify

Background mode: $("$bin_dir/$BIN_NAME" --status | awk '/^background:/ {print $2}')
Check with:      $bin_dir/$BIN_NAME --status
Change with:     $bin_dir/$BIN_NAME --background blur|image|solid|keep
EOF
