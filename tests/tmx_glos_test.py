import unittest

from glossary_v2_test import TestGlossaryBase


class TestGlossaryTmx(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"4-en-en-escape.tmx",
			"4-en-en-escape.tmx.txt",
		}

	def convert_tmx_txt(self, fname, **convertArgs):
		self.convert(
			f"{fname}.tmx",
			f"{fname}-2.txt",
			compareText=f"{fname}.tmx.txt",
			**convertArgs,
		)

	def test_convert_tmx_txt_escape(self):
		self.convert_tmx_txt("4-en-en-escape")


if __name__ == "__main__":
	unittest.main()
