"""
Tests for Tk theme selection from the ``ui.tk.theme`` config option.

Checks that valid ttk themes are applied and unknown ones warn.
"""

from __future__ import annotations

import sys
import tkinter as tk
import unittest
from os.path import abspath, dirname, join

_here = abspath(dirname(__file__))
rootDir = abspath(join(_here, "..", "..", ".."))
sys.path.insert(0, rootDir)

from pyglossary.ui.ui_tk.utils import apply_theme, getThemeColors


class _FakeStyle:
	def __init__(self, names: tuple[str, ...] = ("default", "clam")) -> None:
		self.names = names
		self.used: str | None = None
		self.fail = False
		self.values: dict[tuple[str, str, tuple[str, ...]], str] = {}

	def theme_names(self) -> tuple[str, ...]:
		return self.names

	def theme_use(self, name: str) -> None:
		if self.fail:
			raise tk.TclError("unknown theme")
		self.used = name

	def lookup(
		self,
		styleName: str,
		option: str,
		state: list[str] | None = None,
	) -> str:
		return self.values.get((styleName, option, tuple(state or ())), "")


class TestApplyTheme(unittest.TestCase):
	"""Tests for Test Apply Theme."""

	def test_empty_keeps_default(self) -> None:
		style = _FakeStyle()
		self.assertIsNone(apply_theme(style, "  "))
		self.assertIsNone(style.used)

	def test_sets_configured_theme(self) -> None:
		style = _FakeStyle()
		self.assertEqual(apply_theme(style, " clam "), "clam")
		self.assertEqual(style.used, "clam")

	def test_unknown_theme_warns(self) -> None:
		style = _FakeStyle()
		style.fail = True
		with self.assertLogs("pyglossary", level="WARNING"):
			self.assertIsNone(apply_theme(style, "missing"))


class TestThemeColors(unittest.TestCase):
	"""Tests for deriving widget colors from a ttk theme."""

	def test_content_and_selection_colors(self) -> None:
		style = _FakeStyle()
		style.values = {
			("TFrame", "background", ()): "#dcdad5",
			("TLabel", "foreground", ()): "#000000",
			("Treeview", "background", ()): "#ffffff",
			("Treeview", "foreground", ()): "#000000",
			("Treeview", "background", ("selected",)): "#4a6984",
			("Treeview", "foreground", ("selected",)): "#ffffff",
		}
		colors = getThemeColors(style)
		self.assertEqual(colors["frameBackground"], "#dcdad5")
		self.assertEqual(colors["contentBackground"], "#ffffff")
		self.assertEqual(colors["selectBackground"], "#4a6984")
		self.assertEqual(colors["selectForeground"], "#ffffff")

	def test_falls_back_to_frame_colors(self) -> None:
		style = _FakeStyle()
		style.values = {
			(".", "background", ()): "#33393b",
			(".", "foreground", ()): "#ffffff",
		}
		colors = getThemeColors(style)
		self.assertEqual(colors["contentBackground"], "#33393b")
		self.assertEqual(colors["contentForeground"], "#ffffff")
		self.assertEqual(colors["selectBackground"], "#33393b")
