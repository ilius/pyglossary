import unittest

from glossary_v2_test import TestGlossaryBase


class TestGlossaryLingoesLDF(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"4-bar.ldf": "b1aa776d",
			"100-en-fa.ldf": "06cfedaa",
		}

	def convert_txt_ldf(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.ldf",
			compareText="" if sha1sum else f"{fname2}.ldf",
			sha1sum=sha1sum,
			**convertArgs,
		)

	def convert_ldf_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.ldf",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			**convertArgs,
		)

	def test_convert_txt_ldf_1(self):
		self.convert_txt_ldf(
			"4-bar",
			"4-bar",
		)

	def test_convert_txt_ldf_2(self):
		self.convert_txt_ldf(
			"100-en-fa",
			"100-en-fa",
			sha1sum="05b3ee2c1e3e938294b779776dc7dd56fc202041",
		)

	def test_convert_ldf_txt_1(self):
		self.convert_ldf_txt(
			"4-bar",
			"4-bar",
			infoOverride={
				"name": None,
				"input_file_size": None,
			},
		)


if __name__ == "__main__":
	unittest.main()
