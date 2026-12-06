from __future__ import annotations

import datetime
import hashlib
import importlib
import os
import re
import sys
import types
import unittest
from collections import Counter
from os.path import abspath, dirname, isfile, join
from unittest import mock
from urllib.parse import unquote

rootDir = dirname(dirname(dirname(dirname(abspath(__file__)))))
sys.path.insert(0, rootDir)

from pyglossary.exp import octopus_mdict_writer
from pyglossary.exp.octopus_mdict_writer import mdict_writer
from pyglossary.exp.octopus_mdict_writer.mdict_writer import (
	MDictWriter,
	ParameterError,
	encrypt_key,
)
from pyglossary.exp.octopus_mdict_writer.writer import Writer
from pyglossary.glossary_v2 import ConvertArgs, Glossary
from pyglossary.plugin_prop import PluginProp
from pyglossary.utils.os_utils import listFilesRecursiveRelPath
from tests.glossary_v2_test import TestGlossaryBase, testLocalDataDir

writeFormat = octopus_mdict_writer.name
_re_internal_link = re.compile(
	r'href=(?P<q>["\'])(?:bword://|entry://)(?P<target>.*?)(?P=q)',
)


def _normalizeDefi(defi):
	def repl(m):
		return f"href={m.group('q')}bword://{unquote(m.group('target'))}{m.group('q')}"

	return _re_internal_link.sub(repl, defi)


def _tabEntries(path):
	glos = Glossary()
	glos.directRead(path, formatName="Tabfile")
	entries = Counter()
	for entry in glos:
		if entry.isData():
			continue
		defi = _normalizeDefi(entry.defi)
		for term in entry.l_term:
			entries[(term, defi)] += 1
	glos.cleanup()
	glos.clear()
	return entries


