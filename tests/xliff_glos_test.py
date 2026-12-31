import unittest

from glossary_v2_test import TestGlossaryBase


class TestGlossaryXliff(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"4-en-en-escape.xlf",
			"4-en-en-escape.xlf.txt",
		}

	def convert_xlf_txt(self, fname, **convertArgs):
		self.convert(
			f"{fname}.xlf",
			f"{fname}-2.txt",
			compareText=f"{fname}.xlf.txt",
			**convertArgs,
		)

	def test_convert_xlf_txt_escape(self):
		self.convert_xlf_txt("4-en-en-escape")


if __name__ == "__main__":
	unittest.main()
