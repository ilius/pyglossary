import unittest

from glossary_v2_test import TestGlossaryBase


class TestGlossaryXDXFLax(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"100-cyber_lexicon_en-es-v4.txt",
			"100-cyber_lexicon_en-es-v5.txt",
			"2-en-en-xdxf.xdxf",
			"2-en-en-xdxf-lax.txt",
			"2-en-en-xdxf-lax-wordtitle.txt",
			"2-en-en-xdxf-lax-colors.txt",
			"2-en-en-xdxf-lax-colors-xsl.txt",
		}
		self.dataFileCRC32 |= {
			"100-cyber_lexicon_en-es.xdxf": "8d9ba394",
		}

	def convert_xdxf_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.xdxf",
			f"{fname}-tmp.txt",
			compareText=f"{fname2}.txt",
			inputFormat="XdxfLax",
			**convertArgs,
		)

	def test_convert_xdxf_txt_1(self):
		self.convert_xdxf_txt(
			"100-cyber_lexicon_en-es",
			"100-cyber_lexicon_en-es-v4",
			readOptions={"xsl": True, "word_title": True},
		)

	def test_convert_xdxf_txt_2(self):
		self.convert_xdxf_txt(
			"100-cyber_lexicon_en-es",
			"100-cyber_lexicon_en-es-v5",
			readOptions={"xsl": False, "word_title": True},
		)

	def test_convert_xdxf_txt_options(self):
		self.convert_xdxf_txt(
			"2-en-en-xdxf",
			"2-en-en-xdxf-lax",
		)

	def test_text_after_k(self):
		from pyglossary.glossary_v2 import Glossary

		filename = self.newTempFilePath("text-after-k.xdxf")
		with open(filename, "w", encoding="utf-8") as file:
			file.write(
				'<?xml version="1.0" encoding="UTF-8"?>\n'
				'<xdxf lang_from="ENG" lang_to="ENG" format="visual">\n'
				"<full_name>Test</full_name>\n"
				"<description>Test</description>\n"
				"<ar><k>home</k>\nplace to live</ar>\n"
				"<ar><k>go</k><k>went</k> to <b>move</b> on</ar>\n"
				"</xdxf>\n",
			)
		for xsl in (False, True):
			with self.subTest(xsl=xsl):
				glos = self.glos = Glossary()
				glos.directRead(filename, formatName="XdxfLax", xsl=xsl)
				self.assertEqual(
					[(entry.l_term, entry.defi) for entry in glos],
					[
						(["home"], '<div class="article">place to live</div>'),
						(
							["go", "went"],
							'<div class="article">to <b>move</b> on</div>',
						),
					],
				)

	def test_convert_xdxf_txt_word_title(self):
		self.convert_xdxf_txt(
			"2-en-en-xdxf",
			"2-en-en-xdxf-lax-wordtitle",
			readOptions={"word_title": True},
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
