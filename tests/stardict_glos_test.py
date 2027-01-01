import gzip
import os
import sys
import unittest
from os.path import abspath, dirname, isdir, isfile, join
from unittest.mock import patch

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_errors_test import TestGlossaryErrorsBase

from pyglossary.glossary_v2 import ConvertArgs, Error, Glossary
from pyglossary.plugins.stardict.reader import Reader
from pyglossary.plugins.stardict.writer import Writer
from pyglossary.utils.text_utils import uint32ToBytes

__all__ = ["TestGlossaryStarDictBase"]


class TestGlossaryStarDictBase(TestGlossaryErrorsBase):
	def convert_txt_stardict(  # noqa: PLR0913
		self,
		fname,
		sdDirName,
		syn=True,
		dictzip=False,
		config=None,
		writeOptions=None,
		info=None,
		**convertArgs,
	):
		binExtList = ["idx", "dict"]
		if syn:
			binExtList.append("syn")

		inputFilename = self.downloadFile(f"{fname}.txt")
		outputFilename = self.newTempFilePath(f"{fname}.ifo")
		otherFiles = {ext: self.newTempFilePath(f"{fname}.{ext}") for ext in binExtList}

		glos = self.glos = Glossary()
		if info:
			for key, value in info.items():
				glos.setInfo(key, value)

		if config is not None:
			glos.config = config

		if writeOptions is None:
			writeOptions = {}
		writeOptions["dictzip"] = dictzip

		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				writeOptions=writeOptions,
				**convertArgs,
			)
		)
		self.assertEqual(outputFilename, result)

		self.compareTextFiles(
			outputFilename,
			self.downloadFile(f"{sdDirName}/{fname}.ifo"),
		)

		for ext in binExtList:
			self.compareBinaryFiles(
				otherFiles[ext],
				self.downloadFile(f"{sdDirName}/{fname}.{ext}"),
			)

	def convert_txt_stardict_zip(  # noqa: PLR0913
		self,
		fname,
		sha1sumDict,
		dictzip=False,
		config=None,
		**convertArgs,
	):
		inputFilename = self.downloadFile(f"{fname}.txt")
		outputFilename = self.newTempFilePath(f"{fname}.zip")

		glos = self.glos = Glossary()

		if config is not None:
			glos.config = config

		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				outputFormat="Stardict",
				writeOptions={
					"dictzip": dictzip,
				},
				**convertArgs,
			)
		)
		self.assertEqual(outputFilename, result)

		self.checkZipFileSha1sum(
			outputFilename,
			sha1sumDict=sha1sumDict,
		)

	def convert_stardict_txt(
		self,
		inputFname: str,
		inputDirName: str,
		outputFname: str,
		testId: str,
		syn=True,
		**convertArgs,
	):
		binExtList = ["idx", "dict"]
		if syn:
			binExtList.append("syn")
		for ext in binExtList:
			self.downloadFile(f"{inputDirName}/{inputFname}.{ext}")

		inputFilename = self.downloadFile(f"{inputDirName}/{inputFname}.ifo")
		outputFilename = self.newTempFilePath(
			f"{inputFname}-{testId}.txt",
		)
		expectedFilename = self.downloadFile(f"{outputFname}.txt")
		glos = self.glos = Glossary()

		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				**convertArgs,
			)
		)
		self.assertEqual(outputFilename, result)

		self.compareTextFiles(outputFilename, expectedFilename)


