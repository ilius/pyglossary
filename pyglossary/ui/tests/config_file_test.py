"""
Tests for loading and saving the TOML configuration file.

Verifies that dotted config keys are read from and written to TOML sections.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from os.path import abspath, dirname, join
from pathlib import Path
from unittest.mock import patch

_here = abspath(dirname(__file__))
rootDir = abspath(join(_here, "..", "..", ".."))
sys.path.insert(0, rootDir)

from pyglossary.core import rootConfFile
from pyglossary.ui.base import UIBase

__all__ = ["TestConfigFile"]


class TestConfigFile(unittest.TestCase):
	"""Tests for TOML configuration sections."""

	def test_default_config_matches_saved_output(self) -> None:
		ui = UIBase()
		ui.loadConfig(user=False)
		with tempfile.TemporaryDirectory() as tmp:
			confFile = join(tmp, "config.toml")
			with patch("pyglossary.ui.base.confFile", confFile):
				ui.saveConfig()
			self.assertEqual(
				Path(confFile).read_text(encoding="utf-8"),
				Path(rootConfFile).read_text(encoding="utf-8"),
			)

	def test_loadConfig_reads_sections(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			rootFile = join(tmp, "root.toml")
			userFile = join(tmp, "user.toml")
			Path(rootFile).write_text(
				"log_time = false\n"
				"ui.cmd.color.critical = 196\n"
				"\n"
				"[ui.cmdi.prompt.indent]\n"
				'str = ">"\n'
				"color = 2\n",
				encoding="utf-8",
			)
			Path(userFile).write_text(
				'[ui.cmdi.prompt.indent]\nstr = ">>"\n\n[ui.cmd.color]\ncritical = 7\n',
				encoding="utf-8",
			)
			with (
				patch("pyglossary.ui.base.rootConfFile", rootFile),
				patch("pyglossary.ui.base.confFile", userFile),
			):
				ui = UIBase()
				ui.loadConfig()

		self.assertEqual(ui.config["ui.cmd.color.critical"], 7)
		self.assertEqual(ui.config["ui.cmdi.prompt.indent.str"], ">>")
		self.assertEqual(ui.config["ui.cmdi.prompt.indent.color"], 2)
		self.assertNotIn("cleanup", ui.config)


if __name__ == "__main__":
	unittest.main()
