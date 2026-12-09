from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import shutil
import sys
import tempfile
import tracemalloc
import unittest
import zipfile
from os.path import abspath, dirname, isdir, isfile, join, realpath

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from typing import TYPE_CHECKING, Any

from pyglossary.core import cacheDir, log, tmpDir
from pyglossary.glossary_v2 import ConvertArgs, Glossary
from pyglossary.utils.os_utils import rmtree
from tests.name_langs_test_data import nameLangsTestData

if TYPE_CHECKING:
	from collections.abc import Callable

__all__ = ["ConvertArgs", "Glossary", "TestGlossaryBase", "appTmpDir", "testLocalDataDir"]

tracemalloc.start()

Glossary.init()

testCacheDir = realpath(join(cacheDir, "test"))
appTmpDir = join(cacheDir, "tmp")

testLocalDataDir = join(rootDir, "tests", "data")

os.makedirs(testCacheDir, exist_ok=True)
os.chdir(testCacheDir)

os.makedirs(join(tmpDir, "pyglossary"), exist_ok=True)

convertedInputPaths: set[str] = set()


class TestGlossaryBase(unittest.TestCase):
	def __init__(self, *args, **kwargs):
		unittest.TestCase.__init__(self, *args, **kwargs)
		self.maxDiff = None
		self.dataFile = {
			"4-bar.txt",
			"4-bar-sort.txt",
			"4-empty.txt",
			"3-en-en-lwp.sd/3-en-en-lwp.dict",
			"3-en-en-lwp.sd/3-en-en-lwp.idx",
			"3-en-en-lwp.sd/3-en-en-lwp.ifo",
			"3-en-en-lwp.txt",
			"4-empty-filtered.txt",
			"100-en-de-v4.txt",
			"100-en-fa.txt",
			"100-ja-en.txt",
			"100-en-fa-v3.info",
			"20-rand-en-fa.txt",
		}
		self.dataFileCRC32 = {
			"100-en-de-v4-remove_font_b.txt": "a3144e2f",
		}
		os.environ["CALC_FILE_SIZE"] = "1"

	def addDirCRC32(self, dirPath: str, files: dict[str, str]) -> None:
		for fpath, hash_ in files.items():
			self.dataFileCRC32[f"{dirPath}/{fpath}"] = hash_

	# The setUp() and tearDown() methods allow you to define instructions that
	# will be executed before and after each test method.

	def setUp(self):
		for fname in self.dataFileCRC32:
			assert fname not in self.dataFile, f"{fname=}"
		self.glos = None
		self.tempDir = tempfile.mkdtemp(dir=join(tmpDir, "pyglossary"))

	def tearDown(self):
		if self.glos is not None:
			self.glos.cleanup()
			self.glos.clear()
		if os.getenv("NO_CLEANUP"):
			return
		for direc in (
			self.tempDir,
			appTmpDir,
		):
			if isdir(direc):
				rmtree(direc)

	def fixDownloadFilename(self, filename):
		return filename.replace("/", "__").replace("\\", "__")

	def downloadFile(self, filename: str) -> str:
		fpath = join(testLocalDataDir, filename)
		if not isfile(fpath):
			raise FileNotFoundError(f"missing test data fixture: {filename!r}")
		return fpath

	def downloadDir(self, dirName: str, files: list[str]) -> str:
		dirPath = join(testCacheDir, self.fixDownloadFilename(dirName))
		for fileRelPath in files:
			newFilePath = join(dirPath, fileRelPath)
			if isfile(newFilePath):
				# TODO: check crc-32
				continue
			filePath = self.downloadFile(join(dirName, fileRelPath))
			os.makedirs(dirname(newFilePath), exist_ok=True)
			if realpath(filePath).startswith(realpath(testLocalDataDir) + os.sep):
				shutil.copyfile(filePath, newFilePath)
			else:
				os.rename(filePath, newFilePath)
		return dirPath

	def newTempFilePath(self, filename):
		fpath = join(self.tempDir, filename)
		if isfile(fpath):
			os.remove(fpath)
		return fpath

	def showGlossaryDiff(self, fpath1, fpath2) -> None:
		from pyglossary.ui.tools.diff_glossary import diffGlossary

		diffGlossary(fpath1, fpath2)

	def compareFileSha1(self, fpath: str, expectedSha1: str) -> None:
		self.assertTrue(isfile(fpath), f"{fpath!r} does not exist")
		with open(fpath, mode="rb") as file:
			actualSha1 = hashlib.sha1(file.read()).hexdigest()
		self.assertEqual(actualSha1, expectedSha1, msg=f"{fpath!r}")

	def compareTextFiles(self, fpath1, fpath2, showDiff=False):
		self.assertTrue(isfile(fpath1), f"{fpath1 = }")
		self.assertTrue(isfile(fpath2), f"{fpath2 = }")
		if os.getenv("PYGLOSSARY_UPDATE_TEST_DATA"):
			dataDir = realpath(testLocalDataDir)
			expectedPath = realpath(fpath2)
			if expectedPath.startswith(dataDir + os.sep) and expectedPath.endswith(
				".txt",
			):
				if expectedPath in convertedInputPaths:
					print(f"kept {fpath2} (also used as input)")
					return
				shutil.copyfile(fpath1, fpath2)
				print(f"updated {fpath2}")
				return
		with open(fpath1, encoding="utf-8") as file1:
			text1 = file1.read().rstrip("\n")
		with open(fpath2, encoding="utf-8") as file2:
			text2 = file2.read().rstrip("\n")

		try:
			self.assertEqual(
				len(text1),
				len(text2),
				msg=f"{fpath1!r} differs from {fpath2!r} in file size",
			)
			self.assertEqual(
				text1,
				text2,
				msg=f"{fpath1!r} differs from {fpath2!r}",
			)
		except AssertionError as e:
			if showDiff:
				self.showGlossaryDiff(fpath1, fpath2)
			raise e from None

	def compareBinaryFiles(self, fpath1, fpath2):
		self.assertTrue(isfile(fpath1), f"File {fpath1!r} does not exist")
		self.assertTrue(isfile(fpath2), f"File {fpath2!r} does not exist")
		with open(fpath1, mode="rb") as file1:
			data1 = file1.read()
		with open(fpath2, mode="rb") as file2:
			data2 = file2.read()
		self.assertEqual(len(data1), len(data2), msg=f"{fpath1!r}")
		self.assertTrue(
			data1 == data2,
			msg=f"{fpath1!r} differs from {fpath2!r}",
		)

	def compareZipFiles(
		self,
		fpath1,
		fpath2,
		dataReplaceFuncs: dict[str, Callable],
	):
		zf1 = zipfile.ZipFile(fpath1)
		zf2 = zipfile.ZipFile(fpath2)
		pathList1 = zf1.namelist()
		pathList2 = zf2.namelist()
		if not self.assertEqual(pathList1, pathList2):
			return
		for zfpath in pathList1:
			data1 = zf1.read(zfpath)
			data2 = zf2.read(zfpath)

			func = dataReplaceFuncs.get(zfpath)
			if func is not None:
				data1 = func(data1)
				data2 = func(data2)

			self.assertEqual(len(data1), len(data2), msg=f"{zfpath=}")
			self.assertTrue(
				data1 == data2,
				msg=f"{zfpath=}",
			)

	def checkZipFileSha1sum(
		self,
		fpath,
		sha1sumDict: dict[str, str],
		dataReplaceFuncs: dict[str, Callable] | None = None,
	):
		if dataReplaceFuncs is None:
			dataReplaceFuncs = {}
		zf = zipfile.ZipFile(fpath)
		# pathList = zf.namelist()
		for zfpath, expectedSha1 in sha1sumDict.items():
			data = zf.read(zfpath)
			func = dataReplaceFuncs.get(zfpath)
			if func is not None:
				data = func(data)
			actualSha1 = hashlib.sha1(data).hexdigest()
			self.assertEqual(actualSha1, expectedSha1, msg=f"file: {zfpath}")

	def convert(  # noqa: PLR0913
		self,
		fname,  # input file with extension
		fname2,  # output file with extension
		testId="tmp",  # noqa: ARG002
		compareText="",
		compareBinary="",
		sha1sum=None,
		md5sum=None,
		config=None,
		showDiff=False,
		name: str | None = None,
		**convertKWArgs,
	):
		inputFilename = self.downloadFile(fname)
		convertedInputPaths.add(realpath(inputFilename))
		outputFilename = self.newTempFilePath(fname2)
		glos = self.glos = Glossary()
		if name is not None:
			glos.setInfo("name", name)
		if config is not None:
			glos.config = config
		res = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				**convertKWArgs,
			),
		)
		self.assertEqual(outputFilename, res)

		if compareText:
			self.compareTextFiles(
				outputFilename,
				self.downloadFile(compareText),
				showDiff=showDiff,
			)
			return

		if compareBinary:
			self.compareBinaryFiles(outputFilename, self.downloadFile(compareBinary))
			return

		msg = f"{outputFilename=}"

		if sha1sum:
			with open(outputFilename, mode="rb") as file:
				actualSha1 = hashlib.sha1(file.read()).hexdigest()
			self.assertEqual(sha1sum, actualSha1, msg)
			return

		if md5sum:
			with open(outputFilename, mode="rb") as file:
				actualMd5 = hashlib.md5(file.read()).hexdigest()
			self.assertEqual(md5sum, actualMd5, msg)
			return

	def convert_txt_txt(  # noqa: PLR0913
		self,
		fname,  # input txt file without extension
		fname2,  # expected output txt file without extension
		fnamePrefix="",
		testId="tmp",
		config=None,
		sha1sum=None,
		**convertArgs,
	):
		self.convert(
			f"{fnamePrefix}{fname}.txt",
			f"{fname2}-{testId}.txt",
			compareText="" if sha1sum else f"{fnamePrefix}{fname2}.txt",
			sha1sum=sha1sum,
			testId=testId,
			config=config,
			**convertArgs,
		)

	def convert_txt_txt_sort(self, *args, **convertArgs):
		for sqlite in (None, True, False):
			self.convert_txt_txt(*args, sort=True, sqlite=sqlite, **convertArgs)

		os.environ["NO_SQLITE"] = "1"
		self.convert_txt_txt(*args, sort=True, sqlite=False, **convertArgs)
		del os.environ["NO_SQLITE"]


