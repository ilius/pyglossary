import unittest
from os.path import join

from glossary_v2_test import ConvertArgs, Glossary, TestGlossaryBase


class TestGlossaryTabfile(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

	def test_convert_tabfile_escaped_terms_round_trip(self):
		# The reader unescapes \t and \n in terms (and alt terms), so the
		# writer must escape them back; writing a raw tab/newline in a term
		# corrupts the entry on the next read (the part after the tab moves
		# into the definition, and a newline splits the entry in two).
		inputFpath = join(self.tempDir, "3-en-en.txt")
		with open(inputFpath, mode="w", encoding="utf-8") as file:
			file.write("a\\tb\tdef1\n")
			file.write("c\\nd|alt\\te\tdef2\n")
			file.write("plain\tdef3\n")
		outputFpath = self.newTempFilePath("3-en-en-2.txt")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputFpath,
				inputFormat="Tabfile",
				outputFilename=outputFpath,
				outputFormat="Tabfile",
				sort=False,
			),
		)
		with open(outputFpath, encoding="utf-8") as file:
			lines = [line.rstrip("\n") for line in file if not line.startswith("##")]
		self.assertEqual(
			lines,
			[
				"a\\tb\tdef1",
				"c\\nd|alt\\te\tdef2",
				"plain\tdef3",
			],
		)


if __name__ == "__main__":
	unittest.main()
