import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)


from glossary_v2_errors_test import TestGlossaryErrorsBase
from stardict_glos_test import TestGlossaryStarDictBase

__all__ = ["TestGlossaryStarDictMergeSyns"]


class TestGlossaryStarDictMergeSyns(TestGlossaryStarDictBase):
	def convert_txt_stardict(self, *args, **kwargs):
		kwargs["outputFormat"] = "StardictMergeSyns"
		TestGlossaryStarDictBase.convert_txt_stardict(self, *args, **kwargs)

	def __init__(self, *args, **kwargs):
		TestGlossaryErrorsBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"2-plain-html.txt": "75484314",
			"4-plain-html-alts.txt": "505d4675",
			"2-plain-html-sd-merge-syns-v2/2-plain-html.dict": "2e9d20d8",
			"2-plain-html-sd-merge-syns-v2/2-plain-html.idx": "3956ad72",
			"2-plain-html-sd-merge-syns-v2/2-plain-html.ifo": "1991f125",
			"4-plain-html-alts-sd-merge-syns-v2/4-plain-html-alts.dict": "889f11f8",
			"4-plain-html-alts-sd-merge-syns-v2/4-plain-html-alts.idx": "092ba555",
			"4-plain-html-alts-sd-merge-syns-v2/4-plain-html-alts.ifo": "628abe99",
			# "4-plain-html-alts-sd-merge-syns-v2/4-plain-html-alts.syn": "c07f7111",
			"100-en-de-v4-sd-merge-syns-v2/100-en-de-v4.dict": "5a97476f",
			"100-en-de-v4-sd-merge-syns-v2/100-en-de-v4.idx": "a99f29d2",
			"100-en-de-v4-sd-merge-syns-v2/100-en-de-v4.ifo": "2120708c",
			"100-en-fa-sd-merge-syns-v2/100-en-fa.dict": "223a0d1d",
			"100-en-fa-sd-merge-syns-v2/100-en-fa.idx": "13f1c7af",
			"100-en-fa-sd-merge-syns-v2/100-en-fa.ifo": "248ef828",
		}

	def test_convert_txt_stardict_1_merge_syns(self):
		self.convert_txt_stardict(
			"100-en-fa",
			"100-en-fa-sd-merge-syns-v2",
			syn=False,
			# dictzip=False,
			sha1sumDict={
				"ifo": "87c08a4d9f6bdf551c869b189c2b5e346615d8f0",
				"dict": "1e462e829f9e2bf854ceac2ef8bc55911460c79e",
				"idx": "a4862470b8342bf3d7a00946ab1f6c016be45571",
			},
		)

	def test_convert_txt_stardict_3_merge_syns(self):
		self.convert_txt_stardict(
			"100-en-de-v4",
			"100-en-de-v4-sd-merge-syns-v2",
			syn=False,
			# dictzip=False,
			sha1sumDict={
				"ifo": "fe98d0662786430f9a9d92b6fa66e114a199c81c",
				"dict": "9f8cf0c64607c665ee86f762d885c5b1db0a2de8",
				"idx": "15886cc71526eb4dad74f6b914cd00a6a3e27e01",
			},
		)

	def test_convert_txt_stardict_general_1_merge_syns(self):
		self.convert_txt_stardict(
			"2-plain-html",
			"2-plain-html-sd-merge-syns-v2",
			syn=False,
			# dictzip=False,
			sha1sumDict={
				"ifo": "80c552bf5e0d528e0829a0ef43f9eb0054cae476",
				"dict": "039912b22744e8ff505ce882c7c4a3ba4a749c93",
				"idx": "d00be3248ad304f4da2d871f3c74b71db2917127",
			},
		)

	def test_convert_txt_stardict_general_2_merge_syns(self):
		self.convert_txt_stardict(
			"4-plain-html-alts",
			"4-plain-html-alts-sd-merge-syns-v2",
			syn=False,
			# dictzip=False,
			sha1sumDict={
				"ifo": "248c46af3610c4f2a53563ac71aaf09c3df5ac90",
				"dict": "6f4ad9bdeb2a26a8097ce9704f9206fdc9939356",
				"idx": "512dd067ab3f415297be92f1f45848ecad544941",
			},
		)


if __name__ == "__main__":
	unittest.main()
