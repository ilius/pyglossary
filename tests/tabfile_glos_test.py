import unittest
from os.path import join

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary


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

	def test_read_utf8_bom(self):
		# Some text editors on Windows start a UTF-8 file with a BOM
		for rows in (
			"apple\ta fruit\nzebra\tan animal\n",
			"##name\tTest\napple\ta fruit\nzebra\tan animal\n",
		):
			with self.subTest(rows=rows):
				fpath = self.newTempFilePath("2-en-en-bom.txt")
				with open(fpath, mode="w", encoding="utf-8-sig") as file:
					file.write(rows)
				glos = self.glos = Glossary()
				glos.directRead(fpath, formatName="Tabfile")
				self.assertEqual(
					glos.getInfo("name"),
					"Test" if "#" in rows else "2-en-en-bom.txt",
				)
				self.assertEqual(
					[(entry.l_term, entry.defi) for entry in glos],
					[(["apple"], "a fruit"), (["zebra"], "an animal")],
				)


if __name__ == "__main__":
	unittest.main()