class TestGlossaryOctopusMdictWriter(TestGlossaryBase):
	def setUp(self):
		super().setUp()
		self.pluginAdded = writeFormat not in Glossary.plugins
		if self.pluginAdded:
			prop = PluginProp.fromModule(octopus_mdict_writer)
			Glossary.plugins[prop.name] = prop
			Glossary.formatsWriteOptions[prop.name] = prop.getWriteOptions()
		elif writeFormat not in Glossary.formatsWriteOptions:
			Glossary.formatsWriteOptions[writeFormat] = Glossary.plugins[
				writeFormat
			].getWriteOptions()

	def tearDown(self):
		if self.pluginAdded:
			Glossary.plugins.pop(writeFormat, None)
			Glossary.formatsWriteOptions.pop(writeFormat, None)
		super().tearDown()

	def _roundtrip(self, fixture, writeOptions=None, readOptions=None):
		stem = os.path.splitext(fixture)[0]
		inputPath = join(testLocalDataDir, fixture)
		mdxPath = self.newTempFilePath(f"{stem}.mdx")
		Glossary().convert(
			ConvertArgs(
				inputFilename=inputPath,
				outputFilename=mdxPath,
				inputFormat="Tabfile",
				outputFormat=writeFormat,
				writeOptions=writeOptions or {},
			)
		)
		self.assertTrue(isfile(mdxPath))
		backPath = self.newTempFilePath(f"{stem}-back.txt")
		Glossary().convert(
			ConvertArgs(
				inputFilename=mdxPath,
				outputFilename=backPath,
				inputFormat="OctopusMdict",
				outputFormat="Tabfile",
				readOptions=readOptions or {},
			)
		)
		self.assertEqual(_tabEntries(inputPath), _tabEntries(backPath))
		return mdxPath, backPath

	def test_convert_txt_mdx_roundtrip(self):
		for fixture in (
			"004-bar.txt",
			"006-empty.txt",
			"2-en-en-inline-images.txt",
			"3-en-en-csv-escape.txt",
			"5-en-en.txt",
			"13-en-en.txt",
			"14-en-en-md.txt",
			"21-en-en-appledict-src.txt",
			"24-en-en-markdown.txt",
			"100-cyber_lexicon_en-es-v4.txt",
			"100-en-de-v4.txt",
			"100-en-fa.txt",
			"100-ja-en.txt",
			"225-ja-ja-epwing.txt",
			"freedict-sample-2024-12-19-v4.txt",
		):
			with self.subTest(fixture=fixture):
				self._roundtrip(fixture)

	def test_convert_txt_mdx_encodings(self):
		for encoding in ("utf-8", "utf-16", "gbk", "big5"):
			with self.subTest(encoding=encoding):
				self._roundtrip("004-bar.txt", writeOptions={"encoding": encoding})

	def test_convert_txt_mdx_compression_types(self):
		self._roundtrip("14-en-en-md.txt", writeOptions={"compression_type": 2})

	def test_convert_txt_mdx_non_zlib_compression(self):
		for compression in (0, 1):
			with self.subTest(compression=compression):
				fixture = "14-en-en-md.txt"
				stem = os.path.splitext(fixture)[0]
				outputPath = self.newTempFilePath(f"{stem}-{compression}.mdx")
				result = Glossary().convert(
					ConvertArgs(
						inputFilename=join(testLocalDataDir, fixture),
						outputFilename=outputPath,
						inputFormat="Tabfile",
						outputFormat=writeFormat,
						writeOptions={"compression_type": compression},
					),
				)
				self.assertEqual(result, outputPath)
				self.assertTrue(isfile(outputPath))

	def test_convert_txt_mdx_block_sizes(self):
		self._roundtrip(
			"100-ja-en.txt",
			writeOptions={"key_block_size": 8, "record_block_size": 32},
		)

	def test_convert_txt_mdx_audio(self):
		_mdxPath, backPath = self._roundtrip(
			"13-en-en.txt",
			writeOptions={"audio": True},
			readOptions={"audio": True},
		)
		with open(backPath, encoding="utf-8") as file:
			text = file.read()
		self.assertIn('<audio controls src="audio/sound.mp3"></audio>', text)
		self.assertNotIn('href="sound://', text)

	def test_convert_txt_mdx_mdd_resources(self):
		fixture = "57-en-en-blocks.txt"
		stem = os.path.splitext(fixture)[0]
		inputPath = join(testLocalDataDir, fixture)
		mdxPath = self.newTempFilePath(f"{stem}.mdx")
		Glossary().convert(
			ConvertArgs(
				inputFilename=inputPath,
				outputFilename=mdxPath,
				inputFormat="Tabfile",
				outputFormat=writeFormat,
			)
		)
		mddPath = os.path.splitext(mdxPath)[0] + ".mdd"
		self.assertTrue(isfile(mddPath))

		glos = Glossary()
		glos.directRead(mdxPath, formatName="OctopusMdict")
		dataNames = {entry.getFileName() for entry in glos if entry.isData()}
		glos.cleanup()
		glos.clear()

		resDir = f"{inputPath}_res"
		expected = set(listFilesRecursiveRelPath(resDir))
		self.assertEqual(dataNames, expected)

		backPath = self.newTempFilePath(f"{stem}-back.txt")
		Glossary().convert(
			ConvertArgs(
				inputFilename=mdxPath,
				outputFilename=backPath,
				inputFormat="OctopusMdict",
				outputFormat="Tabfile",
			)
		)
		self.assertEqual(_tabEntries(inputPath), _tabEntries(backPath))

	def test_convert_txt_mdx_fallback_on_writer_error(self):
		inputPath = join(testLocalDataDir, "5-en-en.txt")
		outputPath = self.newTempFilePath("fallback.mdx")
		pluginModule = Glossary.plugins[writeFormat].module
		writerModule = importlib.import_module(f"{pluginModule.__name__}.mdict_writer")
		with (
			mock.patch.object(
				writerModule,
				"MDictWriter",
				side_effect=RuntimeError("boom"),
			),
			mock.patch("traceback.print_exc"),
		):
			Glossary().convert(
				ConvertArgs(
					inputFilename=inputPath,
					outputFilename=outputPath,
					inputFormat="Tabfile",
					outputFormat=writeFormat,
				)
			)
		with open(outputPath, encoding="utf-8") as file:
			text = file.read()
		self.assertIn("apple\n", text)
		self.assertIn("</>\n", text)

	def test_convert_txt_mdx_sha1sum(self):
		fixture = "14-en-en-md.txt"
		inputPath = join(testLocalDataDir, fixture)
		mdxPath = self.newTempFilePath(f"{fixture}.mdx")
		pluginModule = Glossary.plugins[writeFormat].module
		writerModule = importlib.import_module(f"{pluginModule.__name__}.mdict_writer")

		class FixedNow:
			def date(self):
				return datetime.date(2026, 1, 1)

		class FixedDateTime:
			@classmethod
			def now(cls, **_kwargs):
				return FixedNow()

		fixedDatetime = types.SimpleNamespace(
			datetime=FixedDateTime,
			UTC=datetime.UTC,
		)
		with mock.patch.object(writerModule, "datetime", fixedDatetime):
			Glossary().convert(
				ConvertArgs(
					inputFilename=inputPath,
					outputFilename=mdxPath,
					inputFormat="Tabfile",
					outputFormat=writeFormat,
				)
			)
		with open(mdxPath, "rb") as file:
			sha1sum = hashlib.sha1(file.read()).hexdigest()
		self.assertEqual(
			sha1sum,
			"64a45fa83ee4efc59cefdb847c1b54d8e5e33dea",
		)


