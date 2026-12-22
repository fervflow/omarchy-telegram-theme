#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Install, reconfigure or remove the Omarchy -> Telegram Desktop theme sync.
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
config_file="$config_dir/config.json"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-telegram"
theme_file="$state_dir/Omarchy.tdesktop-palette"
# Omarchy's hook runner and `omarchy hook install` use $HOME/.config directly.
hook_dir="$HOME/.config/omarchy/hooks/theme-set.d"
hook_file="$hook_dir/$HOOK_NAME"

background=""
background_set=0
hook_choice=""
hook_set=0
assume_yes=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Installs the generator, palette templates and theme-set hook. On a terminal
with no options it opens a menu to install/reconfigure or uninstall. Re-running
keeps your current choices preselected and only applies what changed.

Options:
  --background MODE  blur (default), image, solid or keep
  --hook             install or keep the theme-set hook (default)
  --no-hook          remove our theme-set hook if installed
  --yes, -y          do not prompt; apply flags and current/default choices
  -h, --help         show this help

After installing, import the generated theme in Telegram once:
  Settings > Chat Settings > Create new theme > Import existing theme
or focus Settings and type:  loadcolors
EOF
}

say() { printf '%s\n' "$*"; }
warn() { printf '%s: %s\n' "$PROG" "$*" >&2; }
die() { warn "$*"; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

while (( $# )); do
  case $1 in
    --background)
      (( $# >= 2 )) || die "--background needs a value"
      background=$2
      background_set=1
      shift 2
      ;;
    --background=*)
      background=${1#*=}
      background_set=1
      shift
      ;;
    --hook)
      hook_choice=yes
      hook_set=1
      shift
      ;;
    --no-hook)
      hook_choice=no
      hook_set=1
      shift
      ;;
    --yes|-y)
      assume_yes=1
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

if (( background_set )); then
  case $background in
    blur|image|solid|keep) ;;
    *) die "--background must be blur, image, solid or keep" ;;
  esac
fi

[[ $EUID -ne 0 ]] || die "run this as your user, not with sudo"

command -v python3 >/dev/null 2>&1 || die "python3 is required"
python3 - <<'EOF' || die "Python 3.11 or newer is required (for tomllib)"
import sys
sys.exit(0 if sys.version_info >= (3, 11) else 1)
EOF

current_background() {
  local mode="blur"
  if [[ -f $config_file ]]; then
    mode=$(python3 - "$config_file" 2>/dev/null <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        data = json.load(handle)
except (OSError, ValueError):
    data = {}
mode = data.get("background", "blur") if isinstance(data, dict) else "blur"
print(mode if mode in ("blur", "image", "solid", "keep") else "blur")
PY
)
  fi
  case $mode in
    blur|image|solid|keep) printf '%s\n' "$mode" ;;
    *) printf 'blur\n' ;;
  esac
}

installed=0
if [[ -e $bin_dir/$BIN_NAME || -e $hook_file ]]; then
  installed=1
fi

hook_present=0
[[ -f $hook_file ]] && hook_present=1

# Fresh installs default to the hook; re-runs keep whether it is installed.
default_hook_choice="yes"
if (( installed && ! hook_present )); then
  default_hook_choice="no"
fi

export GUM_CHOOSE_SHOW_HELP=false GUM_CONFIRM_SHOW_HELP=false

print_header() {
  say "Omarchy → Telegram theme"
  if (( installed )); then
    local hook_state="hook not installed"
    (( hook_present )) && hook_state="hook installed"
    say "Installed: background $(current_background), $hook_state"
  elif [[ -f $config_file ]]; then
    say "Not installed (existing settings will be kept)"
  else
    say "Not installed yet"
  fi
  say
}

choose_main_menu() {
  local configure_label="Install / reconfigure"
  (( installed )) && configure_label="Reconfigure / update"
  local -a options=("$configure_label" "Uninstall" "Exit")
  local choice
  if have gum; then
    choice=$(gum choose --height 6 --header "What would you like to do?" \
      --selected "$configure_label" "${options[@]}") || return $?
    case $choice in
      "$configure_label") menu_choice=configure ;;
      Uninstall) menu_choice=uninstall ;;
      Exit) menu_choice=exit ;;
      *) return 1 ;;
    esac
  else
    local PS3="Choose 1-3: "
    select choice in "${options[@]}"; do
      if [[ -n ${choice:-} ]]; then
        case $choice in
          "$configure_label") menu_choice=configure ;;
          Uninstall) menu_choice=uninstall ;;
          Exit) menu_choice=exit ;;
        esac
        return 0
      fi
      say "Enter 1-3."
    done
    return 130
  fi
}

