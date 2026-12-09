import gc
import gzip
import os
import pathlib
import unittest
import warnings

from glossary_v2_test import ConvertArgs, Glossary, TestGlossaryBase


class TestGlossaryJSON(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"4-bar.json": "7e4b2663",
			"100-en-de-v4.json": "6a20c6f6",
			"100-en-fa.json": "81781f07",
			"100-ja-en.json": "fb81c605",
		}

	def convert_txt_json(self, fname, sha1sum=None):
		self.convert(
			f"{fname}.txt",
			f"{fname}-2.json",
			compareText="" if sha1sum else f"{fname}.json",
			sha1sum=sha1sum,
		)

	def convert_json_txt(self, fname, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.json",
			f"{fname}-2.txt",
			compareText="" if sha1sum else f"{fname}.txt",
			sha1sum=sha1sum,
			**convertArgs,
		)

	def convert_json_json(self, fname, sha1sum=None, **convertArgs):
		self.convert(
			f"{fname}.json",
			f"{fname}-2.json",
			compareText="" if sha1sum else f"{fname}.json",
			sha1sum=sha1sum,
			**convertArgs,
		)

	def test_convert_txt_json_0(self):
		self.convert_txt_json("4-bar")

	def test_convert_txt_json_1(self):
		self.convert_txt_json(
			"100-en-fa", sha1sum="f908d25ea622e92a609a65f0862b755e057a0776"
		)

	def test_convert_txt_json_2(self):
		self.convert_txt_json(
			"100-en-de-v4", sha1sum="1c494f35e57af88db568f67ea11696fe4d11688e"
		)

	def test_convert_txt_json_3(self):
		self.convert_txt_json(
			"100-ja-en", sha1sum="b8e1c950c2b939f0d2bb8d7f686072572255f844"
		)

	def test_convert_json_txt_0(self):
		self.convert_json_txt(
			"4-bar",
			infoOverride={
				"name": None,
				"input_file_size": None,
			},
		)

	def test_convert_json_txt_1(self):
		self.convert_json_txt(
			"6-en-fa",
			infoOverride={"input_file_size": None},
			sha1sum="2496bc5b0859e5e6e0adb0bc12527495f7bdc5ff",
		)

	def test_convert_json_json_1(self):
		self.convert_json_json(
			"6-en-fa", sha1sum="58c341ce2797eb8b9fe8bacff76cb09407761bb7"
		)

	def test_convert_json_txt_2(self):
		self.convert_json_txt(
			"2-en-de-v4", sha1sum="a3af76386c039cfc8adfaa39efedfa306075ee0b"
		)

	def test_convert_json_txt_3(self):
		self.convert_json_txt(
			"4-ja-en",
			infoOverride={"input_file_size": None},
			sha1sum="db5165490be9f620c5170913b4ae2f343d213661",
		)

	def _convert_json_text(
		self,
		inputText,
		expectedText,
		inputName="4-en-en.json",
		config=None,
		ui=None,
	):
		inputFilename = self.newTempFilePath(inputName)
		pathlib.Path(inputFilename).write_text(inputText, encoding="utf-8")

		expectedFilename = self.newTempFilePath(f"{inputName}.expected.txt")
		pathlib.Path(expectedFilename).write_text(expectedText, encoding="utf-8")

		outputFilename = self.newTempFilePath(f"{inputName}.out.txt")
		glos = self.glos = Glossary(ui=ui)
		if config is not None:
			glos.config = config
		result = glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
			),
		)
		self.assertEqual(result, outputFilename)
		self.compareTextFiles(outputFilename, expectedFilename)
		return inputFilename, outputFilename

	def test_convert_json_duplicate_suffix(self):
		self._convert_json_text(
			inputText=(
				"{\n"
				'\t"##name": "Duplicates",\n'
				'\t"ad": "one",\n'
				'\t"ad (2)": "two",\n'
				'\t"-in|in": "three",\n'
				'\t"-in|in (2)": "four",\n'
				'\t"x (2)": "genuine suffix",\n'
				'\t"x": "plain",\n'
				'\t"": ""\n'
				"}\n"
			),
			expectedText=(
				"##name\tDuplicates\n"
				"ad\tone\n"
				"ad\ttwo\n"
				"-in|in\tthree\n"
				"-in|in\tfour\n"
				"x (2)\tgenuine suffix\n"
				"x\tplain\n"
			),
		)

	def test_convert_json_txt_edge_cases(self):
		self._convert_json_text(
			inputText=(
				"{\n"
				'\t"##name": "Test",\n'
				'\t"##": "ignored",\n'
				'\t"##empty": "",\n'
				'\t"##num": 5,\n'
				'\t"alpha|beta": "first",\n'
				'\t"gamma": 42,\n'
				'\t"": "",\n'
				'\t"delta": "last"\n'
				"}\n"
			),
			expectedText=("##name\tTest\nalpha|beta\tfirst\ndelta\tlast\n"),
		)

	def test_convert_json_txt(self):
		self._convert_json_text(
			inputText='{"a": "defi"}\n',
			expectedText=(
				"##name\t2-en-en.json\n"
				"##sourceLang\tEnglish\n"
				"##targetLang\tEnglish\n"
				"a\tdefi\n"
			),
			inputName="2-en-en.json",
		)

	def test_convert_empty_json(self):
		self._convert_json_text(
			inputText="{}\n",
			expectedText=(
				"##name\t0-en-en.json\n##sourceLang\tEnglish\n##targetLang\tEnglish\n"
			),
			inputName="0-en-en.json",
		)

	def test_convert_json_with_resources(self):
		inputFilename, outputFilename = self._convert_json_text(
			inputText=('{\n\t"##name": "Resources",\n\t"one": "1"\n}\n'),
			expectedText="##name\tResources\none\t1\n",
			inputName="2-en-en.json",
		)
		resFilename = os.path.join(f"{inputFilename}_res", "image.png")
		os.makedirs(os.path.dirname(resFilename), exist_ok=True)
		pathlib.Path(resFilename).write_bytes(b"png")

		# Re-run now that the resource directory has been populated.
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
			),
		)
		outputResFilename = os.path.join(f"{outputFilename}_res", "image.png")
		with open(outputResFilename, "rb") as file:
			self.assertEqual(file.read(), b"png")

	def test_convert_compressed_json_with_resources(self):
		jsonText = '{"##name": "Compressed", "one": "1"}\n'
		inputFilename = self.newTempFilePath("2-en-en.json.gz")
		with gzip.open(inputFilename, "wt", encoding="utf-8") as file:
			file.write(jsonText)

		resDir = os.path.join(os.path.dirname(inputFilename), "2-en-en.json_res")
		os.makedirs(resDir, exist_ok=True)
		pathlib.Path(os.path.join(resDir, "image.png")).write_bytes(b"png")

		expectedFilename = self.newTempFilePath("2-en-en.expected.txt")
		pathlib.Path(expectedFilename).write_text(
			"##name\tCompressed\none\t1\n", encoding="utf-8"
		)

		outputFilename = self.newTempFilePath("2-en-en.out.txt")
		glos = self.glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=inputFilename,
				outputFilename=outputFilename,
			),
		)
		self.compareTextFiles(outputFilename, expectedFilename)
		outputResFilename = os.path.join(f"{outputFilename}_res", "image.png")
		with open(outputResFilename, "rb") as file:
			self.assertEqual(file.read(), b"png")

	def test_convert_txt_json_single_term_with_bar(self):
		# A term without alternates must be escaped too, or the reader splits it
		# at "|" (and drops "||" completely).
		lines = ["\\|\\|\tor", "x\\|y\tz", "c:\\\\\\\\d\tpath"]
		inputFpath = self.newTempFilePath("in.txt")
		with open(inputFpath, mode="w", encoding="utf-8") as file:
			file.write("\n".join(lines) + "\n")
		jsonFpath = self.newTempFilePath("out.json")
		outputFpath = self.newTempFilePath("out.txt")
		for src, dst in ((inputFpath, jsonFpath), (jsonFpath, outputFpath)):
			glos = self.glos = Glossary()
			glos.convert(
				ConvertArgs(inputFilename=src, outputFilename=dst, sort=False),
			)
		with open(outputFpath, encoding="utf-8") as file:
			result = [line for line in file.read().splitlines() if line[:2] != "##"]
		self.assertEqual(result, lines)

	def test_invalid_json(self):
		cases = [
			("[]\n", ValueError),
			('{"a"\n', ValueError),
			('{"a" 1}\n', ValueError),
			('{"a": "b" 1}\n', ValueError),
			('{"a": "b"}x\n', ValueError),
			('{"a": "b", 1: "c"}\n', TypeError),
			('{"a": "b", "c": }\n', ValueError),
			('{"a": "b"\n', ValueError),
		]
		with warnings.catch_warnings():
			warnings.simplefilter("ignore", ResourceWarning)
			for index, (inputText, exception) in enumerate(cases):
				with self.subTest(inputText=inputText):
					inputFilename = self.newTempFilePath(f"invalid-{index}.json")
					pathlib.Path(inputFilename).write_text(inputText, encoding="utf-8")
					outputFilename = self.newTempFilePath(f"invalid-{index}.txt")
					glos = self.glos = Glossary()
					with self.assertRaises(exception):
						glos.convert(
							ConvertArgs(
								inputFilename=inputFilename,
								outputFilename=outputFilename,
							),
						)
					gc.collect()


if __name__ == "__main__":
	unittest.main()
