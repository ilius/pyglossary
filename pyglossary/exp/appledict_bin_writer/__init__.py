# Copyright © 2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
#
# This program is a free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, version 3 of the License.
#
# You can get a copy of GNU General Public License along this program
# But you can always get it from http://www.gnu.org/licenses/gpl.txt
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.

"""
Experimental writer for Apple Dictionary binary (``.dictionary``) packages.

Builds the binary ``Body.data`` and ``KeyText.data`` heaps together with
``Info.plist`` metadata from glossary entries. Entries are serialized as
standalone ``d:entry`` XML documents and addressed from the keyed index, so
the generated bundle can be read back by the AppleDict binary reader.

To use this plugin, create a symbolic link from this directory to user plugins
directory, which is ~/.config/pyglossary/plugins/ on Linux or *BSD
See User Plugins section of README.md or
https://github.com/ilius/pyglossary#user-plugins
"""

from __future__ import annotations

import html
import os
import pkgutil
import re
import struct
from io import BytesIO
from os.path import basename, isdir, join
from typing import TYPE_CHECKING, Any

from pyglossary.core import log
from pyglossary.option import BoolOption, StrOption
from pyglossary.plugins.appledict_bin.appledict_file_tools import (
	APPLEDICT_FILE_OFFSET,
)

from . import _soup
from ._content import prepare_content
from ._dict import (
	id_generator,
	indexes_generator,
)
from ._normalize import title as normalize_title
from ._normalize import (
	title_long as normalize_title_long,
)

if TYPE_CHECKING:
	from collections.abc import Generator, Iterator

	from pyglossary.option import Option
	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = [
	"Writer",
	"description",
	"enable",
	"extensionCreate",
	"extensions",
	"kind",
	"lname",
	"name",
	"optionsProp",
	"singleFile",
	"website",
	"wiki",
]

enable = True
lname = "appledict_bin_writer"
name = "AppleDictBinWriter"
description = "AppleDict Binary Writer"
extensions = ()
extensionCreate = ".dictionary/"
singleFile = False
kind = "binary"
wiki = ""
website = (
	"https://support.apple.com/en-gu/guide/dictionary/welcome/mac",
	"Dictionary User Guide for Mac",
)
optionsProp: dict[str, Option] = {
	"clean_html": BoolOption(comment="use BeautifulSoup parser"),
	"css": StrOption(comment="custom .css file path"),
	"index_lang": StrOption(
		customValue=False,
		values=["", "ru", "zh"],
		comment="Additional indexes to dictionary entries",
	),
}

NS_D = "http://www.apple.com/DTDs/DictionaryService-1.0.rng"

_re_index_value = re.compile(
	r"""d:value=(?:"([^"]*)"|'([^']*)')""",
)


def _quote_attr(value: str) -> str:
	"""Quote an XML attribute with double quotes, as the binary reader expects."""
	value = html.unescape(value)
	value = (
		value.replace("&", "&amp;")
		.replace("<", "&lt;")
		.replace(">", "&gt;")
		.replace('"', "&quot;")
	)
	return f'"{value}"'


def _xml_fragment(content: str) -> str:
	"""Normalize HTML content into a well-formed XML fragment."""
	from lxml import etree
	from lxml import html as lxml_html

	root = lxml_html.fragment_fromstring(content, create_parent="div")
	return "".join(
		etree.tostring(child, encoding="unicode", method="xml") for child in root
	)


def _new_heap() -> BytesIO:
	"""Create a heap buffer with the fixed 0x40-byte header and limit field."""
	buffer = BytesIO()
	buffer.write(b"\x00" * APPLEDICT_FILE_OFFSET)
	buffer.write(b"\x00" * 4)  # placeholder for the heap limit
	return buffer


def _finish_heap(buffer: BytesIO) -> bytes:
	"""Fill in the heap limit and return the heap contents."""
	limit = buffer.tell() - APPLEDICT_FILE_OFFSET
	if limit == 4:
		# No sections were written. Pad the file so the offset probe can
		# read a first section header, but keep the limit empty.
		buffer.write(b"\x00" * 8)
		limit = 4
	buffer.seek(APPLEDICT_FILE_OFFSET)
	buffer.write(struct.pack("<i", limit))
	return buffer.getvalue()


def _write_section(buffer: BytesIO, data: bytes) -> int:
	"""
	Append an uncompressed section and return its offset.

	The offset is relative to the start of the 0x40-byte file header, which
	is how heap sizes and article addresses are recorded.
	"""
	offset = buffer.tell() - APPLEDICT_FILE_OFFSET
	nextSectionJump = len(data) + 4
	buffer.write(struct.pack("<ii", nextSectionJump, len(data)))
	buffer.write(data)
	return offset


