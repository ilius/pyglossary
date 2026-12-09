import gzip
import os
import re
import unittest
import zipfile

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import Glossary


class TestGlossaryKobo(TestGlossaryBase):
	def setUp(self):
		if os.getenv("SKIP_TEST_MISSING_DEP"):
			try:
				import marisa_trie  # noqa: F401
			except ImportError:
				self.skipTest("skipping module due to missing dependency: marisa_trie")
		TestGlossaryBase.setUp(self)

	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)
		# self.dataFileCRC32 |= {{})

	def convert_txt_kobo(self, fname, sha1sumDict, **convertArgs):
		outputFname = f"{fname}-2.kobo"
		outputFpath = self.newTempFilePath(outputFname)
		# expectedFpath = self.downloadFile(f"{fname}.kobo.zip")
		self.convert(
			f"{fname}.txt",
			outputFname,
			**convertArgs,
		)
		dataReplaceFuncs = {
			zfname: gzip.decompress for zfname in sha1sumDict if zfname != "words"
		}
		self.checkZipFileSha1sum(
			outputFpath,
			sha1sumDict=sha1sumDict,
			dataReplaceFuncs=dataReplaceFuncs,
		)

	def test_convert_txt_kobo_1(self):
		sha1sumDict = {
			"11.html": "1efd4b3048fc64680ea0fdb553b5835c4492ec35",
			"aa.html": "e1471f8e43ec44ea9db1bdfff6a605a3b23fc2e3",
			"ab.html": "be4271a8508dbb499bafd439810af621a7b3474f",
			"words": "d0f74e854f090fbaa8211bcfd162ad99ec4da0a3",
		}
		self.convert_txt_kobo("100-en-fa", sha1sumDict)

	def test_convert_txt_kobo_2(self):
		sha1sumDict = {
			"words": "1a5debdd530c4ed78214368db931d2767f425cd2",
			"々a.html": "a2258a374f078af361a40c0fba18e13c00462a72",
			"ｔシ.html": "fbaa17f71a8fa39bb552ef0f7eaf5ce6c87b7bc0",
			"アサ.html": "abeff96987c8844db68e55241f8fbb8fcc6d96b3",
			"アホ.html": "c38f00fdabbf8de4b8bb442caf6649f0a734b352",
			"イケ.html": "448c771a3b4834c9aac449f7985324751a3b7743",
			"ウソ.html": "e578467bfff0fcb0c3d605e4426b36855fe59efc",
			"ウネ.html": "56a56ab66d6a9a70dfbb964f4c5a6d300ae29048",
			"オー.html": "d6099a83b970dfb9bc6b6aae76ffcf91cc559dec",
			"シー.html": "3c2a244a3e7641d812ea7cc7bf0c825147ea0583",
			"否.html": "c4d75aa87fa539a5a2641b7198d24344ef98ddbe",
			"斉.html": "cfeb02bfa36726cb952eabca695288d2926a1f7e",
			"論.html": "79f5ab44f6e4e0918526cb6613bdbb456a522689",
			"鱝.html": "538c73d1e664988af8a70175c3159ea53328dd77",
		}
		self.convert_txt_kobo("100-ja-en", sha1sumDict)

	def test_write_headword_with_comma(self):
		glos = self.glos = Glossary()
		for terms in (
			["Washington, D.C."],
			["like father, like son"],
			["DC", "D.C.", "Washington, D.C."],
			["愛", "あい"],
		):
			glos.addEntry(glos.newEntry(terms, "test", defiFormat="m"))
		outputFpath = self.newTempFilePath("headword_with_comma.kobo")
		glos.write(outputFpath, formatName="Kobo")

		def getHeadwords(prefix):
			with zipfile.ZipFile(outputFpath) as zfile:
				content = gzip.decompress(zfile.read(f"{prefix}.html")).decode("utf-8")
			return re.findall('<a name="(.*?)" /><div><b>(.*?)</b>', content)

		self.assertEqual(
			getHeadwords("wa"),
			[
				("Washington, D.C.", "Washington, D.C."),
				("Washington, D.C.", "DC, Washington, D.C."),
			],
		)
		self.assertEqual(
			getHeadwords("li"),
			[("like father, like son", "like father, like son")],
		)
		self.assertEqual(getHeadwords("dc"), [("DC", "DC")])
		self.assertEqual(getHeadwords("11"), [("D.C.", "DC, D.C.")])
		self.assertEqual(getHeadwords("愛"), [("愛", "愛")])
		self.assertEqual(getHeadwords("アイ"), [("アイ", "愛, あい")])


if __name__ == "__main__":
	unittest.main()
