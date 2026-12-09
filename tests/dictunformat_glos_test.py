import os
import unittest

from glossary_v2_test import Glossary, TestGlossaryBase


class TestGlossaryDictunformat(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"7-en-fa-2.dictunformat": "03a13c1a",
			"100-en-fa-2.dictunformat.txt": "df220cdd",
		}
		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_dictunformat_txt(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.dictunformat",
			f"{fname}-tmp.txt",
			compareText="" if sha1sum else f"{fname2}.txt",
			sha1sum=sha1sum,
			**convertArgs,
		)

	def test_reader_info_continuation_line(self):
		from pyglossary.plugins.dictunformat.reader import Reader

		inputFilename = self.newTempFilePath("info-continuation.dictunformat")
		with open(inputFilename, mode="w", encoding="utf-8") as file:
			file.write(
				"00-database-info\n"
				"##:name:My Dict\n"
				"##:description:First line\n"
				"second line\n"
				"_____\n"
				"word\n"
				"definition\n"
				"_____\n",
			)

		glos = Glossary()
		reader = Reader(glos)
		reader.open(inputFilename)
		entries = list(reader)
		reader.close()
		self.assertEqual(
			[(entry.l_term, entry.defi) for entry in entries],
			[(["word"], "definition")],
		)
		self.assertEqual(glos.getInfo("name"), "My Dict")
		self.assertEqual(glos.getInfo("description"), "First line\nsecond line")
		self.assertEqual(glos.getInfo("00-database-info"), "")

	def test_convert_dictunformat_txt_1(self):
		self.convert_dictunformat_txt(
			"7-en-fa-2",
			"7-en-fa-2.dictunformat",
			sha1sum="6a2da62f20e585d94e1daadb037c26e3da55ecd6",
		)


if __name__ == "__main__":
	unittest.main()
