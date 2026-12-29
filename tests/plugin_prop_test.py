from __future__ import annotations

import sys
import unittest
from os.path import abspath, dirname
from types import ModuleType

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary.option import StrOption
from pyglossary.plugin_prop import PluginCheckError, PluginProp


class TestPluginOptionValidation(unittest.TestCase):
	def makeModule(self, optionsProp):
		module = ModuleType("test_plugin")
		module.__file__ = __file__
		module.lname = "test_plugin"
		module.name = "Test Plugin"
		module.description = "Test plugin"
		module.extensions = (".test",)
		module.singleFile = True
		module.optionsProp = optionsProp
		module.__all__ = []
		return module

	def test_snake_case_option_names_pass(self):
		module = self.makeModule({"some_option": StrOption(comment="test")})
		prop = PluginProp.fromModule(module)
		prop.checkModuleMore(module)

	def test_camel_case_option_names_fail(self):
		module = self.makeModule({"someOption": StrOption(comment="test")})
		prop = PluginProp.fromModule(module)
		with self.assertRaisesRegex(PluginCheckError, "must be snake_case"):
			prop.checkModuleMore(module)


if __name__ == "__main__":
	unittest.main()
