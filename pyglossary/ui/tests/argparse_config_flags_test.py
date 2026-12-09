"""
Tests for CLI config flags derived from ``configDefDict``.

Verifies that options such as ``--log-time`` are registered and applied to the
UI configuration object.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import sys
import unittest
from os.path import abspath, dirname, join
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock, patch

if TYPE_CHECKING:
	from pyglossary.stubs.config_types import ConfigType

_here = abspath(dirname(__file__))
rootDir = abspath(join(_here, "..", "..", ".."))
sys.path.insert(0, rootDir)

from pyglossary.ui.argparse_main import configFromArgs, defineFlags

__all__ = [
	"TestBoolConfigFlags",
	"TestConfigFlagConflicts",
	"TestConfigFromArgs",
	"TestDefaultUIType",
	"TestStrConfigFlags",
]

# config key, positive flag, negative flag
BOOL_PAIR_FLAGS: list[tuple[str, str, str]] = [
	("log_time", "--log-time", "--no-log-time"),
	("resources", "--resources", "--no-resources"),
	("cleanup", "--cleanup", "--no-cleanup"),
	("lower", "--lower", "--no-lower"),
	("utf8_check", "--utf8-check", "--no-utf8-check"),
]

# config key, flag (store_true only)
BOOL_STORE_TRUE_FLAGS: list[tuple[str, str]] = [
	("save_info_json", "--info"),
	("rtl", "--rtl"),
	("remove_html_all", "--remove-html-all"),
	("extract_inline_html_images", "--extract-inline-html-images"),
	("normalize_html", "--normalize-html"),
	("prevent_duplicate_terms", "--prevent-duplicate-terms"),
	("trim_arabic_diacritics", "--trim-arabic-diacritics"),
	("unescape_term_links", "--unescape-term-links"),
]

# config key, flag, sample value
STR_FLAGS: list[tuple[str, str, str]] = [
	("remove_html", "--remove-html", "b,i"),
	("skip_term_regex", "--skip-term-regex", "foo.*"),
]


def _make_parser(config: dict[str, Any] | None = None) -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(add_help=False)
	defineFlags(parser, cast("ConfigType", config or {}))
	return parser


class TestBoolConfigFlags(unittest.TestCase):
	parser: argparse.ArgumentParser

	"""Bool config options with ``--flag`` / ``--no-flag`` or ``--flag`` only."""

	@classmethod
	def setUpClass(cls) -> None:
		cls.parser = _make_parser()

	def test_bool_pair_flags_set_namespace_and_config(self) -> None:
		log = Mock()
		for key, flag, no_flag in BOOL_PAIR_FLAGS:
			with self.subTest(key=key, flag=flag, value=True):
				args = self.parser.parse_args([flag])
				self.assertTrue(getattr(args, key))
				self.assertEqual(configFromArgs(args, log), {key: True})
			with self.subTest(key=key, flag=no_flag, value=False):
				args = self.parser.parse_args([no_flag])
				self.assertFalse(getattr(args, key))
				self.assertEqual(configFromArgs(args, log), {key: False})

	def test_bool_store_true_flags(self) -> None:
		log = Mock()
		for key, flag in BOOL_STORE_TRUE_FLAGS:
			with self.subTest(key=key, flag=flag):
				args = self.parser.parse_args([flag])
				self.assertTrue(getattr(args, key))
				self.assertEqual(configFromArgs(args, log), {key: True})
			with self.subTest(key=key, omitted=True):
				args = self.parser.parse_args([])
				self.assertIsNone(getattr(args, key, None))
				self.assertNotIn(key, configFromArgs(args, log))


class TestStrConfigFlags(unittest.TestCase):
	parser: argparse.ArgumentParser

	"""Tests for Test Str Config Flags."""

	@classmethod
	def setUpClass(cls) -> None:
		cls.parser = _make_parser()

	def test_str_flags_accept_values(self) -> None:
		log = Mock()
		for key, flag, value in STR_FLAGS:
			with self.subTest(key=key, flag=flag):
				args = self.parser.parse_args([flag, value])
				self.assertEqual(getattr(args, key), value)
				self.assertEqual(configFromArgs(args, log), {key: value})


class TestConfigFlagConflicts(unittest.TestCase):
	parser: argparse.ArgumentParser

	"""Tests for Test Config Flag Conflicts."""

	@classmethod
	def setUpClass(cls) -> None:
		cls.parser = _make_parser()

	def test_conflicting_bool_pair_exits(self) -> None:
		with contextlib.redirect_stderr(io.StringIO()):
			with self.assertRaises(SystemExit):
				self.parser.parse_args(["--log-time", "--no-log-time"])

	def test_duplicate_positive_bool_pair_exits(self) -> None:
		with contextlib.redirect_stderr(io.StringIO()):
			with self.assertRaises(SystemExit):
				self.parser.parse_args(["--log-time", "--log-time"])


class TestDefaultUIType(unittest.TestCase):
	"""Tests for the ``--ui`` default from ``PYGLOSSARY_DEFAULT_UI``."""

	def _parse(self, argv: list[str] | None = None) -> argparse.Namespace:
		return _make_parser().parse_args(argv or [])

	def test_default_is_auto(self) -> None:
		with patch.dict(os.environ, {}, clear=False):
			os.environ.pop("PYGLOSSARY_DEFAULT_UI", None)
			self.assertEqual(self._parse().ui_type, "auto")

	def test_env_var_sets_default(self) -> None:
		with patch.dict(os.environ, {"PYGLOSSARY_DEFAULT_UI": "slint"}):
			self.assertEqual(self._parse().ui_type, "slint")

	def test_flag_overrides_env_var(self) -> None:
		with patch.dict(os.environ, {"PYGLOSSARY_DEFAULT_UI": "slint"}):
			self.assertEqual(self._parse(["--ui=tk"]).ui_type, "tk")


class TestConfigFromArgs(unittest.TestCase):
	"""Tests for Test Config From Args."""

	def test_omits_unset_flags(self) -> None:
		parser = _make_parser()
		args = parser.parse_args([])
		self.assertEqual(configFromArgs(args, Mock()), {})


if __name__ == "__main__":
	unittest.main()
