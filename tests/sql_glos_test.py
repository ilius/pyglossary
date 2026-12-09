import os
import unittest

from glossary_v2_test import Glossary, TestGlossaryBase


class TestGlossarySQL(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"100-en-fa.txt-v3.sql": "793d4eb2",
		}
		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_txt_sql(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.sql",
			compareText="" if sha1sum else f"{fname2}.sql",
			sha1sum=sha1sum,
			**convertArgs,
		)

	def test_write_empty_terms_and_nul(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry([], "empty"))
		glos.addEntry(glos.newEntry(["apple"], "a\x00b"))
		outputFilename = self.newTempFilePath("empty-terms.sql")
		glos.write(outputFilename, formatName="Sql")
		with open(outputFilename, encoding="utf-8") as file:
			sql = file.read()
		self.assertNotIn("\x00", sql)
		self.assertIn("INSERT INTO word VALUES(1, 'apple', 'ab');", sql)

	def test_convert_txt_sql_1(self):
		self.convert_txt_sql(
			"100-en-fa",
			"100-en-fa.txt-v3",
			sha1sum="d546f030b23e7f64512ac6afa6d67e4abdb98cd9",
		)


if __name__ == "__main__":
	unittest.main()
