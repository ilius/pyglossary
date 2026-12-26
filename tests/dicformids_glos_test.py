import os
import unittest
from os.path import join

from glossary_v2_test import ConvertArgs, Glossary, TestGlossaryBase


class TestGlossaryDictionaryForMIDs(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

	def convert_txt_mids(self, fname, sha1sumDict, **convertArgs):
		outputFname = f"{fname}-2.mids.zip"
		outputFpath = self.newTempFilePath(outputFname)
		# expectedFpath = self.downloadFile(f"{fname}.mids.zip")
		self.convert(
			f"{fname}.txt",
			outputFname,
			**convertArgs,
		)
		self.checkZipFileSha1sum(outputFpath, sha1sumDict)

	def test_convert_txt_mids_1(self):
		sha1sumDict = {
			"DictionaryForMIDs.properties": "8be8b5bfb48ebb44d2a57db19de7686b5c474055",
			"directory1.csv": "daaaa988cfc5ea4f4d7450bd5bc6b5645d0cc2a4",
			"index1.csv": "7cd33ceb7c43142606542c70aff1a54ebbce4373",
			"searchlist.csv": "4f4513d1550436e867e1a79dbd073a7e5bb38e32",
		}
		self.convert_txt_mids("100-en-fa", sha1sumDict)

	def test_convert_txt_mids_txt_multi_line_definitions(self):
		midsDir = join(self.tempDir, "100-en-fa-3.mids")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=self.downloadFile("100-en-fa.txt"),
				outputFilename=midsDir,
			),
		)
		with open(join(midsDir, "directory1.csv"), encoding="utf-8") as file:
			for line in file:
				self.assertEqual(line.count("\t"), 1, line)

		def readEntries(filename: str, formatName: str) -> list[tuple[str, str]]:
			glos = Glossary()
			glos.directRead(filename, formatName=formatName)
			return sorted((entry.s_term, entry.defi) for entry in glos)

		self.assertEqual(
			readEntries(midsDir, "Dicformids"),
			readEntries(self.downloadFile("100-en-fa.txt"), "Tabfile"),
		)

	def test_write_escapes_definition(self):
		midsDir = join(self.tempDir, "escape.mids")
		defi = "line 1\nline 2\tC:\\new\\temp"
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry("term", defi, defiFormat="m"))
		glos.write(midsDir, formatName="Dicformids")
		with open(join(midsDir, "directory1.csv"), encoding="utf-8") as file:
			self.assertEqual(
				file.read(),
				"term\tline 1\\nline 2\\tC:\\\\new\\\\temp\n",
			)
		glos2 = Glossary()
		glos2.directRead(midsDir, formatName="Dicformids")
		self.assertEqual([entry.defi for entry in glos2], [defi])

	def test_convert_mids_txt_many_directory_files(self):
		# Writer splits entries into directory1.csv, directory2.csv, ...
		# (500 entries each), so a glossary with over 4500 entries has
		# 10+ files; reading them back must keep numeric file order.
		midsDir = join(self.tempDir, "12-en-en.mids")
		os.mkdir(midsDir)
		for i in range(1, 13):
			with open(
				join(midsDir, f"directory{i}.csv"),
				mode="w",
				encoding="utf-8",
			) as file:
				file.write(f"term{i:02d}\tdef{i}\n")
		outputFpath = self.newTempFilePath("12-en-en.txt")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=midsDir,
				inputFormat="Dicformids",
				outputFilename=outputFpath,
				outputFormat="Tabfile",
				sort=False,
			),
		)
		with open(outputFpath, encoding="utf-8") as file:
			terms = [line.split("\t")[0] for line in file if line.startswith("term")]
		self.assertEqual(terms, [f"term{i:02d}" for i in range(1, 13)])


if __name__ == "__main__":
	unittest.main()
