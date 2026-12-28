import sys
import unittest
from os.path import abspath, dirname, join
from xml.etree import ElementTree

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import Glossary


class TestGlossaryMobi(TestGlossaryBase):
	def test_write_mobi_escape_info(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "English & French")
		glos.setInfo("author", "Jane Doe <jane@example.com>")
		glos.setInfo("copyright", "(c) A & B")
		glos.setInfo("description", "a <b>sample</b> dictionary")
		glos.addEntry(glos.newEntry(["apple"], "apple definition"))
		outputDir = self.newTempFilePath("escape-info-mobi")
		glos.write(outputDir, formatName="Mobi")

		with open(join(outputDir, "OEBPS", "content.opf"), "rb") as file:
			opf = ElementTree.fromstring(file.read())

		ns = {"dc": "http://purl.org/metadata/dublin_core"}
		self.assertEqual(opf.find(".//dc:Title", ns).text, "English & French")
		self.assertEqual(
			opf.find(".//dc:Creator", ns).text,
			"Jane Doe <jane@example.com>",
		)
		self.assertEqual(opf.find(".//dc:Rights", ns).text, "(c) A & B")
		self.assertEqual(
			opf.find(".//dc:description", ns).text,
			"a <b>sample</b> dictionary",
		)


if __name__ == "__main__":
	unittest.main()
