import unittest

from glossary_v2_test import TestGlossaryBase


class TestGlossaryStarDictTextual(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"stardict-mixed-types-2.xml.txt",
			"stardict-xdxf-2.xml-h.txt",
			"6-en-en-sdt-branches.xml",
			"6-en-en-sdt-branches.xml.txt",
			"6-en-en-sdt-branches.xml-xdxf-raw.txt",
		}
		self.dataFileCRC32 |= {
			"8-en-fa-sdt.xml": "7294852a",
			"100-en-fa-sdt.xml.txt": "1b3b4b14",
			"stardict-xdxf-2.xml": "b3285d5c",
			"stardict-xdxf-2.xml-x.txt": "de63f937",
			"stardict-mixed-types-2.xml": "51d9ceb2",
		}

	def convert_txt_sdxml(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.xml",
			compareText="" if sha1sum else f"{fname2}.xml",
			sha1sum=sha1sum,
			outputFormat="StardictTextual",
			**convertArgs,
		)

	def convert_sdxml_txt(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.xml",
			f"{fname}-2.txt",
			compareText="" if sha1sum else f"{fname2}.txt",
			sha1sum=sha1sum,
			inputFormat="StardictTextual",
			**convertArgs,
		)

	def test_convert_txt_sdxml_1(self):
		self.convert_txt_sdxml(
			"100-en-fa",
			"100-en-fa-sdt",
			sha1sum="4b6f43592a1f9de9dab768e33931fe0258e0fbec",
		)

	def test_convert_sdxml_txt_1(self):
		self.convert_sdxml_txt(
			"8-en-fa-sdt",
			"100-en-fa-sdt.xml",
			sha1sum="9d848392516eb18a004279b6f528ca2306885b14",
		)

	def test_convert_sdxml_txt_2(self):
		self.convert_sdxml_txt(
			"stardict-mixed-types-2",
			"stardict-mixed-types-2.xml",
		)

	def test_convert_sdxml_txt_3(self):
		self.convert_sdxml_txt(
			"stardict-xdxf-2",
			"stardict-xdxf-2.xml-h",
			readOptions={"xdxf_to_html": True},
		)

	def test_convert_sdxml_txt_4(self):
		self.convert_sdxml_txt(
			"stardict-xdxf-2",
			"stardict-xdxf-2.xml-x",
			readOptions={"xdxf_to_html": False},
			sha1sum="dcbca7e1b6febede72a43a72a87eaa8c21049177",
		)

	def test_convert_sdxml_txt_5(self):
		self.convert_sdxml_txt(
			"6-en-en-sdt-branches",
			"6-en-en-sdt-branches.xml",
		)

	def test_convert_sdxml_txt_6(self):
		self.convert_sdxml_txt(
			"6-en-en-sdt-branches",
			"6-en-en-sdt-branches.xml-xdxf-raw",
			readOptions={"xdxf_to_html": False},
		)


if __name__ == "__main__":
	unittest.main()
