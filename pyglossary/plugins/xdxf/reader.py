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
Read XDXF ``.xdxf`` XML dictionary files.

Parses XDXF article elements into glossary headwords with structured HTML
definitions. Resolves XDXF markup tags, cross-references, and optional styling
directives from the XML source.
"""

from __future__ import annotations

import typing
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
	import io
	from collections.abc import Iterator, Sequence

	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType
	from pyglossary.stubs.lxml_types import Element

from lxml import etree as ET

from pyglossary.compress import (
	compressionOpen,
	stdCompressions,
)
from pyglossary.core import log
from pyglossary.utils.io_utils import nullBinaryIO
from pyglossary.utils.lxml_utils import drop_previous_siblings
from pyglossary.utils.text_utils import toStr

__all__ = ["Reader"]


if TYPE_CHECKING:

	class TransformerType(typing.Protocol):
		"""Transformer Type."""

		def transform(self, article: Element) -> str: ...


class Reader:
	"""Read XDXF glossary files."""

	defiFormats = ["h", "x"]

	useByteProgress = True
	compressions = stdCompressions
	depends = {
		"lxml": "lxml",
	}

	_html: bool = True
	_xsl: bool = False
	_auto_rtl: bool = True
	_example_padding: int = 10
	_term_title: bool = False
	_pron_color: str = "gray"
	_gram_color: str = "green"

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

	def makeTransformer(self) -> None:
		if self._xsl:
			from pyglossary.xdxf.xsl_transform import XslXdxfTransformer

			self._htmlTr = XslXdxfTransformer(
				encoding=self._encoding,
				example_padding=self._example_padding,
				pron_color=self._pron_color,
				gram_color=self._gram_color,
			)
			return

		from pyglossary.xdxf.py_transform import XdxfTransformer

		self._htmlTr = XdxfTransformer(
			encoding=self._encoding,
			auto_rtl=self._auto_rtl,
			example_padding=self._example_padding,
			pron_color=self._pron_color,
			gram_color=self._gram_color,
		)

	def open(self, filename: str) -> None:
		# <!DOCTYPE xdxf SYSTEM "http://xdxf.sourceforge.net/xdxf_lousy.dtd">

		self._filename = filename
		self._setDefaultDefiFormat()

		cfile = self._file = compressionOpen(
			self._filename,
			mode="rb",
		)

		self._readInfo(cfile)
		self._setFileSize(cfile)

	def _setDefaultDefiFormat(self) -> None:
		if self._html:
			self.makeTransformer()
			self._glos.setDefaultDefiFormat("h")
		else:
			self._glos.setDefaultDefiFormat("x")

	def _readInfo(self, cfile: io.IOBase) -> None:
		context = ET.iterparse(
			cfile,
			events=("end",),
		)
		for _, elem_ in context:
			elem = cast("Element", elem_)
			if elem.tag in {"meta_info", "ar", "k", "abr", "dtrn"}:
				break
			self._setInfoFromElement(elem)

	def _setInfoFromElement(self, elem: Element) -> None:
		# every other tag before </meta_info> or </ar> is considered info
		if elem.tag in {"abbr_def", "abbreviations", "authors", "languages"}:
			return
		# in case of multiple <from> or multiple <to> tags, the last one
		# will be stored.
		# Very few formats support more than one language pair in their
		# metadata, so it's not very useful to have multiple
		if elem.tag == "from":
			self._setLangFromElement(elem, "sourceLangName")
			return
		if elem.tag == "to":
			self._setLangFromElement(elem, "targetLangName")
			return
		if not elem.text:
			if elem.tag != "br":
				log.warning(f"empty tag <{elem.tag}>")
			return
		key = self.infoKeyMap.get(elem.tag, elem.tag)
		self._glos.setInfo(key, elem.text)

	def _setLangFromElement(self, elem: Element, attr: str) -> None:
		for raw_key, raw_value in elem.attrib.items():
			key = raw_key.decode() if isinstance(raw_key, bytes) else raw_key
			value = raw_value.decode() if isinstance(raw_value, bytes) else raw_value
			if key.endswith("}lang"):
				setattr(self._glos, attr, value.split("-")[0])
				break

	def _setFileSize(self, cfile: io.IOBase) -> None:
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
		context = ET.iterparse(
			self._file,
			events=("end",),
			tag="ar",
		)
		for _, article_ in context:
			article = cast("Element", article_)
			article.tail = None
			terms = [toStr(w) for w in self.titles(article)]
			if self._htmlTr:
				if not self._term_title:
					for titleElement in article.findall("k"):
						article.remove(titleElement)
				defi = self._htmlTr.transform(article)
				defiFormat = "h"
			else:
				b_defi = cast("bytes", ET.tostring(article, encoding=self._encoding))
				defi = b_defi[4:-5].decode(self._encoding).strip()
				defiFormat = "x"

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
			n_opts = len([c for c in title_element if c.tag == "opt"])
			if n_opts:
				new_titles = [
					self._mktitle(title_element, comb)
					for j in range(n_opts + 1)
					for comb in combinations(list(range(n_opts)), j)
				]
			else:
				new_titles = [self._mktitle(title_element)]
			new_titles = [title for title in new_titles if title]
			if not new_titles:
				log.warning(f"empty title element: {self.tostring(title_element)}")
				continue
			titles += new_titles

		return titles

	def _mktitle(  # noqa: PLR6301
		self,
		title_element: Element,
		include_opts: Sequence[int] | None = None,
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
