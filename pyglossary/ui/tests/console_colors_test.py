"""
Tests for :mod:`pyglossary.ui.console_colors`.

Checks that console foreground colors adapt to light and dark backgrounds.
"""

from __future__ import annotations

import sys
import unittest
from os.path import abspath, dirname, join

_here = abspath(dirname(__file__))
rootDir = abspath(join(_here, "..", "..", ".."))
sys.path.insert(0, rootDir)

from pyglossary.ui import console_colors as cc


class TestIsLightBackground(unittest.TestCase):
	"""Tests for Test Is Light Background."""

	def test_white_is_light(self) -> None:
		self.assertTrue(cc.is_light_background(255, 255, 255))

	def test_black_is_not_light(self) -> None:
		self.assertFalse(cc.is_light_background(0, 0, 0))


class TestConsoleColors(unittest.TestCase):
	"""Tests for Test Console Colors."""

	def test_light_background_uses_black_normal_text(self) -> None:
		colors = cc.console_colors(light_bg=True)
		for level in ("INFO", "DEBUG", "TRACE"):
			self.assertEqual(colors[level], "#000000")

	def test_dark_background_keeps_light_text(self) -> None:
		colors = cc.console_colors(light_bg=False)
		self.assertNotEqual(colors["INFO"], "#000000")
