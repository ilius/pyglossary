import os
import shutil
import sys
import unittest
from os.path import abspath, dirname, isdir, isfile, join

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import (
	TestGlossaryBase,
	testLocalDataDir,
)

from pyglossary.glossary_v2 import ConvertArgs, Glossary


class DummyUI:
	def progressInit(self, *args, **kwargs):
		pass

	def progress(self, *args, **kwargs):
		pass

	def progressEnd(self, *args, **kwargs):
		pass


class TestGlossaryGetttestPo(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"4-en-en.po",
			"4-en-en.po.txt",
			"5-en-en-context-plural.po",
			"5-en-en-context-plural.po.txt",
			"5-en-en-context-plural-no-alts.po.txt",
		}
		self.dataFileCRC32 |= {
			"100-en-fa.po": "694de186",
			"100-en-fa.po.txt": "f0c3ea53",
		}

		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_txt_po(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.po",
			compareText=f"{fname2}.po",
			**convertArgs,
		)

	def convert_po_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.po",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			**convertArgs,
		)

	def test_convert_txt_po_1(self):
		self.convert_txt_po("100-en-fa", "100-en-fa")

	# TODO
	def test_convert_po_txt_1(self):
		self.convert_po_txt(
			"100-en-fa",
			"100-en-fa.po",
			infoOverride={"input_file_size": None},
		)

	def test_convert_po_txt_local(self):
		self.convert_po_txt(
			"4-en-en",
			"4-en-en.po",
			infoOverride={"input_file_size": None},
		)

	def test_convert_po_txt_no_alts(self):
		self.convert_po_txt(
			"4-en-en",
			"4-en-en.po",
			config={"enable_alts": False},
			infoOverride={"input_file_size": None},
		)

	def test_convert_po_txt_context_plural(self):
		self.convert_po_txt(
			"5-en-en-context-plural",
			"5-en-en-context-plural.po",
			infoOverride={"input_file_size": None},
		)

	def test_convert_po_txt_context_plural_no_alts(self):
		self.convert_po_txt(
			"5-en-en-context-plural",
			"5-en-en-context-plural-no-alts.po",
			config={"enable_alts": False},
			infoOverride={"input_file_size": None},
		)

	def test_convert_txt_po_single_term_with_bar(self):
		# A term without alternates must be escaped too, or the reader splits it at "|"
		lines = ["\\|\\|\tor", "a\\|b|c\talternates", "x\\|y\tz", "c:\\\\d\tpath"]
		inputFpath = self.newTempFilePath("in.txt")
		with open(inputFpath, mode="w", encoding="utf-8") as file:
			file.write("\n".join(lines) + "\n")
		poFpath = self.newTempFilePath("out.po")
		outputFpath = self.newTempFilePath("out.txt")
		for src, dst in ((inputFpath, poFpath), (poFpath, outputFpath)):
			glos = self.glos = Glossary()
			glos.convert(
				ConvertArgs(inputFilename=src, outputFilename=dst, sort=False),
			)
		with open(outputFpath, encoding="utf-8") as file:
			result = [line for line in file.read().splitlines() if line[:2] != "##"]
		self.assertEqual(result, lines)

	def test_reader_unterminated_quote(self):
		from pyglossary.plugins.gettext_po.reader import Reader

		inputFilename = self.newTempFilePath("4-en-en-unterminated.po")
		with open(inputFilename, mode="w", encoding="utf-8") as file:
			file.write('msgid "unterminated\nmsgstr "value"\n')

		reader = Reader(Glossary())
		reader.open(inputFilename)
		with self.assertRaises(ValueError):
			list(reader)
		reader.close()

	def test_reader_whitespace_and_no_space_keywords(self):
		from pyglossary.plugins.gettext_po.reader import Reader

		inputFilename = self.newTempFilePath("2-en-en-whitespace.po")
		with open(inputFilename, mode="w", encoding="utf-8") as file:
			file.write(
				'msgctxt\t"menu"\n'
				'msgid\t"open"\n'
				'msgstr\t"show"\n'
				"\n"
				'msgid "goose"\n'
				'msgid_plural\t"geese"\n'
				'msgstr[0]"a large bird"\n'
				'msgstr[1]\t"large birds"\n',
			)

		reader = Reader(Glossary())
		reader.open(inputFilename)
		entries = list(reader)
		reader.close()
		self.assertEqual(
			[(entry.l_term, entry.defi) for entry in entries],
			[
				(["open (menu)"], "show"),
				(["goose", "geese"], "a large bird\nlarge birds"),
			],
		)

	def test_reader_missing_msgid_after_indexed_msgstr(self):
		from pyglossary.plugins.gettext_po.reader import Reader

		inputFilename = self.newTempFilePath("1-en-en-missing-msgid.po")
		with open(inputFilename, mode="w", encoding="utf-8") as file:
			file.write(
				'msgid "goose"\n'
				'msgid_plural "geese"\n'
				'msgstr[0] "a large bird"\n'
				'msgstr "missing msgid"\n',
			)

		reader = Reader(Glossary())
		reader.open(inputFilename)
		with self.assertLogs("pyglossary", level="ERROR") as logs:
			entries = list(reader)
		reader.close()
		self.assertTrue(any("msgid omitted!" in line for line in logs.output))
		self.assertEqual(
			[(entry.l_term, entry.defi) for entry in entries],
			[(["goose", "geese"], "missing msgid")],
		)

	def test_convert_po_po_with_resources(self):
		from pyglossary.plugins.gettext_po.reader import Reader

		inputFilename = self.newTempFilePath("4-en-en-res.po")
		shutil.copyfile(
			join(testLocalDataDir, "4-en-en.po"),
			inputFilename,
		)
		os.makedirs(join(f"{inputFilename}_res", "sub"))
		with open(join(f"{inputFilename}_res", "sub", "image.png"), "wb") as file:
			file.write(b"image")

		outputFilename = self.newTempFilePath("4-en-en-res-out.po")
		glos = self.glos = Glossary(ui=DummyUI())
		glos.convert(
			ConvertArgs(
				inputFilename,
				outputFilename=outputFilename,
			),
		)
		self.assertTrue(
			isfile(join(f"{outputFilename}_res", "sub", "image.png")),
		)

		reader = Reader(Glossary(ui=DummyUI()))
		reader.open(inputFilename)
		self.assertEqual(reader.countResourceFiles(), 1)
		self.assertEqual(len(reader), 6)
		self.assertEqual(len(reader), 6)
		reader.close()

		outputTxtFilename = self.newTempFilePath("4-en-en-res-out.txt")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename,
				outputFilename=outputTxtFilename,
			),
		)
		self.assertTrue(isfile(outputTxtFilename))

		outputNoResFilename = self.newTempFilePath("4-en-en-no-res-out.po")
		glos = self.glos = Glossary(ui=DummyUI())
		glos.convert(
			ConvertArgs(
				inputFilename,
				outputFilename=outputNoResFilename,
				writeOptions={"resources": False},
			),
		)
		self.assertFalse(isdir(f"{outputNoResFilename}_res"))


if __name__ == "__main__":
	unittest.main()
