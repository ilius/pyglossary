import os
import unittest

from glossary_v2_test import TestGlossaryBase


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

	def test_convert_dictunformat_txt_1(self):
		self.convert_dictunformat_txt(
			"7-en-fa-2",
			"7-en-fa-2.dictunformat",
			sha1sum="6a2da62f20e585d94e1daadb037c26e3da55ecd6",
		)


if __name__ == "__main__":
	unittest.main()