class TestGlossaryStarDict(TestGlossaryStarDictBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryErrorsBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"004-bar.sd/004-bar.dict": "9ea397f8",
			"004-bar.sd/004-bar.idx": "cf9440cf",
			"004-bar.sd/004-bar.ifo": "ada870e4",
			"004-bar.sd/004-bar.syn": "286b17bf",
			"100-en-de-v4-sd-v2/100-en-de-v4.dict": "5a97476f",
			"100-en-de-v4-sd-v2/100-en-de-v4.idx": "a99f29d2",
			"100-en-de-v4-sd-v2/100-en-de-v4.ifo": "2120708c",
			"100-en-fa-sd-v2/100-en-fa.dict": "223a0d1d",
			"100-en-fa-sd-v2/100-en-fa.idx": "6df43378",
			"100-en-fa-sd-v2/100-en-fa.ifo": "bb916827",
			"100-en-fa-sd-v2/100-en-fa.syn": "1160fa0b",
			"100-en-fa-sd-v2.txt": "0b8b2ac0",
			"100-en-fa-sd-nostt/100-en-fa.dict": "efdfaf68",
			"100-en-fa-sd-nostt/100-en-fa.idx": "dbfbce1e",
			"100-en-fa-sd-nostt/100-en-fa.ifo": "77d3b180",
			"100-en-fa-sd-nostt/100-en-fa.syn": "1160fa0b",
			# FIXME: remove empty description line from 100-en-fa.ifo
			# stardict-mixed-types-1.ifo, "stardict-mixed-types-2.ifo
			"100-ja-en.sd/100-ja-en.dict": "39715f01",
			"100-ja-en.sd/100-ja-en.idx": "adf0e552",
			"100-ja-en.sd/100-ja-en.ifo": "b01e368c",
			"100-ja-en.sd/100-ja-en.syn": "76e6df95",
			"300-ru-en.txt": "77cfee2f",
			"300-ru-en.sd/300-ru-en.dict": "8be7fa4c",
			"300-ru-en.sd/300-ru-en.idx": "1cd30f1a",
			"300-ru-en.sd/300-ru-en.ifo": "0b135812",
			"300-ru-en.sd/300-ru-en.syn": "87ee3372",
			"stardict-mixed-types-2.sd/stardict-mixed-types-2.dict": "2e43237a",
			"stardict-mixed-types-2.sd/stardict-mixed-types-2.idx": "65a1f9fc",
			"stardict-mixed-types-2.sd/stardict-mixed-types-2.ifo": "e1063b84",
			"stardict-mixed-types-2.sd.txt": "94de4bc6",
			"002-plain-html.txt": "75484314",
			"002-plain-html.sd/002-plain-html.dict": "2e9d20d8",
			"002-plain-html.sd/002-plain-html.idx": "3956ad72",
			"002-plain-html.sd/002-plain-html.ifo": "1991f125",
			"004-plain-html-alts.txt": "505d4675",
			"004-plain-html-alts.sd/004-plain-html-alts.dict": "889f11f8",
			"004-plain-html-alts.sd/004-plain-html-alts.idx": "edbe368d",
			"004-plain-html-alts.sd/004-plain-html-alts.ifo": "b9b92fa3",
			"004-plain-html-alts.sd/004-plain-html-alts.syn": "c07f7111",
		}

	def test_convert_txt_stardict_0(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-v2",
			config={"auto_sqlite": True},
			direct=True,
		)
		self.assertLogWarning(
			"Ignoring --direct,"
			" direct mode is not possible when sorting is needed,"
			" falling back to indirect mode",
		)

	def test_convert_txt_stardict_1(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"100-en-fa",
				"100-en-fa-sd-v2",
				sqlite=sqlite,
			)

	def test_convert_txt_stardict_0_sametypeseq1(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-nostt",
			writeOptions={
				"sametypesequence": "-",
			},
		)

	def test_convert_txt_stardict_0_sametypeseq2(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-v2",
			writeOptions={
				"sametypesequence": None,  # same as "" means auto
			},
		)

	def test_convert_txt_stardict_1_zip(self):
		sha1sumDict = {
			"100-en-fa.dict": "1e462e829f9e2bf854ceac2ef8bc55911460c79e",
			"100-en-fa.idx": "943005945b35abf3a3e7b80375c76daa87e810f0",
			"100-en-fa.ifo": "bf12a932385f54dfcf5ab023d89a8dbd7091e60f",
			"100-en-fa.syn": "fcefc76628fed18b84b9aa83cd7139721b488545",
		}
		for sqlite in (None, False, True):
			self.convert_txt_stardict_zip(
				"100-en-fa",
				sha1sumDict=sha1sumDict,
				sqlite=sqlite,
			)

	def test_convert_txt_stardict_2(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"004-bar",
				"004-bar.sd",
				sqlite=sqlite,
			)

	def test_convert_txt_stardict_3(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"100-en-de-v4",
				"100-en-de-v4-sd-v2",
				syn=False,
				sqlite=sqlite,
			)

	def test_convert_txt_stardict_4(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"100-ja-en",
				"100-ja-en.sd",
				syn=True,
				sqlite=sqlite,
			)

	def test_convert_txt_stardict_5(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"300-ru-en",
				"300-ru-en.sd",
				syn=True,
				sqlite=sqlite,
			)

	def test_convert_txt_stardict_sqlite_no_alts(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-v2",
			config={"enable_alts": False},
			sqlite=True,
		)
		self.assertLogWarning(
			"SQLite mode only works with enable_alts=True, force-enabling it.",
		)

	def test_convert_stardict_txt_1(self):
		self.convert_stardict_txt(
			"100-en-fa",
			"100-en-fa-sd-v2",
			"100-en-fa-sd-v2",
			"1",
		)

	def test_convert_stardict_txt_mixed_types_1(self):
		self.convert_stardict_txt(
			"stardict-mixed-types-2",
			"stardict-mixed-types-2.sd",
			"stardict-mixed-types-2.sd",
			"mixed-types-1",
			syn=False,
		)

	def test_convert_stardict_txt_mixed_types_2(self):
		self.convert_stardict_txt(
			"stardict-mixed-types-2",
			"stardict-mixed-types-2.sd",
			"stardict-mixed-types-2.sd",
			"mixed-types-1",
			syn=False,
			readOptions={"xdxf_to_html": False},
		)

	def test_convert_stardict_txt_types_lwp(self):
		self.convert_stardict_txt(
			"3-en-en-lwp",
			"3-en-en-lwp.sd",
			"3-en-en-lwp",
			"types-lwp",
			syn=False,
		)

	def test_convert_txt_stardict_general_1(self):
		self.convert_txt_stardict(
			"002-plain-html",
			"002-plain-html.sd",
			syn=False,
		)

	def test_convert_txt_stardict_general_2(self):
		self.convert_txt_stardict(
			"004-plain-html-alts",
			"004-plain-html-alts.sd",
			syn=True,
		)

	def test_write_to_new_dir_with_trailing_sep(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["word"], "defi"))

		dirPath = self.newTempFilePath("sd-trailing-sep")
		outputFilename = dirPath + os.sep

		result = glos.write(
			outputFilename,
			formatName="Stardict",
			sametypesequence="m",
		)

		self.assertTrue(isdir(outputFilename))
		self.assertEqual(result, outputFilename)
		self.assertTrue(isfile(join(dirPath, "sd-trailing-sep.ifo")))
		self.assertTrue(isfile(join(dirPath, "sd-trailing-sep.idx")))
		self.assertTrue(isfile(join(dirPath, "sd-trailing-sep.dict")))

	def test_write_to_existing_dir_with_trailing_sep(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["word"], "defi"))

		dirPath = self.newTempFilePath("sd-existing-dir")
		os.makedirs(dirPath)
		outputFilename = dirPath + os.sep

		result = glos.write(
			outputFilename,
			formatName="Stardict",
			sametypesequence="m",
		)

		self.assertEqual(result, outputFilename)
		self.assertTrue(isfile(join(dirPath, "sd-existing-dir.ifo")))

	def test_write_creates_missing_parent_dir(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["word"], "defi"))

		parentDir = self.newTempFilePath("sd-missing-parent")
		outputFilename = join(parentDir, "out.ifo")

		result = glos.write(
			outputFilename,
			formatName="Stardict",
			sametypesequence="m",
		)

		self.assertTrue(isdir(parentDir))
		self.assertEqual(result, outputFilename)
		self.assertTrue(isfile(outputFilename))

	def test_convert_stardict_txt_res_dirs(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["test"], "test defi"))
		glos.addEntry(glos.newDataEntry("img/icon.png", b"PNG"))
		glos.addEntry(glos.newDataEntry("audio/en/hello.mp3", b"MP3"))

		outputFilename = self.newTempFilePath("nested-res.ifo")
		glos.write(outputFilename, formatName="Stardict", sqlite=False)

		glos2 = self.glos = Glossary()
		glos2.directRead(outputFilename)
		dataFileNames = sorted(entry.getFileName() for entry in glos2 if entry.isData())
		self.assertEqual(
			dataFileNames,
			["audio/en/hello.mp3", "img/icon.png"],
		)

	def test_read_from_directory(self):
		dirPath = self.newTempFilePath("stardict-dir")
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["hello"], "world"))
		glos.write(dirPath + os.sep, formatName="Stardict", sametypesequence="m")

		for inputPath in (dirPath, dirPath + os.sep):
			glos = self.glos = Glossary()
			self.assertTrue(glos.directRead(inputPath, formatName="Stardict"))
			self.assertEqual([entry.s_word for entry in glos], ["hello"])