def _write_key_section(
	buffer: BytesIO,
	articleOffset: int,
	keyword: str,
) -> None:
	"""Append a single-key section to the ``KeyText.data`` heap."""
	keywordBytes = keyword.encode("utf-16-le")
	payload = (
		struct.pack("<i", articleOffset)
		+ struct.pack("<H", len(keywordBytes))
		+ keywordBytes
	)
	data = (
		struct.pack("<H", 1)  # number of word forms
		+ struct.pack("<H", 0)  # unnamed field before the first lexeme
		+ struct.pack("<H", len(payload))
		+ payload
	)
	_write_section(buffer, data)


class Writer:
	"""Write glossary files in AppleDict binary format."""

	defiFormats = {
		"m": "m",
		"h": "h",
		"x": "h",
		"b": "b",
	}

	depends = {
		"lxml": "lxml",
		"bs4": "beautifulsoup4",
		"html5lib": "html5lib",
		"colorize_pinyin": "colorize-pinyin",
		"pymorphy3": "pymorphy3",
	}

	_clean_html: bool = True
	_css: str = ""
	_index_lang: str = ""

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._dirname = ""

	def open(self, dirname: str) -> None:
		self._dirname = os.path.normpath(dirname)
		if not isdir(self._dirname):
			os.makedirs(self._dirname, exist_ok=True)

	def finish(self) -> None:
		self._dirname = ""

	def _entry_xml(
		self,
		entry: EntryType,
		generate_id: Iterator[str],
		generate_indexes: Any,
		xdxf_to_html: Any,
	) -> tuple[str, list[str], list[str]] | None:
		terms = entry.l_term
		term, alts = terms[0], terms[1:]

		BeautifulSoup = _soup.BeautifulSoup
		long_title = normalize_title_long(
			normalize_title(term, BeautifulSoup),
		)
		if not long_title:
			return None

		defi = entry.defi
		content_title: str | None = long_title
		if entry.defiFormat == "x":
			defi = xdxf_to_html.transformByInnerString(defi)
			content_title = None
		content = prepare_content(content_title, defi, BeautifulSoup)
		if BeautifulSoup is None:
			content = _xml_fragment(content)

		id_ = next(generate_id)
		quoted_title = _quote_attr(long_title)

		xml = (
			f'<d:entry xmlns:d="{NS_D}" id="{id_}" d:title={quoted_title}>\n'
			+ content
			+ "\n</d:entry>\n"
		)

		extra_indexes: list[str] = []
		if self._index_lang:
			indexes = generate_indexes(long_title, alts, content, BeautifulSoup)
			for match in _re_index_value.finditer(indexes):
				value = match.group(1) if match.group(1) is not None else match.group(2)
				extra_indexes.append(html.unescape(value))
		return xml, alts, extra_indexes

	def _write_css(self, path: str, cssData: bytes | None = None) -> None:
		cssPath = join(path, "DefaultStyle.css")
		if cssData is not None:
			data = cssData
		elif self._css:
			with open(self._css, "rb") as fromFile:
				data = fromFile.read()
		else:
			data = pkgutil.get_data(
				"pyglossary.exp.appledict_bin_writer",
				"templates/Dictionary.css",
			)
			if data is None:
				raise RuntimeError("failed to load templates/Dictionary.css")
		with open(cssPath, "wb") as toFile:
			toFile.write(data)

	def _write_plist(self, path: str, fileNameBase: str) -> None:
		import plistlib

		glos = self._glos
		bundle_id = glos.getInfo("CFBundleIdentifier") or fileNameBase.replace(
			" ",
			"",
		)
		name = glos.getInfo("name") or fileNameBase

		indexes = [
			{
				"IDXIndexWritable": False,
				"IDXIndexPath": "KeyText.index",
				"IDXIndexAccessMethod": "com.apple.TrieAccessMethod",
				"IDXIndexName": "DCSKeywordIndex",
				"IDXIndexDataSizeLength": 2,
				"IDXIndexBigEndian": False,
				"IDXIndexDataFields": {
					"IDXVariableDataFields": [
						{
							"IDXDataFieldName": "DCSKeyword",
							"IDXDataSizeLength": 2,
						},
					],
				},
				"IDXIndexKeyMatchingMethods": [
					"IDXExactMatch",
					"IDXPrefixMatch",
					"IDXCommonPrefixMatch",
					"IDXWildcardMatch",
					"IDXAllMatch",
				],
				"IDXIndexSupportDataID": False,
				"TrieAuxiliaryDataOptions": {
					"IDXIndexPath": "KeyText.data",
				},
			},
			{
				"IDXIndexWritable": False,
				"IDXIndexPath": "EntryID.index",
				"IDXIndexAccessMethod": "com.apple.TrieAccessMethod",
				"IDXIndexName": "DCSReferenceIndex",
				"IDXIndexDataSizeLength": 2,
				"IDXIndexBigEndian": False,
				"IDXIndexDataFields": {
					"IDXExternalDataFields": [
						{
							"IDXDataFieldName": "DCSExternalBodyID",
							"IDXDataSize": 4,
							"IDXIndexName": "DCSBodyDataIndex",
						},
					],
				},
				"IDXIndexKeyMatchingMethods": ["IDXExactMatch"],
				"IDXIndexSupportDataID": False,
				"TrieAuxiliaryDataOptions": {
					"IDXIndexPath": "EntryID.data",
				},
			},
			{
				"IDXIndexPath": "Body.data",
				"IDXIndexAccessMethod": "com.apple.HeapAccessMethod",
				"IDXIndexName": "DCSBodyDataIndex",
				"IDXIndexBigEndian": False,
				"IDXIndexDataFields": {
					"IDXVariableDataFields": [
						{
							"IDXDataFieldName": "DCSBodyData",
							"IDXDataSizeLength": 4,
						},
					],
				},
				"IDXIndexWritable": False,
				"IDXIndexSupportDataID": True,
			},
		]

		metadata: dict[str, Any] = {
			"CFBundleIdentifier": bundle_id,
			"CFBundleDisplayName": name,
			"CFBundleName": fileNameBase,
			"CFBundleInfoDictionaryVersion": "6.0",
			"CFBundleShortVersionString": glos.getInfo("edition") or "1.0",
			"DCSDictionaryCSS": "DefaultStyle.css",
			"IDXDictionaryVersion": 3,
			"IDXDictionaryIndexes": indexes,
		}

		for metaKey, infoKey in (
			("DCSDictionaryCopyright", "copyright"),
			("DCSDictionaryManufacturerName", "author"),
		):
			value = glos.getInfo(infoKey)
			if value:
				metadata[metaKey] = value

		sourceLang = glos.sourceLangName
		targetLang = glos.targetLangName
		if sourceLang or targetLang:
			metadata["DCSDictionaryLanguages"] = [
				{
					"DCSDictionaryDescriptionLanguage": sourceLang,
					"DCSDictionaryIndexLanguage": targetLang,
				},
			]

		with open(join(path, "Info.plist"), "wb") as toFile:
			plistlib.dump(metadata, toFile)

	def write(self) -> Generator[None, EntryType, None]:
		from pyglossary.xdxf.py_transform import XdxfTransformer

		_soup.setup_beautifulsoup(self._clean_html)

		contentsPath = join(self._dirname, "Contents")
		resourcesPath = join(contentsPath, "Resources")
		os.makedirs(resourcesPath, exist_ok=True)

		generate_id = id_generator()
		generate_indexes = indexes_generator(self._index_lang)

		xdxf_to_html = XdxfTransformer(encoding="utf-8")

		bodyHeap = _new_heap()
		keyHeap = _new_heap()
		seenKeywords: set[tuple[int, str]] = set()
		cssData: bytes | None = None

		while True:
			entry = yield
			if entry is None:
				break

			if entry.isData():
				if entry.getFileName() in {"style.css", "DefaultStyle.css"}:
					if cssData is None:
						cssData = entry.data
					continue
				entry.save(resourcesPath)
				continue

			result = self._entry_xml(
				entry,
				generate_id,
				generate_indexes,
				xdxf_to_html,
			)
			if result is None:
				continue
			xml, alts, extra_indexes = result

			articleOffset = _write_section(
				bodyHeap,
				xml.encode("utf-8"),
			)

			BeautifulSoup = _soup.BeautifulSoup
			long_title = normalize_title_long(
				normalize_title(entry.l_term[0], BeautifulSoup),
			)
			keywords = [
				normalize_title_long(normalize_title(alt, BeautifulSoup)) for alt in alts
			]
			keywords += extra_indexes
			for keyword in keywords:
				if not keyword or keyword == long_title:
					continue
				key = (articleOffset, keyword)
				if key in seenKeywords:
					continue
				seenKeywords.add(key)
				_write_key_section(
					keyHeap,
					articleOffset,
					keyword,
				)

		bodyData = _finish_heap(bodyHeap)
		keyTextData = _finish_heap(keyHeap)

		with open(join(contentsPath, "Body.data"), "wb") as toFile:
			toFile.write(bodyData)
		with open(join(contentsPath, "KeyText.data"), "wb") as toFile:
			toFile.write(keyTextData)

		self._write_css(contentsPath, cssData)

		fileNameBase = basename(self._dirname).replace(".", "_")
		self._write_plist(contentsPath, fileNameBase)

		log.info(
			f"wrote {len(bodyData)} bytes of Body.data and "
			f"{len(keyTextData)} bytes of KeyText.data",
		)
