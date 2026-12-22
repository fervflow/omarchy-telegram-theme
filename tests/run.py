#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the Omarchy -> Telegram theme generator.

Run with:  python3 tests/run.py -v
No third-party dependencies, no network, no changes outside temporary dirs.
"""

from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import pty
import select
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "bin" / "omarchy-telegram-theme"

_loader = importlib.machinery.SourceFileLoader("omarchy_telegram_theme", str(MODULE_PATH))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
assert _spec is not None
omtg = importlib.util.module_from_spec(_spec)
sys.modules[_loader.name] = omtg
_loader.exec_module(omtg)


DARK_THEME = """
mode = "dark"
accent = "#89b4fa"
selection = "#45475a"
muted = "#585b70"
background = "#1e1e2e"
dark_background = "#161622"
darker_background = "#101019"
lighter_background = "#313244"
foreground = "#cdd6f4"
red = "#f38ba8"
yellow = "#f9e2af"
orange = "#f6b6ab"
green = "#a6e3a1"
cyan = "#94e2d5"
blue = "#89b4fa"
magenta = "#f5c2e7"
bright_red = "#f38ba8"
bright_green = "#a6e3a1"
bright_yellow = "#f9e2af"
bright_blue = "#89b4fa"
bright_cyan = "#94e2d5"
bright_magenta = "#f5c2e7"
"""

LIGHT_THEME = """
mode = "light"
accent = "#3760bf"
selection = "#c4d2f0"
selection_foreground = "#283457"
muted = "#596583"
background = "#e9ecf5"
dark_background = "#dfe4f0"
darker_background = "#d2d9e9"
lighter_background = "#f7f8fc"
foreground = "#080808"
red = "#ad3459"
yellow = "#80601c"
orange = "#a34d28"
green = "#456a27"
cyan = "#006b7d"
blue = "#3760bf"
magenta = "#7848ab"
bright_red = "#b62e5d"
bright_yellow = "#8a581c"
bright_green = "#39702f"
bright_cyan = "#007187"
bright_blue = "#315fc9"
bright_magenta = "#8546b4"
"""


class Sandbox(unittest.TestCase):
    """Each test gets XDG dirs plus a copy of the vendored palettes."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(prefix="omtg-test-")
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name)
        self._saved_env = {key: os.environ.get(key) for key in (
            "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "OMARCHY_THEME_DIR",
        )}
        for key in ("XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            os.environ[key] = str(self.home / key.lower())
        self.addCleanup(self._restore_env)

        share = self.home / "xdg_data_home" / "omarchy-telegram"
        share.mkdir(parents=True)
        for name in ("base-day.tdesktop-theme", "base-night.tdesktop-theme"):
            (share / name).write_bytes((ROOT / "share" / name).read_bytes())

        self.theme_dir = self.home / "theme"
        self.theme_dir.mkdir()
        self.write_theme(DARK_THEME)

    def _restore_env(self) -> None:
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def write_theme(self, toml: str) -> Path:
        path = self.theme_dir / "colors.toml"
        path.write_text(toml, encoding="utf-8")
        return path

    def build(self, mode: str = "keep") -> dict[str, omtg.Color]:
        theme = omtg.parse_theme_file(self.theme_dir / "colors.toml")
        return omtg.build_theme_colors(
            theme,
            omtg.load_palette_file(ROOT / "share" / "base-day.tdesktop-theme"),
            omtg.load_palette_file(ROOT / "share" / "base-night.tdesktop-theme"),
        )


class PaletteTests(Sandbox):
    def test_render_is_parseable_and_has_no_duplicates(self) -> None:
        theme = omtg.parse_theme_file(self.theme_dir / "colors.toml")
        palette = self.build()
        text = omtg.render_palette(palette, theme, "keep")
        entries = omtg.parse_palette(text, "generated")
        keys = [entry.key for entry in entries]
        self.assertEqual(len(keys), len(set(keys)), "duplicate keys in generated palette")
        self.assertEqual(len(keys), len(palette))
        self.assertIn("windowBg", keys)
        self.assertIn("msgOutBg", keys)

    def test_every_vendored_key_is_emitted(self) -> None:
        palette = self.build()
        expected = set()
        for name in ("base-day.tdesktop-theme", "base-night.tdesktop-theme"):
            for entry in omtg.parse_palette(
                (ROOT / "share" / name).read_text(encoding="utf-8"), name
            ):
                expected.add(entry.key)
        missing = expected - set(palette)
        self.assertFalse(missing, f"keys missing from output: {sorted(missing)[:10]}")

    def test_light_and_dark_use_their_own_background(self) -> None:
        dark = self.build()
        self.assertEqual(str(dark["windowBg"]), "#1e1e2e")
        self.write_theme(LIGHT_THEME)
        light = self.build()
        self.assertEqual(str(light["windowBg"]), "#e9ecf5")
        self.assertEqual(str(light["windowFg"]), "#080808")

    def test_accent_reaches_buttons_and_selection(self) -> None:
        palette = self.build()
        self.assertEqual(str(palette["windowBgActive"]), "#89b4fa")
        self.assertEqual(str(palette["activeButtonBg"]), "#89b4fa")
        self.assertEqual(str(palette["dialogsUnreadBg"]), "#89b4fa")
        self.assertGreaterEqual(
            omtg.contrast(palette["windowFgActive"], palette["windowBgActive"]), 4.5
        )

    def test_bubbles_are_readable_in_both_modes(self) -> None:
        for toml in (DARK_THEME, LIGHT_THEME):
            self.write_theme(toml)
            palette = self.build()
            for label, fg, bg in (
                ("incoming text", "historyTextInFg", "msgInBg"),
                ("outgoing text", "historyTextOutFg", "msgOutBg"),
                ("incoming link", "historyLinkInFg", "msgInBg"),
                ("outgoing link", "historyLinkOutFg", "msgOutBg"),
                ("window", "windowFg", "windowBg"),
                ("button", "activeButtonFg", "activeButtonBg"),
            ):
                with self.subTest(toml=toml.splitlines()[0], pair=label):
                    ratio = omtg.contrast(palette[fg], palette[bg])
                    self.assertGreaterEqual(ratio, 3.0, f"{label}: {ratio:.2f}:1")

    def test_badges_and_metadata_are_readable(self) -> None:
        """Kanagawa-style cream accents used to put white text on a cream badge."""
        theme = omtg.parse_color
        cases = [
            # (mode, background, foreground, accent, muted)
            ("dark", "#1f1f28", "#dcd7ba", "#dcd7ba", "#54546D"),
            ("dark", "#1e1e2e", "#cdd6f4", "#f9e2af", "#585b70"),
            ("light", "#e9ecf5", "#080808", "#1d4ed8", "#596583"),
            ("light", "#faf4ed", "#575279", "#d7827e", "#9893a5"),
        ]
        accents = ("red", "green", "yellow", "orange", "blue", "cyan", "magenta")
        for mode, background, foreground, accent, muted in cases:
            self.write_theme(
                f'mode = "{mode}"\nbackground = "{background}"\nforeground = "{foreground}"\n'
                f'accent = "{accent}"\nmuted = "{muted}"\n'
                + "\n".join(f'{name} = "{accent}"' for name in accents)
            )
            palette = self.build()
            with self.subTest(mode=mode, accent=accent):
                self.assertGreaterEqual(omtg.contrast(palette["sideBarBadgeFg"], palette["sideBarBadgeBg"]), 4.5)
                self.assertGreaterEqual(omtg.contrast(palette["sideBarBadgeFg"], palette["sideBarBadgeBgMuted"]), 4.5)
                self.assertGreaterEqual(omtg.contrast(palette["dialogsUnreadFg"], palette["dialogsUnreadBg"]), 4.5)
                self.assertGreaterEqual(omtg.contrast(palette["dialogsUnreadFg"], palette["dialogsUnreadBgMuted"]), 4.5)
                self.assertGreaterEqual(omtg.contrast(palette["trayCounterFg"], palette["trayCounterBg"]), 4.5)
                # Muted and normal badges must be tellable apart (CIELAB dE).
                self.assertGreaterEqual(
                    omtg.delta_e(palette["sideBarBadgeBg"], palette["sideBarBadgeBgMuted"]), 12.0
                )
                self.assertGreaterEqual(
                    omtg.delta_e(palette["dialogsUnreadBg"], palette["dialogsUnreadBgMuted"]), 12.0
                )
                for fg, bg in (("msgInDateFg", "msgInBg"), ("msgOutDateFg", "msgOutBg")):
                    self.assertGreaterEqual(
                        omtg.contrast(palette[fg], palette[bg]), 3.0,
                        f"{fg} on {bg}",
                    )
                self.assertEqual(omtg._contrast_report(palette), [])

    def test_muted_fill_desaturates_without_dimming(self) -> None:
        accent = omtg.parse_color("#dcd7ba")
        muted = omtg.muted_tone(accent, 0.6)
        self.assertLess(omtg.chroma(muted), omtg.chroma(accent))
        self.assertLess(abs(omtg.lab_lightness(muted) - omtg.lab_lightness(accent)), 3.0)

    def test_readable_prefers_a_small_step_over_black(self) -> None:
        blue = omtg.parse_color("#7e9cd8")
        bubble = omtg.parse_color("#5f5e5a")
        adjusted = omtg.readable(blue, bubble, 3.0)
        self.assertGreaterEqual(omtg.contrast(adjusted, bubble), 3.0)
        self.assertLess(omtg.delta_e(adjusted, blue), omtg.delta_e(omtg.parse_color("#000000"), blue))

    def test_selected_bubbles_stay_readable(self) -> None:
        for toml in (DARK_THEME, LIGHT_THEME):
            self.write_theme(toml)
            palette = self.build()
            for label, fg, bg in (
                ("selected in", "historyTextInFgSelected", "msgInBgSelected"),
                ("selected out", "historyTextOutFgSelected", "msgOutBgSelected"),
            ):
                ratio = omtg.contrast(palette[fg], palette[bg])
                self.assertGreaterEqual(ratio, 3.0, f"{label}: {ratio:.2f}:1")

    def test_alpha_is_preserved_for_overlays(self) -> None:
        palette = self.build()
        self.assertLess(palette["msgServiceBg"].a, 255)
        self.assertLess(palette["scrollBarBg"].a, 255)
        self.assertEqual(palette["msgInShadow"].a, 0)

    def test_main_menu_is_a_surface_not_the_accent(self) -> None:
        """Telegram's #17212b is a blue-grey surface, not a colour.

        HSL saturation classified it as chromatic and turned the whole main
        menu drawer accent-blue in dark themes.
        """
        for toml in (DARK_THEME, LIGHT_THEME):
            self.write_theme(toml)
            theme = omtg.parse_theme_file(self.theme_dir / "colors.toml")
            palette = self.build()
            with self.subTest(toml=toml.splitlines()[1]):
                self.assertEqual(palette["mainMenuBg"], theme.background)
                self.assertLess(
                    omtg.contrast(palette["mainMenuCoverBg"], theme.background), 3.0,
                    "cover should stay close to the background",
                )
                self.assertNotEqual(palette["mainMenuBg"], theme.accent)

    def test_telegram_navy_is_neutral_but_blue_is_not(self) -> None:
        navy = omtg.parse_color("#17212b")
        hover = omtg.parse_color("#232e3c")
        telegram_blue = omtg.parse_color("#276899")
        tokyo_muted = omtg.parse_color("#596583")
        self.assertTrue(omtg._is_neutral(navy))
        self.assertTrue(omtg._is_neutral(hover))
        self.assertTrue(omtg._is_neutral(tokyo_muted))
        self.assertFalse(omtg._is_neutral(telegram_blue))

    def test_missing_required_key_is_rejected(self) -> None:
        self.write_theme('mode = "dark"\nbackground = "#000000"\n')
        with self.assertRaises(omtg.ThemeError):
            omtg.parse_theme_file(self.theme_dir / "colors.toml")

    def test_bad_colour_is_rejected(self) -> None:
        self.write_theme(DARK_THEME.replace('accent = "#89b4fa"', 'accent = "blue"'))
        with self.assertRaises(omtg.ThemeError):
            omtg.parse_theme_file(self.theme_dir / "colors.toml")


class FileTests(Sandbox):
    def test_generate_is_idempotent(self) -> None:
        destination, first = omtg.generate(
            self.theme_dir / "colors.toml", background_mode="keep"
        )
        self.assertTrue(first)
        content = destination.read_bytes()
        destination, second = omtg.generate(
            self.theme_dir / "colors.toml", background_mode="keep"
        )
        self.assertFalse(second)
        self.assertEqual(content, destination.read_bytes())

    def test_generate_preserves_inode(self) -> None:
        """Telegram's watcher is per-inode; theme updates must not rename."""
        destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="keep")
        inode = destination.stat().st_ino
        self.write_theme(LIGHT_THEME)
        destination, changed = omtg.generate(
            self.theme_dir / "colors.toml", background_mode="keep"
        )
        self.assertTrue(changed)
        self.assertEqual(destination.stat().st_ino, inode)
        self.assertIn("Theme: theme (light)", destination.read_text(encoding="utf-8"))

    def test_refresh_touches_unchanged_file(self) -> None:
        destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="keep")
        before = destination.stat().st_mtime_ns
        _, changed = omtg.generate(
            self.theme_dir / "colors.toml", background_mode="keep", refresh=True
        )
        self.assertTrue(changed)
        self.assertGreater(destination.stat().st_mtime_ns, before)

    def test_keep_mode_is_a_bare_palette(self) -> None:
        destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="keep")
        data = destination.read_bytes()
        self.assertFalse(data.startswith(b"PK\x03\x04"))
        omtg.parse_palette(data.decode("utf-8"), "generated")

    def test_zip_modes_contain_palette_and_background(self) -> None:
        # No wallpaper is configured in the sandbox, so image modes fall back
        # to a solid PNG; either way there must be exactly one background.
        for mode in ("solid", "blur", "image"):
            with self.subTest(mode=mode):
                destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode=mode)
                with zipfile.ZipFile(io.BytesIO(destination.read_bytes())) as archive:
                    names = archive.namelist()
                    self.assertEqual(len(names), 2, names)
                    self.assertIn("colors.tdesktop-theme", names)
                    backgrounds = [name for name in names if name.startswith("background.")]
                    self.assertEqual(len(backgrounds), 1, names)
                    scheme = archive.read("colors.tdesktop-theme").decode("utf-8")
                    self.assertIn("windowBg:", scheme)

    def test_generated_zip_is_deterministic(self) -> None:
        first = (ROOT / "bin" / "omarchy-telegram-theme").read_bytes()
        self.assertTrue(first)
        first_destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="solid")
        first_bytes = first_destination.read_bytes()
        first_destination.unlink()
        omtg.cache_dir().mkdir(parents=True, exist_ok=True)
        second_destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="solid")
        self.assertEqual(first_bytes, second_destination.read_bytes())

    def test_solid_png_pixels(self) -> None:
        png = omtg.solid_png(omtg.Color(0x1E, 0x1E, 0x2E))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        length, kind = struct.unpack(">I4s", png[8:16])
        self.assertEqual(kind, b"IHDR")
        width, height, depth, color_type = struct.unpack(">IIBB", png[16:26])
        self.assertEqual((width, height, depth, color_type), (omtg.SOLID_SIZE, omtg.SOLID_SIZE, 8, 2))
        # Locate IDAT, inflate and check the first pixel.
        offset = 8
        idat = b""
        while offset < len(png):
            chunk_length = struct.unpack(">I", png[offset : offset + 4])[0]
            chunk_kind = png[offset + 4 : offset + 8]
            chunk = png[offset + 8 : offset + 8 + chunk_length]
            if chunk_kind == b"IDAT":
                idat += chunk
            offset += 12 + chunk_length
        raw = zlib.decompress(idat)
        self.assertEqual(raw[:4], bytes([0, 0x1E, 0x1E, 0x2E]))

    def test_missing_wallpaper_falls_back_to_solid(self) -> None:
        os.environ["OMARCHY_BACKGROUND"] = str(self.home / "does-not-exist.png")
        with contextlib.redirect_stderr(io.StringIO()):
            destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="blur")
        with zipfile.ZipFile(io.BytesIO(destination.read_bytes())) as archive:
            self.assertIn("background.png", archive.namelist())

    def test_missing_renderer_falls_back_to_solid(self) -> None:
        wallpaper = self.home / "wall.png"
        wallpaper.write_bytes(b"\x89PNG\r\n\x1a\n")  # never actually decoded
        os.environ["OMARCHY_BACKGROUND"] = str(wallpaper)
        original = omtg._first_tool
        omtg._first_tool = lambda candidates: None  # type: ignore[assignment]
        self.addCleanup(setattr, omtg, "_first_tool", original)
        with contextlib.redirect_stderr(io.StringIO()):
            destination, _ = omtg.generate(self.theme_dir / "colors.toml", background_mode="blur")
        with zipfile.ZipFile(io.BytesIO(destination.read_bytes())) as archive:
            self.assertIn("background.png", archive.namelist())