choose_background_gum() {
  local current=$1 selected choice
  local -a options=(
    "blur — Blurred Omarchy wallpaper (recommended)"
    "image — Sharp Omarchy wallpaper"
    "solid — Solid theme background colour"
    "keep — Keep Telegram's current wallpaper"
  )
  case $current in
    blur) selected=${options[0]} ;;
    image) selected=${options[1]} ;;
    solid) selected=${options[2]} ;;
    keep) selected=${options[3]} ;;
  esac
  choice=$(gum choose --height 8 --header "Chat background" \
    --selected "$selected" "${options[@]}") || return $?
  selected_background=${choice%% *}
  case $selected_background in
    blur|image|solid|keep) return 0 ;;
    *) return 1 ;;
  esac
}

choose_background_plain() {
  local current=$1 choice index
  local -a modes=(blur image solid keep)
  local -a labels=(
    "blurred Omarchy wallpaper (recommended)"
    "sharp Omarchy wallpaper"
    "solid theme background colour"
    "keep Telegram's current wallpaper"
  )
  say "Chat background:"
  for index in "${!modes[@]}"; do
    if [[ ${modes[index]} == "$current" ]]; then
      say "  $((index + 1))) ${modes[index]} — ${labels[index]} (current)"
    else
      say "  $((index + 1))) ${modes[index]} — ${labels[index]}"
    fi
  done
  while true; do
    printf 'Choose 1-4 [Enter keeps %s]: ' "$current"
    if ! IFS= read -r choice; then say; return 130; fi
    if [[ -z $choice ]]; then
      selected_background=$current
      return 0
    fi
    case $choice in
      1) selected_background=blur; return 0 ;;
      2) selected_background=image; return 0 ;;
      3) selected_background=solid; return 0 ;;
      4) selected_background=keep; return 0 ;;
      *) say "Enter 1-4." ;;
    esac
  done
}

choose_hook_gum() {
  local current=$1 selected choice
  local yes="yes — Update Telegram automatically on every omarchy theme set"
  local no="no — Update only when I run omarchy-telegram-theme"
  if [[ $current == yes ]]; then selected=$yes; else selected=$no; fi
  choice=$(gum choose --height 4 --header "Automatic theme sync" \
    --selected "$selected" "$yes" "$no") || return $?
  selected_hook=${choice%% *}
  [[ $selected_hook == yes || $selected_hook == no ]] || return 1
}

choose_hook_plain() {
  local current=$1 answer prompt
  if [[ $current == yes ]]; then prompt="Y/n"; else prompt="y/N"; fi
  while true; do
    printf 'Automatic sync hook? [%s] ' "$prompt"
    if ! IFS= read -r answer; then say; return 130; fi
    if [[ -z $answer ]]; then answer=$current; fi
    case ${answer,,} in
      y|yes) selected_hook=yes; return 0 ;;
      n|no) selected_hook=no; return 0 ;;
      *) say "Enter y or n." ;;
    esac
  done
}

confirm_choice() {
  local prompt=$1 default=$2
  local status=0 answer suffix
  if have gum; then
    if [[ $default == yes ]]; then
      gum confirm --default=true "$prompt" || status=$?
    else
      gum confirm --default=false "$prompt" || status=$?
    fi
    return "$status"
  fi
  if [[ $default == yes ]]; then suffix="Y/n"; else suffix="y/N"; fi
  while true; do
    printf '%s [%s] ' "$prompt" "$suffix"
    if ! IFS= read -r answer; then say; return 130; fi
    if [[ -z $answer ]]; then
      [[ $default == yes ]] && return 0
      return 1
    fi
    case ${answer,,} in
      y|yes) return 0 ;;
      n|no) return 1 ;;
      *) say "Enter y or n." ;;
    esac
  done
}

install_file() {
  local src=$1 dest=$2 mode=$3 label=$4 verb
  if [[ -f $dest ]] && cmp -s "$src" "$dest" && [[ $(stat -c '%a' "$dest") == "$mode" ]]; then
    say "  unchanged  $label: $dest"
    return 0
  fi
  if [[ -e $dest ]]; then verb="updated"; else verb="installed"; fi
  install -Dm"$mode" "$src" "$dest"
  say "  $verb  $label: $dest"
}

install_hook() {
  local src="$here/hooks/theme-set.d/$HOOK_NAME" verb
  [[ -f $src ]] || die "missing hook source: $src"
  if [[ -f $hook_file ]] && cmp -s "$src" "$hook_file" \
     && [[ $(stat -c '%a' "$hook_file") == 755 ]]; then
    say "  unchanged  hook: $hook_file"
    return 0
  fi
  if [[ -e $hook_file ]]; then verb="updated"; else verb="installed"; fi
  if have omarchy && omarchy hook install theme-set "$src" >/dev/null 2>&1; then
    :
  else
    install -Dm755 "$src" "$hook_file"
  fi
  say "  $verb  hook: $hook_file"
}

