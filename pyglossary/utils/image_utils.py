"""
Extract inline HTML images to external files or data entries.

``extractInlineHtmlImageData`` scans definition HTML for ``data:image/...;base64,``
``src`` attributes and inline ``<svg>`` elements, returning the modified HTML
together with the decoded image bytes.

``extractInlineHtmlImages`` writes the extracted image bytes under a target
directory and returns their paths.

These functions are used in plugins and entry filters.
"""

from __future__ import annotations

import base64
import logging
import re
from os.path import join

from .text_utils import crc32hex

__all__ = ["extractInlineHtmlImageData", "extractInlineHtmlImages"]

log = logging.getLogger("pyglossary")

re_inline_image = re.compile('src="(data:image/[^<>"]*)"')
re_inline_svg = re.compile(
	r"<svg\b[^>]*(?:/>|>.*?</svg\s*>)",
	re.DOTALL | re.IGNORECASE,
)
re_svg_open = re.compile(r"<svg\b", re.IGNORECASE)
re_svg_xmlns = re.compile(r"\bxmlns\s*=", re.IGNORECASE)


def _imageFormatExt(imgFormat: str) -> str:
	imgFormat = imgFormat.lower()
	if imgFormat == "svg+xml":
		return "svg"
	return imgFormat.split("+", 1)[0]


def extractInlineHtmlImageData(
	defi: str,
	fnamePrefix: str = "",
) -> tuple[str, list[tuple[str, bytes]]]:
	"""Extract inline images (base64 and SVG) without writing any files."""
	imageDataDict: dict[str, bytes] = {}

	def addImage(imgData: bytes, imgFormat: str) -> str:
		imgFname = f"{fnamePrefix}{crc32hex(imgData)}.{_imageFormatExt(imgFormat)}"
		imageDataDict[imgFname] = imgData
		return imgFname

	def subFunc(m: re.Match[str]) -> str:
		src = m.group(1)[len("data:image/") :]
		i = src.find(";")
		if i < 0:
			log.error(f"no semicolon, bad inline img src: {src[:60]}...")
			return ""
		imgFormat, src = src[:i], src[i + 1 :]
		if not src.startswith("base64,"):
			log.error(f"no 'base64,', bad inline img src: {src[:60]}...")
			return ""
		imgDataB64 = src[len("base64,") :]
		try:
			imgData = base64.b64decode(imgDataB64)
		except ValueError:
			log.exception("error decoding inline image")
			return ""
		return f'src="./{addImage(imgData, imgFormat)}"'

	def svgSubFunc(m: re.Match[str]) -> str:
		svg = m.group(0)
		if not re_svg_xmlns.search(svg):
			svg = re_svg_open.sub(
				'<svg xmlns="http://www.w3.org/2000/svg"',
				svg,
				count=1,
			)
		imgData = svg.encode("utf-8")
		imgFname = addImage(imgData, "svg")
		return f'<img src="./{imgFname}" />'

	defi = re_inline_image.sub(subFunc, defi)
	defi = re_inline_svg.sub(svgSubFunc, defi)

	return defi, list(imageDataDict.items())


def extractInlineHtmlImages(
	defi: str,
	outDir: str,
	fnamePrefix: str = "",
) -> tuple[str, list[tuple[str, str]]]:
	defi, imageDataList = extractInlineHtmlImageData(defi, fnamePrefix=fnamePrefix)

	images: list[tuple[str, str]] = []
	for imgFname, imgData in imageDataList:
		imgPath = join(outDir, imgFname)
		with open(imgPath, mode="wb") as file:
			file.write(imgData)
		images.append((imgFname, imgPath))

	return defi, images
