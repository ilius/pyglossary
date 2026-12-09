import gzip
import os
import sys
import unittest
from os.path import abspath, dirname, isdir, isfile, join
from unittest.mock import patch

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

import pathlib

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
		sha1sumDict=None,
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

		if sha1sumDict:
			self.compareFileSha1(outputFilename, sha1sumDict["ifo"])
			for ext in binExtList:
				self.compareFileSha1(otherFiles[ext], sha1sumDict[ext])
			return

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

	def convert_stardict_txt(  # noqa: PLR0913
		self,
		inputFname: str,
		inputDirName: str,
		outputFname: str,
		testId: str,
		syn=True,
		sha1sum=None,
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
		expectedFilename = "" if sha1sum else self.downloadFile(f"{outputFname}.txt")
		glos = self.glos = Glossary()

		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				**convertArgs,
			)
		)
		self.assertEqual(outputFilename, result)

		if sha1sum:
			self.compareFileSha1(outputFilename, sha1sum)
		else:
			self.compareTextFiles(outputFilename, expectedFilename)


class TestGlossaryStarDict(TestGlossaryStarDictBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryErrorsBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"4-bar.sd/4-bar.dict": "9ea397f8",
			"4-bar.sd/4-bar.idx": "cf9440cf",
			"4-bar.sd/4-bar.ifo": "ada870e4",
			"4-bar.sd/4-bar.syn": "286b17bf",
			"100-en-de-v4-sd-v2/100-en-de-v4.dict": "5a97476f",
			"100-en-de-v4-sd-v2/100-en-de-v4.idx": "a99f29d2",
			"100-en-de-v4-sd-v2/100-en-de-v4.ifo": "2120708c",
			"100-en-fa-sd-v2/100-en-fa.dict": "223a0d1d",
			"100-en-fa-sd-v2/100-en-fa.idx": "6df43378",
			"100-en-fa-sd-v2/100-en-fa.ifo": "bb916827",
			"100-en-fa-sd-v2/100-en-fa.syn": "1160fa0b",
			"100-en-fa-sd-v2.txt": "e16799b5",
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
			"2-plain-html.txt": "75484314",
			"2-plain-html.sd/2-plain-html.dict": "2e9d20d8",
			"2-plain-html.sd/2-plain-html.idx": "3956ad72",
			"2-plain-html.sd/2-plain-html.ifo": "1991f125",
			"4-plain-html-alts.txt": "505d4675",
			"4-plain-html-alts.sd/4-plain-html-alts.dict": "889f11f8",
			"4-plain-html-alts.sd/4-plain-html-alts.idx": "edbe368d",
			"4-plain-html-alts.sd/4-plain-html-alts.ifo": "b9b92fa3",
			"4-plain-html-alts.sd/4-plain-html-alts.syn": "c07f7111",
		}

	def test_convert_txt_stardict_0(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-v2",
			config={"auto_sqlite": True},
			direct=True,
			sha1sumDict={
				"ifo": "bf12a932385f54dfcf5ab023d89a8dbd7091e60f",
				"dict": "1e462e829f9e2bf854ceac2ef8bc55911460c79e",
				"idx": "943005945b35abf3a3e7b80375c76daa87e810f0",
				"syn": "fcefc76628fed18b84b9aa83cd7139721b488545",
			},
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
				sha1sumDict={
					"ifo": "bf12a932385f54dfcf5ab023d89a8dbd7091e60f",
					"dict": "1e462e829f9e2bf854ceac2ef8bc55911460c79e",
					"idx": "943005945b35abf3a3e7b80375c76daa87e810f0",
					"syn": "fcefc76628fed18b84b9aa83cd7139721b488545",
				},
			)

	def test_convert_txt_stardict_0_sametypeseq1(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-nostt",
			writeOptions={
				"sametypesequence": "-",
			},
			sha1sumDict={
				"ifo": "a2c7b219b1c133b834f4b36a6b3f193a6d188143",
				"dict": "fb1b2eb74cbfaddd2939ad1d0dbda9a87cf6c52c",
				"idx": "d3d1bfe1903f38bc3388287e0b5e6ab92114138a",
				"syn": "fcefc76628fed18b84b9aa83cd7139721b488545",
			},
		)

	def test_convert_txt_stardict_0_sametypeseq2(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-v2",
			writeOptions={
				"sametypesequence": None,  # same as "" means auto
			},
			sha1sumDict={
				"ifo": "bf12a932385f54dfcf5ab023d89a8dbd7091e60f",
				"dict": "1e462e829f9e2bf854ceac2ef8bc55911460c79e",
				"idx": "943005945b35abf3a3e7b80375c76daa87e810f0",
				"syn": "fcefc76628fed18b84b9aa83cd7139721b488545",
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
				"4-bar",
				"4-bar.sd",
				sqlite=sqlite,
				sha1sumDict={
					"ifo": "2e52d3aaa86e905f96dc02405cc0366e262d1984",
					"dict": "a5d2505692908dd41ceb8bb3cb7dd35ce8e5b484",
					"idx": "cdfd392b9d2a064e173a4d513d1e789a34e9633d",
					"syn": "bcbe5fd021cdfeec5795892a9deb13d837caa5bb",
				},
			)

	def test_convert_txt_stardict_3(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"100-en-de-v4",
				"100-en-de-v4-sd-v2",
				syn=False,
				sqlite=sqlite,
				sha1sumDict={
					"ifo": "fe98d0662786430f9a9d92b6fa66e114a199c81c",
					"dict": "9f8cf0c64607c665ee86f762d885c5b1db0a2de8",
					"idx": "15886cc71526eb4dad74f6b914cd00a6a3e27e01",
				},
			)

	def test_convert_txt_stardict_4(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"100-ja-en",
				"100-ja-en.sd",
				syn=True,
				sqlite=sqlite,
				sha1sumDict={
					"ifo": "777f99c0d7be155d9ecfafe3010dd6a4e102f0f7",
					"dict": "b42ae318d70e4dd04b213dba5bb3a5e685241f1b",
					"idx": "3dfacf45631b85d3f3451f7c76a957e40d9004a7",
					"syn": "6b6886617398096884852b87c16890bd6147213f",
				},
			)

	def test_convert_txt_stardict_5(self):
		for sqlite in (None, False, True):
			self.convert_txt_stardict(
				"4-ru-en",
				"300-ru-en.sd",
				syn=True,
				sqlite=sqlite,
				sha1sumDict={
					"ifo": "297ac9c7438e2132703437e31e14f7cb0b206fd9",
					"dict": "d912e81c41de83529462b1628ebfc6ea617a49cd",
					"idx": "ec4ddaede06229c2321a9399f43df036de95c53b",
					"syn": "bb71d3bfbc5e471c11558694a7c197188e6372c9",
				},
			)

	def test_convert_txt_stardict_sqlite(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-v2",
			sqlite=True,
			sha1sumDict={
				"ifo": "bf12a932385f54dfcf5ab023d89a8dbd7091e60f",
				"dict": "1e462e829f9e2bf854ceac2ef8bc55911460c79e",
				"idx": "943005945b35abf3a3e7b80375c76daa87e810f0",
				"syn": "fcefc76628fed18b84b9aa83cd7139721b488545",
			},
		)

	def test_convert_stardict_txt_1(self):
		self.convert_stardict_txt(
			"3-en-en-lwp",
			"3-en-en-lwp.sd",
			"3-en-en-lwp",
			"1",
			syn=False,
			sha1sum="9b9c8e5eda5d36d67ecf5a0e249e9ce8713693ed",
		)

	def test_convert_stardict_txt_mixed_types_1(self):
		self.convert_stardict_txt(
			"stardict-mixed-types-2",
			"stardict-mixed-types-2.sd",
			"stardict-mixed-types-2.sd",
			"mixed-types-1",
			syn=False,
			sha1sum="03a59c67b98d46410af6a53e58331d152cc571ee",
		)

	def test_convert_stardict_txt_mixed_types_2(self):
		self.convert_stardict_txt(
			"stardict-mixed-types-2",
			"stardict-mixed-types-2.sd",
			"stardict-mixed-types-2.sd",
			"mixed-types-1",
			syn=False,
			readOptions={"xdxf_to_html": False},
			sha1sum="03a59c67b98d46410af6a53e58331d152cc571ee",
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
			"2-plain-html",
			"2-plain-html.sd",
			syn=False,
			sha1sumDict={
				"ifo": "80c552bf5e0d528e0829a0ef43f9eb0054cae476",
				"dict": "039912b22744e8ff505ce882c7c4a3ba4a749c93",
				"idx": "d00be3248ad304f4da2d871f3c74b71db2917127",
			},
		)

	def test_convert_txt_stardict_general_2(self):
		self.convert_txt_stardict(
			"4-plain-html-alts",
			"4-plain-html-alts.sd",
			syn=True,
			sha1sumDict={
				"ifo": "1898e64594ad2e835509d21e71972ae7e0d26269",
				"dict": "6f4ad9bdeb2a26a8097ce9704f9206fdc9939356",
				"idx": "396f9fcd550071155c8f810f06374dbeb24317e0",
				"syn": "411fb7bbc8d26f6a4a128e34628fb4ecbae1286e",
			},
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
			self.assertEqual([entry.s_term for entry in glos], ["hello"])


class TestGlossaryErrorsStarDict(TestGlossaryErrorsBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryErrorsBase.__init__(self, *args, **kwargs)

	def test_convert_from_stardict_invalid_sametypesequence(self):
		fname = "foobar"
		inputFilename = self.newTempFilePath(f"{fname}.ifo")
		outputFilename = self.newTempFilePath(f"{fname}.txt")

		pathlib.Path(inputFilename).write_text(
			"""StarDict's dict ifo file
version=3.0.0
bookname=Test
wordcount=123
idxfilesize=1234
sametypesequence=abcd
""",
			encoding="utf-8",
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
		pathlib.Path(ifoPath).write_text("\n".join(ifoLines) + "\n", encoding="utf-8")
		pathlib.Path(idxPath).write_bytes(idxBytes)
		if dictzip:
			with gzip.open(dictPath, mode="wb") as file:
				file.write(dictBytes)
		else:
			pathlib.Path(dictPath).write_bytes(dictBytes)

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
