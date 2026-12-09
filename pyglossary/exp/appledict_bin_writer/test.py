from __future__ import annotations

import sys
import unittest
from os.path import abspath, dirname, isfile, join

rootDir = dirname(dirname(dirname(dirname(abspath(__file__)))))
sys.path.insert(0, rootDir)

from pyglossary.exp import appledict_bin_writer
from pyglossary.glossary_v2 import ConvertArgs, Glossary
from pyglossary.plugin_prop import PluginProp
from tests.glossary_v2_test import TestGlossaryBase, testLocalDataDir

writeFormat = appledict_bin_writer.name


class TestGlossaryAppleDictBinWriter(TestGlossaryBase):
	def setUp(self) -> None:
		super().setUp()
		self.pluginAdded = writeFormat not in Glossary.plugins
		if self.pluginAdded:
			prop = PluginProp.fromModule(appledict_bin_writer)
			Glossary.plugins[prop.name] = prop
			Glossary.formatsWriteOptions[prop.name] = prop.getWriteOptions()
		elif writeFormat not in Glossary.formatsWriteOptions:
			Glossary.formatsWriteOptions[writeFormat] = Glossary.plugins[
				writeFormat
			].getWriteOptions()

	def tearDown(self) -> None:
		if self.pluginAdded:
			Glossary.plugins.pop(writeFormat, None)
			Glossary.formatsWriteOptions.pop(writeFormat, None)
		super().tearDown()

	def test_convert_txt_to_appledict_bin(self) -> None:
		inputFilePath = join(testLocalDataDir, "21-en-en-appledict-src.txt")
		outputDirPath = self.newTempFilePath("21-en-en-appledict-src.dictionary")
		self.glos = Glossary()

		result = self.glos.convert(
			ConvertArgs(
				inputFilename=inputFilePath,
				outputFilename=outputDirPath,
				inputFormat="Tabfile",
				outputFormat=writeFormat,
			)
		)
		self.assertEqual(result, outputDirPath)

		contentsPath = join(outputDirPath, "Contents")
		for fname in ("Info.plist", "Body.data", "KeyText.data", "DefaultStyle.css"):
			self.assertTrue(isfile(join(contentsPath, fname)), fname)

		backFilePath = self.newTempFilePath("21-en-en-appledict-src-back.txt")
		glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=outputDirPath,
				outputFilename=backFilePath,
				inputFormat="AppleDictBin",
				outputFormat="Tabfile",
				readOptions={"html_full": False},
			)
		)
		with open(backFilePath, encoding="utf-8") as file:
			text = file.read()
		for term in ("plain", "green", "margins", "xhtml", "links"):
			self.assertIn(f"{term}\t", text)

	def test_convert_appledict_to_appledict_bin_resources(self) -> None:
		inputDirPath = join(testLocalDataDir, "6-en-en-appledict")
		outputDirPath = self.newTempFilePath("6-en-en-appledict-bin.dictionary")
		self.glos = Glossary()

		result = self.glos.convert(
			ConvertArgs(
				inputFilename=inputDirPath,
				outputFilename=outputDirPath,
				inputFormat="AppleDict",
				outputFormat=writeFormat,
			)
		)
		self.assertEqual(result, outputDirPath)

		for relPath in ("note.txt", join("audio", "beep.mp3")):
			self.compareBinaryFiles(
				join(outputDirPath, "Contents", "Resources", relPath),
				join(inputDirPath, "OtherResources", relPath),
			)

		backFilePath = self.newTempFilePath("6-en-en-appledict-bin-back.txt")
		glos = Glossary()
		glos.convert(
			ConvertArgs(
				inputFilename=outputDirPath,
				outputFilename=backFilePath,
				inputFormat="AppleDictBin",
				outputFormat="Tabfile",
				readOptions={"html_full": False},
			)
		)
		with open(backFilePath, encoding="utf-8") as file:
			text = file.read()
		self.assertIn("alpha|alpha-alt\t", text)
		self.assertIn("gamma|gamma-alt-one|gamma-alt-two\t", text)


if __name__ == "__main__":
	unittest.main()
