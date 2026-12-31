import datetime
import hashlib
import json
import sys
import unittest
import zipfile
from os.path import abspath, basename, dirname, isfile, join

from freezegun import freeze_time

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary
from pyglossary.plugin_lib.yomichan_package import readSubStructuredContent

testTimeEpoch = 1730579400
testTime = datetime.datetime.fromtimestamp(testTimeEpoch, tz=datetime.UTC)

writeOptionsFixture = (
	"##name\tSample: Yomichan write options test\n"
	"##sourceLang\tja\n"
	"##targetLang\ten\n"
	"大学|だいがく\tuniversity\n"
	"あま·い|あまい\tsweet\n"
	"だいがく【大学】|大学\tuniversity campus\n"
	"見る\tto see\\n関連語: 観る\n"
	"食べる\tto eat\\n(動上一)\\n(動五)\\nスル\\n(動カ変)\\n(形)\n"
	"東京|とうきょう\tTokyo\n"
)


class TestGlossaryYomichan(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFile |= {
			"02-yomichan-deinflection.zip",
			"8-ja-ja-yomichan-term-meta.zip",
			"8-ja-ja-yomichan-term-meta.txt",
		}
		self.dataFileCRC32 |= {
			"050-JMdict-English-v3.txt": "6068b9a7",
		}

	@freeze_time(testTime)
	def convert_to_yomichan(
		self,
		inputFname,
		testId,
		sha1sum="",
		**convertArgs,
	):
		inputFilename = (
			inputFname if isfile(inputFname) else self.downloadFile(inputFname)
		)
		outputFilename = self.newTempFilePath(
			f"{basename(inputFname).replace('.', '_')}-{testId}.zip",
		)

		glos = self.glos = Glossary()
		res = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
				outputFormat="Yomichan",
				**convertArgs,
			)
		)
		self.assertEqual(outputFilename, res)

		if sha1sum:
			with open(outputFilename, mode="rb") as file:
				actualSha1 = hashlib.sha1(file.read()).hexdigest()
			self.assertEqual(sha1sum, actualSha1, f"{outputFilename=}")

		return self.readTermBanks(outputFilename)

	def writeOptionsFixturePath(self) -> str:
		path = join(self.tempDir, "6-ja-en.txt")
		with open(path, mode="w", encoding="utf-8") as file:
			file.write(writeOptionsFixture)
		return path

	def readTermBanks(self, filename: str) -> list[list[list]]:
		with zipfile.ZipFile(filename) as zf:
			names = sorted(
				name
				for name in zf.namelist()
				if name.startswith("term_bank_") and name.endswith(".json")
			)
			return [json.loads(zf.read(name)) for name in names]

	def getTermsWithDefinition(
		self,
		termBanks: list[list[list]],
		definition: str,
	) -> list[list]:
		return [
			term for termBank in termBanks for term in termBank if term[5] == [definition]
		]

	def test_write_options_term_from_headword_only(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="term_from_headword_only",
			writeOptions={"term_from_headword_only": False},
		)
		terms = self.getTermsWithDefinition(termBanks, "university campus")
		self.assertEqual({term[0] for term in terms}, {"だいがく【大学】", "大学"})

	def test_write_options_no_term_from_reading(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="no_term_from_reading",
			writeOptions={
				"term_from_headword_only": False,
				"no_term_from_reading": False,
			},
		)
		terms = self.getTermsWithDefinition(termBanks, "university")
		self.assertEqual({term[0] for term in terms}, {"大学", "だいがく"})

	def test_write_options_delete_word_pattern(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="delete_word_pattern",
			writeOptions={"delete_word_pattern": "·"},
		)
		terms = self.getTermsWithDefinition(termBanks, "sweet")
		self.assertEqual({term[0] for term in terms}, {"あまい"})

	def test_write_options_ignore_word_with_pattern(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="ignore_word_with_pattern",
			writeOptions={
				"term_from_headword_only": False,
				"no_term_from_reading": False,
				"ignore_word_with_pattern": r"【.+】",
			},
		)
		terms = self.getTermsWithDefinition(termBanks, "university campus")
		self.assertEqual({term[0] for term in terms}, {"大学"})

	def test_write_options_alternates_from_word_pattern(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="alternates_from_word_pattern",
			writeOptions={
				"term_from_headword_only": False,
				"no_term_from_reading": False,
				"alternates_from_word_pattern": r"(\w+)【(\w+)】",
			},
		)
		terms = self.getTermsWithDefinition(termBanks, "university campus")
		self.assertEqual(
			{term[0] for term in terms},
			{"だいがく【大学】", "大学", "だいがく"},
		)

	def test_write_options_alternates_from_word_pattern_multiple_terms(self):
		# Only the original words are searched, not the alternates found
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="alternates_from_word_pattern_multiple_terms",
			writeOptions={
				"term_from_headword_only": False,
				"no_term_from_reading": False,
				"alternates_from_word_pattern": "[^·]+",
			},
		)
		terms = self.getTermsWithDefinition(termBanks, "sweet")
		self.assertEqual(
			{term[0] for term in terms},
			{"あま·い", "あまい", "あま", "い"},
		)

	def test_write_options_alternates_from_defi_pattern(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="alternates_from_defi_pattern",
			writeOptions={
				"term_from_headword_only": False,
				"no_term_from_reading": False,
				"alternates_from_defi_pattern": r"関連語: (\S+)",
			},
		)
		terms = self.getTermsWithDefinition(termBanks, "to see\n関連語: 観る")
		self.assertEqual({term[0] for term in terms}, {"見る", "観る"})

	def test_write_options_rules(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="rules",
			writeOptions={
				"rule_v1_defi_pattern": r"^\(動上一\)$",
				"rule_v5_defi_pattern": r"^\(動五\)$",
				"rule_vs_defi_pattern": r"^スル$",
				"rule_vk_defi_pattern": r"^\(動カ変\)$",
				"rule_adji_defi_pattern": r"^\(形\)$",
			},
		)
		terms = [term for termBank in termBanks for term in termBank]
		term = next(term for term in terms if term[0] == "食べる")
		self.assertEqual(term[3], "v1 v5 vs vk adj-i")

	def test_write_options_term_bank_size(self):
		termBanks = self.convert_to_yomichan(
			self.writeOptionsFixturePath(),
			testId="term_bank_size",
			writeOptions={"term_bank_size": 1},
		)
		self.assertEqual(len(termBanks), 6)
		self.assertTrue(all(len(termBank) == 1 for termBank in termBanks))

	def test_convert_txt_yomichan_1(self):
		self.convert_to_yomichan(
			"050-JMdict-English-v3.txt",
			testId="1",
			# sha1sum="e54bc12755924586c306831b54a44a3dfd45cf7b",  # FIXME
		)

	def test_convert_txt_yomichan_2(self):
		self.convert_to_yomichan(
			"100-ja-en.txt",
			testId="2",
			# sha1sum="02bf6195eba15d0e76b3b119fa9c57d3f17eb169",  # FIXME
		)

	def test_convert_yomichan_txt_1(self):
		self.convert(
			"02-yomichan-deinflection.zip",
			"02-yomichan-deinflection.txt",
			sha1sum="2d4ca22a2bb93ba1830478dd68f0c75b8309f56f",
			inputFormat="Yomichan",
		)

	def test_convert_yomichan_txt_term_meta(self):
		self.convert(
			"8-ja-ja-yomichan-term-meta.zip",
			"8-ja-ja-yomichan-term-meta.txt",
			compareText="8-ja-ja-yomichan-term-meta.txt",
			inputFormat="Yomichan",
		)

	def test_read_sub_structured_content_no_extra_spaces(self):
		content = [
			"盛る",
			{
				"tag": "span",
				"data": {"class": "bracket paren_close"},
				"content": "）",
			},
			"竹製の蓋",
			{
				"tag": "span",
				"data": {"class": "furigana furigana_paren"},
				"content": [
					{
						"tag": "span",
						"data": {"class": "furigana_reading"},
						"content": "ふた",
					},
				],
			},
			"付きの器",
			"。",
		]
		self.assertEqual(
			readSubStructuredContent(content),
			'盛る<span class="bracket paren_close" style="">）</span>'
			'竹製の蓋<span class="furigana furigana_paren" style="">'
			'<span class="furigana_reading" style="">ふた</span></span>'
			"付きの器。",
		)


if __name__ == "__main__":
	unittest.main()
