import os
import pathlib
import sys
import unicodedata
import unittest
from os.path import isfile, join
from typing import TYPE_CHECKING, cast
from unittest import mock

from glossary_v2_test import TestGlossaryBase, testLocalDataDir

from pyglossary.entry import DataEntry
from pyglossary.glossary_v2 import Glossary
from pyglossary.plugins.aard2_slob._slob_obj import Slob
from pyglossary.plugins.aard2_slob._writer import Writer as SlobWriter
from pyglossary.plugins.aard2_slob.reader import Reader
from pyglossary.plugins.aard2_slob.writer import Writer as PluginWriter

if TYPE_CHECKING:
	from pyglossary.plugins.aard2_slob._blob import Blob


SlobFixtures = {
	"3-en-en-tags.slob",
	"3-en-en-tags-bad-magic.slob",
	"3-en-en-tags-bad-encoding.slob",
	"3-en-en-tags-bad-compression.slob",
	"3-en-en-tags-truncated.slob",
	"3-en-en-tags-oversized.slob",
}


class TestGlossarySlobRead(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= SlobFixtures
		self.dataFile |= {
			"1-en-en-min.slob",
			"res/data.json",
		}

	def setUp(self):
		TestGlossaryBase.setUp(self)

	def convert_slob_txt(self, fname, fname2, resFiles, sha1sum=None, **convertArgs):
		resFilesPath = {
			resFileName: self.newTempFilePath(f"{fname}-2.txt_res/{resFileName}")
			for resFileName in resFiles
		}

		self.convert(
			f"{fname}.slob",
			f"{fname}-2.txt",
			compareText="" if sha1sum else f"{fname2}.txt",
			sha1sum=sha1sum,
			**convertArgs,
		)

		for resFileName in resFiles:
			fpath1 = self.downloadFile(f"res/{resFileName}")
			fpath2 = resFilesPath[resFileName]
			self.compareBinaryFiles(fpath1, fpath2)

	def test_reader_all_tags_and_content_types(self):
		glos = Glossary()
		reader = Reader(glos)
		reader.open(self.downloadFile("3-en-en-tags.slob"))

		self.assertEqual(len(reader), 4)
		self.assertEqual(reader.countResourceFiles(), 0)
		self.assertEqual(glos.getInfo("name"), "Sample SLOB")
		self.assertEqual(glos.getInfo("author"), "PyGlossary tests")
		self.assertEqual(
			glos.getInfo("copyright"),
			"Synthetic sample for PyGlossary tests\nMIT\nhttps://example.invalid/license",
		)
		self.assertEqual(glos.getInfo("website"), "sample_slob")
		self.assertEqual(glos.getInfo("edition"), "1")
		self.assertEqual(glos.getInfo("slob.custom.unknown"), "custom value")

		entries = [entry for entry in reader if entry is not None]
		self.assertEqual(len(entries), 3)
		htmlEntries = [
			entry for entry in entries if not entry.isData() and entry.defiFormat == "h"
		]
		self.assertEqual(len(htmlEntries), 1)
		self.assertIn('href="entry://other"', htmlEntries[0].defi)
		self.assertIn('href="http://example.invalid/x"', htmlEntries[0].defi)
		textEntries = [
			entry for entry in entries if not entry.isData() and entry.defiFormat == "m"
		]
		self.assertEqual(len(textEntries), 1)
		self.assertEqual(textEntries[0].defi, "banana plain text")
		dataEntries = [entry for entry in entries if entry.isData()]
		self.assertEqual(len(dataEntries), 1)
		self.assertEqual(dataEntries[0].getFileName(), "data.json")
		reader.close()

	def test_reader_missing_optional_tags(self):
		glos = Glossary()
		reader = Reader(glos)
		reader.open(join(testLocalDataDir, "1-en-en-min.slob"))
		try:
			self.assertEqual(len(reader), 1)
			self.assertEqual([entry.s_term for entry in reader], ["word"])
		finally:
			reader.close()
		self.assertEqual(glos.getInfo("name"), "Minimal")
		self.assertEqual(glos.getInfo("author"), "")
		self.assertEqual(glos.getInfo("copyright"), "")
		self.assertEqual(glos.getInfo("website"), "")
		self.assertEqual(glos.getInfo("edition"), "")

	def test_reader_not_open(self):
		glos = Glossary()
		reader = Reader(glos)
		self.assertEqual(len(reader), 0)
		with self.assertRaises(RuntimeError):
			next(iter(reader))
		reader.close()

	def test_reader_icu_missing(self):
		glos = Glossary()
		reader = Reader(glos)
		with mock.patch.dict(sys.modules, {"icu": None}):
			with self.assertRaises(ModuleNotFoundError):
				reader.open(self.downloadFile("3-en-en-tags.slob"))

	def test_convert_slob_txt_1(self):
		self.convert_slob_txt(
			"3-en-en-tags",
			"2-en-en-tags",
			resFiles=["data.json"],
			sha1sum="eeeb137c1f7677c989661e74d9ea57d1e99606e1",
		)

	def test_convert_slob_txt_2(self):
		self.convert_slob_txt(
			"3-en-en-tags",
			"2-en-en-tags",
			resFiles=["data.json"],
			direct=False,
			sha1sum="eeeb137c1f7677c989661e74d9ea57d1e99606e1",
		)

	def test_convert_slob_txt_3(self):
		self.convert_slob_txt(
			"3-en-en-tags",
			"2-en-en-tags",
			resFiles=["data.json"],
			sqlite=True,
			sha1sum="eeeb137c1f7677c989661e74d9ea57d1e99606e1",
		)

	def test_convert_slob_txt_4(self):
		self.convert_slob_txt(
			"3-en-en-tags",
			"2-en-en-tags",
			resFiles=["data.json"],
			sort=True,
			sha1sum="eeeb137c1f7677c989661e74d9ea57d1e99606e1",
		)


class TestGlossarySlobWrite(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"300-ru-en.txt": "77cfee2f",
		}

	def setUp(self):
		TestGlossaryBase.setUp(self)

	def makeWriter(self, name="test.slob", metadata=True, **kwargs):
		glos = Glossary()
		glos.setInfo("name", "Test dictionary")
		if metadata:
			glos.setInfo("creationTime", "2024-01-02T03:04:05+00:00")
			glos.setInfo("author", "Tester")
			glos.setInfo("license", "MIT")
		path = self.newTempFilePath(name)
		writer = PluginWriter(glos)
		writer.open(path)
		for key, value in kwargs.items():
			setattr(writer, key, value)
		return writer, path, glos

	def test_plugin_writer_open_existing_and_finish_unopened(self):
		glos = Glossary()
		writer = PluginWriter(glos)
		writer.finish()

		path = self.newTempFilePath("existing.slob")
		pathlib.Path(path).write_bytes(b"old")
		writer = PluginWriter(glos)
		writer.open(path)
		writer.finish()
		self.assertTrue(os.path.isfile(path))
		self.assertFalse(os.path.isfile(path + ".bak"))

		writer = PluginWriter(glos)
		with mock.patch.dict(sys.modules, {"icu": None}):
			with self.assertRaises(ModuleNotFoundError):
				writer.open(self.newTempFilePath("icu.slob"))

	def test_plugin_writer_add_entry_branches(self):
		writer, path, glos = self.makeWriter(
			_term_title=True,
			_separate_alternates=True,
			_audio_goldendict=True,
		)
		entry = glos.newEntry(("word", "alt"), "plain definition", defiFormat="m")
		writer.addEntry(entry)

		entry = glos.newEntry("html", "<b>html</b>", defiFormat="h")
		writer.addEntry(entry)

		entry = glos.newEntry("xterm", "xdxf definition", defiFormat="x")
		writer.addEntry(entry)

		writer.finish()
		self.assertTrue(os.path.isfile(path))

		writer = PluginWriter(glos)
		with self.assertRaises(ValueError):
			writer.addEntry(entry)

	def test_plugin_writer_add_entry_with_content_type_and_no_metadata(self):
		writer, path, glos = self.makeWriter(
			name="content-type.slob",
			metadata=False,
			_content_type="application/x-custom",
			_audio_goldendict=False,
		)
		entry = glos.newEntry(("one", "two"), '<a href="sound://x">x</a>', defiFormat="h")
		writer.addEntry(entry)
		writer.finish()
		self.assertTrue(os.path.isfile(path))

	def test_plugin_writer_add_data_entry_branches(self):
		writer, path, glos = self.makeWriter()

		writer.addDataEntry(glos.newDataEntry("image.png", b"png"))
		writer.addDataEntry(glos.newDataEntry("file.unknown", b"x"))
		writer.addDataEntry(DataEntry("\ud800.png", b"x"))

		writer.finish()
		self.assertTrue(os.path.isfile(path))

		writer = PluginWriter(glos)
		with self.assertRaises(ValueError):
			writer.addDataEntry(glos.newDataEntry("image.png", b"png"))

	def test_plugin_writer_write_generator(self):
		writer, path, glos = self.makeWriter(
			_file_size_approx=10000,
			_file_size_approx_check_num_entries=2,
		)
		generator = writer.write()
		next(generator)
		generator.send(glos.newEntry("a", "definition", defiFormat="m"))
		generator.send(glos.newDataEntry("image.png", b"png"))
		with self.assertRaises(StopIteration):
			generator.send(None)
		writer.finish()
		self.assertTrue(os.path.isfile(path))

		writer = PluginWriter(glos)
		with self.assertRaises(ValueError):
			next(writer.write())

	def test_convert_txt_slob_1(self):
		fname = "100-en-fa"
		os.environ["SLOB_TIMESTAMP"] = "2023-01-01T12:00:0.000000+00:00"
		self.convert(
			f"{fname}.txt",
			f"{fname}.slob",
			# sha1sum="",
			# compareBinary="",
			# slob file is different each time (and so its sha1sum and md5sum)
			# even with same exact tags!
			# writeOptions={"compression": ""},
		)

	def test_finalize_resolve_aliases(self):
		path = os.path.join(self.tempDir, "aliases.slob")
		too_many_redirects = []
		target_not_found = []

		def observer(event):
			if event.name == "too_many_redirects":
				too_many_redirects.append(event.data)
			elif event.name == "alias_target_not_found":
				target_not_found.append(event.data)

		w = SlobWriter(path, observer=observer)
		data = ["z", "b", "q", "a", "u", "g", "p", "n"]
		for k in data:
			value = ";".join(unicodedata.name(c) for c in k)
			w.add(value.encode("ascii"), k)

		w.add_alias("w", "u")
		w.add_alias("small u", "u")
		w.add_alias("y1", "y2")
		w.add_alias("y2", "y3")
		w.add_alias("y3", "z")
		w.add_alias("ZZZ", "YYY")

		w.add_alias("l3", "l1")
		w.add_alias("l1", "l2")
		w.add_alias("l2", "l3")

		w.add_alias("a1", ("a", "a-frag1"))
		w.add_alias("a2", "a1")
		w.add_alias("a3", ("a2", "a-frag2"))

		w.add_alias("g1", "g")
		w.add_alias("g2", ("g1", "g-frag1"))

		w.add_alias("n or p", "n")
		w.add_alias("n or p", "p")

		w.finalize()

		self.assertEqual(set(too_many_redirects), {"l1", "l2", "l3"})
		self.assertEqual(
			set(target_not_found),
			{"l1", "l2", "l3", "YYY"},
		)

		with Slob(path) as reader:
			d = reader.as_dict()

			def get(key):
				return [item.content.decode("ascii") for item in d[key]]

			self.assertEqual(get("w"), ["LATIN SMALL LETTER U"])
			self.assertEqual(get("small u"), ["LATIN SMALL LETTER U"])
			self.assertEqual(get("y1"), ["LATIN SMALL LETTER Z"])
			self.assertEqual(get("y2"), ["LATIN SMALL LETTER Z"])
			self.assertEqual(get("y3"), ["LATIN SMALL LETTER Z"])
			self.assertEqual(get("ZZZ"), [])
			self.assertEqual(get("l1"), [])
			self.assertEqual(get("l2"), [])
			self.assertEqual(get("l3"), [])
			self.assertEqual(len(list(d["n or p"])), 2)

			item_a1 = cast("Blob", next(d["a1"]))
			self.assertEqual(item_a1.content, b"LATIN SMALL LETTER A")
			self.assertEqual(item_a1.fragment, "a-frag1")

			item_a2 = cast("Blob", next(d["a2"]))
			self.assertEqual(item_a2.content, b"LATIN SMALL LETTER A")
			self.assertEqual(item_a2.fragment, "a-frag1")

			item_a3 = cast("Blob", next(d["a3"]))
			self.assertEqual(item_a3.content, b"LATIN SMALL LETTER A")
			self.assertEqual(item_a3.fragment, "a-frag1")

			item_g1 = cast("Blob", next(d["g1"]))
			self.assertEqual(item_g1.content, b"LATIN SMALL LETTER G")
			self.assertEqual(item_g1.fragment, "")

			item_g2 = cast("Blob", next(d["g2"]))
			self.assertEqual(item_g2.content, b"LATIN SMALL LETTER G")
			self.assertEqual(item_g2.fragment, "g-frag1")

	def test_convert_txt_slob_2_file_size_approx(self):
		if os.getenv("SKIP_TEST_SLOB_WRITE_FILE_SIZE_APPROX"):
			print("skipping test_convert_txt_slob_2_file_size_approx")
			return
		fname = "4-ru-en"
		file_size_approx = 25000
		files = [
			self.newTempFilePath("4-ru-en.slob"),
			self.newTempFilePath("4-ru-en.1.slob"),
			self.newTempFilePath("4-ru-en.2.slob"),
			self.newTempFilePath("4-ru-en.3.slob"),
		]
		self.convert(
			f"{fname}.txt",
			f"{fname}.slob",
			writeOptions={
				"file_size_approx": file_size_approx,
				"file_size_approx_check_num_entries": 1,
			},
			compareBinary="",
			# slob file is different each time (and so its sha1sum and md5sum)
		)
		self.assertTrue(isfile(files[0]))
		for fpath in files:
			if isfile(fpath):
				self.assertGreater(os.path.getsize(fpath), 0)


if __name__ == "__main__":
	unittest.main()
