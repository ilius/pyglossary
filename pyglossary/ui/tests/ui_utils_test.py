import os
import sys
import unittest
from os.path import abspath, dirname, isabs, join

_here = abspath(dirname(__file__))
rootDir = abspath(join(_here, "..", "..", ".."))
sys.path.insert(0, rootDir)

from pyglossary.ui.utils import (
	abspath2,
	escapeNRB,
	localFileUrlToPath,
	unescapeNRB,
)


class TestUiUtils(unittest.TestCase):
	def test_abspath2(self):
		self.assertEqual(abspath2("/tmp/../x"), "/tmp/../x")
		path = abspath2("relative/file.txt")
		self.assertTrue(isabs(path))
		self.assertEqual(path, os.path.join(os.getcwd(), "relative/file.txt"))

	def test_escapeNRB(self):
		self.assertEqual(escapeNRB("a"), "a")
		self.assertEqual(escapeNRB("a\nb"), "a\\nb")
		self.assertEqual(escapeNRB("a\rb"), "a\\rb")
		self.assertEqual(escapeNRB("a\\b"), "a\\\\b")

	def test_unescapeNRB(self):
		self.assertEqual(unescapeNRB("a\\nb"), "a\nb")
		self.assertEqual(unescapeNRB("a\\rb"), "a\rb")
		self.assertEqual(unescapeNRB("a\\\\b"), "a\\b")
		self.assertEqual(unescapeNRB("a\\\\\\nb"), "a\\\nb")

	def test_localFileUrlToPath(self):
		f = localFileUrlToPath
		for url in (
			"https://github.com/ilius/pyglossary",
			"http://example.com/a.txt",
			"ftp://example.com/a.txt",
			"smb://server/share/a.txt",
		):
			with self.assertRaises(ValueError):
				f(url)
		self.assertEqual(f("/home/test/abc.txt"), "/home/test/abc.txt")
		self.assertEqual(f("/home/test/a%20b.txt"), "/home/test/a b.txt")
		self.assertEqual(f("C:/Users/test/abc.txt"), "C:/Users/test/abc.txt")
		self.assertEqual(f("relative/abc.txt"), "relative/abc.txt")
		self.assertEqual(
			f("file:///home/test/abc.txt"),
			"/home/test/abc.txt",
		)
		self.assertEqual(
			f("file:///home/test/%D8%AA%D8%B3%D8%AA.txt"),
			"/home/test/تست.txt",
		)
		self.assertEqual(
			f("file://localhost/home/test/abc.txt"),
			"/home/test/abc.txt",
		)
		self.assertEqual(
			f("file://server/share/abc.txt"),
			"//server/share/abc.txt",
		)
		self.assertEqual(
			f("file:///C:/Users/test/abc.txt"),
			"C:/Users/test/abc.txt",
		)
		self.assertEqual(f("file://"), "")
		self.assertEqual(
			f("file:///home/test/abc.txt\r\n"),
			"/home/test/abc.txt",
		)
		self.assertEqual(
			f("file:///home/test/abc.txt\n"),
			"/home/test/abc.txt",
		)
		self.assertEqual(
			f("file:/home/test/abc.txt"),
			"/home/test/abc.txt",
		)
		self.assertEqual(f("file://C:/x"), "C:/x")
		self.assertEqual(f("file://[::1"), "file://[::1")
		self.assertEqual(f("file://Server/Share"), "//Server/Share")


if __name__ == "__main__":
	unittest.main()
