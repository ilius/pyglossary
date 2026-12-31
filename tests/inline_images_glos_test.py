from __future__ import annotations

import os
import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary


class TestGlossaryInlineImages(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"2-en-en-inline-images.txt",
		}

	def test_extract_filter_emits_data_entries(self) -> None:
		inputFilename = self.downloadFile("2-en-en-inline-images.txt")
		glos = self.glos = Glossary()
		glos.config = {"extract_inline_html_images": True}
		glos.directRead(inputFilename)
		entries = list(glos)

		dataEntries = [entry for entry in entries if entry.isData()]
		self.assertEqual(len(dataEntries), 2)
		self.assertEqual(
			{entry.getFileName().rsplit(".", 1)[-1] for entry in dataEntries},
			{"png", "svg"},
		)
		entryList = [entry for entry in entries if not entry.isData()]
		self.assertEqual(len(entryList), 2)
		for entry in entryList:
			self.assertNotIn("data:image/png;base64,", entry.defi)
			self.assertNotIn("<circle", entry.defi)
			self.assertEqual(entry.defiFormat, "h")

	def test_extract_filter_with_sort(self) -> None:
		inputFilename = self.downloadFile("2-en-en-inline-images.txt")
		outputPath = self.newTempFilePath("2-en-en-inline-images-sort.txt")
		glos = self.glos = Glossary()
		glos.config = {"extract_inline_html_images": True}
		glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputPath,
				sort=True,
			),
		)
		with open(outputPath, encoding="utf-8") as file:
			lines = [
				line for line in file.read().splitlines() if not line.startswith("#")
			]
		self.assertTrue(lines[0].startswith("apple-svg"))
		self.assertTrue(lines[1].startswith("zebra-base64"))
		resDir = f"{outputPath}_res"
		self.assertEqual(
			{fname.rsplit(".", 1)[-1] for fname in os.listdir(resDir)},
			{"png", "svg"},
		)


if __name__ == "__main__":
	unittest.main()
