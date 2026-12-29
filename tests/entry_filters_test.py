from __future__ import annotations

import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary.entry import Entry
from pyglossary.entry_filters import NormalizeHtml
from pyglossary.glossary_v2 import Glossary


class TestNormalizeHtml(unittest.TestCase):
	def test_preserves_attribute_values(self) -> None:
		entry = Entry(
			"word",
			'<A HREF="bword://HelloWorld" CLASS=MyClass>Text</A> '
			"<IMG SRC='Pic.PNG' ALT=\"A B=C\"> "
			'<A TITLE="a>b<c" CLASS=X>Text</A>',
			defiFormat="h",
		)
		NormalizeHtml(Glossary()).run(entry)
		self.assertEqual(
			entry.defi,
			'<a href="bword://HelloWorld" class=MyClass>Text</a> '
			"<img src='Pic.PNG' alt=\"A B=C\"> "
			'<a title="a>b<c" class=X>Text</a>',
		)


if __name__ == "__main__":
	unittest.main()
