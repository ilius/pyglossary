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
			"DictionaryForMIDs.properties": "4260a87d6cdd55622dcfe395880bc913f96102b8",
			"directory1.csv": "1f1ab12b107608a1513254fff3c323bbcdfbd5cf",
			"index1.csv": "494268da410c520e56142b47610f6bbcfd53c79f",
			"searchlist.csv": "4f4513d1550436e867e1a79dbd073a7e5bb38e32",
		}
		self.convert_txt_mids("100-en-fa", sha1sumDict)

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
