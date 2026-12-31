import os
import pathlib
import unittest

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary


class TestGlossaryDictOrg(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"5-fa-en.txt",
			"5-fa-en.dtxt",
		}

		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_txt_dict_org_source(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.dtxt",
			compareText=f"{fname2}.dtxt",
			**convertArgs,
		)

	def test_convert_txt_dict_org_source_fa_en(self):
		self.convert_txt_dict_org_source(
			"5-fa-en",
			"5-fa-en",
		)

	def convert_dict_org_source_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.dtxt",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			**convertArgs,
		)

	def test_convert_dict_org_source_txt_fa_en(self):
		self.convert_dict_org_source_txt(
			"5-fa-en",
			"5-fa-en",
		)

	def test_convert_dict_org_source_txt_en_en(self):
		inputText = (
			"This header text before the first headword is ignored.\n"
			"\n"
			":alpha:first line\n"
			"second line\n"
			"\n"
			"fourth line after a blank line\n"
			"\n"
			":beta:see :gamma: for details\n"
			"\n"
			":broken\n"
			":gamma:third entry\n"
		)
		expectedText = (
			"##name\t3-en-en.dtxt\n"
			"##sourceLang\tEnglish\n"
			"##targetLang\tEnglish\n"
			"alpha\tfirst line\\nsecond line\\n\\n"
			"fourth line after a blank line\n"
			"beta\tsee :gamma: for details\n"
			"gamma\tthird entry\n"
		)
		inputFilename = self.newTempFilePath("3-en-en.dtxt")
		pathlib.Path(inputFilename).write_text(inputText, encoding="utf-8")
		expectedFilename = self.newTempFilePath("3-en-en.expected.txt")
		pathlib.Path(expectedFilename).write_text(expectedText, encoding="utf-8")
		outputFilename = self.newTempFilePath("3-en-en-2.txt")
		glos = self.glos = Glossary()
		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
			),
		)
		self.assertEqual(result, outputFilename)
		self.compareTextFiles(outputFilename, expectedFilename)

	def test_convert_txt_dict_org_source_txt_alternates(self):
		inputText = "beta|b2|b 3\tsecond\nx\\|y\tbar in one headword\n"
		inputFilename = self.newTempFilePath("2-en-en-alts.txt")
		with open(inputFilename, "w", encoding="utf-8") as file:
			file.write(inputText)
		dtxtFilename = self.newTempFilePath("2-en-en-alts.dtxt")
		outputFilename = self.newTempFilePath("2-en-en-alts-2.txt")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=dtxtFilename,
			),
		)
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=dtxtFilename,
				outputFilename=outputFilename,
			),
		)
		glos = self.glos = Glossary()
		self.assertTrue(glos.directRead(outputFilename))
		self.assertEqual(
			[entry.l_term for entry in glos],
			[["beta", "b2", "b 3"], ["x|y"]],
		)

	def test_convert_txt_dict_org_source_txt_alternates_custom_separator(self):
		inputText = "beta|b2\tsecond\nx;   y\tthird\n"
		inputFilename = self.newTempFilePath("2-en-en-alts-sep.txt")
		with open(inputFilename, "w", encoding="utf-8") as file:
			file.write(inputText)
		dtxtFilename = self.newTempFilePath("2-en-en-alts-sep.dtxt")
		outputFilename = self.newTempFilePath("2-en-en-alts-sep-2.txt")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=dtxtFilename,
				writeOptions={"term_sep": ";   "},
			),
		)
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=dtxtFilename,
				outputFilename=outputFilename,
				readOptions={"term_sep": ";   "},
			),
		)
		glos = self.glos = Glossary()
		self.assertTrue(glos.directRead(outputFilename))
		self.assertEqual(
			[entry.l_term for entry in glos],
			[["beta", "b2"], ["x;   y"]],
		)


if __name__ == "__main__":
	unittest.main()
