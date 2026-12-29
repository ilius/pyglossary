from __future__ import annotations

import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary.entry_filters import NormalizeHtml


class TestNormalizeHtml(unittest.TestCase):
	def test_preserves_attribute_values(self) -> None:
		f = NormalizeHtml(None)  # type: ignore[arg-type]
		self.assertEqual(
			f._fixDefi(
				'<A HREF="bword://HelloWorld" CLASS=MyClass>Text</A> '
				"<IMG SRC='Pic.PNG' ALT=\"A B=C\">"
			),
			'<a href="bword://HelloWorld" class=MyClass>Text</a> '
			"<img src='Pic.PNG' alt=\"A B=C\">",
		)


if __name__ == "__main__":
	unittest.main()
