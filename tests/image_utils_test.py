from __future__ import annotations

import base64
import sys
import tempfile
import unittest
from os.path import abspath, dirname, isfile, join

rootDir = dirname(dirname(abspath(__file__)))
sys.path.insert(0, rootDir)

from pyglossary.utils.image_utils import (
	extractInlineHtmlImageData,
	extractInlineHtmlImages,
)

__all__ = ["TestExtractInlineHtmlImages"]

PNG_DATA = base64.b64decode(
	"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
)
PNG_B64 = base64.b64encode(PNG_DATA).decode()
SVG = '<svg width="10" height="10"><circle cx="5" cy="5" r="4"/></svg>'


class TestExtractInlineHtmlImages(unittest.TestCase):
	def test_extract_base64_and_svg_data(self) -> None:
		defi = f'<p><img src="data:image/png;base64,{PNG_B64}"/></p>{SVG}'
		result, images = extractInlineHtmlImageData(defi)
		self.assertNotIn("data:image/png;base64,", result)
		self.assertNotIn("<circle", result)
		self.assertEqual(len(images), 2)
		imageDict = dict(images)
		pngName, pngData = next(
			(name, data) for name, data in imageDict.items() if name.endswith(".png")
		)
		svgName, svgData = next(
			(name, data) for name, data in imageDict.items() if name.endswith(".svg")
		)
		self.assertEqual(pngData, PNG_DATA)
		self.assertIn(f'src="./{pngName}"', result)
		self.assertIn(f'src="./{svgName}"', result)
		self.assertIn(b'xmlns="http://www.w3.org/2000/svg"', svgData)

	def test_extract_writes_files(self) -> None:
		with tempfile.TemporaryDirectory() as tmpDir:
			defi = f'<img src="data:image/png;base64,{PNG_B64}"/>'
			result, images = extractInlineHtmlImages(defi, tmpDir)
			self.assertEqual(len(images), 1)
			fname, path = images[0]
			self.assertTrue(isfile(path))
			self.assertEqual(path, join(tmpDir, fname))
			with open(path, "rb") as file:
				self.assertEqual(file.read(), PNG_DATA)
			self.assertIn(f'src="./{fname}"', result)


if __name__ == "__main__":
	unittest.main()
