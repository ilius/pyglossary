import os
import tempfile
import unittest
import zipfile

from pyglossary.compress import compress


class TestCompressZip(unittest.TestCase):
	def test_zip_directory_with_trailing_slash(self) -> None:
		with tempfile.TemporaryDirectory() as tmpDir:
			dirPath = os.path.join(tmpDir, "dictdir")
			os.makedirs(os.path.join(dirPath, "empty_sub"))
			with open(os.path.join(dirPath, "a.txt"), "w", encoding="utf-8") as f:
				f.write("hi")

			result = compress(dirPath + os.sep, "zip")

			self.assertEqual(result, dirPath + ".zip")
			self.assertTrue(os.path.isfile(result))
			with zipfile.ZipFile(result) as zf:
				self.assertEqual(
					sorted(zf.namelist()),
					["a.txt", "empty_sub/"],
				)
