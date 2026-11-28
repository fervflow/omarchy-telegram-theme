#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Remove the Omarchy -> Telegram Desktop theme sync.
#
# The generated theme file is kept by default because Telegram still points at
# it; switch to another theme inside Telegram before using --purge.

set -euo pipefail

readonly PROG="uninstall.sh"
readonly BIN_NAME="omarchy-telegram-theme"
readonly HOOK_NAME="50-telegram-theme"

bin_dir="${XDG_BIN_HOME:-$HOME/.local/bin}"
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-telegram"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy-telegram"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-telegram"
cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/omarchy-telegram"
hook_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/hooks/theme-set.d"
theme_file="$state_dir/Omarchy.tdesktop-palette"

purge=0
assume_yes=0

usage() {
  cat <<'EOF'
Usage: ./uninstall.sh [--purge] [--yes]

Options:
  --purge  also remove the generated theme, config and cache
  --yes    do not ask before --purge
  -h, --help

Without --purge the generated theme file and your settings are kept, because
Telegram still references the file. Select another theme in Telegram first.
EOF
}

say() { printf '%s\n' "$*"; }
warn() { printf '%s: %s\n' "$PROG" "$*" >&2; }
die() { warn "$*"; exit 1; }

while (( $# )); do
  case $1 in
    --purge) purge=1; shift ;;
    --yes|-y) assume_yes=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option: $1 (try --help)" ;;
  esac
done

[[ $EUID -ne 0 ]] || die "run this as your user, not with sudo"

rm -f "$hook_dir/$HOOK_NAME"
rm -f "$bin_dir/$BIN_NAME"
rm -rf "$data_dir"

say "Removed the hook, command and palette templates."

if (( purge )); then
  if (( ! assume_yes )); then
    if [[ -t 0 ]]; then
      printf 'Delete %s, settings and cache? [y/N] ' "$theme_file"
      read -r answer
    else
      die "refusing to purge without --yes when stdin is not a terminal"
    fi
    case ${answer:-} in
      y|Y|yes|YES) ;;
      *) say "Kept the generated theme, settings and cache."; exit 0 ;;
    esac
  fi
  rm -f "$theme_file"
  rm -rf "$config_dir" "$cache_dir" "$state_dir"
  say "Purged the generated theme, settings and cache."
else
  say "Kept:"
  say "  $theme_file"
  say "  $config_dir/config.json"
  say "Telegram still uses that file until you pick another theme in its Settings."
fi
