# xdxf file format reader and utils to convert xdxf to html.
#
# Copyright © 2025 Saeed Rasooli
# Copyright © 2016 ivan tkachenko me@ratijas.tk
#
# some parts of this file include code from:
# Aard Dictionary Tools <http://aarddict.org>.
# Copyright © 2008-2009  Igor Tkach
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
Read XDXF dictionaries with embedded CSS and JavaScript.

Parses XDXF XML like the standard reader but preserves linked stylesheets and
script blocks in definitions. Converts XDXF markup to HTML while inlining CSS
and JS resources referenced by the source archive.
"""

from __future__ import annotations

# mypy: ignore-errors
import re
import typing
from json import dumps
from os.path import join
from typing import TYPE_CHECKING, cast

from lxml import etree as ET

from pyglossary.compress import (
	compressionOpen,
	stdCompressions,
)
from pyglossary.core import log, rootDir
from pyglossary.utils.io_utils import nullBinaryIO
from pyglossary.utils.lxml_utils import drop_previous_siblings
from pyglossary.utils.text_utils import toStr

if TYPE_CHECKING:
	import io
	from collections.abc import Iterator, Sequence

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType
	from pyglossary.stubs.lxml_types import Element

	class TransformerType(typing.Protocol):
		"""Transformer Type."""

		def transform(self, article: Element) -> str: ...


__all__ = ["Reader"]


class Reader:
	"""Read XDXF CSS glossary files."""

	defiFormats = ["h", "b"]

	useByteProgress = True
	compressions = stdCompressions
	depends = {
		"lxml": "lxml",
	}

	_html: bool = True

	infoKeyMap = {
		"full_name": "name",
		"full_title": "name",
	}

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self._filename = ""
		self._file: io.IOBase = nullBinaryIO
		self._encoding = "utf-8"
		self._htmlTr: TransformerType | None = None
		self._re_span_k = re.compile(
			'<span class="k">[^<>]*</span>(<br/>)?',
		)
		self._has_added_css: bool = False
		self._has_added_js: bool = False
		self._abbr_defs_js: bytes

	def makeTransformer(self) -> None:
		from pyglossary.xdxf.css_js_transform import XdxfTransformer

		self._htmlTr = XdxfTransformer(encoding=self._encoding)

	def open(self, filename: str) -> None:
		# <!DOCTYPE xdxf SYSTEM "http://xdxf.sourceforge.net/xdxf_lousy.dtd">

		self._filename = filename
		self.makeTransformer()
		self._glos.setDefaultDefiFormat("h")

		cfile = self._file = cast(
			"io.IOBase",
			compressionOpen(
				self._filename,
				mode="rb",
			),
		)

		context = ET.iterparse(  # type: ignore
			cfile,
			events=("end",),
		)
		abbr_defs = self._load_metadata(context)
		self._abbr_defs_js = self.generate_abbr_js(abbr_defs)
		del context

		self._update_file_size(cfile)

	def _load_metadata(self, context: Iterator[tuple[str, Element]]) -> list[Element]:
		abbr_defs: list[Element] = []
		for _, elem_ in context:
			elem = cast("Element", elem_)
			if elem.tag in {"meta_info", "ar", "k", "abr", "dtrn"}:
				break
			# every other tag before </meta_info> or </ar> is considered info
			if elem.tag == "abbr_def":
				abbr_defs.append(elem)
				continue
			# in case of multiple <from> or multiple <to> tags, the last one
			# will be stored.
			# Very few formats support more than one language pair in their
			# metadata, so it's not very useful to have multiple
			if elem.tag == "from":
				self._set_lang(elem, source=True)
				continue
			if elem.tag == "to":
				self._set_lang(elem, source=False)
				continue
			if not elem.text:
				if elem.tag != "br":
					log.warning(f"empty tag <{elem.tag}>")
				continue
			key = self.infoKeyMap.get(elem.tag, elem.tag)
			self._glos.setInfo(key, elem.text)
		return abbr_defs

	def _set_lang(self, elem: Element, source: bool) -> None:
		for key, value in elem.attrib.items():
			if key.endswith("}lang"):
				lang = value.split("-")[0]
				if source:
					self._glos.sourceLangName = lang
				else:
					self._glos.targetLangName = lang
				break

	def _update_file_size(self, cfile: io.IOBase) -> None:
		if cfile.seekable():
			cfile.seek(0, 2)
			self._fileSize = cfile.tell()
			cfile.seek(0)
			self._glos.setInfo("input_file_size", str(self._fileSize))
		else:
			log.warning("XDXF Reader: file is not seekable")
			self._file.close()
			self._file = compressionOpen(self._filename, mode="rb")

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		return 0

	def __iter__(self) -> Iterator[EntryType]:
		context = ET.iterparse(  # type: ignore
			self._file,
			events=("end",),
			tag="ar",
		)

		if not self._has_added_css:
			self._has_added_css = True
			cssPath = join(rootDir, "pyglossary", "xdxf", "xdxf.css")
			with open(cssPath, "rb") as css_file:
				yield self._glos.newDataEntry("css/xdxf.css", css_file.read())

		if self._abbr_defs_js is not None and not self._has_added_js:
			self._has_added_js = True
			yield self._glos.newDataEntry("js/xdxf.js", self._abbr_defs_js)

		for _, article_ in context:
			article = cast("Element", article_)
			article.tail = None
			terms = [toStr(w) for w in self.titles(article)]

			defi = self._htmlTr.transform(article)
			defiFormat = "h"
			if len(terms) == 1:
				defi = self._re_span_k.sub("", defi)

			defi = (
				"<!DOCTYPE html><html><head>"
				'<link rel="stylesheet" href="css/xdxf.css"/>'
				f"</head><body>{defi}"
				'<script type="text/javascript" src="js/xdxf.js"></script>'
				"</body></html>"
			)
			# log.info(f"{defi=}, {words=}")
			yield self._glos.newEntry(
				terms,
				defi,
				defiFormat=defiFormat,
				byteProgress=(self._file.tell(), self._fileSize),
			)
			# clean up preceding siblings to save memory
			# this can reduce memory usage from 1 GB to ~25 MB
			drop_previous_siblings(article)

	def close(self) -> None:
		self._file.close()
		self._file = nullBinaryIO

	def generate_abbr_js(self, abbr_defs: list[Element]) -> bytes:
		abbr_map_js = """const abbr_map = new Map();\n"""
		for abbr_def in abbr_defs:
			abbr_k_list: list[str] = []
			abbr_v_text = ""
			for child in abbr_def.iterchildren():
				if child.tag == "abbr_k":
					abbr_k_list.append(self._htmlTr.stringify_children(child).strip())
				if child.tag == "abbr_v":
					abbr_v_text = self._htmlTr.stringify_children(child).strip()
			for abbr_k in abbr_k_list:
				if abbr_k and abbr_v_text:
					abbr_map_js += (
						f"abbr_map.set({dumps(abbr_k, ensure_ascii=False)}, "
						f"{dumps(abbr_v_text, ensure_ascii=False)});\n"
					)
		with open(join(rootDir, "pyglossary", "xdxf", "xdxf.js"), "rb") as js_file:
			return abbr_map_js.encode(encoding="utf-8") + js_file.read()

	@staticmethod
	def tostring(
		elem: Element,
	) -> str:
		return (
			ET.tostring(
				elem,
				method="html",
				pretty_print=True,
			)
			.decode("utf-8")
			.strip()
		)

	def titles(self, article: Element) -> list[str]:
		"""
		:param article: <ar> tag
		:return: (title (str) | None, alternative titles (set))
		"""
		from itertools import combinations

		titles: list[str] = []
		for title_element in article.findall("k"):
			if title_element.text is None:
				# TODO: look for <opt> tag?
				log.warning(f"empty title element: {self.tostring(title_element)}")
				continue
			n_opts = len([c for c in title_element if c.tag == "opt"])
			if n_opts:
				titles += [
					self._mktitle(title_element, comb)
					for j in range(n_opts + 1)
					for comb in combinations(list(range(n_opts)), j)
				]
			else:
				titles.append(self._mktitle(title_element))

		return titles

	def _mktitle(  # noqa: PLR6301
		self,
		title_element: Element,
		include_opts: Sequence | None = None,
	) -> str:
		if include_opts is None:
			include_opts = ()
		title = title_element.text or ""
		opt_i = -1
		for c in title_element:
			if c.tag == "nu" and c.tail:
				if title:
					title += c.tail
				else:
					title = c.tail
			if c.tag == "opt" and c.text is not None:
				opt_i += 1
				if opt_i in include_opts:
					title += c.text
				if c.tail:
					title += c.tail
		return title.strip()