remove_hook() {
  if [[ -e $hook_file ]]; then
    rm -f "$hook_file"
    say "  removed    hook: $hook_file"
  else
    say "  unchanged  hook (not installed): $hook_file"
  fi
}

apply_install() {
  local mode=$1 hook=$2 generation_failed=0 verify_output status
  say
  say "Applying:"
  install -d "$bin_dir" "$data_dir" "$config_dir"
  install_file "$here/bin/$BIN_NAME" "$bin_dir/$BIN_NAME" 755 "command"
  install_file "$here/share/base-day.tdesktop-theme" \
    "$data_dir/base-day.tdesktop-theme" 644 "day palette"
  install_file "$here/share/base-night.tdesktop-theme" \
    "$data_dir/base-night.tdesktop-theme" 644 "night palette"
  if [[ $hook == yes ]]; then
    install_hook
  else
    remove_hook
  fi
  if ! "$bin_dir/$BIN_NAME" --background "$mode"; then
    warn "could not generate the theme file yet; it will be created by the first theme change"
    generation_failed=1
  fi
  say
  say "Settings: background $mode, hook $hook"
  if (( generation_failed )); then
    say "Theme file was not generated; fix the active Omarchy theme and run this installer again."
    return 0
  fi
  if verify_output=$("$bin_dir/$BIN_NAME" --verify 2>&1); then
    say "$verify_output"
  else
    say "Next, import the theme once in Telegram (skip if already done):"
    say "  1. Focus Settings and type  loadcolors"
    say "     (or Chat Settings > Create new theme > Import existing theme)"
    say "  2. Choose: $theme_file"
    say "  3. Click \"Keep changes\", then turn Auto-night mode off."
    say "Then verify while Telegram is running: $bin_dir/$BIN_NAME --verify"
  fi
  say "Manage:  re-run this installer to reconfigure or uninstall"
  say "Status:  $bin_dir/$BIN_NAME --status"
}

run_uninstall_menu() {
  [[ -f $here/uninstall.sh ]] || die "missing $here/uninstall.sh"
  local status=0 purge=0
  confirm_choice "Also delete the generated theme, settings and cache?" no || status=$?
  if (( status == 130 )); then
    say "Cancelled; nothing changed."
    return 130
  fi
  if (( status == 0 )); then purge=1; fi
  say
  if (( purge )); then
    say "Note: choose another theme inside Telegram first, or Telegram keeps pointing at the removed file."
    "$here/uninstall.sh" --purge --yes
  else
    "$here/uninstall.sh"
  fi
}

interactive=0
if (( ! assume_yes && ! background_set && ! hook_set )) && [[ -t 0 && -t 1 ]]; then
  interactive=1
fi

if (( interactive )); then
  print_header
  choose_main_menu || { say "Cancelled."; exit 0; }
  case $menu_choice in
    exit)
      say "Bye."
      exit 0
      ;;
    uninstall)
      status=0
      run_uninstall_menu || status=$?
      exit "$status"
      ;;
  esac

  current_mode=$(current_background)
  selected_background=$current_mode
  selected_hook=$default_hook_choice
  say
  if have gum; then
    choose_background_gum "$current_mode" || { say "Cancelled; nothing changed."; exit 130; }
    say
    choose_hook_gum "$default_hook_choice" || { say "Cancelled; nothing changed."; exit 130; }
  else
    choose_background_plain "$current_mode" || { say "Cancelled; nothing changed."; exit 130; }
    say
    choose_hook_plain "$default_hook_choice" || { say "Cancelled; nothing changed."; exit 130; }
  fi
  say
  say "Summary:"
  say "  Background: $selected_background"
  if [[ $selected_hook == yes ]]; then
    say "  Hook:       install / keep the theme-set hook"
  elif (( hook_present )); then
    say "  Hook:       remove the theme-set hook"
  else
    say "  Hook:       do not install"
  fi
  status=0
  confirm_choice "Apply these changes?" no || status=$?
  if (( status == 130 )); then
    say "Cancelled; nothing changed."
    exit 130
  elif (( status != 0 )); then
    say "Cancelled; nothing changed."
    exit 0
  fi
else
  selected_background=$background
  [[ -n $selected_background ]] || selected_background=$(current_background)
  selected_hook=$hook_choice
  [[ -n $selected_hook ]] || selected_hook=$default_hook_choice
fi

apply_install "$selected_background" "$selected_hook"
