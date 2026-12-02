from __future__ import annotations

import os
import plistlib
import shutil
import struct
import sys
import unittest
import zlib
from os.path import abspath, dirname, join

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase, testLocalDataDir

from pyglossary.glossary_v2 import ConvertArgs, Glossary
from pyglossary.plugins.appledict_bin.reader import Reader

APPLE_DICT_BIN_FIXTURE = "7-en-en-appledict.dictionary"
APPLE_NS = "http://www.apple.com/DTDs/DictionaryService-1.0.rng"


def _heapBytes(sections: list[bytes]) -> bytes:
	"""Build a minimal AppleDict heap from raw section payloads."""
	buffer = bytearray(b"\x00" * 0x40)
	buffer += b"\x00" * 4
	for data in sections:
		buffer += struct.pack("<ii", len(data) + 4, len(data))
		buffer += data
	if sections:
		limit = len(buffer) - 0x40
	else:
		buffer += b"\x00" * 8
		limit = 4
	buffer[0x40:0x44] = struct.pack("<i", limit)
	return bytes(buffer)


def _keyData(articleOffset: int, keyword: str, flag: int | None = None) -> bytes:
	"""Build one KeyText section payload with an optional fixed flag."""
	keywordBytes = keyword.encode("utf-16-le")
	payload = struct.pack("<i", articleOffset)
	if flag is not None:
		payload += struct.pack("<H", flag)
	payload += struct.pack("<H", len(keywordBytes)) + keywordBytes
	return (
		struct.pack("<H", 1)  # word form count
		+ struct.pack("<H", 0)  # unnamed field
		+ struct.pack("<H", len(payload))
		+ payload
	)


def _compressKeyText(raw: bytes) -> bytes:
	"""Re-pack an uncompressed KeyText heap into a single compressed section."""
	limit = struct.unpack_from("<i", raw, 0x40)[0]
	offset = 4
	sections: list[bytes] = []
	while offset < limit:
		nextJump, bigLen = struct.unpack_from("<ii", raw, 0x40 + offset)
		data = raw[0x40 + offset + 8 : 0x40 + offset + 8 + bigLen]
		sections.append(struct.pack("<i", bigLen) + data)
		offset += nextJump + 4
	decompressed = b"".join(sections)
	compressed = zlib.compress(decompressed)

	buffer = bytearray(b"\x00" * 0x40)
	buffer += b"\x00" * 4
	buffer += struct.pack("<i", len(compressed) + 4)  # section stride
	buffer += struct.pack("<ii", len(compressed) + 4, len(decompressed))
	buffer += compressed
	buffer += b"\x00" * 8  # zero-length terminator section
	buffer[0x40:0x44] = struct.pack("<i", len(buffer) - 0x40)
	return bytes(buffer)