class ConfigTests(Sandbox):
    def test_default_config(self) -> None:
        config = omtg.load_config(omtg.config_path())
        self.assertEqual(config["background"], omtg.DEFAULT_BACKGROUND_MODE)

    def test_unknown_keys_survive_roundtrip(self) -> None:
        path = omtg.config_path()
        omtg.save_config(path, {"background": "solid", "future": {"accent": "#fff"}})
        config = omtg.load_config(path)
        self.assertEqual(config["background"], "solid")
        self.assertEqual(config["future"], {"accent": "#fff"})

    def test_invalid_mode_is_rejected(self) -> None:
        path = omtg.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"background": "plaid"}))
        with self.assertRaises(omtg.ThemeError):
            omtg.load_config(path)

    def test_installer_defaults_match_generator(self) -> None:
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn(omtg.DEFAULT_BACKGROUND_MODE, installer)


class ColourTests(unittest.TestCase):
    def test_parse_short_and_alpha(self) -> None:
        self.assertEqual(str(omtg.parse_color("#abc")), "#aabbcc")
        self.assertEqual(str(omtg.parse_color("#aabbccdd")), "#aabbccdd")
        self.assertEqual(omtg.parse_color("#aabbcc").a, 255)

    def test_contrast(self) -> None:
        black = omtg.parse_color("#000000")
        white = omtg.parse_color("#ffffff")
        self.assertAlmostEqual(omtg.contrast(black, white), 21.0, places=1)

    def test_readable_never_loses_contrast(self) -> None:
        background = omtg.parse_color("#1e1e2e")
        for value in ("#2a2a3a", "#89b4fa", "#1e1e2e"):
            foreground = omtg.parse_color(value)
            adjusted = omtg.readable(foreground, background, 4.5)
            self.assertGreaterEqual(omtg.contrast(adjusted, background), 4.5)

    def test_overlay_keeps_alpha(self) -> None:
        overlay = omtg.parse_color("#ffffff33")
        background = omtg.parse_color("#000000")
        composited = omtg.over(overlay, background)
        self.assertLess(composited.r, 0x60)