class TestMdictWriter(TestGlossaryBase):
	def _write(self, data, **kwargs):
		outputPath = self.newTempFilePath("mdict-writer.mdx")
		with open(outputPath, "wb") as file:
			MDictWriter(data, title="Title", description="Description", **kwargs).write(
				file,
			)
		self.assertTrue(isfile(outputPath))
		return outputPath

	def test_write_version_1_2(self):
		self._write([("a", "def a"), ("b", "def b")], version="1.2")

	def test_write_simple_dict_input(self):
		self._write({"a": "def a", "b": "def b"})

	def test_write_encrypt_index(self):
		self._write(
			[("a", "def a")],
			encrypt_index=True,
			encrypt_key=b"0123456789abcdef",
		)

	def test_write_encrypted_with_email(self):
		self._write(
			[("a", "def a")],
			encrypt_key=b"0123456789abcdef",
			register_by="email",
			user_email="user@example.com",
		)

	def test_write_encrypted_with_device_id(self):
		self._write(
			[("a", "def a")],
			encrypt_key=b"0123456789abcdef",
			register_by="device_id",
			user_device_id="device-1",
		)

	def test_write_version_1_2_encrypted(self):
		self._write(
			[("a", "def a")],
			version="1.2",
			encrypt_key=b"0123456789abcdef",
			register_by="email",
			user_email="user@example.com",
		)

	def test_write_version_1_2_encrypt_index_error(self):
		outputPath = self.newTempFilePath("v1.2-encrypted-index.mdx")
		with self.assertRaisesRegex(ParameterError, "not supported in version 1.2"):
			with open(outputPath, "wb") as file:
				MDictWriter(
					[("a", "def a")],
					title="Title",
					description="Description",
					version="1.2",
					encrypt_index=True,
				).write(file)

	def test_write_encrypted_without_registration_details(self):
		for register_by in ("email", "device_id"):
			with self.subTest(register_by=register_by):
				self._write(
					[("a", "def a")],
					encrypt_key=b"0123456789abcdef",
					register_by=register_by,
				)

	def test_lzo_fallback_to_zlib(self):
		with mock.patch.object(mdict_writer, "HAVE_LZO", False):
			self._write([("a", "def a")], compression_type=1)

	def test_invalid_parameters(self):
		cases = (
			({"encoding": "latin-1"}, "Unknown encoding"),
			({"version": "3.0"}, "Unknown version"),
			({"register_by": "phone"}, "Unknown register_by type"),
			({"compression_type": 3}, "Unknown compression type"),
		)
		for kwargs, message in cases:
			with self.subTest(kwargs=kwargs):
				outputPath = self.newTempFilePath("invalid.mdx")
				with self.assertRaisesRegex(ParameterError, message):
					with open(outputPath, "wb") as file:
						MDictWriter(
							[("a", "def a")],
							title="Title",
							description="Description",
							**kwargs,
						).write(file)

	def test_encrypt_key_errors(self):
		with self.assertRaisesRegex(ParameterError, "exactly one"):
			encrypt_key(b"key")
		with self.assertRaisesRegex(ParameterError, "exactly one"):
			encrypt_key(b"key", email="a@example.com", device_id="device")


class TestWriter(TestGlossaryBase):
	def test_fixDefi_invalid_percent_encoding(self):
		writer = Writer(Glossary())
		defi = '<a href="entry://bad%FF">bad</a>'
		self.assertEqual(
			writer.fixDefi(defi),
			'<a href="entry://bad%25FF">bad</a>',
		)

	def test_write_no_entries(self):
		class Entry:
			def isData(self):
				return False

			l_term = []
			defi = "definition"

		writer = Writer(Glossary())
		outputPath = self.newTempFilePath("no-entries.mdx")
		writer.open(outputPath)
		gen = writer.write()
		next(gen)
		gen.send(Entry())
		with self.assertLogs("pyglossary", level="WARNING") as logs:
			with self.assertRaises(StopIteration):
				gen.send(None)
		self.assertIn("No entries to write", "\n".join(logs.output))
		self.assertFalse(isfile(outputPath))

	def test_write_data_only(self):
		class DataEntry:
			def isData(self):
				return True

			s_word = "file.bin"
			data = b"data"

		writer = Writer(Glossary())
		outputPath = self.newTempFilePath("data-only.mdx")
		writer.open(outputPath)
		gen = writer.write()
		next(gen)
		gen.send(DataEntry())
		with self.assertRaises(StopIteration):
			gen.send(None)
		self.assertFalse(isfile(outputPath))
		self.assertTrue(isfile(f"{os.path.splitext(outputPath)[0]}.mdd"))


if __name__ == "__main__":
	unittest.main()
