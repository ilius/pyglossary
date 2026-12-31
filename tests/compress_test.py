import os
import sys
import tempfile
import unittest
import zipfile
from os.path import abspath, dirname

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary.compress import compress, zipFileOrDir


class TestCompressZip(unittest.TestCase):
	def test_zip_directory_with_trailing_slash(self) -> None:
		with tempfile.TemporaryDirectory() as tmpDir:
			dirPath = os.path.join(tmpDir, "dictdir")
			os.makedirs(dirPath)
			with open(os.path.join(dirPath, "a.txt"), "w", encoding="utf-8") as f:
				f.write("hi")

			result = compress(dirPath + os.sep * 2, "zip")

			self.assertEqual(result, dirPath + ".zip")
			self.assertTrue(os.path.isfile(result))
			self.assertFalse(os.path.isdir(dirPath))
			with zipfile.ZipFile(result) as zf:
				self.assertEqual(sorted(zf.namelist()), ["a.txt"])

	def test_zipFileOrDir_with_trailing_slash_and_empty_dir(self) -> None:
		with tempfile.TemporaryDirectory() as tmpDir:
			dirPath = os.path.join(tmpDir, "dictdir")
			os.makedirs(os.path.join(dirPath, "empty_sub"))
			with open(os.path.join(dirPath, "a.txt"), "w", encoding="utf-8") as f:
				f.write("hi")

			zipFileOrDir(dirPath + os.sep)

			zipPath = dirPath + ".zip"
			self.assertTrue(os.path.isfile(zipPath))
			self.assertFalse(os.path.isdir(dirPath))
			with zipfile.ZipFile(zipPath) as zf:
				self.assertEqual(
					sorted(zf.namelist()),
					["a.txt", "empty_sub/"],
				)
