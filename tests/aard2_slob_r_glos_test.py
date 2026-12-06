import sys
import unittest
from unittest import mock

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import Glossary
from pyglossary.plugins.aard2_slob.reader import Reader

SlobFixtures = {
	"3-en-en-tags.slob",
	"3-en-en-tags-bad-magic.slob",
	"3-en-en-tags-bad-encoding.slob",
	"3-en-en-tags-bad-compression.slob",
	"3-en-en-tags-truncated.slob",
	"3-en-en-tags-oversized.slob",
}


class TestGlossarySlobRead(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= SlobFixtures
		self.dataFileCRC32 |= {
			"100-en-fa-res.slob": "0216d006",
			"100-en-fa-res-slob.txt": "c73100b3",
			"100-en-fa-res-slob-sort.txt": "8253fe96",
		}

	def setUp(self):
		TestGlossaryBase.setUp(self)

	def convert_slob_txt(self, fname, fname2, resFiles, **convertArgs):
		resFilesPath = {
			resFileName: self.newTempFilePath(f"{fname}-2.txt_res/{resFileName}")
			for resFileName in resFiles
		}

		self.convert(
			f"{fname}.slob",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			**convertArgs,
		)

		for resFileName in resFiles:
			fpath1 = self.downloadFile(f"res/{resFileName}")
			fpath2 = resFilesPath[resFileName]
			self.compareBinaryFiles(fpath1, fpath2)

	def test_reader_all_tags_and_content_types(self):
		glos = Glossary()
		reader = Reader(glos)
		reader.open(self.downloadFile("3-en-en-tags.slob"))

		self.assertEqual(len(reader), 4)
		self.assertEqual(reader.countResourceFiles(), 0)
		self.assertEqual(glos.getInfo("name"), "Sample SLOB")
		self.assertEqual(glos.getInfo("author"), "PyGlossary tests")
		self.assertEqual(
			glos.getInfo("copyright"),
			"Synthetic sample for PyGlossary tests\nMIT\nhttps://example.invalid/license",
		)
		self.assertEqual(glos.getInfo("website"), "sample_slob")
		self.assertEqual(glos.getInfo("edition"), "1")
		self.assertEqual(glos.getInfo("slob.custom.unknown"), "custom value")

		entries = [entry for entry in reader if entry is not None]
		self.assertEqual(len(entries), 3)
		htmlEntries = [
			entry for entry in entries if not entry.isData() and entry.defiFormat == "h"
		]
		self.assertEqual(len(htmlEntries), 1)
		self.assertIn('href="bword://other"', htmlEntries[0].defi)
		self.assertIn('href="http://example.invalid/x"', htmlEntries[0].defi)
		textEntries = [
			entry for entry in entries if not entry.isData() and entry.defiFormat == "m"
		]
		self.assertEqual(len(textEntries), 1)
		self.assertEqual(textEntries[0].defi, "banana plain text")
		dataEntries = [entry for entry in entries if entry.isData()]
		self.assertEqual(len(dataEntries), 1)
		self.assertEqual(dataEntries[0].getFileName(), "data.json")
		reader.close()

	def test_reader_not_open(self):
		glos = Glossary()
		reader = Reader(glos)
		self.assertEqual(len(reader), 0)
		with self.assertRaises(RuntimeError):
			next(iter(reader))
		reader.close()

	def test_reader_icu_missing(self):
		glos = Glossary()
		reader = Reader(glos)
		with mock.patch.dict(sys.modules, {"icu": None}):
			with self.assertRaises(ModuleNotFoundError):
				reader.open(self.downloadFile("3-en-en-tags.slob"))

	def test_convert_slob_txt_1(self):
		self.convert_slob_txt(
			"100-en-fa-res",
			"100-en-fa-res-slob",
			resFiles=[
				"stardict.png",
				"test.json",
			],
		)

	def test_convert_slob_txt_2(self):
		self.convert_slob_txt(
			"100-en-fa-res",
			"100-en-fa-res-slob",
			resFiles=[
				"stardict.png",
				"test.json",
			],
			direct=False,
		)

	def test_convert_slob_txt_3(self):
		self.convert_slob_txt(
			"100-en-fa-res",
			"100-en-fa-res-slob",
			resFiles=[
				"stardict.png",
				"test.json",
			],
			sqlite=True,
		)

	def test_convert_slob_txt_4(self):
		self.convert_slob_txt(
			"100-en-fa-res",
			"100-en-fa-res-slob-sort",
			resFiles=[
				"stardict.png",
				"test.json",
			],
			sort=True,
		)


if __name__ == "__main__":
	unittest.main()
