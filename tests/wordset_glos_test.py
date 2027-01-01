import json
import os
import unittest
from os.path import join

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary


class TestGlossaryWordset(TestGlossaryBase):
	def convert_wordset_txt(self, data: dict) -> str:
		inputDir = join(self.tempDir, "wordset")
		os.mkdir(inputDir)
		with open(join(inputDir, "a.json"), mode="w", encoding="utf-8") as file:
			json.dump(data, file)
		outputFilename = self.newTempFilePath("wordset.txt")
		glos = self.glos = Glossary()
		res = glos.convert(
			ConvertArgs(
				inputFilename=inputDir,
				outputFilename=outputFilename,
				inputFormat="Wordset",
				outputFormat="Tabfile",
			),
		)
		self.assertEqual(outputFilename, res)
		with open(outputFilename, encoding="utf-8") as file:
			return file.read()

	def test_convert_wordset_txt_escape(self):
		text = self.convert_wordset_txt(
			{
				"ampersand": {
					"word": "ampersand",
					"meanings": [
						{
							"id": "1",
							"def": 'the character "&", as in <b>',
							"example": "write a & b",
							"speech_part": "noun",
						},
					],
				},
			},
		)
		self.assertIn(
			"ampersand\t"
			'<p><font color="green">noun</font><br>'
			'the character "&amp;", as in &lt;b&gt;<br>'
			"<i>write a &amp; b</i></p>\n",
			text,
		)


if __name__ == "__main__":
	unittest.main()
