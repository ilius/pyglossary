import unittest

from glossary_v2_test import TestGlossaryBase


class TestGlossaryXDXFLax(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"2-en-en-xdxf.xdxf",
			"2-en-en-xdxf-lax.txt",
			"2-en-en-xdxf-lax-wordtitle.txt",
			"2-en-en-xdxf-lax-colors.txt",
			"2-en-en-xdxf-lax-colors-xsl.txt",
		}
		self.dataFileCRC32 |= {
			"3-cyber_lexicon_en-es.xdxf": "8d9ba394",
		}

	def convert_xdxf_txt(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.xdxf",
			f"{fname}-tmp.txt",
			compareText="" if sha1sum else f"{fname2}.txt",
			sha1sum=sha1sum,
			inputFormat="XdxfLax",
			**convertArgs,
		)

	def test_convert_xdxf_txt_options(self):
		self.convert_xdxf_txt(
			"2-en-en-xdxf",
			"2-en-en-xdxf-lax",
		)

	def test_convert_xdxf_txt_term_title(self):
		self.convert_xdxf_txt(
			"2-en-en-xdxf",
			"2-en-en-xdxf-lax-wordtitle",
			readOptions={"term_title": True},
		)

	def test_convert_xdxf_txt_colors(self):
		self.convert_xdxf_txt(
			"2-en-en-xdxf",
			"2-en-en-xdxf-lax-colors",
			readOptions={
				"pron_color": "blue",
				"gram_color": "red",
			},
		)

	def test_convert_xdxf_txt_colors_xsl(self):
		self.convert_xdxf_txt(
			"2-en-en-xdxf",
			"2-en-en-xdxf-lax-colors-xsl",
			readOptions={
				"xsl": True,
				"pron_color": "blue",
				"gram_color": "red",
			},
		)


if __name__ == "__main__":
	unittest.main()