class TestGlossary(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"100-en-fa-sort.txt": "8165f1b6",
			"100-en-fa-sort-headword.txt": "1a765481",
			"100-en-fa-sort-headword-fa.txt": "0aac6418",
			"100-en-fa-sort-ebook.txt": "9749551a",
			"100-en-fa-sort-ebook3.txt": "422b76fd",
			"100-en-fa-lower.txt": "e9a64757",
			"100-en-fa-remove_html_all-v3.txt": "d611c978",
			"100-en-fa-rtl.txt": "7a7ed533",
			"8-en-fa-alphabet-sample.txt": "b4856532",
			"8-en-fa-alphabet-sample-sorted-default.txt": "c1b86724",
			"8-en-fa-alphabet-sample-sorted-en.txt": "e97f337d",
			"8-en-fa-alphabet-sample-sorted-fa.txt": "08431d0a",
			"8-en-fa-alphabet-sample-sorted-latin-fa.txt": "0e6f47bb",
		}

	def setUp(self):
		TestGlossaryBase.setUp(self)
		self.prevLogLevel = log.level
		log.setLevel(logging.ERROR)

	def tearDown(self):
		TestGlossaryBase.tearDown(self)
		log.setLevel(self.prevLogLevel)

	def test__str__1(self):
		glos = self.glos = Glossary()
		self.assertEqual(str(glos), "Glossary{filename: '', name: None}")

	def test__str__2(self):
		glos = self.glos = Glossary()
		glos._filename = "test.txt"
		self.assertEqual(str(glos), "Glossary{filename: 'test.txt', name: None}")

	def test__str__3(self):
		glos = self.glos = Glossary()
		glos.setInfo("title", "Test Title")
		self.assertEqual(
			str(glos),
			"Glossary{filename: '', name: 'Test Title'}",
		)

	def test__str__4(self):
		glos = self.glos = Glossary()
		glos._filename = "test.txt"
		glos.setInfo("title", "Test Title")
		self.assertEqual(
			str(glos),
			"Glossary{filename: 'test.txt', name: 'Test Title'}",
		)

	def test_info_1(self):
		glos = self.glos = Glossary()
		glos.setInfo("test", "ABC")
		self.assertEqual(glos.getInfo("test"), "ABC")

	def test_info_2(self):
		glos = self.glos = Glossary()
		glos.setInfo("bookname", "Test Glossary")
		self.assertEqual(glos.getInfo("title"), "Test Glossary")

	def test_info_3(self):
		glos = self.glos = Glossary()
		glos.setInfo("bookname", "Test Glossary")
		glos.setInfo("title", "Test 2")
		self.assertEqual(glos.getInfo("name"), "Test 2")
		self.assertEqual(glos.getInfo("bookname"), "Test 2")
		self.assertEqual(glos.getInfo("title"), "Test 2")

	def test_info_4(self):
		glos = self.glos = Glossary()
		glos.setInfo("test", 123)
		self.assertEqual(glos.getInfo("test"), "123")

	def test_info_del_1(self):
		glos = self.glos = Glossary()
		glos.setInfo("test", "abc")
		self.assertEqual(glos.getInfo("test"), "abc")
		glos.setInfo("test", None)
		self.assertEqual(glos.getInfo("test"), "")

	def test_info_del_2(self):
		glos = self.glos = Glossary()
		glos.setInfo("test", None)
		self.assertEqual(glos.getInfo("test"), "")

	def test_setInfo_err1(self):
		glos = self.glos = Glossary()
		try:
			glos.setInfo(1, "a")
		except TypeError as e:
			self.assertEqual(str(e), "invalid key=1, must be str")
		else:
			self.fail("must raise a TypeError")

	def test_getInfo_err1(self):
		glos = self.glos = Glossary()
		try:
			glos.getInfo(1)
		except TypeError as e:
			self.assertEqual(str(e), "invalid key=1, must be str")
		else:
			self.fail("must raise a TypeError")

	def test_getExtraInfos_1(self):
		glos = self.glos = Glossary()
		glos.setInfo("a", "test 1")
		glos.setInfo("b", "test 2")
		glos.setInfo("c", "test 3")
		glos.setInfo("d", "test 4")
		glos.setInfo("name", "my name")

		self.assertEqual(
			glos.getExtraInfos(["b", "c", "title"]),
			{"a": "test 1", "d": "test 4"},
		)

	def test_infoKeys_1(self):
		glos = self.glos = Glossary()
		glos.setInfo("a", "test 1")
		glos.setInfo("b", "test 2")
		glos.setInfo("name", "test name")
		glos.setInfo("title", "test title")

		self.assertEqual(
			glos.infoKeys(),
			["a", "b", "name"],
		)

	def test_config_attr_get(self):
		glos = self.glos = Glossary()
		try:
			glos.config  # noqa: B018
		except NotImplementedError:
			pass
		else:
			self.fail("must raise NotImplementedError")

	def test_config_attr_set(self):
		glos = self.glos = Glossary()
		glos.config = {"lower": True}
		self.assertEqual(glos.getConfig("lower", False), True)

	def test_directRead_txt_1(self):
		inputFilename = self.downloadFile("100-en-fa.txt")
		glos = self.glos = Glossary()
		res = glos.directRead(filename=inputFilename)
		self.assertTrue(res)
		self.assertEqual(glos.sourceLangName, "English")
		self.assertEqual(glos.targetLangName, "Persian")
		self.assertIn("Sample: ", glos.getInfo("name"))

		entryCount = sum(1 for _ in glos)
		self.assertEqual(entryCount, 100)

	def test_lang_1(self):
		glos = self.glos = Glossary()
		self.assertEqual(glos.sourceLangName, "")
		self.assertEqual(glos.targetLangName, "")
		glos.sourceLangName = "ru"
		glos.targetLangName = "de"
		self.assertEqual(glos.sourceLangName, "Russian")
		self.assertEqual(glos.targetLangName, "German")

	def test_lang_get_source(self):
		glos = self.glos = Glossary()
		glos.setInfo("sourcelang", "farsi")
		self.assertEqual(glos.sourceLangName, "Persian")

	def test_lang_get_target(self):
		glos = self.glos = Glossary()
		glos.setInfo("targetlang", "malay")
		self.assertEqual(glos.targetLangName, "Malay")

	def test_lang_set_source(self):
		glos = self.glos = Glossary()
		glos.sourceLangName = "en"
		self.assertEqual(glos.sourceLangName, "English")

	def test_lang_set_source_empty(self):
		glos = self.glos = Glossary()
		glos.sourceLangName = ""
		self.assertEqual(glos.sourceLangName, "")

	def test_lang_set_target(self):
		glos = self.glos = Glossary()
		glos.targetLangName = "fa"
		self.assertEqual(glos.targetLangName, "Persian")

	def test_lang_set_target_empty(self):
		glos = self.glos = Glossary()
		glos.targetLangName = ""
		self.assertEqual(glos.targetLangName, "")

	def test_lang_getObj_source(self):
		glos = self.glos = Glossary()
		glos.setInfo("sourcelang", "farsi")
		self.assertIsNotNone(glos.sourceLang)
		if glos.sourceLang is not None:
			self.assertEqual(glos.sourceLang.name, "Persian")

	def test_lang_getObj_target(self):
		glos = self.glos = Glossary()
		glos.setInfo("targetlang", "malay")
		self.assertIsNotNone(glos.targetLang)
		if glos.targetLang is not None:
			self.assertEqual(glos.targetLang.name, "Malay")

	def test_lang_detect_dataset_1(self):
		for name, sourceLang, targetLang in nameLangsTestData:
			glos = self.glos = Glossary()
			glos.setInfo("name", name)
			glos.detectLangsFromName()
			self.assertEqual(
				(glos.sourceLangName, glos.targetLangName),
				(sourceLang or "", targetLang or ""),
				f"{name=}",
			)

	def test_lang_detect_1(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "en-fa")
		glos.detectLangsFromName()
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("English", "Persian"),
		)

	def test_lang_detect_2(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "test-en-fa")
		glos.detectLangsFromName()
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("English", "Persian"),
		)

	def test_lang_detect_3(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "eng to per")
		glos.detectLangsFromName()
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("English", "Persian"),
		)

	def test_lang_detect_4(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "Test english to farsi")
		glos.detectLangsFromName()
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("English", "Persian"),
		)

	def test_lang_detect_5(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "freedict-eng-deu.index")
		glos.detectLangsFromName()
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("English", "German"),
		)

	def test_lang_detect_6(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "Church Slavonic-deu.index")
		glos.detectLangsFromName()
		print(glos.sourceLangName)
		# ("Church Slavonic", "German"),
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("", ""),
		)

	# FIXME: should be either ("", "") or ("Fijian", "German")
	def test_lang_detect_7(self):
		glos = self.glos = Glossary()
		glos.setInfo("name", "Na vosa vaka-Viti-deu.index")
		glos.detectLangsFromName()
		self.assertEqual(
			(glos.sourceLangName, glos.targetLangName),
			("Nauruan", "German"),
		)

	def convert_to_txtZip(
		self,
		fname,  # input file with extension
		fname2,  # expected output file without extensions
		testId="tmp",
		config=None,
		**convertKWArgs,
	):
		inputFilename = self.downloadFile(fname)
		outputTxtName = f"{fname2}-{testId}.txt"
		outputFilename = self.newTempFilePath(f"{outputTxtName}.zip")
		expectedFilename = self.downloadFile(f"{fname2}.txt")
		glos = self.glos = Glossary()
		if config is not None:
			glos.config = config
		res = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				**convertKWArgs,
			),
		)
		self.assertEqual(outputFilename, res)
		zf = zipfile.ZipFile(outputFilename)
		self.assertTrue(
			outputTxtName in zf.namelist(),
			msg=f"{outputTxtName} not in {zf.namelist()}",
		)
		with open(expectedFilename, encoding="utf-8") as expectedFile:
			expectedText = expectedFile.read()
		actualText = zf.read(outputTxtName).decode("utf-8")
		self.assertEqual(len(actualText), len(expectedText))
		self.assertEqual(actualText, expectedText)

	def test_txt_txtZip_1(self):
		self.convert_to_txtZip(
			"100-en-fa.txt",
			"100-en-fa",
			testId="txt_txtZip_1",
			infoOverride={"input_file_size": None},
		)

	def test_sort_1(self):
		self.convert_txt_txt_sort(
			"100-en-fa",
			"100-en-fa-sort",
			testId="sort_1",
			sha1sum="3226b668ba7b0777bb79afc9ea25705e590edd42",
		)

	def test_sort_2(self):
		self.convert_txt_txt_sort(
			"100-en-fa",
			"100-en-fa-sort",
			testId="sort_2",
			sha1sum="3226b668ba7b0777bb79afc9ea25705e590edd42",
			sortKeyName="headword_lower",
		)

	def test_sort_3(self):
		self.convert_txt_txt_sort(
			"100-en-fa",
			"100-en-fa-sort-headword",
			testId="sort_3",
			sha1sum="793360009ce0f1d3dd436754845d2deb6a5d1105",
			sortKeyName="headword",
		)

	def test_sort_4(self):
		self.convert_txt_txt_sort(
			"20-rand-en-fa",
			"20-rand-en-fa-sort-headword",
			testId="sort_4",
			sha1sum="f26126ffcd537c8118ded39d0079652d89b5c214",
			sortKeyName="headword",
		)

	def test_sort_5(self):
		self.convert_txt_txt_sort(
			"20-rand-en-fa",
			"20-rand-en-fa-sort-headword-w1256",
			testId="sort_5",
			sha1sum="f26126ffcd537c8118ded39d0079652d89b5c214",
			sortKeyName="headword",
			sortEncoding="windows-1256",
		)

	def test_sort_6(self):
		self.convert_txt_txt_sort(
			"20-rand-en-fa",
			"20-rand-en-fa-sort-w1256",
			testId="sort_6",
			sha1sum="002c86055053bc867aaea4cee0e8451b0c5047a2",
			sortKeyName="headword_lower",
			sortEncoding="windows-1256",
		)

	def test_sort_7(self):
		self.convert_txt_txt_sort(
			"100-en-fa",
			"100-en-fa-sort-ebook",
			testId="sort_7",
			sha1sum="b3e495fd9bbd77d7ee4781003fd3c63b891a88c7",
			sortKeyName="ebook",
		)

	def test_sort_8(self):
		self.convert_txt_txt_sort(
			"100-en-fa",
			"100-en-fa-sort-ebook3",
			testId="sort_8",
			sha1sum="c085c0ab5008ec6c01c282a374877e683ae09bbc",
			sortKeyName="ebook_length3",
		)

	def test_lower_1(self):
		self.convert_txt_txt(
			"100-en-fa",
			"100-en-fa-lower",
			testId="lower_1",
			sha1sum="9db9841e87cb9cbe3ac25ad0706b1dff30356d60",
			config={"lower": True},
		)

	def test_rtl_1(self):
		self.convert_txt_txt(
			"100-en-fa",
			"100-en-fa-rtl",
			testId="rtl_1",
			sha1sum="5f9b99c0f557b345609eb4f1cacecb984973237b",
			config={"rtl": True},
		)

	def test_remove_html_all_1(self):
		self.convert_txt_txt(
			"100-en-fa",
			"100-en-fa-remove_html_all-v3",
			testId="remove_html_all_1",
			sha1sum="1d2fe377de68326ac4c2983f2f6693ac22a3e489",
			config={"remove_html_all": True},
		)

	def test_remove_html_1(self):
		self.convert_txt_txt(
			"100-en-de-v4",
			"100-en-de-v4-remove_font_b",
			testId="remove_html_1",
			sha1sum="0eccdb269c8b425e3cdab0273af717c47cf1cf63",
			config={"remove_html": "font,b"},
		)

	def test_save_info_json(self):
		fname = "100-en-fa"
		testId = "save_info_json"
		infoPath = self.newTempFilePath(f"{fname}-{testId}.info")
		self.convert_txt_txt(
			fname,
			fname,
			testId=testId,
			config={"save_info_json": True},
			infoOverride={"input_file_size": None},
		)
		with open(infoPath, encoding="utf8") as file:
			infoDict = json.load(file)
		with open(self.downloadFile(f"{fname}-v3.info"), encoding="utf8") as file:
			infoDictExpected = json.load(file)
		for key, value in infoDictExpected.items():
			self.assertIn(key, infoDict)
			self.assertEqual(value, infoDict.get(key))

	def test_convert_sqlite_direct_error(self):
		glos = self.glos = Glossary()
		try:
			glos.convert(
				ConvertArgs(
					inputFilename="foo.txt",
					outputFilename="bar.txt",
					direct=True,
					sqlite=True,
				),
			)
		except ValueError as e:
			self.assertEqual(str(e), "Conflicting arguments: direct=True, sqlite=True")
		else:
			self.fail("must raise a ValueError")

	def test_txt_txt_bar(self):
		for direct in (None, False, True):
			self.convert_txt_txt(
				"4-bar",
				"4-bar",
				testId="bar",
				direct=direct,
				infoOverride={
					"name": None,
					"input_file_size": None,
				},
			)

	def test_txt_txt_bar_sort(self):
		self.convert_txt_txt_sort(
			"4-bar",
			"4-bar-sort",
			testId="bar_sort",
		)

	def test_txt_txt_empty_filtered(self):
		for direct in (None, False, True):
			self.convert_txt_txt(
				"4-empty",
				"4-empty-filtered",
				testId="empty_filtered",
				direct=direct,
			)

	def test_txt_txt_empty_filtered_sqlite(self):
		for sqlite in (None, False, True):
			self.convert_txt_txt(
				"4-empty",
				"4-empty-filtered",
				testId="empty_filtered_sqlite",
				sqlite=sqlite,
			)

	def test_txt_txt_res_dirs(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["test"], "test defi"))
		glos.addEntry(glos.newDataEntry("img/icon.png", b"PNG"))
		glos.addEntry(glos.newDataEntry("audio/en/hello.mp3", b"MP3"))

		outputFilename = self.newTempFilePath("nested-res.txt")
		glos.write(outputFilename, formatName="Tabfile")

		glos2 = self.glos = Glossary()
		glos2.directRead(outputFilename)
		dataFileNames = sorted(entry.getFileName() for entry in glos2 if entry.isData())
		self.assertEqual(
			dataFileNames,
			["audio/en/hello.mp3", "img/icon.png"],
		)

	def test_dataEntry_save(self):
		glos = self.glos = Glossary()
		tmpFname = "test_dataEntry_save"
		entry = glos.newDataEntry(tmpFname, b"test")
		saveFpath = entry.save(self.tempDir)
		self.assertTrue(
			isfile(saveFpath),
			msg=f"saved file does not exist: {saveFpath}",
		)

	def test_dataEntry_getFileName(self):
		glos = self.glos = Glossary()
		tmpFname = "test_dataEntry_getFileName"
		entry = glos.newDataEntry(tmpFname, b"test")
		self.assertEqual(entry.getFileName(), tmpFname)

	def test_dataEntry_tmpPath_not_derived_from_fname(self):
		glos = self.glos = Glossary()
		tmpDataDir = realpath(glos.tmpDataDir)
		evilNames = [
			"../../../../supersecret.txt",
			"..\\..\\..\\..\\supersecret.txt",
			"C:\\supersecret.txt",
			"\\\\server\\share\\supersecret.txt",
			"/tmp/supersecret.txt",
		]
		for fname in evilNames:
			with self.subTest(fname=fname):
				first = glos.newDataEntry(fname, b"first")
				second = glos.newDataEntry(fname, b"second")
				self.assertEqual(first.getFileName(), fname)
				self.assertNotEqual(first.tmpPath, second.tmpPath)
				for entry in (first, second):
					tmpPath = entry.tmpPath
					self.assertIsNotNone(tmpPath)
					assert tmpPath is not None
					self.assertEqual(dirname(realpath(tmpPath)), tmpDataDir)

	def test_cleanup_noFile(self):
		glos = self.glos = Glossary()
		glos.cleanup()

	def test_cleanup_cleanup(self):
		glos = self.glos = Glossary()
		tmpFname = "test_cleanup_cleanup"
		entry = glos.newDataEntry(tmpFname, b"test")

		tmpFpath = entry.tmpPath
		self.assertTrue(bool(tmpFpath), msg="entry tmpPath is empty")
		if tmpFpath:
			self.assertTrue(
				isfile(tmpFpath),
				msg=f"tmp file does not exist: {tmpFpath}",
			)

		glos.cleanup()

		if tmpFpath:
			self.assertTrue(
				not isfile(tmpFpath),
				msg=f"tmp file still exists: {tmpFpath}",
			)

	def test_cleanup_noCleanup(self):
		glos = self.glos = Glossary()
		tmpFname = "test_cleanup_noCleanup"
		entry = glos.newDataEntry(tmpFname, b"test")

		tmpFpath = entry.tmpPath
		self.assertTrue(bool(tmpFpath), msg="entry tmpPath is empty")
		if tmpFpath:
			self.assertTrue(
				isfile(tmpFpath),
				msg=f"tmp file does not exist: {tmpFpath}",
			)

		glos.config = {"cleanup": False}
		glos.cleanup()

		if tmpFpath:
			self.assertTrue(
				isfile(tmpFpath),
				msg=f"tmp file does not exist: {tmpFpath}",
			)

	def addWordsList(
		self,
		glos: Glossary,
		terms: list[str],
		newDefiFunc: Callable[[Any], str] = str,
		defiFormat: str = "",
	) -> list[list[str]]:
		wordsList = []
		for index, line in enumerate(terms):
			terms = line.rstrip().split("|")
			wordsList.append(terms)
			glos.addEntry(
				glos.newEntry(
					terms,
					newDefiFunc(index),
					defiFormat=defiFormat,
				),
			)

		return wordsList

	def addWords(self, glos, wordsStr, **kwargs):
		return self.addWordsList(glos, wordsStr.split("\n"), **kwargs)

	tenWordsStr = """comedic
tubenose
organosol
adipocere
gid
next friend
bitter apple
caca|ca-ca
darkling beetle
japonica"""

	tenWordsStr2 = """comedic
Tubenose
organosol
Adipocere
gid
Next friend
bitter apple
Caca|ca-ca
darkling beetle
Japonica"""

	tenWordsStrFa = (
		"بیمارانه\nگالوانومتر\nنقاهت\nرشک"
		"مندی\nناکاستنی\nشگفتآفرینی\nچندپاری\nنامبارکی\nآماسش\nانگیزنده"
	)

	def test_addEntries_1(self):
		glos = self.glos = Glossary()
		wordsList = self.addWords(
			glos,
			self.tenWordsStr,
			newDefiFunc=lambda _i: str(random.randint(0, 10000)),
		)
		self.assertEqual(wordsList, [entry.l_term for entry in glos])

	def test_addEntries_2(self):
		# entry filters don't apply to loaded entries (added with addEntry)
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["a"], "test 1"))
		glos.addEntry(glos.newEntry([""], "test 2"))
		glos.addEntry(glos.newEntry(["b"], "test 3"))
		glos.addEntry(glos.newEntry([], "test 4"))
		glos.updateEntryFilters()
		self.assertEqual(
			[["a"], [""], ["b"], []],
			[entry.l_term for entry in glos],
		)

	def test_addEntries_3(self):
		glos = self.glos = Glossary()
		glos.addEntry(glos.newEntry(["a"], "test 1"))
		glos.addEntry(glos.newEntry(["b"], "test 3"))
		glos.addEntry(
			glos.newDataEntry(
				"file.bin",
				b"hello\x00world",
			),
		)
		glos.updateEntryFilters()
		wordListList = []
		dataEntries = []
		for entry in glos:
			wordListList.append(entry.l_term)
			if entry.isData():
				dataEntries.append(entry)
		self.assertEqual(
			wordListList,
			[["a"], ["b"], ["file.bin"]],
		)
		self.assertEqual(len(dataEntries), 1)
		self.assertEqual(dataEntries[0].getFileName(), "file.bin")
		self.assertEqual(dataEntries[0].data, b"hello\x00world")

	def test_skip_term_regex(self):
		from pyglossary.entry_filters import SkipTermRegex

		glos = self.glos = Glossary()
		filt = SkipTermRegex(glos, r"skip-.*")
		self.assertIsNotNone(filt.run(glos.newEntry(["keep"], "def1")))
		self.assertIsNone(filt.run(glos.newEntry(["skip-me"], "def2")))
		self.assertIsNone(filt.run(glos.newEntry(["also", "skip-alt"], "def3")))
		filt = SkipTermRegex(glos, r"skip")
		self.assertIsNone(filt.run(glos.newEntry(["skip"], "def4")))
		self.assertIsNotNone(filt.run(glos.newEntry(["skip-more"], "def5")))
		self.assertIsNotNone(
			filt.run(
				glos.newDataEntry(
					"file.bin",
					b"hello\x00world",
				),
			),
		)

	def test_prevent_duplicate_terms(self):
		from pyglossary.entry_filters import PreventDuplicateTerms

		glos = self.glos = Glossary()
		filt = PreventDuplicateTerms(glos)
		entries = [
			glos.newEntry(["a"], "def1"),
			glos.newEntry(["a"], "def2"),
			glos.newEntry(["a"], "def3"),
			glos.newEntry(["a"], "def4"),
			glos.newEntry(["a", "b"], "def5"),
			glos.newEntry(["a", "b"], "def6"),
			glos.newEntry(["a", "b"], "def7"),
			glos.newEntry(["a", "b"], "def8"),
			glos.newEntry(["a (2)", "b"], "def9"),
		]
		for entry in entries:
			self.assertIsNotNone(filt.run(entry))
		self.assertEqual(
			[entry.l_term for entry in entries],
			[
				["a"],
				["a (2)"],
				["a (3)"],
				["a (4)"],
				["a", "b"],
				["a (2)", "b"],
				["a (3)", "b"],
				["a (4)", "b"],
				["a (2) (2)", "b"],
			],
		)

	def test_skip_term_regex_not_enabled(self):
		glos = self.glos = Glossary()
		glos.config = {}
		glos.updateEntryFilters()
		self.assertNotIn("skip_term_regex", glos._entryFiltersName)

	def test_read_filename(self):
		glos = self.glos = Glossary()
		glos.directRead(self.downloadFile("4-bar.txt"))
		self.assertEqual(glos.filename, join(testLocalDataDir, "4-bar"))

	def test_wordTitleStr_em1(self):
		glos = self.glos = Glossary()
		self.assertEqual(glos.wordTitleStr(""), "")

	def test_wordTitleStr_em2(self):
		glos = self.glos = Glossary()
		glos._defiHasWordTitle = True
		self.assertEqual(glos.wordTitleStr("test1"), "")

	def test_wordTitleStr_b1(self):
		glos = self.glos = Glossary()
		self.assertEqual(glos.wordTitleStr("test1"), "<b>test1</b><br>")

	def test_wordTitleStr_b2(self):
		glos = self.glos = Glossary()
		self.assertEqual(
			glos.wordTitleStr("test1", class_="headword"),
			'<b class="headword">test1</b><br>',
		)

	def test_wordTitleStr_cjk1(self):
		glos = self.glos = Glossary()
		self.assertEqual(
			glos.wordTitleStr("test1", sample="くりかえし"),
			"<big>test1</big><br>",
		)

	def test_wordTitleStr_cjk2(self):
		glos = self.glos = Glossary()
		self.assertEqual(
			glos.wordTitleStr("くりかえし"),
			"<big>くりかえし</big><br>",
		)

	def test_convert_sortLocale_default_1(self):
		self.convert_txt_txt_sort(
			"8-en-fa-alphabet-sample",
			"8-en-fa-alphabet-sample-sorted-default",
			fnamePrefix="",
			testId="sorted-default",
			sha1sum="7390be8c80e9e02d3a452e5c4eaa6c66eb18fd46",
			sortKeyName="headword_lower",
		)

	def test_convert_sortLocale_en_1(self):
		self.convert_txt_txt_sort(
			"8-en-fa-alphabet-sample",
			"8-en-fa-alphabet-sample-sorted-en",
			fnamePrefix="",
			testId="sorted-en-headword_lower",
			sha1sum="7390be8c80e9e02d3a452e5c4eaa6c66eb18fd46",
			sortKeyName="headword_lower:en_US.UTF-8",
		)

	def test_convert_sortLocale_fa_1(self):
		self.convert_txt_txt_sort(
			"8-en-fa-alphabet-sample",
			"8-en-fa-alphabet-sample-sorted-fa",
			fnamePrefix="",
			testId="sorted-fa-headword_lower",
			sha1sum="c155c88c837a0d876b028bd47b3882b328f9618a",
			sortKeyName="headword_lower:fa_IR.UTF-8",
		)

	def test_convert_sortLocale_fa_2(self):
		self.convert_txt_txt_sort(
			"8-en-fa-alphabet-sample",
			"8-en-fa-alphabet-sample-sorted-latin-fa",
			fnamePrefix="",
			testId="sorted-latin-fa",
			sha1sum="7390be8c80e9e02d3a452e5c4eaa6c66eb18fd46",
			sortKeyName="headword_lower:fa-u-kr-latn-arab",
		)

	def test_convert_sortLocale_fa_3(self):
		self.convert_txt_txt_sort(
			"100-en-fa",
			"100-en-fa-sort-headword-fa",
			testId="sorted-fa-headword",
			sha1sum="c899ad473f4c2fa9d542a69834c7381bd3a178f1",
			sortKeyName="headword:fa",
		)


if __name__ == "__main__":
	unittest.main()
