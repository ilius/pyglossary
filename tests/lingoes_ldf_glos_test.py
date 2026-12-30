import unittest

from glossary_v2_test import Glossary, TestGlossaryBase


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

	def test_convert_ldf_txt_1(self):
		self.convert_ldf_txt(
			"004-bar",
			"004-bar",
			infoOverride={
				"name": None,
				"input_file_size": None,
			},
		)

	def readEntries(self, text: str):
		fpath = self.newTempFilePath("test.ldf")
		with open(fpath, "w", encoding="utf-8") as file:
			file.write(text)
		glos = self.glos = Glossary()
		glos.directRead(fpath)
		return [(entry.l_term, entry.defi) for entry in glos]

	def test_read_last_entry_without_empty_line(self):
		head = "###Title: Test\n###Author: Me\n\napple\na fruit\n\n"
		expected = [(["apple"], "a fruit"), (["zebra"], "an animal")]
		for tail in ("zebra\nan animal", "zebra\nan animal\n", "zebra\nan animal\n\n"):
			with self.subTest(tail=tail):
				self.assertEqual(self.readEntries(head + tail), expected)
				self.assertEqual(self.glos.getInfo("title"), "Test")

	def test_read_hash_sign(self):
		self.assertEqual(
			self.readEntries(
				"###Title: Test\n\n#tag\na hash tag\n\nheading\nMarkdown:<br/>\n### x: y\n\n",
			),
			[(["#tag"], "a hash tag"), (["heading"], "Markdown:\n\n### x: y")],
		)


if __name__ == "__main__":
	unittest.main()
