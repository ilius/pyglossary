from __future__ import annotations

import os
import sys
import unittest
from contextlib import suppress
from os.path import abspath, basename, dirname, isfile, join
from types import SimpleNamespace
from unittest.mock import patch

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase

from pyglossary.core import cacheDir
from pyglossary.exp.glossary_creator import GlossaryCreator
from pyglossary.flags import ALWAYS
from pyglossary.glossary_utils import WriteError
from pyglossary.glossary_v2 import Glossary
from pyglossary.plugin_handler import PluginHandler


class TestGlossaryCreator(TestGlossaryBase):
	def readTerms(self, filename: str) -> list[str]:
		glos = Glossary()
		try:
			glos.directRead(filename)
			return [entry.s_term for entry in glos]
		finally:
			glos.cleanup()
			glos.clear()

	def test_unknown_format(self):
		with self.assertRaises(WriteError) as ctx:
			GlossaryCreator(self.newTempFilePath("out.txt"), "NoSuchFormat")
		self.assertEqual(
			str(ctx.exception),
			"No plugin 'NoSuchFormat' was found",
		)

	def test_invalid_sort_key_name(self):
		with self.assertRaises(WriteError) as ctx:
			GlossaryCreator(
				self.newTempFilePath("out.ifo"),
				"Stardict",
				sortKeyName="no-such-sort-key",
			)
		self.assertEqual(
			str(ctx.exception),
			"invalid sortKeyName='no-such-sort-key'",
		)

	def test_plugin_without_sort_key_name(self):
		plugin = SimpleNamespace(
			sortOnWrite=ALWAYS,
			sortKeyName=None,
			name="FakeSorted",
		)
		with patch.dict(PluginHandler.plugins, {"FakeSorted": plugin}):
			with self.assertRaises(WriteError) as ctx:
				GlossaryCreator(self.newTempFilePath("out.dat"), "FakeSorted")
		self.assertEqual(
			str(ctx.exception),
			"No sortKeyName in plugin 'FakeSorted'",
		)

	def test_tabfile_unsorted(self):
		filename = self.newTempFilePath("created.txt")
		creator = GlossaryCreator(
			filename,
			"Tabfile",
			resources=True,
			enable_info=False,
		)
		self.glos = creator.glos
		self.assertIsInstance(creator.glos, Glossary)

		creator.setInfo("title", "Created Glossary")
		creator.addEntry("beta", "plain defi")
		creator.addEntry(["alpha", "alt alpha"], "<b>html defi</b>", "h")
		creator.addEntryObj(creator.glos.newEntry("gamma", "xdxf defi", "x"))
		creator.addDataEntry("images/icon.png", b"PNG")

		result = creator.finish(enable_info=True)

		self.assertEqual(result, abspath(filename))
		with open(filename, encoding="utf-8") as file:
			self.assertEqual(
				file.read(),
				"##name\tCreated Glossary\n"
				"beta\tplain defi\n"
				"alpha|alt alpha\t<b>html defi</b>\n"
				"gamma\txdxf defi\n",
			)
		with open(join(f"{filename}_res", "images", "icon.png"), "rb") as file:
			self.assertEqual(file.read(), b"PNG")

	def test_stardict_sorted_in_memory(self):
		filename = self.newTempFilePath("created-in-memory.ifo")
		creator = GlossaryCreator(
			filename,
			"Stardict",
			sqlite=False,
			sametypesequence="m",
		)
		self.glos = creator.glos
		creator.setInfo("title", "Sorted Glossary")
		creator.addEntry("zeta", "last")
		creator.addEntry("Beta", "middle")
		creator.addEntryObj(creator.glos.newEntry("alpha", "first"))

		result = creator.finish()

		self.assertEqual(result, abspath(filename))
		self.assertFalse(creator.glos.sqlite)
		with open(filename, encoding="utf-8") as file:
			info = file.read()
		self.assertIn("bookname=Sorted Glossary\n", info)
		self.assertIn("wordcount=3\n", info)
		self.assertIn("sametypesequence=m\n", info)
		self.assertEqual(
			self.readTerms(filename),
			["alpha", "Beta", "zeta"],
		)

	def test_stardict_custom_sort_key_and_tmp_db(self):
		filename = self.newTempFilePath("created-custom-sort.ifo")
		tmpDbFile = self.newTempFilePath("entries.db")
		with open(tmpDbFile, "wb") as file:
			file.write(b"not a sqlite database")

		creator = GlossaryCreator(
			filename,
			"Stardict",
			sqlite=True,
			tmpDbFile=tmpDbFile,
			sortKeyName="headword",
			sortEncoding="utf-8",
			sametypesequence="m",
		)
		self.glos = creator.glos
		for word in ["zeta", "alpha", "Beta"]:
			creator.addEntry(word, f"defi {word}")

		result = creator.finish()

		self.assertEqual(result, abspath(filename))
		self.assertTrue(isfile(tmpDbFile))
		self.assertTrue(creator.glos.sqlite)
		self.assertEqual(
			self.readTerms(filename),
			["Beta", "alpha", "zeta"],
		)

	def test_default_sqlite_db_file(self):
		filename = self.newTempFilePath("created-default-db.ifo")
		dbPath = join(cacheDir, f"{basename(filename)}.db")
		self.addCleanup(lambda: os.remove(dbPath) if isfile(dbPath) else None)

		creator = GlossaryCreator(
			filename,
			"Stardict",
			sametypesequence="m",
		)
		self.glos = creator.glos
		self.assertTrue(isfile(dbPath))
		creator.addEntry("word", "defi")

		result = creator.finish()

		self.assertEqual(result, abspath(filename))
		self.assertTrue(creator.glos.sqlite)
		self.assertEqual(self.readTerms(filename), ["word"])
		del creator
		with suppress(OSError):
			os.remove(dbPath)


if __name__ == "__main__":
	unittest.main()
