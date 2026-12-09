import os
import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase


class TestGlossaryWiktextract(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"10-kaikki-fa-PlacesInIran.jsonl": "f7f4a92f",
			"10-kaikki-fa-pos-adv.jsonl": "2ddcbbbd",
			"3-kaikki-fa-selection.jsonl": "31223225",
			"3-kaikki-fa-selection-v3.txt": "5f5a8971",
			"10-kaikki-fa-PlacesInIran-category-v3.txt": "fd2ac93e",
			"10-kaikki-fa-PlacesInIran-v3.txt": "a22918ae",
			"10-kaikki-fa-pos-adv-v3.txt": "1fb60b28",
			"10-kaikki-fa-pos-adv-term_title-v3.txt": "3aafdf4b",
		}

		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_jsonl_txt(self, fname, fname2, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.jsonl",
			f"{fname}-2.txt",
			compareText="" if sha1sum else f"{fname2}.txt",
			sha1sum=sha1sum,
			infoOverride={
				# without this, glos name would become f"wiktextract__{fname}.jsonl"
				"name": f"{fname}.jsonl",
			},
			**convertArgs,
		)

	def test_convert_jsonl_txt_1(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-PlacesInIran",
			"10-kaikki-fa-PlacesInIran-v3",
			sha1sum="59118037fc11eae3bf779998ae7be1f99d3a802f",
		)

	def test_convert_jsonl_txt_1_cats(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-PlacesInIran",
			"10-kaikki-fa-PlacesInIran-category-v3",
			readOptions={
				"categories": True,
			},
			sha1sum="b70fb040712e31ea23116c32d1047eb6ae76e5fe",
		)

	def test_convert_jsonl_txt_2(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-pos-adv",
			"10-kaikki-fa-pos-adv-v3",
			sha1sum="2d75a5997467a00340dc847531ee0187a1c8a1de",
		)

	def test_convert_jsonl_txt_2_term_title(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-pos-adv",
			"10-kaikki-fa-pos-adv-term_title-v3",
			readOptions={
				"term_title": True,
			},
			sha1sum="a3d0587d6e262c50f85773e6fe8b9b6e9b38019f",
		)

	def test_convert_jsonl_txt_3(self):
		self.convert_jsonl_txt(
			"3-kaikki-fa-selection",
			"3-kaikki-fa-selection-v3",
			sha1sum="51389f4c645edba6bc0c446e5901795e7b4d2313",
		)
		# testing these features
		# "antonyms" in sense
		# "topics" in sense
		# "form_of" in sense


if __name__ == "__main__":
	unittest.main()