FAKE_GUM = r"""#!/usr/bin/env bash
set -euo pipefail
cmd=${1:-}
shift || true
case $cmd in
  choose)
    header=""
    while (( $# )); do
      case $1 in
        --header) header=$2; shift 2 ;;
        --selected|--height) shift 2 ;;
        *) shift ;;
      esac
    done
    case $header in
      "What would you like to do?") printf '%s\n' "${FAKE_MENU:?}" ;;
      "Chat background") printf '%s\n' "${FAKE_BACKGROUND:?}" ;;
      "Automatic theme sync") printf '%s\n' "${FAKE_HOOK:?}" ;;
      *) exit 1 ;;
    esac
    ;;
  confirm)
    exit "${FAKE_CONFIRM:-0}"
    ;;
  *) exit 1 ;;
esac
"""


class InstallerTests(unittest.TestCase):
    """install.sh runs end-to-end against a sandbox HOME."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(prefix="omtg-installer-")
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name)
        self.theme_dir = self.home / "theme"
        self.theme_dir.mkdir()
        (self.theme_dir / "colors.toml").write_text(DARK_THEME, encoding="utf-8")
        self.env = os.environ.copy()
        self.env.update(
            {
                "HOME": str(self.home),
                "XDG_BIN_HOME": str(self.home / "bin"),
                "XDG_DATA_HOME": str(self.home / "data"),
                "XDG_STATE_HOME": str(self.home / "state"),
                "XDG_CONFIG_HOME": str(self.home / "config"),
                "XDG_CACHE_HOME": str(self.home / "cache"),
                "OMARCHY_THEME_DIR": str(self.theme_dir),
                "OMARCHY_BACKGROUND": str(self.home / "no-such-wallpaper"),
            }
        )
        self.bin_path = self.home / "bin" / "omarchy-telegram-theme"
        self.data_dir = self.home / "data" / "omarchy-telegram"
        self.config_file = self.home / "config" / "omarchy-telegram" / "config.json"
        self.theme_file = self.home / "state" / "omarchy-telegram" / "Omarchy.tdesktop-palette"
        self.hook_file = (
            self.home / ".config" / "omarchy" / "hooks" / "theme-set.d" / "50-telegram-theme"
        )

    def install(self, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        merged = self.env.copy()
        if env:
            merged.update(env)
        return subprocess.run(
            [str(ROOT / "install.sh"), *args],
            cwd=self.home,
            env=merged,
            input="",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120,
            check=False,
        )

    def uninstall(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(ROOT / "uninstall.sh"), *args],
            cwd=self.home,
            env=self.env,
            input="",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
            check=False,
        )

    def snapshot(self, *paths: Path) -> dict[Path, tuple[int, int, bytes]]:
        return {
            path: (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
            for path in paths
        }

    def run_install_tty(self, env: dict[str, str]) -> tuple[int, str]:
        """Run the interactive installer against a pseudo-terminal + fake gum."""
        fake_bin = self.home / "fakebin"
        fake_bin.mkdir(exist_ok=True)
        gum = fake_bin / "gum"
        gum.write_text(FAKE_GUM, encoding="utf-8")
        gum.chmod(0o755)
        merged = self.env.copy()
        merged["PATH"] = f"{fake_bin}:{merged['PATH']}"
        merged.update(env)
        master, slave = pty.openpty()
        process = subprocess.Popen(
            [str(ROOT / "install.sh")],
            cwd=self.home,
            env=merged,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            close_fds=True,
        )
        os.close(slave)
        output = bytearray()
        deadline = time.monotonic() + 120
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    process.kill()
                    self.fail("interactive installer timed out")
                ready, _, _ = select.select([master], [], [], min(remaining, 0.2))
                if ready:
                    try:
                        chunk = os.read(master, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    output.extend(chunk)
                elif process.poll() is not None:
                    break
            returncode = process.wait(timeout=10)
        finally:
            os.close(master)
            if process.poll() is None:
                process.kill()
                process.wait()
        return returncode, output.decode("utf-8", "replace")

    def test_install_with_flags_is_idempotent(self) -> None:
        first = self.install("--background", "solid", "--no-hook")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(self.bin_path.is_file())
        self.assertTrue((self.data_dir / "base-day.tdesktop-theme").is_file())
        self.assertTrue((self.data_dir / "base-night.tdesktop-theme").is_file())
        self.assertEqual(
            json.loads(self.config_file.read_text(encoding="utf-8")),
            {"background": "solid"},
        )
        self.assertTrue(self.theme_file.read_bytes().startswith(b"PK\x03\x04"))
        self.assertFalse(self.hook_file.exists())

        tracked = (
            self.bin_path,
            self.data_dir / "base-day.tdesktop-theme",
            self.data_dir / "base-night.tdesktop-theme",
            self.config_file,
            self.theme_file,
        )
        before = self.snapshot(*tracked)
        second = self.install("--background", "solid", "--no-hook")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.snapshot(*tracked), before)
        self.assertIn("unchanged", second.stdout)

    def test_hook_install_reinstall_and_removal(self) -> None:
        first = self.install("--background", "keep", "--hook")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(self.hook_file.is_file())
        self.assertEqual(self.hook_file.stat().st_mode & 0o777, 0o755)
        other_hook = self.hook_file.parent / "other-hook"
        other_hook.write_text("keep me\n", encoding="utf-8")
        before = self.snapshot(self.hook_file)

        second = self.install("--background", "keep", "--hook")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.snapshot(self.hook_file), before)

        removed = self.install("--background", "keep", "--no-hook")
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertFalse(self.hook_file.exists())
        self.assertTrue(other_hook.exists())
        self.assertTrue(self.bin_path.is_file())

    def test_reconfigure_preserves_unrelated_config(self) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text(
            json.dumps({"background": "blur", "future": {"accent": "#fff"}}),
            encoding="utf-8",
        )
        result = self.install("--background", "image", "--no-hook")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(self.config_file.read_text(encoding="utf-8")),
            {"background": "image", "future": {"accent": "#fff"}},
        )

    def test_yes_uses_defaults_on_fresh_install(self) -> None:
        result = self.install("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(self.config_file.read_text(encoding="utf-8"))["background"],
            "blur",
        )
        self.assertTrue(self.hook_file.is_file())

    def test_help_and_invalid_options(self) -> None:
        help_result = self.install("--help")
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("--background", help_result.stdout)
        bad = self.install("--background", "plaid")
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(self.bin_path.exists())

    def test_uninstall_keeps_then_purges(self) -> None:
        self.assertEqual(self.install("--background", "solid", "--hook").returncode, 0)
        kept = self.uninstall()
        self.assertEqual(kept.returncode, 0, kept.stderr)
        self.assertFalse(self.bin_path.exists())
        self.assertFalse(self.hook_file.exists())
        self.assertTrue(self.theme_file.exists())
        self.assertTrue(self.config_file.exists())

        self.assertEqual(self.install("--background", "solid", "--hook").returncode, 0)
        cache_file = self.home / "cache" / "omarchy-telegram" / "cached.jpg"
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_bytes(b"cache")
        purged = self.uninstall("--purge", "--yes")
        self.assertEqual(purged.returncode, 0, purged.stderr)
        self.assertFalse(self.theme_file.exists())
        self.assertFalse(self.config_file.exists())
        self.assertFalse(cache_file.exists())

    def test_tui_reconfigures_with_current_choices(self) -> None:
        self.assertEqual(self.install("--background", "keep", "--no-hook").returncode, 0)
        returncode, output = self.run_install_tty(
            {
                "FAKE_MENU": "Reconfigure / update",
                "FAKE_BACKGROUND": "solid — Solid theme background colour",
                "FAKE_HOOK": "yes — Update Telegram automatically on every omarchy theme set",
                "FAKE_CONFIRM": "0",
            }
        )
        self.assertEqual(returncode, 0, output)
        self.assertEqual(
            json.loads(self.config_file.read_text(encoding="utf-8"))["background"],
            "solid",
        )
        self.assertTrue(self.hook_file.is_file())

    def test_tui_main_menu_uninstall(self) -> None:
        self.assertEqual(self.install("--background", "solid", "--hook").returncode, 0)
        returncode, output = self.run_install_tty(
            {
                "FAKE_MENU": "Uninstall",
                "FAKE_CONFIRM": "1",
            }
        )
        self.assertEqual(returncode, 0, output)
        self.assertFalse(self.bin_path.exists())
        self.assertFalse(self.hook_file.exists())
        self.assertTrue(self.theme_file.exists())

    def test_tui_main_menu_uninstall_purge(self) -> None:
        self.assertEqual(self.install("--background", "solid", "--hook").returncode, 0)
        returncode, output = self.run_install_tty(
            {
                "FAKE_MENU": "Uninstall",
                "FAKE_CONFIRM": "0",
            }
        )
        self.assertEqual(returncode, 0, output)
        self.assertFalse(self.bin_path.exists())
        self.assertFalse(self.theme_file.exists())
        self.assertFalse(self.config_file.exists())

    def test_shell_scripts_parse(self) -> None:
        for relative in ("install.sh", "uninstall.sh", "hooks/theme-set.d/50-telegram-theme"):
            result = subprocess.run(
                ["bash", "-n", str(ROOT / relative)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, f"{relative}: {result.stderr}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
