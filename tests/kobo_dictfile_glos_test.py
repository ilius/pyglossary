import unittest

import mistune
from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import Glossary


class TestGlossaryDictfile(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"22-en-en.df": "edff6de1",
			"18-en-en.df.txt": "93a2450f",
			"18-en-en.df.txt.df": "8e952e56",
			"res/01cf5b41.gif": "01cf5b41",
			"res/1f3c1a36.gif": "1f3c1a36",
			"res/3af9fd5d.gif": "3af9fd5d",
			"res/6684158d.gif": "6684158d",
		}

	def convert_df_txt(
		self, fname, fname2, resFiles, sha1sum=None, resSha1=None, **convertArgs
	):
		resFilesPath = {
			resFileName: self.newTempFilePath(f"{fname}-2.txt_res/{resFileName}")
			for resFileName in resFiles
		}
		if resSha1 is None:
			resSha1 = {}

		self.convert(
			f"{fname}.df",
			f"{fname}-2.txt",
			compareText="" if sha1sum else f"{fname2}.txt",
			sha1sum=sha1sum,
			**convertArgs,
		)

		for resFileName in resFiles:
			self.compareFileSha1(resFilesPath[resFileName], resSha1[resFileName])

	def convert_txt_df(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.df",
			compareText="" if sha1sum else f"{fname2}.df",
			sha1sum=sha1sum,
			**convertArgs,
		)

	def test_convert_df_txt_1(self):
		self.convert_df_txt(
			"22-en-en",
			"18-en-en.df",
			resFiles=[
				"01cf5b41.gif",
				"1f3c1a36.gif",
				"3af9fd5d.gif",
				"6684158d.gif",
			],
			resSha1={
				"01cf5b41.gif": "62eeab502b0df10f7f9252375656ca2efd568d37",
				"1f3c1a36.gif": "3201eef1ba79c6441025445e748c3defdc58a6a0",
				"3af9fd5d.gif": "c98421bf6f0aa6aa838ce54e7defdf00ec9e49cf",
				"6684158d.gif": "0719f8bfc9d737efa05ba84046d4b94366ddceb3",
			},
		)

	def test_convert_txt_df_1(self):
		self.convert_txt_df(
			"18-en-en.df",
			"18-en-en.df.txt",
			sha1sum="8b702b9b8ec7a1ada76987a6d4e9f24b2a094430",
		)

	def test_special_chars_at_line_start(self):
		defis = {
			"at": "@ sign\n@ second line",
			"and": "& co.\n& second line",
			"colon": ": one\n:: second line",
		}
		fname = self.newTempFilePath("special-chars.df")
		glos = self.glos = Glossary()
		for term, defi in defis.items():
			glos.addEntry(glos.newEntry(term, defi, defiFormat="m"))
		self.assertTrue(glos.write(fname, formatName="Dictfile"))

		glos = self.glos = Glossary()
		self.assertTrue(glos.directRead(fname, formatName="Dictfile"))
		self.assertEqual(
			{entry.s_term: entry.defi for entry in glos},
			{term: mistune.html(defi).strip() for term, defi in defis.items()},
		)


if __name__ == "__main__":
	unittest.main()
