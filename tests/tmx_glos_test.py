import unittest

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary


class TestGlossaryTmx(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"4-en-en-escape.tmx",
			"5-en-en-inline.tmx",
		}

	def convert_tmx_txt(self, fname, expectedText, **convertArgs):
		inputFilename = self.downloadFile(f"{fname}.tmx")
		outputFilename = self.newTempFilePath(f"{fname}-2.txt")
		glos = self.glos = Glossary()
		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				**convertArgs,
			),
		)
		self.assertEqual(result, outputFilename)

		expectedFilename = self.newTempFilePath(f"{fname}.expected.txt")
		with open(expectedFilename, mode="w", encoding="utf-8") as file:
			file.write(expectedText)
		self.compareTextFiles(outputFilename, expectedFilename)

	def test_convert_tmx_txt_escape(self):
		self.convert_tmx_txt(
			"4-en-en-escape",
			expectedText=(
				"##name\t4-en-en-escape.tmx\n"
				"##sourceLang\tEnglish\n"
				"apple\ta round fruit\n"
				"bold tag\tuse &lt;b&gt; if a &lt; b"
				"<br/><b>Q&amp;A:</b> see &lt;strong&gt; &amp; CSS\n"
				'R&D\tresearch &amp; "development"\n'
				"entity\twrite &amp;lt; to get &lt;\n"
			),
		)

	def test_convert_tmx_txt_inline(self):
		self.convert_tmx_txt(
			"5-en-en-inline",
			expectedText=(
				"##name\t5-en-en-inline.tmx\n"
				"##sourceLang\tEnglish\n"
				"save file as\tclick Save now\n"
				"picture\tan image &amp; more\n"
				"nested\ta b c d e\n"
				"footnote\ta note in a page\n"
				"comment\tbefore after\n"
			),
		)


if __name__ == "__main__":
	unittest.main()
