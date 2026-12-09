from __future__ import annotations

import sys
import unittest
from os.path import abspath, dirname

from glossary_v2_test import TestGlossaryBase

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)


class TestGlossaryDictfile(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"24-cedict.u8": "de30cdd3",
			"24-cedict.txt": "37c560d3",
			"24-cedict-links.txt": "bab4defb",
			"24-cedict-nocolor.txt": "c8eeed59",
			"24-cedict-trad.txt": "ede1c39b",
			"24-cedict-v2.txt": "66a67d8f",
			"24-cedict-v2-links.txt": "e4a0e076",
			"24-cedict-v2-nocolor.txt": "711fbe18",
			"24-cedict-v2-trad.txt": "2d1eb6e1",
		}

	def convert_edict_txt(self, fname, fname2):
		self.convert(
			f"{fname}.u8",
			f"{fname}-2.txt",
			compareText=f"{fname2}.txt",
			name=f"{fname}.u8",
			readOptions={
				"summary_alternatives": True,
			},
		)

	def test_convert_edict_txt_1(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-1a.txt",
			sha1sum="96ef38a80ec22bb0cb0f6a9be9990cfce5e12244",
			name="24-cedict.u8",
		)

	def test_convert_edict_txt_1_old(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-1b.txt",
			sha1sum="d7f1acb053376a9742bd0650912498d993b3ad02",
			name="24-cedict.u8",
			readOptions={
				"summary_alternatives": True,
			},
		)

	def test_convert_edict_txt_2(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-2a.txt",
			sha1sum="63b469c4c8b9a506f81a2e7b4e1d81be0f072e3c",
			name="24-cedict.u8",
			readOptions={
				"traditional_title": True,
			},
		)

	def test_convert_edict_txt_2_old(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-2b.txt",
			sha1sum="b99219dc80cd97cebf7442d697e9ece5eddb5777",
			name="24-cedict.u8",
			readOptions={
				"traditional_title": True,
				"summary_alternatives": True,
			},
		)

	def test_convert_edict_txt_3(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-3a.txt",
			sha1sum="c780bb9d4574ac3cc8ab5b29885bf327309d12e3",
			name="24-cedict.u8",
			readOptions={
				"colorize_tones": False,
			},
		)

	def test_convert_edict_txt_3_old(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-3b.txt",
			sha1sum="0a6b21300c8b53c56b94e48e929693fe7838b165",
			name="24-cedict.u8",
			readOptions={
				"colorize_tones": False,
				"summary_alternatives": True,
			},
		)

	def test_convert_edict_txt_4(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-4a.txt",
			sha1sum="6d7e67982414b38c211fd89d5e24ae2c709c856d",
			name="24-cedict.u8",
			readOptions={
				"link_references": True,
			},
		)

	def test_convert_edict_txt_4_old(self):
		self.convert(
			"24-cedict.u8",
			"24-cedict-4b.txt",
			sha1sum="ce19aafcb2ed11ab07bf681f43458e4ac209bc98",
			name="24-cedict.u8",
			readOptions={
				"link_references": True,
				"summary_alternatives": True,
			},
		)


if __name__ == "__main__":
	unittest.main()
