import json
import os
import sys
import unittest
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import ConvertArgs, Glossary, TestGlossaryBase


class TestGlossaryWiktextract(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"wiktextract/10-kaikki-fa-PlacesInIran.jsonl": "f7f4a92f",
			"wiktextract/10-kaikki-fa-pos-adv.jsonl": "2ddcbbbd",
			"wiktextract/03-kaikki-fa-selection.jsonl": "31223225",
			"wiktextract/03-kaikki-fa-selection-v3.txt": "9e6dcb38",
			"wiktextract/10-kaikki-fa-PlacesInIran-category-v3.txt": "da7ae87d",
			"wiktextract/10-kaikki-fa-PlacesInIran-v3.txt": "c904b376",
			"wiktextract/10-kaikki-fa-pos-adv-v3.txt": "6bd35c97",
			"wiktextract/10-kaikki-fa-pos-adv-word_title-v3.txt": "3217ea15",
		}

		os.environ["CALC_FILE_SIZE"] = "1"

	def convert_jsonl_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"wiktextract/{fname}.jsonl",
			f"{fname}-2.txt",
			compareText=f"wiktextract/{fname2}.txt",
			infoOverride={
				# without this, glos name would become f"wiktextract__{fname}.jsonl"
				"name": f"{fname}.jsonl",
			},
			**convertArgs,
		)

	def test_convert_jsonl_txt_repeated_ruby(self):
		data = {
			"word": "日",
			"lang": "Japanese",
			"lang_code": "ja",
			"pos": "noun",
			"senses": [
				{
					"glosses": ["day"],
					"examples": [
						{
							"english": "Sunday.",
							"roman": "Nichiyōbi.",
							"text": "日曜日。",
							"ruby": [["日", "にち"], ["曜", "よう"], ["日", "び"]],
						},
						{
							"text": "今日は良い日だ。",
							"ruby": [["今日", "きょう"], ["日", "ひ"]],
						},
						{
							"text": "雨の日も雪の日も。",
							"ruby": [["日", "ひ"], ["日", "ひ"]],
						},
						{
							"text": "日曜日",
							"ruby": [["日", "にち"], ["月", "げつ"], ["日", "び"]],
						},
					],
				},
			],
		}
		jsonl = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
		inputFilename = self.newTempFilePath("1-ja-en-ruby.jsonl")
		with open(inputFilename, mode="w", encoding="utf-8") as file:
			file.write(jsonl)

		outputFilename = self.newTempFilePath("1-ja-en-ruby-2.txt")
		glos = self.glos = Glossary()
		glos.setInfo("name", "1-ja-en-ruby.jsonl")
		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
			),
		)
		self.assertEqual(result, outputFilename)

		expectedText = (
			"##name\t1-ja-en-ruby.jsonl\n"
			"##input_file_size\t466\n"
			"##sourceLang\tJapanese\n"
			"##targetLang\tEnglish\n"
			'日\t<div><div class="pos"><font color="green">noun</font></div>'
			'day<br><div class="examples">Examples:<br>'
			'<div class="example" style="padding: 10px 20px;"><ul>'
			"<li>日(にち)曜(よう)日(び)。</li>"
			"<li><b>roman</b>: Nichiyōbi.</li>"
			"<li><b>english</b>: Sunday.</li></ul></div>"
			'<div class="example" style="padding: 10px 20px;">'
			"今日(きょう)は良い日(ひ)だ。</div>"
			'<div class="example" style="padding: 10px 20px;">'
			"雨の日(ひ)も雪の日(ひ)も。</div>"
			'<div class="example" style="padding: 10px 20px;">'
			"日(にち)曜日</div></div><br></div>\n"
		)
		expectedFilename = self.newTempFilePath("1-ja-en-ruby.expected.txt")
		with open(expectedFilename, mode="w", encoding="utf-8") as file:
			file.write(expectedText)
		self.compareTextFiles(outputFilename, expectedFilename)

	def test_convert_jsonl_txt_1(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-PlacesInIran",
			"10-kaikki-fa-PlacesInIran-v3",
		)

	def test_convert_jsonl_txt_1_cats(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-PlacesInIran",
			"10-kaikki-fa-PlacesInIran-category-v3",
			readOptions={
				"categories": True,
			},
		)

	def test_convert_jsonl_txt_2(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-pos-adv",
			"10-kaikki-fa-pos-adv-v3",
		)

	def test_convert_jsonl_txt_2_word_title(self):
		self.convert_jsonl_txt(
			"10-kaikki-fa-pos-adv",
			"10-kaikki-fa-pos-adv-word_title-v3",
			readOptions={
				"word_title": True,
			},
		)

	def test_convert_jsonl_txt_3(self):
		self.convert_jsonl_txt(
			"03-kaikki-fa-selection",
			"03-kaikki-fa-selection-v3",
		)
		# testing these features
		# "antonyms" in sense
		# "topics" in sense
		# "form_of" in sense


if __name__ == "__main__":
	unittest.main()
