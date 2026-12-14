"""
Tests for the CLI entry point :mod:`pyglossary.ui.main`.

Exercises ``mainNoExit`` end to end: argument preparation, config overrides,
read/write option validation, runner selection, conversion, and failure paths.
"""

from __future__ import annotations

import contextlib
import io
import logging
import sys
import tempfile
import unittest
from os.path import abspath, dirname, join
from unittest.mock import Mock, patch

_here = abspath(dirname(__file__))
rootDir = abspath(join(_here, "..", "..", ".."))
sys.path.insert(0, rootDir)

from pyglossary import core
from pyglossary.ui.main import main, mainNoExit

INPUT_FILE = join(rootDir, "tests", "data", "1-en-en-comment.txt")


class TestMainNoExit(unittest.TestCase):
	"""Tests for Test Main No Exit."""

	def setUp(self) -> None:
		self.tempDir = tempfile.TemporaryDirectory()
		self.outputFile = join(self.tempDir.name, "out.csv")

		self.logger = logging.getLogger("pyglossary")
		self.oldHandlers = self.logger.handlers[:]
		self.oldLevel = self.logger.level
		self.oldNoColor = core.noColor

		patchers = [
			patch("pyglossary.ui.main.core.checkCreateConfDir"),
			patch("pyglossary.ui.base.isfile", return_value=False),
		]
		for patcher in patchers:
			patcher.start()
			self.addCleanup(patcher.stop)

	def tearDown(self) -> None:
		self.logger.handlers[:] = self.oldHandlers
		self.logger.setLevel(self.oldLevel)
		core.noColor = self.oldNoColor
		self.tempDir.cleanup()

	def runMain(self, *argv: str) -> tuple[int, str, str]:
		stdout = io.StringIO()
		stderr = io.StringIO()
		with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
			returnCode = mainNoExit(["pyglossary", *argv])
		return returnCode, stdout.getvalue(), stderr.getvalue()

	def test_version_prints_version_and_returns_zero(self) -> None:
		returnCode, stdout, _stderr = self.runMain("--version")
		self.assertEqual(returnCode, 0)
		self.assertIn("PyGlossary", stdout)

	def test_help_prints_usage_and_returns_zero(self) -> None:
		returnCode, stdout, _stderr = self.runMain("--help")
		self.assertEqual(returnCode, 0)
		self.assertIn("Supported input formats:", stdout)

	def test_none_ui_with_help_disables_color(self) -> None:
		returnCode, _stdout, _stderr = self.runMain("--ui=none", "--help")
		self.assertEqual(returnCode, 0)
		self.assertTrue(core.noColor)

	def test_sqlite_and_non_utf8_encoding_warn(self) -> None:
		with patch.object(sys, "getdefaultencoding", return_value="ascii"):
			returnCode, stdout, stderr = self.runMain("--sqlite", "--help")
		self.assertEqual(returnCode, 0)
		self.assertIn("System encoding is not utf-8", stdout + stderr)

	def test_debug_verbosity_logs_language_lookup(self) -> None:
		returnCode, stdout, stderr = self.runMain("-v", "4", "--help")
		self.assertEqual(returnCode, 0)
		self.assertIn("en ->", stdout + stderr)

	def test_invalid_flags_return_two(self) -> None:
		cases = [
			("--sqlite", "--direct"),
			("--sort-key", "foo"),
			("--sort-encoding", "utf-8"),
			("--sort", "--sort-key", "__not_a_sort_key__"),
		]
		for argv in cases:
			with self.subTest(argv=argv):
				returnCode, _stdout, _stderr = self.runMain(*argv)
				self.assertEqual(returnCode, 2)

	def test_conflicting_ui_flags_return_two(self) -> None:
		cases = [
			("--ui=gtk", "--ui=qt"),
			("--qt", "--gtk"),
			("-u", "gtk", "--slint"),
			("--cmd", "--web"),
		]
		for argv in cases:
			with self.subTest(argv=argv):
				returnCode, _stdout, stderr = self.runMain(*argv)
				self.assertEqual(returnCode, 2)
				self.assertIn("Conflicting UI flags", stderr)

	def test_malformed_options_return_two(self) -> None:
		cases = [
			("--read-options", "no_equals"),
			("--write-options", "no_equals"),
			("--json-read-options", "[]"),
			("--json-write-options", "[]"),
		]
		for argv in cases:
			with self.subTest(argv=argv):
				returnCode, _stdout, _stderr = self.runMain(*argv)
				self.assertEqual(returnCode, 2)

	def test_invalid_read_option_for_input_returns_two(self) -> None:
		returnCode, _stdout, stderr = self.runMain(
			"--ui=none",
			INPUT_FILE,
			self.outputFile,
			"--read-options",
			"bogus=1",
		)
		self.assertEqual(returnCode, 2)
		self.assertIn("Invalid option name", stderr)

	def test_invalid_write_option_for_output_returns_two(self) -> None:
		returnCode, _stdout, stderr = self.runMain(
			"--ui=none",
			INPUT_FILE,
			self.outputFile,
			"--write-options",
			"bogus=1",
		)
		self.assertEqual(returnCode, 2)
		self.assertIn("Invalid option name", stderr)

	def test_no_runner_for_non_interactive_cmd_returns_two(self) -> None:
		returnCode, _stdout, stderr = self.runMain(
			"--ui=cmd",
			"--no-interactive",
		)
		self.assertEqual(returnCode, 2)
		self.assertIn("no input file given", stderr)

	def test_runner_receives_prepared_arguments(self) -> None:
		runner = Mock(return_value=True)
		with patch("pyglossary.ui.runner.getRunner", return_value=runner):
			returnCode, _stdout, _stderr = self.runMain(
				"--ui=none",
				INPUT_FILE,
				self.outputFile,
				"--source-lang",
				"en",
				"--target-lang",
				"fr",
				"--name",
				"Test name",
				"--license",
				"Test license",
				"--copyright",
				"Test copyright",
				"--read-options",
				"encoding=utf-8",
				"--json-write-options",
				'{"delimiter": ";"}',
				"--direct",
			)
		self.assertEqual(returnCode, 0)
		runner.assert_called_once()
		kwargs = runner.call_args.kwargs
		self.assertEqual(kwargs["inputFilename"], INPUT_FILE)
		self.assertEqual(kwargs["outputFilename"], self.outputFile)
		self.assertEqual(kwargs["inputFormat"], None)
		self.assertEqual(kwargs["outputFormat"], None)
		self.assertIsNone(kwargs["glossarySetAttrs"])
		self.assertEqual(kwargs["readOptions"], {"encoding": "utf-8"})
		self.assertEqual(kwargs["writeOptions"], {"delimiter": ";"})
		self.assertEqual(kwargs["convertOptions"]["direct"], True)
		self.assertEqual(
			kwargs["convertOptions"]["infoOverride"],
			{
				"sourceLang": "English",
				"targetLang": "French",
				"name": "Test name",
				"license": "Test license",
				"copyright": "Test copyright",
			},
		)

	def test_invalid_language_override_is_skipped(self) -> None:
		runner = Mock(return_value=True)
		with patch("pyglossary.ui.runner.getRunner", return_value=runner):
			returnCode, stdout, stderr = self.runMain(
				"--ui=none",
				INPUT_FILE,
				self.outputFile,
				"--source-lang",
				"__not_a_language__",
				"--target-lang",
				"en",
			)
		self.assertEqual(returnCode, 0)
		self.assertIn("unknown language", stdout + stderr)
		infoOverride = runner.call_args.kwargs["convertOptions"]["infoOverride"]
		self.assertEqual(infoOverride, {"targetLang": "English"})

	def test_runner_failure_returns_one(self) -> None:
		runner = Mock(return_value=False)
		with patch("pyglossary.ui.runner.getRunner", return_value=runner):
			returnCode, _stdout, _stderr = self.runMain(
				"--ui=none",
				INPUT_FILE,
				self.outputFile,
			)
		self.assertEqual(returnCode, 1)

	def test_keyboard_interrupt_returns_one(self) -> None:
		runner = Mock(side_effect=KeyboardInterrupt)
		with patch("pyglossary.ui.runner.getRunner", return_value=runner):
			returnCode, _stdout, stderr = self.runMain(
				"--ui=none",
				INPUT_FILE,
				self.outputFile,
			)
		self.assertEqual(returnCode, 1)
		self.assertIn("Cancelled", stderr)

	def test_real_conversion_via_none_ui_returns_zero(self) -> None:
		returnCode, _stdout, _stderr = self.runMain(
			"--ui=none",
			INPUT_FILE,
			self.outputFile,
		)
		self.assertEqual(returnCode, 0)
		self.assertTrue(self.outputFile.endswith(".csv"))


class TestMain(unittest.TestCase):
	"""``main`` delegates to ``mainNoExit`` and exits with its return code."""

	def test_main_exits_with_main_no_exit_code(self) -> None:
		with patch("pyglossary.ui.main.mainNoExit", return_value=7) as mockRun:
			with self.assertRaises(SystemExit) as ctx:
				main()
		self.assertEqual(ctx.exception.code, 7)
		mockRun.assert_called_once()


if __name__ == "__main__":
	unittest.main()
