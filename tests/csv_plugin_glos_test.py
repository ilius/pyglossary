import os
import shutil
import sys
import threading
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


class TestGlossaryCSV(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"0-en-en-csv-comments.csv",
			"2-en-en-csv-edge.csv",
			"2-en-en-csv-edge.txt",
			"2-en-en-csv-edge-no-info.csv",
			"3-en-en-csv-escape.csv",
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-escaped.csv",
			"3-en-en-csv-escape-add_defi_format.csv",
			"3-en-en-csv-escape-no-info.csv",
			"3-en-en-csv-escape-word_title.csv",
		}
		self.dataFileCRC32 |= {
			"100-en-de-v4.csv": "2890fb3e",
			"100-en-fa.csv": "eb8b0474",
			"100-en-fa-semicolon.csv": "b3f04599",
			"100-ja-en.csv": "7af18cf3",
		}
		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_txt_csv(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.csv",
			compareText=f"{fname2}.csv",
			**convertArgs,
		)

	def convert_csv_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"{fname}.csv",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			**convertArgs,
		)

	def test_convert_txt_csv_1(self):
		self.convert_txt_csv("100-en-fa", "100-en-fa")

	def test_convert_txt_csv_2(self):
		self.convert_txt_csv("100-en-de-v4", "100-en-de-v4")

	def test_convert_txt_csv_3(self):
		self.convert_txt_csv("100-ja-en", "100-ja-en")

	def test_convert_txt_csv_4(self):
		self.convert_txt_csv(
			"100-en-fa",
			"100-en-fa-semicolon",
			writeOptions={"delimiter": ";"},
		)

	def test_convert_csv_txt_1(self):
		self.convert_csv_txt(
			"100-en-fa",
			"100-en-fa",
			infoOverride={"input_file_size": None},
		)

	def test_convert_csv_txt_2(self):
		self.convert_csv_txt(
			"100-en-de-v4",
			"100-en-de-v4",
		)

	def test_convert_csv_txt_3(self):
		self.convert_csv_txt(
			"100-ja-en",
			"100-ja-en",
			infoOverride={"input_file_size": None},
		)

	def test_convert_txt_csv_5(self):
		self.convert_csv_txt(
			"100-en-fa-semicolon",
			"100-en-fa",
			readOptions={"delimiter": ";"},
			infoOverride={"input_file_size": None},
		)

	def test_convert_txt_csv_no_res_dir(self):
		inputFilename = self.downloadFile("100-en-fa.txt")
		outputFilename = self.newTempFilePath("100-en-fa-no-res.csv")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename,
				outputFilename=outputFilename,
			),
		)
		self.assertFalse(isdir(f"{outputFilename}_res"))

	def test_convert_csv_txt_escape(self):
		self.convert(
			"3-en-en-csv-escape.csv",
			"3-en-en-csv-escape-out.txt",
			compareText="3-en-en-csv-escape.txt",
		)

	def test_convert_txt_csv_escape(self):
		self.convert(
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-out.csv",
			compareText="3-en-en-csv-escape-escaped.csv",
			infoOverride={"input_file_size": None},
		)

	def test_convert_csv_txt_edge_rows(self):
		self.convert(
			"2-en-en-csv-edge.csv",
			"2-en-en-csv-edge-out.txt",
			compareText="2-en-en-csv-edge.txt",
		)

	def test_convert_txt_csv_add_defi_format(self):
		self.convert(
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-add_defi_format-out.csv",
			compareText="3-en-en-csv-escape-add_defi_format.csv",
			writeOptions={"add_defi_format": True},
			infoOverride={"input_file_size": None},
		)

	def test_convert_csv_txt_add_defi_format(self):
		self.convert(
			"3-en-en-csv-escape-add_defi_format.csv",
			"3-en-en-csv-escape-add_defi_format-out.txt",
			compareText="3-en-en-csv-escape.txt",
			readOptions={"defi_format": True},
		)

	def test_convert_txt_csv_word_title(self):
		self.convert(
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-word_title-out.csv",
			compareText="3-en-en-csv-escape-word_title.csv",
			writeOptions={"word_title": True},
			infoOverride={"input_file_size": None},
		)

	def test_convert_csv_txt_no_info(self):
		self.convert(
			"2-en-en-csv-edge.csv",
			"2-en-en-csv-edge-no-info-out.csv",
			compareText="2-en-en-csv-edge-no-info.csv",
			writeOptions={"enable_info": False},
		)

	def test_convert_txt_csv_encoding_normalized(self):
		self.convert(
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-encoding-normalized-out.csv",
			compareText="3-en-en-csv-escape-escaped.csv",
			writeOptions={"encoding": "UTF-8"},
			infoOverride={"input_file_size": None},
		)

	def test_convert_txt_csv_encoding_future_typing(self):
		self.convert(
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-encoding-future-typing-out.csv",
			compareText="3-en-en-csv-escape-escaped.csv",
			writeOptions={"encoding": "future_typing"},
			infoOverride={"input_file_size": None},
		)

	def test_convert_txt_csv_removes_empty_res_dir(self):
		outputFilename = self.newTempFilePath("3-en-en-csv-escape-empty-res.csv")
		os.makedirs(f"{outputFilename}_res")
		self.convert(
			"3-en-en-csv-escape.txt",
			"3-en-en-csv-escape-empty-res.csv",
			compareText="3-en-en-csv-escape-escaped.csv",
			infoOverride={"input_file_size": None},
		)
		self.assertFalse(isdir(f"{outputFilename}_res"))

	def test_convert_csv_csv_with_resources(self):
		from pyglossary.plugins.csv_plugin.reader import Reader

		inputFilename = self.newTempFilePath("2-en-en-csv-edge.csv")
		shutil.copyfile(
			join(testLocalDataDir, "2-en-en-csv-edge.csv"),
			inputFilename,
		)
		os.makedirs(join(f"{inputFilename}_res", "sub"))
		with open(join(f"{inputFilename}_res", "sub", "image.png"), "wb") as file:
			file.write(b"image")

		outputFilename = self.newTempFilePath("2-en-en-csv-edge-res.csv")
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

		outputNoResFilename = self.newTempFilePath("2-en-en-csv-edge-no-res.csv")
		glos = self.glos = Glossary(ui=DummyUI())
		glos.convert(
			ConvertArgs(
				inputFilename,
				outputFilename=outputNoResFilename,
				writeOptions={"resources": False},
			),
		)
		self.assertFalse(isdir(f"{outputNoResFilename}_res"))

		reader = Reader(Glossary())
		reader.open(inputFilename)
		self.assertEqual(reader.countResourceFiles(), 0)
		reader.close()

	@unittest.skipUnless(hasattr(os, "mkfifo"), "mkfifo is not available")
	def test_convert_nonseekable_csv(self):
		fifoFilename = join(self.tempDir, "2-en-en-csv-edge.csv")
		os.mkfifo(fifoFilename)
		with open(join(testLocalDataDir, "2-en-en-csv-edge.csv"), "rb") as file:
			data = file.read()

		def writeFifo():
			with open(fifoFilename, "wb") as file:
				file.write(data)

		thread = threading.Thread(target=writeFifo, daemon=True)
		thread.start()

		glos = self.glos = Glossary(ui=DummyUI())
		glos.directRead(fifoFilename)
		self.assertEqual(
			[entry.l_term[0] for entry in glos],
			["apple", "banana"],
		)
		thread.join()

	def test_reader_edge_rows(self):
		from pyglossary.plugins.csv_plugin.reader import Reader

		reader = Reader(Glossary())
		with self.assertRaises(RuntimeError):
			next(iter(reader))

		reader.open(join(testLocalDataDir, "2-en-en-csv-edge.csv"))
		self.assertEqual(reader.countResourceFiles(), 0)
		self.assertEqual(len(reader), 9)

		entries = list(reader)
		self.assertEqual(len(entries), 4)
		self.assertEqual(
			[entry.l_term[0] for entry in entries if entry is not None],
			["apple", "banana"],
		)
		self.assertEqual(len(reader), 4)
		reader.close()

		with self.assertRaises(RuntimeError):
			next(iter(reader))

	def test_reader_comments_only(self):
		from pyglossary.plugins.csv_plugin.reader import Reader

		glos = self.glos = Glossary()
		reader = Reader(glos)
		reader.open(join(testLocalDataDir, "0-en-en-csv-comments.csv"))
		self.assertEqual(list(reader), [])
		self.assertEqual(glos.getInfo("name"), "CSV comments only")
		reader.close()

	def test_reader_internal_edge_branches(self):
		import gzip

		from pyglossary.plugins.csv_plugin.reader import Reader

		reader = Reader(Glossary())
		reader._file = None
		reader.close()

		class BrokenFile:
			def close(self):
				raise RuntimeError("close failed")

		reader = Reader(Glossary())
		reader._file = BrokenFile()
		reader.close()

		gzipFilename = self.newTempFilePath("3-en-en-csv-escape.csv.gz")
		with (
			open(join(testLocalDataDir, "3-en-en-csv-escape.csv"), "rb") as src,
			gzip.open(gzipFilename, "wb") as dst,
		):
			shutil.copyfileobj(src, dst)
		reader = Reader(Glossary())
		reader.open(gzipFilename)
		reader._file = reader._file.fileobj
		self.assertEqual(len(reader), 0)
		reader.close()

		reader = Reader(Glossary())
		with self.assertRaises(RuntimeError):
			next(reader._iterRows())

	def test_write_empty_terms(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry([], "empty"))
		glos.addEntry(glos.newEntry(["apple"], "def"))
		outputFilename = self.newTempFilePath("empty-terms.csv")
		glos.write(outputFilename, formatName="Csv")
		with open(outputFilename, encoding="utf-8") as file:
			self.assertEqual(file.read(), '"apple","def"\n')

	def test_read_utf8_bom(self):
		# Excel starts a "CSV UTF-8" file with a BOM
		for rows in (
			'"apple","a fruit"\nzebra,an animal\n',
			'"#name","Test"\napple,a fruit\nzebra,an animal\n',
		):
			with self.subTest(rows=rows):
				fpath = self.newTempFilePath("2-en-en-bom.csv")
				with open(fpath, mode="w", encoding="utf-8-sig") as file:
					file.write(rows)
				glos = self.glos = Glossary()
				glos.directRead(fpath, formatName="Csv")
				self.assertEqual(
					glos.getInfo("name"),
					"Test" if "#" in rows else "2-en-en-bom.csv",
				)
				self.assertEqual(
					[(entry.l_term, entry.defi) for entry in glos],
					[(["apple"], "a fruit"), (["zebra"], "an animal")],
				)


if __name__ == "__main__":
	unittest.main()