class TestGlossaryAppleDictBin(TestGlossaryBase):
	def setUp(self):
		if os.getenv("SKIP_TEST_MISSING_DEP"):
			try:
				import biplist  # noqa: F401
			except ImportError:
				self.skipTest("skipping module due to missing dependency: biplist")
		TestGlossaryBase.setUp(self)

	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		hashDict = {
			"appledict-bin/002-simple.txt": "32a1dbc4",
			"appledict-bin/002-simple.txt_res/style.css": "a83210cb",
			"appledict-bin/006-en-oxfjord_v10.11_c2_t3.txt": "2d3844bf",
			"appledict-bin/006-en-oxfjord_v10.11_c2_t3.txt_res/style.css": "14c3cf2c",
		}
		self.dataFileCRC32 |= hashDict

		self.addDirCRC32(
			"appledict-bin/002-simple.dictionary",
			{
				"Contents/Info.plist": "fa73dd65",
				"Contents/Body.data": "3c073986",
				"Contents/DefaultStyle.css": "a83210cb",
				"Contents/EntryID.data": "37305249",
				"Contents/EntryID.index": "8c30a3fa",
				"Contents/Images/_internal_dictionary.png": "da4d4eb1",
				"Contents/KeyText.data": "aefe15e0",
				"Contents/KeyText.index": "b723c5b2",
				"Contents/MyDictionary.xsl": "023de1ea",
				"Contents/MyDictionary_prefs.html": "09a9f6e9",
			},
		)
		self.addDirCRC32(
			"appledict-bin/006-en-oxfjord_v10.11_c2_t3.dictionary",
			{
				"Contents/Info.plist": "328abb6f",
				"Contents/Resources/Body.data": "03fe72e8",
				"Contents/Resources/DefaultStyle.css": "c243b56a",
				"Contents/Resources/EntryID.data": "d31adec1",
				"Contents/Resources/EntryID.index": "6eea272c",
				"Contents/Resources/KeyText.data": "d4417c62",
				"Contents/Resources/KeyText.index": "59f9ab67",
			},
		)

	def convert_appledict_binary_to_txt(
		self,
		baseName: str,
		files: list[str],
		html_full: bool = False,
		resFiles: dict[str, str] | None = None,
	):
		if resFiles is None:
			resFiles = {}
		self.glos = Glossary()
		inputDirPath = self.downloadDir(
			f"appledict-bin/{baseName}.dictionary",
			files,
		)
		outputFilePath = self.newTempFilePath(f"{baseName}.txt")
		expectedOutputFilePath = self.downloadFile(
			f"appledict-bin/{baseName}.txt",
		)
		expectedStylePath = self.downloadFile(
			f"appledict-bin/{baseName}.txt_res/style.css",
		)

		result = self.glos.convert(
			ConvertArgs(
				inputFilename=inputDirPath,
				outputFilename=outputFilePath,
				inputFormat="AppleDictBin",
				outputFormat="Tabfile",
				readOptions={
					"html_full": html_full,
				},
			)
		)
		self.assertIsNotNone(result)
		self.assertEqual(result, outputFilePath)

		self.compareTextFiles(
			outputFilePath,
			expectedOutputFilePath,
		)
		self.compareTextFiles(
			join(outputFilePath + "_res", "style.css"),
			expectedStylePath,
		)
		for relPath, inputRelPath in resFiles.items():
			self.compareBinaryFiles(
				join(outputFilePath + "_res", relPath),
				join(inputDirPath, inputRelPath),
			)

	def test_appledict_binary_to_txt_0(self):
		baseName = "002-simple"
		files = [
			"Contents/Body.data",
			"Contents/DefaultStyle.css",
			"Contents/EntryID.data",
			"Contents/EntryID.index",
			"Contents/Images/_internal_dictionary.png",
			"Contents/Info.plist",
			"Contents/KeyText.data",
			"Contents/KeyText.index",
			"Contents/MyDictionary.xsl",
			"Contents/MyDictionary_prefs.html",
		]
		internal = "Images/_internal_dictionary.png"
		resFiles = {
			internal: f"Contents/{internal}",
		}
		self.convert_appledict_binary_to_txt(baseName, files, resFiles=resFiles)

	def test_appledict_binary_to_txt_1(self):
		baseName = "006-en-oxfjord_v10.11_c2_t3"
		files = [
			"Contents/Info.plist",
			"Contents/Resources/Body.data",
			"Contents/Resources/DefaultStyle.css",
			"Contents/Resources/EntryID.data",
			"Contents/Resources/EntryID.index",
			"Contents/Resources/KeyText.data",
			"Contents/Resources/KeyText.index",
		]
		self.convert_appledict_binary_to_txt(baseName, files)

	def _binFixturePath(self):
		return join(testLocalDataDir, APPLE_DICT_BIN_FIXTURE)

	def _copyBinFixture(self, name):
		return shutil.copytree(
			self._binFixturePath(),
			join(self.tempDir, name),
		)

	def _editPlist(self, dirPath, edit):
		plistPath = join(dirPath, "Contents", "Info.plist")
		with open(plistPath, "rb") as file:
			metadata = plistlib.load(file)
		edit(metadata)
		with open(plistPath, "wb") as file:
			plistlib.dump(metadata, file)

	def _openReader(self, path):
		reader = Reader(Glossary(ui=object()))
		try:
			list(reader.open(path))
		except Exception:
			reader.close()
			raise
		return reader

	def test_reader_api_and_paths(self):
		fixturePath = self._binFixturePath()

		reader = Reader(Glossary(ui=object()))
		self.assertEqual(len(reader), 0)
		self.assertEqual(reader.countResourceFiles(), 0)
		list(reader.open(fixturePath))
		self.assertEqual(len(reader), 4)
		self.assertEqual(reader.countResourceFiles(), 0)
		reader.close()

		reader = self._openReader(join(fixturePath, "Contents"))
		reader.close()

		reader = self._openReader(join(fixturePath, "Contents", "Body.data"))
		reader.close()

		fixtureCopy = self._copyBinFixture("appledict-bin-resources-body")
		contentsPath = join(fixtureCopy, "Contents")
		resourcesPath = join(contentsPath, "Resources")
		for fname in ("Body.data", "KeyText.data"):
			os.replace(
				join(contentsPath, fname),
				join(resourcesPath, fname),
			)
		reader = self._openReader(join(resourcesPath, "Body.data"))
		reader.close()

	def test_reader_invalid_paths(self):
		fixturePath = self._binFixturePath()

		emptyDir = join(self.tempDir, "appledict-bin-empty")
		os.mkdir(emptyDir)
		with self.assertRaises(OSError):
			self._openReader(emptyDir)

		with self.assertRaises(OSError):
			self._openReader(join(fixturePath, "Contents", "DefaultStyle.css"))

		invalidParent = join(self.tempDir, "appledict-bin-invalid-body")
		os.makedirs(invalidParent)
		bodyPath = join(invalidParent, "Body.data")
		with open(bodyPath, "wb"):
			pass
		with self.assertRaises(OSError):
			self._openReader(bodyPath)

		missingBody = self._copyBinFixture("appledict-bin-missing-body")
		os.remove(join(missingBody, "Contents", "Body.data"))
		with self.assertRaises(OSError):
			self._openReader(missingBody)

	def test_reader_metadata_errors(self):
		missingPlist = self._copyBinFixture("appledict-bin-missing-plist")
		os.remove(join(missingPlist, "Contents", "Info.plist"))
		with self.assertRaises(OSError):
			self._openReader(missingPlist)

		badPlist = self._copyBinFixture("appledict-bin-bad-plist")
		with open(join(badPlist, "Contents", "Info.plist"), "wb") as file:
			file.write(b"not a plist")
		with self.assertRaises(OSError):
			self._openReader(badPlist)

		emptyLangs = self._copyBinFixture("appledict-bin-empty-langs")
		self._editPlist(
			emptyLangs,
			lambda metadata: metadata.update(DCSDictionaryLanguages=[]),
		)
		reader = self._openReader(emptyLangs)
		reader.close()

	def test_reader_read_options(self):
		inputPath = self._binFixturePath()

		for readOptions, expected in (
			({}, "<!DOCTYPE html>"),
			({"html_full": False}, "<div>"),
			({"html": False}, ""),
		):
			outputPath = self.newTempFilePath(
				"appledict-bin-options-" + str(len(readOptions)) + ".txt",
			)
			glos = Glossary()
			glos.convert(
				ConvertArgs(
					inputFilename=inputPath,
					outputFilename=outputPath,
					inputFormat="AppleDictBin",
					outputFormat="Tabfile",
					readOptions=readOptions,
				)
			)
			with open(outputPath, encoding="utf-8") as file:
				text = file.read()
			if expected:
				self.assertIn(expected, text)

	def test_reader_body_errors(self):
		def writeBody(dirPath, data):
			with open(join(dirPath, "Contents", "Body.data"), "wb") as file:
				file.write(data)

		noEntry = self._copyBinFixture("appledict-bin-no-entry")
		writeBody(noEntry, _heapBytes([b"no entry tag here"]))
		with self.assertRaises(OSError):
			self._openReader(noEntry)

		bigOffset = self._copyBinFixture("appledict-bin-big-offset")
		writeBody(
			bigOffset,
			_heapBytes([b"ABCDE<d:entry xmlns:d='" + APPLE_NS.encode() + b"'/>"]),
		)
		with self.assertRaises(OSError):
			self._openReader(bigOffset)

		shortPrefix = self._copyBinFixture("appledict-bin-short-prefix")
		shortEntry = (
			f'<d:entry xmlns:d="{APPLE_NS}" id="tiny" d:title="tiny">x</d:entry>\n'
		).encode()
		writeBody(
			shortPrefix,
			_heapBytes([len(shortEntry).to_bytes(4, "little")[:3] + shortEntry]),
		)
		reader = self._openReader(shortPrefix)
		self.assertEqual(len(reader), 1)
		list(reader)
		reader.close()

		noEntryElement = self._copyBinFixture("appledict-bin-no-entry-element")
		writeBody(
			noEntryElement,
			_heapBytes([f'<d:entryX xmlns:d="{APPLE_NS}"/>'.encode()]),
		)
		reader = self._openReader(noEntryElement)
		list(reader)
		reader.close()

		noTitle = self._copyBinFixture("appledict-bin-no-title")
		writeBody(
			noTitle,
			_heapBytes(
				[
					f'<d:entry xmlns:d="{APPLE_NS}" id="x"><p>hi</p></d:entry>'.encode(),
				],
			),
		)
		reader = self._openReader(noTitle)
		reader.close()

		noIdClose = self._copyBinFixture("appledict-bin-no-id-close")
		writeBody(
			noIdClose,
			_heapBytes([f"<d:entry xmlns:d='{APPLE_NS}' id=\"abc".encode()]),
		)
		reader = self._openReader(noIdClose)
		reader.close()

		noTitleClose = self._copyBinFixture("appledict-bin-no-title-close")
		writeBody(
			noTitleClose,
			_heapBytes(
				[
					f'<d:entry xmlns:d=\'{APPLE_NS}\' id="x" d:title="abc'.encode(),
				],
			),
		)
		reader = self._openReader(noTitleClose)
		reader.close()

		badXml = self._copyBinFixture("appledict-bin-bad-xml")
		writeBody(
			badXml,
			_heapBytes(
				[
					f'<d:entry xmlns:d="{APPLE_NS}" id="x" d:title="t">'
					f"<b></d:entry>".encode(),
				],
			),
		)
		reader = self._openReader(badXml)
		from lxml import etree

		with self.assertRaises(etree.XMLSyntaxError):
			list(reader)
		reader.close()

	def test_reader_keytext_compression(self):
		inputDir = self._copyBinFixture("appledict-bin-compressed-keytext")
		keyTextPath = join(inputDir, "Contents", "KeyText.data")
		with open(keyTextPath, "rb") as file:
			rawKeyText = file.read()
		with open(keyTextPath, "wb") as file:
			file.write(_compressKeyText(rawKeyText))

		def addCompression(metadata):
			firstIndex = metadata["IDXDictionaryIndexes"][0]
			firstIndex["TrieAuxiliaryDataOptions"]["HeapDataCompressionType"] = 1

		self._editPlist(inputDir, addCompression)

		outputPath = self.newTempFilePath("appledict-bin-compressed.txt")
		glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputDir,
				outputFilename=outputPath,
				inputFormat="AppleDictBin",
				outputFormat="Tabfile",
				readOptions={"html_full": False},
			)
		)
		with open(outputPath, encoding="utf-8") as file:
			text = file.read()
		self.assertIn("alpha|alpha-alt\t", text)

	def test_reader_keytext_fixed_fields(self):
		def setFixedFields(count):
			def edit(metadata):
				firstIndex = metadata["IDXDictionaryIndexes"][0]
				firstIndex["IDXIndexDataFields"]["IDXFixedDataFields"] = [
					{"IDXDataFieldName": "DCSPrivateFlag", "IDXDataSize": 2}
					for _ in range(count)
				]

			return edit

		def writeKeyText(dirPath, data):
			with open(join(dirPath, "Contents", "KeyText.data"), "wb") as file:
				file.write(data)

		twoFields = self._copyBinFixture("appledict-bin-two-fixed-fields")
		self._editPlist(twoFields, setFixedFields(2))
		reader = self._openReader(twoFields)
		reader.close()

		badFlagDir = self._copyBinFixture("appledict-bin-bad-flag")
		self._editPlist(badFlagDir, setFixedFields(1))
		writeKeyText(badFlagDir, _heapBytes([_keyData(4, "alpha-alt", 0x40)]))
		reader = self._openReader(badFlagDir)
		reader.close()

		secondLang = self._copyBinFixture("appledict-bin-second-lang-flag")
		self._editPlist(secondLang, setFixedFields(1))
		writeKeyText(secondLang, _heapBytes([_keyData(4, "alpha-alt", 0x22)]))
		outputPath = self.newTempFilePath("appledict-bin-fixed.txt")
		glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=secondLang,
				outputFilename=outputPath,
				inputFormat="AppleDictBin",
				outputFormat="Tabfile",
				readOptions={"html_full": False},
			)
		)
		with open(outputPath, encoding="utf-8") as file:
			text = file.read()
		self.assertIn("alpha|alpha-alt\t", text)

	def test_reader_resource_symlink(self):
		inputDir = self._copyBinFixture("appledict-bin-broken-symlink")
		os.symlink(
			join(self.tempDir, "does-not-exist"),
			join(inputDir, "Contents", "Resources", "broken"),
		)
		reader = self._openReader(inputDir)
		list(reader)
		reader.close()


if __name__ == "__main__":
	unittest.main()
