"""Unit tests for Aard2 SLOB internals that do not need a Glossary object."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from os.path import abspath, dirname, join
from unittest import mock

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary.plugins.aard2_slob import _compressions
from pyglossary.plugins.aard2_slob._binary import meld_ints
from pyglossary.plugins.aard2_slob._blob import KeydItemDict
from pyglossary.plugins.aard2_slob._collate import TERTIARY
from pyglossary.plugins.aard2_slob._exceptions import (
	IncorrectFileSize,
	UnknownCompression,
	UnknownEncoding,
	UnknownFileFormat,
)
from pyglossary.plugins.aard2_slob._item_lists import Bin, ItemList
from pyglossary.plugins.aard2_slob._multifile import MultiFileReader
from pyglossary.plugins.aard2_slob._slob_obj import Slob
from pyglossary.plugins.aard2_slob._struct import StructReader, StructWriter
from pyglossary.plugins.aard2_slob._writer import Writer as SlobWriter

dataDir = join(dirname(abspath(__file__)), "data")


class SlobTestCase(unittest.TestCase):
	"""Base class providing temporary files and access to test fixtures."""

	def setUp(self):
		self.tmpdir = tempfile.TemporaryDirectory(prefix="aard2_slob_test-")

	def tearDown(self):
		self.tmpdir.cleanup()

	def newTempFilePath(self, name: str) -> str:
		return join(self.tmpdir.name, name)

	@staticmethod
	def fixturePath(name: str) -> str:
		return join(dataDir, name)


class TestBadFileFixtures(SlobTestCase):
	def test_bad_file_fixtures(self):
		cases = {
			"3-en-en-tags-bad-magic.slob": UnknownFileFormat,
			"3-en-en-tags-bad-encoding.slob": UnknownEncoding,
			"3-en-en-tags-bad-compression.slob": UnknownCompression,
			"3-en-en-tags-truncated.slob": IncorrectFileSize,
			"3-en-en-tags-oversized.slob": IncorrectFileSize,
		}
		for name, exception in cases.items():
			with self.subTest(name=name):
				with self.assertRaises(exception):
					Slob(self.fixturePath(name))


class TestSlobObject(SlobTestCase):
	def test_slob_object_properties_and_get(self):
		path = self.fixturePath("3-en-en-tags.slob")
		with Slob(path) as slob:
			self.assertEqual(len(slob), 4)
			self.assertTrue(slob.identity)
			self.assertEqual(slob.blob_count, 3)
			self.assertEqual(slob.compression, "lzma2")
			self.assertEqual(slob.encoding, "utf-8")
			self.assertIn("text/html; charset=utf-8", slob.content_types)

			blob = slob[0]
			self.assertEqual(str(blob), blob.key)
			self.assertIn("Blob", repr(blob))
			contentType, content = slob.get(blob.identity)
			self.assertEqual(contentType, blob.content_type)
			self.assertEqual(content, blob.content)

			with self.assertRaises(IndexError):
				slob[999]
			with self.assertRaises(IndexError):
				slob.get(meld_ints(999, 0))

			for dict_ in (
				slob.as_dict(),
				slob.as_dict(TERTIARY, maxlength=2),
			):
				self.assertEqual(len(dict_), len(slob))
				self.assertIn(blob.key, dict_)
				self.assertNotIn("missing", dict_)
				self.assertFalse("missing" in dict_)
				self.assertEqual(len(list(dict_["banana"])), 1)


class TestSlobInternalHelpers(SlobTestCase):
	def test_multifile_reader(self):
		path1 = self.newTempFilePath("part1")
		path2 = self.newTempFilePath("part2")
		with open(path1, "wb") as f:
			f.write(b"ab")
		with open(path2, "wb") as f:
			f.write(b"cd")

		reader = MultiFileReader(path1, path2)
		self.assertFalse(reader.isatty())
		self.assertTrue(reader.readable())
		self.assertTrue(reader.seekable())
		self.assertFalse(reader.writable())
		self.assertEqual(reader.seek(1), 1)
		self.assertEqual(reader.read(2), b"bc")
		self.assertEqual(reader.seek(1, io.SEEK_CUR), 4)
		self.assertEqual(reader.seek(-1, io.SEEK_END), 3)
		with self.assertRaises(ValueError):
			reader.seek(0, 99)
		self.assertEqual(reader.read(), b"d")
		reader.close()
		self.assertTrue(reader.closed)

	def test_struct_reader_and_writer(self):
		with self.assertRaises(ValueError):
			StructReader(io.BytesIO(b"\x00")).read_tiny_text()

		data = bytes([255]) + b"ab\x00" + b"c" * (255 - 3)
		reader = StructReader(io.BytesIO(data), encoding="utf-8")
		self.assertEqual(reader.read_tiny_text(), "ab")
		noTerminator = StructReader(
			io.BytesIO(bytes([255]) + b"x" * 255),
			encoding="utf-8",
		)
		self.assertEqual(noTerminator.read_tiny_text(), "x" * 255)
		reader.write(b"x")
		reader.flush()
		reader.close()

		writer = StructWriter(io.BytesIO(), encoding="utf-8")
		writer.write_byte(1)
		with self.assertRaises(ValueError):
			StructWriter(io.BytesIO(), encoding=None).write_text("x")
		with self.assertRaises(ValueError):
			writer.write_text("x" * (2**16))

	def test_item_list_type_and_index_errors(self):
		reader = StructReader(io.BytesIO(b"\x00" * 8))
		with self.assertRaises(TypeError):
			ItemList(reader, 0, None, ">I")

		itemList = ItemList(reader, 0, 0, ">I")
		self.assertIsNone(itemList._read_item())
		with self.assertRaises(IndexError):
			itemList[0]

	def test_bin_and_keyd_item_dict(self):
		bin_ = Bin(1, b"\x00\x00\x00\x00\x00\x00\x00\x01a")
		self.assertEqual(bin_[0], b"a")
		with self.assertRaises(IndexError):
			bin_[1]

		class FakeBlob:
			def __init__(self, key):
				self.key = key

		dict_ = KeydItemDict([FakeBlob("a"), FakeBlob("b")], TERTIARY)
		self.assertEqual(len(dict_), 2)
		self.assertIn("a", dict_)
		self.assertNotIn("c", dict_)

	def test_init_compressions_with_missing_modules(self):
		originalModules = _compressions._basicCompressionModules
		realImport = __import__

		def failingLoader():
			raise ImportError("missing")

		def fakeImport(name, *args, **kwargs):
			if name == "lzma":
				raise ImportError("missing")
			return realImport(name, *args, **kwargs)

		try:
			_compressions._basicCompressionModules = {"fake": failingLoader}
			with mock.patch("builtins.__import__", side_effect=fakeImport):
				compressions = _compressions._init_compressions()
		finally:
			_compressions._basicCompressionModules = originalModules

		self.assertNotIn("fake", compressions)
		self.assertNotIn("lzma2", compressions)


class TestSlobWriterEdge(SlobTestCase):
	def test_constructor_errors(self):
		path = self.newTempFilePath("existing.slob")
		with open(path, "wb"):
			pass
		with self.assertRaises(SystemExit):
			SlobWriter(path)
		with self.assertRaises(UnknownEncoding):
			SlobWriter(self.newTempFilePath("bad-encoding.slob"), encoding="x-bad")
		with self.assertRaises(UnknownCompression):
			SlobWriter(
				self.newTempFilePath("bad-compression.slob"),
				compression="x-bad",
			)

	def test_writer_events_and_close_without_finalize(self):
		events = []
		path = self.newTempFilePath("events.slob")
		writer = SlobWriter(path, observer=events.append)
		writer.tag("n" * 256, "value")
		writer.tag("name", "v" * 256)
		with mock.patch(
			"pyglossary.plugins.aard2_slob._writer.MAX_LARGE_BYTE_STRING_LEN",
			1,
		):
			writer.add(b"xx", "big")
		with (
			mock.patch(
				"pyglossary.plugins.aard2_slob._writer.MAX_TEXT_LEN",
				1,
			),
			mock.patch(
				"pyglossary.plugins.aard2_slob._writer.MAX_TINY_TEXT_LEN",
				1,
			),
		):
			writer.add(b"x", "key", content_type="type")
			writer.add(b"x", "key")
			writer.add(b"x", "key", "frag")
			writer.add_alias("alias", "target")
			writer.add_alias("a", "target")
		writer.min_bin_size = 0
		writer.add(b"x", "flush")
		writer.f_ref_positions.close = mock.Mock(side_effect=Exception)
		writer.close()

		self.assertLessEqual(
			{"tag_name_too_long", "tag_value_too_long", "content_too_long"},
			{event.name for event in events},
		)
		self.assertIn("content_type_too_long", {event.name for event in events})
		self.assertIn("key_too_long", {event.name for event in events})
		self.assertIn("alias_too_long", {event.name for event in events})
		self.assertIn("alias_target_too_long", {event.name for event in events})
		self.assertIn("name", writer.tags)
		self.assertEqual(writer.tags["name"], "")

	def test_writer_context_manager_finalize_then_close(self):
		path = self.newTempFilePath("context.slob")
		with SlobWriter(path) as writer:
			writer.add(b"a", "a")
			writer.finalize()
			writer._write_current_bin()
		self.assertTrue(os.path.isfile(path))

	def test_writer_close_after_finalize(self):
		path = self.newTempFilePath("closed.slob")
		writer = SlobWriter(path)
		writer.add(b"a", "a")
		writer.finalize()
		writer.close()


if __name__ == "__main__":
	unittest.main()
