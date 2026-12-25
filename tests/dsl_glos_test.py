import os
import sys
import unittest
import zipfile
from os.path import abspath, dirname, join

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from glossary_v2_test import TestGlossaryBase

from pyglossary.glossary_v2 import ConvertArgs, Glossary
from pyglossary.plugins.dsl.reader import Reader


class TestGlossaryDSL(TestGlossaryBase):
	def __init__(self, *args, **kwargs):
		TestGlossaryBase.__init__(self, *args, **kwargs)

		self.dataFileCRC32 |= {
			"dsl/100-RussianAmericanEnglish-ru-en.dsl": "c24491e0",
			"dsl/100-RussianAmericanEnglish-ru-en-v3.txt": "43b6d58e",
			"dsl/001-empty-lines-br.dsl": "6f2fca1a",
			"dsl/001-empty-lines-br.txt": "74e578ff",
			"dsl/002-m-tag_multiline-paragraph.dsl": "334079e3",
			"dsl/002-m-tag_multiline-paragraph-v2.txt": "d5001afd",
			"dsl/003-ref-target-c.dsl": "9c1396c4",
			"dsl/003-ref-target-c.txt": "ab41cedf",
			"dsl/006-include/included.dsl": "10ef1018",
			"dsl/006-include/main.dsl": "8325d538",
			"dsl/006-include/main.txt": "d7ed9f2b",
		}

	def convert_string_dsl_txt(
		self,
		dsl: str,
		txtExpected: str,
		removeInfo: bool = True,
		**convertArgs,
	):
		dsl_fname = self.newTempFilePath("string.dsl")
		txt_fname = self.newTempFilePath("string.txt")
		with open(dsl_fname, "w", encoding="utf-8") as file:
			file.write(dsl)

		glos = self.glos = Glossary()
		# glos.config = config
		res = glos.convert(
			ConvertArgs(
				inputFilename=dsl_fname,
				outputFilename=txt_fname,
				**convertArgs,
			),
		)
		self.assertEqual(txt_fname, res)

		with open(txt_fname, encoding="utf-8") as file:
			txtActual = file.read()

		if removeInfo:
			txtActual = "\n".join(
				[
					line
					for line in txtActual.split("\n")
					if line and not line.startswith("#")
				],
			)

		self.assertEqual(txtExpected, txtActual)

	def convert_dsl_txt(self, fname, fname2, **convertArgs):
		self.convert(
			f"dsl/{fname}.dsl",
			f"{fname}-2.txt",
			compareText=f"dsl/{fname2}.txt",
			**convertArgs,
		)

	def test_include(self):
		dirName = "dsl/006-include"
		fname = "main"
		files = ["included.dsl", "main.dsl"]

		inputDirPath = self.downloadDir(dirName, files)
		inputFilePath = join(inputDirPath, f"{fname}.dsl")
		outputFilePath = self.newTempFilePath(f"{fname}-2.txt")
		expectedOutputFilePath = self.downloadFile(join(dirName, f"{fname}.txt"))
		self.glos = Glossary()
		result = self.glos.convert(
			ConvertArgs(
				inputFilename=inputFilePath,
				outputFilename=outputFilePath,
			)
		)
		self.assertIsNotNone(result)
		self.assertEqual(result, outputFilePath)

		self.compareTextFiles(
			outputFilePath,
			expectedOutputFilePath,
		)

	def test_companion_file_headers_do_not_overwrite_main_info(self):
		files = {
			"main.dsl": '#NAME "Main"\n#INDEX_LANGUAGE "English"\n'
			'#CONTENTS_LANGUAGE "English"\n#INCLUDE "inc.dsl"\n\n'
			"test\n\t[p]abbr[/p] main\n",
			"inc.dsl": '#NAME "Included"\n#INDEX_LANGUAGE "Russian"\n'
			'#CONTENTS_LANGUAGE "Russian"\n\ntest 2\n\tincluded\n',
			"main_abrv.dsl": '#NAME "Abbrev"\n#INDEX_LANGUAGE "German"\n'
			'#CONTENTS_LANGUAGE "German"\n\nabbr\n\tabbreviation\n',
		}
		for name, text in files.items():
			with open(join(self.tempDir, name), "w", encoding="utf-8") as file:
				file.write(text)
		glos = self.glos = Glossary()
		glos.directRead(join(self.tempDir, "main.dsl"))
		terms = [entry.s_term for entry in glos]
		self.assertEqual(glos.getInfo("name"), "Main")
		self.assertEqual(glos.sourceLangName, "English")
		self.assertEqual(glos.targetLangName, "English")
		self.assertEqual(terms, ["test 2", "test"])

	def test_include_outside_dict_dir_is_not_read(self):
		outsideDir = join(self.tempDir, "outside")
		dictDir = join(self.tempDir, "dict")
		os.makedirs(join(dictDir, "sub"))
		os.makedirs(outsideDir)
		outsideDsl = join(outsideDir, "secret.dsl")
		with open(outsideDsl, "w", encoding="utf-8") as file:
			file.write('#NAME "secret"\n\nsecret term\n\tsecret def\n')
		with open(join(dictDir, "sub", "ok.dsl"), "w", encoding="utf-8") as file:
			file.write('#NAME "ok"\n\nok term\n\tok def\n')
		with open(join(dictDir, "sub", "mid.dsl"), "w", encoding="utf-8") as file:
			file.write('#INCLUDE "../../outside/secret.dsl"\n\nmid term\n\tmid def\n')
		main = join(dictDir, "main.dsl")
		with open(main, "w", encoding="utf-8") as file:
			file.write(
				'#NAME "main"\n#INDEX_LANGUAGE "English"\n'
				'#CONTENTS_LANGUAGE "English"\n'
				'#INCLUDE "../outside/secret.dsl"\n'
				f'#INCLUDE "{outsideDsl}"\n'
				'#INCLUDE "sub/ok.dsl"\n'
				'#INCLUDE "sub/mid.dsl"\n\n'
				"main term\n\tmain def\n"
			)

		glos = self.glos = Glossary()
		glos.directRead(main)
		terms = sorted(entry.s_term for entry in glos if not entry.isData())
		self.assertNotIn("secret term", terms)
		self.assertIn("ok term", terms)
		self.assertIn("main term", terms)
		self.assertIn("mid term", terms)

	def test_resource_outside_dict_dir_is_not_read(self):
		secretPath = join(self.tempDir, "secret.txt")
		with open(secretPath, "w", encoding="utf-8") as file:
			file.write("TOP SECRET")
		dictDir = join(self.tempDir, "dict")
		os.makedirs(join(dictDir, "sub"))
		with open(join(dictDir, "sub", "ok.png"), "wb") as file:
			file.write(b"\x89PNG-ok")
		try:
			os.symlink(secretPath, join(dictDir, "link.png"))
		except (OSError, NotImplementedError):
			pass  # symlinks not supported here, skip that case
		dslPath = join(dictDir, "poc.dsl")
		dsl = (
			'#NAME "poc"\n#INDEX_LANGUAGE "English"\n'
			'#CONTENTS_LANGUAGE "English"\n\n'
			"hello\n"
			"\t[s]../secret.txt[/s]\n"
			f"\t[s]{secretPath}[/s]\n"
			"\t[s]link.png[/s]\n"
			"\t[s]sub/ok.png[/s]\n"
		)
		with open(dslPath, "w", encoding="utf-8") as file:
			file.write(dsl)

		reader = Reader(Glossary())
		reader.open(dslPath)
		try:
			dataEntries = {
				entry.getFileName(): entry.data for entry in reader if entry.isData()
			}
		finally:
			reader.close()

		self.assertEqual(dataEntries, {"sub/ok.png": b"\x89PNG-ok"})

	def test_resource_files_zip_companion(self):
		dslPath = join(self.tempDir, "poc.dsl")
		dsl = (
			'#NAME "poc"\n#INDEX_LANGUAGE "English"\n'
			'#CONTENTS_LANGUAGE "English"\n\n'
			"hello\n"
			"\t[s]img/photo.png[/s]\n"
		)
		with open(dslPath, "w", encoding="utf-8") as file:
			file.write(dsl)
		with zipfile.ZipFile(dslPath + ".files.zip", mode="w") as zf:
			zf.writestr("img/photo.png", b"\x89PNG-zipped")

		reader = Reader(Glossary())
		reader.open(dslPath)
		try:
			dataEntries = {
				entry.getFileName(): entry.data for entry in reader if entry.isData()
			}
			resCount = reader.countResourceFiles()
		finally:
			reader.close()

		self.assertEqual(dataEntries, {"img/photo.png": b"\x89PNG-zipped"})
		self.assertEqual(resCount, 1)

	def test_resource_file_not_found(self):
		dslPath = join(self.tempDir, "poc.dsl")
		dsl = (
			'#NAME "poc"\n#INDEX_LANGUAGE "English"\n'
			'#CONTENTS_LANGUAGE "English"\n\n'
			"hello\n"
			"\t[s]missing.png[/s]\n"
		)
		with open(dslPath, "w", encoding="utf-8") as file:
			file.write(dsl)

		reader = Reader(Glossary())
		reader.open(dslPath)
		try:
			dataEntries = {
				entry.getFileName(): entry.data for entry in reader if entry.isData()
			}
			resCount = reader.countResourceFiles()
		finally:
			reader.close()

		self.assertEqual(dataEntries, {})
		self.assertEqual(resCount, 0)

	def test_russianAmericanEnglish(self):
		self.convert_dsl_txt(
			"100-RussianAmericanEnglish-ru-en",
			"100-RussianAmericanEnglish-ru-en-v3",
		)

	def test_empty_lines_br(self):
		self.convert_dsl_txt(
			"001-empty-lines-br",
			"001-empty-lines-br",
		)

	def test_m_tag_multiline_paragraph(self):
		self.convert_dsl_txt(
			"002-m-tag_multiline-paragraph",
			"002-m-tag_multiline-paragraph-v2",
		)

	def test_ref_target_c(self):
		self.convert_dsl_txt(
			"003-ref-target-c",
			"003-ref-target-c",
		)

	def test_headword_formatting_bashkir_basque(self):
		# from Bashkir -> Basque dict (001-headword-with-formatting.dsl)
		dsl = (
			"{[c slategray]}{to }{[/c]}tell "
			"{[c slategray]}smb{[/c]} how to do "
			"{[c slategray]}smth{[/c]}\n    [m1][trn]"
			"рассказать кому-либо, как что-либо делать[/trn][/m]"
		)
		txt = (
			"tell smb how to do smth\t"
			'<b><font color="slategray">to </font>tell '
			'<font color="slategray">smb</font> how to do '
			'<font color="slategray">smth</font></b><br/>'
			'<p style="padding-left:1em;margin:0">'
			"рассказать кому-либо, как что-либо делать</p>"
		)
		self.convert_string_dsl_txt(dsl, txt)

	def test_headword_formatting_english(self):
		dsl = (
			"{[c slategray]}{to }{[/c]}tell"
			" {[c violet]}smb{[/c]} {[u]}how{[/u]}"
			" to do {[c violet]}smth{[/c]} {[sub]subscript[/sub]}\n"
			"   [m1]1. main meaning[/m]\n"
			"   [m2]a. first submeaning[/m]\n"
			"   [m2]b. second submeaning[/m]\n"
		)
		txt = (
			"tell smb how to do smth\t"
			'<b><font color="slategray">to </font>tell'
			' <font color="violet">smb</font> <u>how</u>'
			' to do <font color="violet">smth</font> <sub>subscript</sub></b><br/>'
			'<p style="padding-left:1em;margin:0">1. main meaning</p>'
			'<p style="padding-left:2em;margin:0">a. first submeaning</p>'
			'<p style="padding-left:2em;margin:0">b. second submeaning</p>'
		)
		self.convert_string_dsl_txt(dsl, txt)

	def test_p_unclosed(self):
		dsl = "headword\n   [m1][p]test\n"
		txt = (
			"headword\t"
			'<p style="padding-left:1em;margin:0">'
			'<i class="p"><font color="green">test\\n</font></i>'
		)
		self.convert_string_dsl_txt(dsl, txt)

	def test_process_tag(self):
		dsl = (
			"headword\n"
			" [*]section[/*]\n"
			" [ex]example[/ex]\n"
			" [t]transcript[/t]\n"
			" [i]italic[/i]\n"
			" [b]bold[/b]\n"
			" [u]underline[/u]\n"
			" [']accent[/']\n"
			" [sup]sup[/sup]\n"
			" [sub]sub[/sub]\n"
			" [trn]translation[/trn][!trn]not trn[/!trn]"
			"[trs]trans[/trs][!trs]not trs[/!trs]\n"
			" [lang]lang[/lang][com]comment[/com]\n"
			" [ref]ref target[/ref][url]example.com[/url]\n"
			" [c]green[/c][c red]red text[/c]\n"
			" [m]default[/m][m0]zero[/m][m2]two[/m]\n"
			" [p]label[/p]\n"
			" [unknown]mystery[/unknown]\n"
		)
		txt = (
			"headword\t"
			'<span class="sec">section</span><br/>'
			'<span class="ex"><font color="steelblue">example</font></span><br/>'
			'<font face="Helvetica" class="dsl_t">transcript</font><br/>'
			"<i>italic</i><br/><b>bold</b><br/><u>underline</u><br/>"
			'<u class="accent">accent</u><br/><sup>sup</sup><br/><sub>sub</sub><br/>'
			"translationnot trntransnot trs<br/>"
			"langcomment<br/>"
			'<a href="bword://ref target">ref target</a>'
			'<a href="http://example.com">example.com</a><br/>'
			'<font color="green">green</font><font color="red">red text</font>'
			'<p style="padding-left:0.3em;margin:0">default</p>'
			'<p style="padding-left:0.3em;margin:0">zero</p>'
			'<p style="padding-left:2em;margin:0">two</p><br/>'
			'<i class="p"><font color="green">label</font></i><br/>'
			"mystery"
		)
		self.convert_string_dsl_txt(dsl, txt)

	def test_subentries_and_no_terms(self):
		dsl = (
			"headword\n"
			"  main def\n"
			"  @ first\n"
			"  text one\n"
			"  @ second\n"
			"  text two\n"
			"  @\n"
			"  main after\n"
			"  @ final\n"
			"  final text\n"
			"\n"
			"badtitle {[unclosed}\n"
			"  ignored\n"
			"\n"
			"goodheadword\n"
			"  good def\n"
		)
		txt = (
			"headword\tmain def"
			'<p style="padding-left:2em;margin:0">'
			'<a href="bword://first">first</a>'
			'<p style="padding-left:2em;margin:0">'
			'<a href="bword://second">second</a>'
			"<br/>main after"
			'<p style="padding-left:2em;margin:0">'
			'<a href="bword://final">final</a>\n'
			"first\ttext one\n"
			"second\ttext two\n"
			"final\tfinal text\n"
			"goodheadword\tgood def"
		)
		self.convert_string_dsl_txt(dsl, txt)

	def test_headword_paran(self):
		self.convert_string_dsl_txt(
			"headword with (parenthesis)\n    test",
			"headword with parenthesis|headword with\ttest",
		)

	def test_headword_paran_2(self):
		self.convert_string_dsl_txt(
			"(headword with) parenthesis\n    test",
			"headword with parenthesis|parenthesis\ttest",
		)

	def test_headword_paran_escaped(self):
		self.convert_string_dsl_txt(
			"headword \\(with escaped parenthesis\\)\n    test",
			"headword (with escaped parenthesis)\ttest",
		)

	def test_headword_paran_escaped_2(self):
		self.convert_string_dsl_txt(
			"headword (with escaped right \\) parenthesis)\n    test",
			"headword with escaped right \\\\) parenthesis|headword\ttest",
		)

	def test_headword_curly(self):
		txt = (
			"headword with curly brackets\t"
			"<b>headword with <b>curly brackets</b></b><br/>test"
		)
		self.convert_string_dsl_txt(
			"headword with {[b]}curly brackets{[/b]}\n    test",
			txt,
		)

	def test_headword_curly_escaped(self):
		self.convert_string_dsl_txt(
			"headword with escaped \\{\\}curly brackets\\{\n    test",
			"headword with escaped {}curly brackets{\ttest",
		)

	def test_headword_special_chars(self):
		self.convert_string_dsl_txt(
			"R&D\n    test\na < b > c\n    test",
			"R&D\ttest\na < b > c\ttest",
		)

	def test_headword_special_chars_tilde(self):
		self.convert_string_dsl_txt(
			"R&D\n    ~ manager, see [ref]AT&T[/ref]",
			'R&D\tR&amp;D manager, see <a href="bword://AT&amp;T">AT&amp;T</a>',
		)

	def test_headword_special_chars_paran(self):
		self.convert_string_dsl_txt(
			"Q&A (B&B)\n    test",
			"Q&A B&B|Q&A\ttest",
		)

	def test_headword_special_chars_curly(self):
		self.convert_string_dsl_txt(
			"R&D {[i]}x & y{[/i]}\n    test",
			"R&D x & y\t<b>R&amp;D <i>x &amp; y</i></b><br/>test",
		)

	def test_double_brackets_1(self):
		self.convert_string_dsl_txt(
			"test\n    hello [[world]]",
			"test\thello [world]",
		)

	def test_double_brackets_2(self):
		self.convert_string_dsl_txt(
			"test\n    hello [[",
			"test\thello [",
		)

	def test_double_brackets_3(self):
		self.convert_string_dsl_txt(
			"test\n    hello ]]",
			"test\thello ]",
		)

	def test_ref_double_ltgt(self):
		self.convert_string_dsl_txt(
			"test\n    hello <<world>>",
			'test\thello <a href="bword://world">world</a>',
		)

	def test_ref_double_ltgt_escaped(self):
		self.convert_string_dsl_txt(
			"test\n    hello \\<<world\\>>",
			"test\thello &lt;&lt;world&gt;&gt;",
		)

	def test_tag_attr_unclosed(self):
		for dsl in (
			"headword\n [c red",
			"headword\n [c color=   ",
			'headword\n [c color="',
			"headword\n [c color=value",
			"headword\n [c color=value\\",
		):
			with self.subTest(dsl=dsl):
				self.convert_string_dsl_txt(dsl, "")

	def test_tag_attr_unquoted_space(self):
		self.convert_string_dsl_txt(
			"headword\n [c color=red green]x[/c]",
			'headword\t<font color="green">x</font>',
		)

	def test_empty_tag(self):
		for dsl in (
			"headword\n []",
			"headword\n    []",
		):
			with self.subTest(dsl=dsl):
				self.convert_string_dsl_txt(dsl, "")

	def test_ref_unclosed(self):
		self.convert_string_dsl_txt(
			"headword\n hello <<",
			"headword\thello",
		)

	def test_ref_escaped_gt(self):
		self.convert_string_dsl_txt(
			"headword\n hello <<a\\>b>>",
			'headword\thello <a href="bword://a&gt;b">a&gt;b</a>',
		)

	def test_ref_trailing_backslash(self):
		self.convert_string_dsl_txt(
			"headword\n hello <<a\\",
			'headword\thello <a href="bword://a">a</a>',
		)

	def test_url_unclosed(self):
		self.convert_string_dsl_txt("headword\n [url]", "")

	def test_url_trailing_backslash(self):
		self.convert_string_dsl_txt(
			"headword\n [url]example.com/a\\",
			'headword\t<a href="http://example.com/a">example.com/a</a>',
		)

	def test_url_escaped_bracket(self):
		self.convert_string_dsl_txt(
			"headword\n [url]example.com/a\\]b[/url]",
			'headword\t<a href="http://example.com/a]b">example.com/a]b</a>',
		)

	def test_media_unclosed(self):
		self.convert_string_dsl_txt("headword\n [s]", "")

	def test_media_audio(self):
		self.convert_string_dsl_txt(
			"headword\n [s]sound.wav[/s]",
			"headword\t"
			'<object type="audio/x-wav" data="sound.wav" '
			'width="40" height="40">'
			'<param name="autoplay" value="false" />'
			"</object>",
		)

	def test_tilde_current_key(self):
		self.convert_string_dsl_txt(
			"headword\n hello ~ world",
			"headword\thello headword world",
		)

	def test_closing_bracket_before_open(self):
		self.convert_string_dsl_txt(
			"headword\n hello ]][world",
			"headword\thello ]world",
		)

	def test_text_transform_error(self):
		self.convert_string_dsl_txt("headword\n    [unclosed", "")

	def test_headword_unclosed_paren(self):
		self.convert_string_dsl_txt(
			"headword (unclosed\n    test",
			"headword unclosed|headword\ttest",
		)

	def test_headword_unclosed_paren_backslash(self):
		self.convert_string_dsl_txt(
			"headword (foo\\\n    test",
			"headword foo|headword\ttest",
		)

	def test_headword_unclosed_curly(self):
		self.convert_string_dsl_txt(
			"headword {unclosed\n    test",
			"headword\ttest",
		)

	def test_headword_unclosed_curly_backslash(self):
		self.convert_string_dsl_txt(
			"headword {foo\\\n    test",
			"headword\ttest",
		)

	def test_headword_curly_escaped_backslash(self):
		self.convert_string_dsl_txt(
			"headword {foo\\ bar}\n    test",
			"headword\t<b>headword foo&nbsp;bar</b><br/>test",
		)

	def test_resource_empty_and_root_paths_ignored(self):
		dslPath = join(self.tempDir, "poc.dsl")
		dsl = (
			'#NAME "poc"\n#INDEX_LANGUAGE "English"\n'
			'#CONTENTS_LANGUAGE "English"\n\n'
			"hello\n"
			"\t[s][/s]\n"
			"\t[s].[/s]\n"
		)
		with open(dslPath, "w", encoding="utf-8") as file:
			file.write(dsl)

		reader = Reader(Glossary())
		reader.open(dslPath)
		try:
			dataEntries = {
				entry.getFileName(): entry.data for entry in reader if entry.isData()
			}
			resCount = reader.countResourceFiles()
			readerLen = len(reader)
		finally:
			reader.close()

		self.assertEqual(dataEntries, {})
		self.assertEqual(resCount, 0)
		self.assertEqual(readerLen, 0)

	def test_detect_encoding_failure(self):
		dslPath = join(self.tempDir, "bad.dsl")
		with open(dslPath, "wb") as file:
			file.write(b"\xff\xfe\x00")

		reader = Reader(Glossary())
		with self.assertRaises(ValueError):
			reader.open(dslPath)

	def test_abbrev_special_chars(self):
		files = {
			"main.dsl": '#NAME "main"\n\nterm\n\t[p]R&D[/p] def\n',
			"main_abrv.dsl": '#NAME "abbr"\n\nR&D\n\tresearch\n',
		}
		for name, text in files.items():
			with open(join(self.tempDir, name), "w", encoding="utf-8") as file:
				file.write(text)
		glos = self.glos = Glossary()
		glos.directRead(join(self.tempDir, "main.dsl"))
		entries = list(glos)
		self.assertEqual(len(entries), 1)
		self.assertEqual(
			entries[0].defi,
			'<i class="p"><font color="green" title="research">R&amp;D</font></i> def',
		)

	def test_abbrev_file_with_resource(self):
		with open(join(self.tempDir, "main.dsl"), "w", encoding="utf-8") as file:
			file.write(
				'#NAME "main"\n#INDEX_LANGUAGE "English"\n'
				'#CONTENTS_LANGUAGE "English"\n\n'
				"term\n\t[p]abbr[/p] def\n"
			)
		with open(
			join(self.tempDir, "main_abrv.dsl"),
			"w",
			encoding="utf-8",
		) as file:
			file.write('#NAME "abbr"\n\nabbr\n\t[s]x.wav[/s]\n')
		with open(join(self.tempDir, "x.wav"), "wb") as file:
			file.write(b"RIFF")

		glos = self.glos = Glossary()
		glos.directRead(join(self.tempDir, "main.dsl"))
		entries = [entry for entry in glos if not entry.isData()]
		self.assertEqual(len(entries), 1)
		self.assertTrue(
			entries[0].defi.startswith(
				'<i class="p"><font color="green" title="&lt;object',
			),
		)
		self.assertTrue(entries[0].defi.endswith("</font></i> def"))


if __name__ == "__main__":
	unittest.main()
