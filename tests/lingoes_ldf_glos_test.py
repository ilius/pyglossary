import unittest

from glossary_v2_test import Glossary, TestGlossaryBase


class TestGlossaryLingoesLDF(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"4-bar.ldf": "b1aa776d",
			"100-en-fa.ldf": "06cfedaa",
		}

	def convert_txt_ldf(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.ldf",
			compareText="" if sha1sum else f"{fname2}.ldf",
			sha1sum=sha1sum,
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
			"4-bar",
			"4-bar",
		)

	def test_convert_txt_ldf_2(self):
		self.convert_txt_ldf(
			"100-en-fa",
			"100-en-fa",
			sha1sum="05b3ee2c1e3e938294b779776dc7dd56fc202041",
		)

	def test_convert_ldf_txt_1(self):
		self.convert_ldf_txt(
			"4-bar",
			"4-bar",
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
