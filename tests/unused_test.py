import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary import __version__
from pyglossary.logger import format_exception
from pyglossary.plugins.ebook_kobo import (
	description,
	enable,
	extensionCreate,
	extensions,
	kind,
	lname,
	name,
	optionsProp,
	singleFile,
	website,
	wiki,
)
from pyglossary.plugins.stardict import (
	description,
	enable,
	extensionCreate,
	extensions,
	kind,
	lname,
	name,
	optionsProp,
	singleFile,
	website,
	wiki,
)
from pyglossary.plugins.stardict.reader import Reader
from pyglossary.plugins.tabfile import (
	description,
	enable,
	extensionCreate,
	extensions,
	kind,
	lname,
	name,
	optionsProp,
	singleFile,
	website,
	wiki,
)
from pyglossary.plugins.tabfile.writer import Writer
from pyglossary.plugins.wudict_md import (
	description,
	enable,
	extensionCreate,
	extensions,
	kind,
	lname,
	name,
	optionsProp,
	singleFile,
	website,
	wiki,
)
from pyglossary.plugins.wudict_md.reader import Reader
from pyglossary.plugins.wudict_md.writer import Writer
from pyglossary.sort_keys import LocaleNamedSortKey


class TestDummy(unittest.TestCase):
	def test_test(self):
		pass
