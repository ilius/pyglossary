import unittest

from glossary_v2_test import ConvertArgs, Glossary, TestGlossaryBase


class TestGlossaryLingoesLDF(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"004-bar.ldf": "b1aa776d",
			"100-en-fa.ldf": "503d1a9b",
		}

	def convert_txt_ldf(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.ldf",
			compareText=f"{fname2}.ldf",
			**convertArgs,
		)

	def convert_ldf_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.ldf",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			**convertArgs,
		)

	def test_convert_txt_ldf_1(self):
		self.convert_txt_ldf(
			"004-bar",
			"004-bar",
		)

	def test_convert_txt_ldf_2(self):
		self.convert_txt_ldf(
			"100-en-fa",
			"100-en-fa",
		)

	def test_convert_txt_ldf_single_term_with_bar(self):
		# A term without alternates must be escaped too, or the reader splits it at "|"
		lines = ["\\|\\|\tor", "a\\|b|c\talternates", "x\\|y\tz", "c:\\\\d\tpath"]
		inputFpath = self.newTempFilePath("in.txt")
		with open(inputFpath, mode="w", encoding="utf-8") as file:
			file.write("\n".join(lines) + "\n")
		ldfFpath = self.newTempFilePath("out.ldf")
		outputFpath = self.newTempFilePath("out.txt")
		for src, dst in ((inputFpath, ldfFpath), (ldfFpath, outputFpath)):
			glos = self.glos = Glossary()
			glos.convert(
				ConvertArgs(inputFilename=src, outputFilename=dst, sort=False),
			)
		with open(outputFpath, encoding="utf-8") as file:
			result = [line for line in file.read().splitlines() if line[:2] != "##"]
		self.assertEqual(result, lines)

	def test_convert_ldf_txt_1(self):
		self.convert_ldf_txt(
			"004-bar",
			"004-bar",
			infoOverride={
				"name": None,
				"input_file_size": None,
			},
		)

	def readEntries(
		self,
		text: str,
	) -> tuple[list[tuple[list[str], str]], Glossary]:
		fpath = self.newTempFilePath("test.ldf")
		with open(fpath, "w", encoding="utf-8") as file:
			file.write(text)
		glos = Glossary()
		glos.directRead(fpath)
		return [(entry.l_term, entry.defi) for entry in glos], glos

	def test_read_last_entry_without_empty_line(self) -> None:
		head = "###Title: Test\n###Author: Me\n\napple\na fruit\n\n"
		expected = [(["apple"], "a fruit"), (["zebra"], "an animal")]
		for tail in ("zebra\nan animal", "zebra\nan animal\n", "zebra\nan animal\n\n"):
			with self.subTest(tail=tail):
				entries, glos = self.readEntries(head + tail)
				self.assertEqual(entries, expected)
				self.assertEqual(glos.getInfo("title"), "Test")

	def test_read_hash_sign(self) -> None:
		entries, _ = self.readEntries(
			"###Title: Test\n\n#tag\na hash tag\n\nheading\nMarkdown:<br/>\n### x: y\n\n",
		)
		self.assertEqual(
			entries,
			[(["#tag"], "a hash tag"), (["heading"], "Markdown:\n\n### x: y")],
		)


if __name__ == "__main__":
	unittest.main()