class TestGlossaryErrorsStarDict(TestGlossaryErrorsBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryErrorsBase.__init__(self, *args, **kwargs)

	def test_convert_from_stardict_invalid_sametypesequence(self):
		fname = "foobar"
		inputFilename = self.newTempFilePath(f"{fname}.ifo")
		outputFilename = self.newTempFilePath(f"{fname}.txt")

		with open(inputFilename, mode="w", encoding="utf-8") as file:
			file.write(
				"""StarDict's dict ifo file
version=3.0.0
bookname=Test
wordcount=123
idxfilesize=1234
sametypesequence=abcd
""",
			)

		glos = self.glos = Glossary()

		with self.assertRaisesRegex(
			Error,
			"Invalid sametypesequence = 'abcd'",
		):
			glos.convert(
				ConvertArgs(
					inputFilename=inputFilename,
					outputFilename=outputFilename,
				)
			)

		# self.assertLogCritical(f"Reading file {relpath(inputFilename)!r} failed.")

	def writeStardictFixture(
		self,
		basename,
		records,
		dictBytes,
		sametypesequence=None,
		dictzip=False,
	):
		ifoPath = self.newTempFilePath(f"{basename}.ifo")
		idxPath = self.newTempFilePath(f"{basename}.idx")
		dictPath = self.newTempFilePath(
			f"{basename}.dict.dz" if dictzip else f"{basename}.dict",
		)

		idxBytes = b""
		for term, offset, size in records:
			idxBytes += term + b"\x00" + uint32ToBytes(offset) + uint32ToBytes(size)

		ifoLines = [
			"StarDict's dict ifo file",
			"version=3.0.0",
			f"bookname={basename}",
			f"wordcount={len(records)}",
			f"idxfilesize={len(idxBytes)}",
		]
		if sametypesequence is not None:
			ifoLines.append(f"sametypesequence={sametypesequence}")
		with open(ifoPath, mode="w", encoding="utf-8") as file:
			file.write("\n".join(ifoLines) + "\n")
		with open(idxPath, mode="wb") as file:
			file.write(idxBytes)
		if dictzip:
			with gzip.open(dictPath, mode="wb") as file:
				file.write(dictBytes)
		else:
			with open(dictPath, mode="wb") as file:
				file.write(dictBytes)

		return ifoPath

	def test_read_stardict_empty_index(self):
		inputFilename = self.writeStardictFixture(
			"empty-index",
			records=[],
			dictBytes=b"",
		)

		glos = self.glos = Glossary()
		glos.directRead(inputFilename)
		self.assertEqual(list(glos), [])
		self.assertLogWarning("indexData is empty")

	def test_read_stardict_corrupted_entries(self):
		dictBytes = b"mhello\x00" + b"\x01bad\x00"
		shortSize = len(dictBytes) + 10
		inputFilename = self.writeStardictFixture(
			"corrupted-entries",
			records=[
				(b"", 0, 7),
				(b"ok", 0, 7),
				(b"corrupt", 7, 5),
				(b"short", 0, shortSize),
			],
			dictBytes=dictBytes,
		)

		glos = self.glos = Glossary()
		glos.directRead(inputFilename)
		entries = list(glos)

		self.assertEqual([entry.s_term for entry in entries], ["ok"])
		self.assertEqual(entries[0].defi, "hello")
		self.assertLogError("Data file is corrupted. Word b'corrupt'")
		self.assertLogError("Unable to read definition for word b'short'")

	def test_read_stardict_dictzip_bad_offset(self):
		inputFilename = self.writeStardictFixture(
			"dictzip-bad-offset",
			records=[(b"badoffset", 100000, 1)],
			dictBytes=b"hello",
			dictzip=True,
		)

		glos = self.glos = Glossary()
		glos.directRead(inputFilename)
		self.assertEqual(list(glos), [])
		self.assertLogError("Unable to read definition for word b'badoffset'")

	def test_iter_reader_not_open(self):
		reader = Reader(Glossary())
		with self.assertRaisesRegex(
			RuntimeError,
			"iterating over a reader while it's not open",
		):
			next(iter(reader))


class TestGlossaryStarDictSplit(TestGlossaryErrorsBase):
	def test_write_splits_when_dict_exceeds_size_limit(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "Split Test")

		for i in range(3):
			glos.addEntry(glos.newEntry([f"word{i}"], "x" * 20))

		outputFilename = self.newTempFilePath("split-test.ifo")
		part1Filename = self.newTempFilePath("split-test.1.ifo")
		part2Filename = self.newTempFilePath("split-test.2.ifo")

		with patch.object(Writer, "dictMarkMax", return_value=50):
			glos.write(
				outputFilename,
				formatName="Stardict",
				sametypesequence="m",
			)

		for ext in ("ifo", "idx", "dict"):
			self.assertTrue(isfile(f"{outputFilename[:-4]}.{ext}"))
			self.assertTrue(isfile(f"{part1Filename[:-4]}.{ext}"))
			self.assertFalse(isfile(f"{part2Filename[:-4]}.{ext}"))

		with open(outputFilename, encoding="utf-8") as ifoFile:
			part0Ifo = ifoFile.read()
		with open(part1Filename, encoding="utf-8") as ifoFile:
			part1Ifo = ifoFile.read()

		self.assertIn("bookname=Split Test (part 1)", part0Ifo)
		self.assertIn("bookname=Split Test (part 2)", part1Ifo)
		self.assertIn("wordcount=2", part0Ifo)
		self.assertIn("wordcount=1", part1Ifo)

	def test_write_splits_with_max_file_size_option(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "Split Test")

		for i in range(3):
			glos.addEntry(glos.newEntry([f"word{i}"], "x" * 20))

		outputFilename = self.newTempFilePath("split-max-size.ifo")
		part1Filename = self.newTempFilePath("split-max-size.1.ifo")

		glos.write(
			outputFilename,
			formatName="Stardict",
			sametypesequence="m",
			max_file_size=50,
		)

		for ext in ("ifo", "idx", "dict"):
			self.assertTrue(isfile(f"{outputFilename[:-4]}.{ext}"))
			self.assertTrue(isfile(f"{part1Filename[:-4]}.{ext}"))

		with open(outputFilename, encoding="utf-8") as ifoFile:
			part0Ifo = ifoFile.read()
		with open(part1Filename, encoding="utf-8") as ifoFile:
			part1Ifo = ifoFile.read()

		self.assertIn("bookname=Split Test (part 1)", part0Ifo)
		self.assertIn("bookname=Split Test (part 2)", part1Ifo)
		self.assertIn("wordcount=2", part0Ifo)
		self.assertIn("wordcount=1", part1Ifo)

	def test_convert_splits_with_max_file_size_in_sqlite_mode(self):
		inputFilename = self.newTempFilePath("split-sqlite.txt")
		outputFilename = self.newTempFilePath("split-sqlite.ifo")
		with open(inputFilename, "w", encoding="utf-8") as file:
			file.writelines(f"word{i}|alt{i}\t{'x' * 20}\n" for i in range(3))

		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				outputFormat="Stardict",
				writeOptions={"sametypesequence": "m", "max_file_size": 30},
				sqlite=True,
			),
		)

		base = outputFilename[: -len(".ifo")]
		for i, partBase in enumerate((base, f"{base}.1", f"{base}.2")):
			with open(f"{partBase}.syn", "rb") as file:
				self.assertEqual(file.read(), f"alt{i}".encode() + bytes(5))

	def test_write_single_entry_too_big_raises(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["big"], "x" * 100))

		outputFilename = self.newTempFilePath("split-too-big.ifo")

		with patch.object(Writer, "dictMarkMax", return_value=50):
			with self.assertRaisesRegex(
				Error,
				"single entry definition is too big",
			):
				glos.write(
					outputFilename,
					formatName="Stardict",
					sametypesequence="m",
				)


if __name__ == "__main__":
	unittest.main()
