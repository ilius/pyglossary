# The MIT License (MIT)
# Copyright © 2012-2016 Alberto Pettarin (alberto@albertopettarin.it)
# Copyright © 2025 Saeed Rasooli <saeed.gnu@gmail.com>
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""
Write Kobo e-reader ``.kobo`` dictionary packages.

Builds Kobo dictionary archives with gzip-compressed definition blobs and
collation metadata. Formats HTML definitions and headword indexes for Kobo
e-reader dictionary slots.
"""

from __future__ import annotations

import html
import os
import re
import tempfile
import unicodedata
from gzip import compress, decompress
from operator import itemgetter
from pathlib import Path
from pickle import dumps, loads
from typing import TYPE_CHECKING

from pyglossary.core import cacheDir, exc_note, log, pip, trace
from pyglossary.utils.os_utils import indir, rmtree

if TYPE_CHECKING:
	from collections.abc import Generator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]


def _unicode_has_prefix(c: str, *prefix: str) -> bool:
	return unicodedata.name(c, "").startswith(prefix)


def _is_cyrillic(c: str) -> bool:
	return _unicode_has_prefix(c, "CYRILLIC") or c in {
		# Combining Half Marks (Titlo left/right half marks)
		"\ufe2e",  # COMBINING CYRILLIC TITLO LEFT HALF
		"\ufe2f",  # COMBINING CYRILLIC TITLO RIGHT HALF
		# Phonetic Extensions:
		"\u1d2b",  # CYRILLIC LETTER SMALL CAPITAL EL
		"\u1d78",  # MODIFIER LETTER CYRILLIC EN
	}


def _is_han_char(c: str) -> bool:
	# Japanese kanji / Chinese hanzi
	return _unicode_has_prefix(c, "CJK")


def _is_kana(c: str) -> bool:
	return _unicode_has_prefix(c, "HIRAGANA", "KATAKANA")


def _to_katakana(s: str) -> str:
	import jaconv

	return jaconv.hira2kata(s)


def _fixFilename(fname: str) -> str:
	return Path(fname.replace("/", "2F").replace("\\", "5C")).name


class Writer:
	"""Write glossary files in Kobo ebook format."""

	defiFormats = {
		"m": "m",
		"h": "h",
		"x": "x",
		"b": "",  # dropped
	}

	WORDS_FILE_NAME = "words"

	compressions = ("zip",)

	depends = {
		"jaconv": "jaconv",
		"marisa_trie": "marisa-trie",
	}

	@staticmethod
	def stripFullHtmlError(entry: EntryType, error: str) -> None:
		log.error(f"error in stripFullHtml: {error}, terms={entry.l_term!r}")

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._filename = ""
		self._tmpDir = ""
		self._terms: list[str] = []
		self._data: list[tuple[str, bytes]] = []
		self._data_entry_count = 0
		self._img_pattern = re.compile(
			'<img src="([^<>"]*?)"( [^<>]*?)?>',
			re.DOTALL,
		)
		# img tag has no closing
		glos.stripFullHtml(errorHandler=self.stripFullHtmlError)

	def get_prefix(self, term: str) -> str:  # noqa: PLR6301
		if not term:
			return "11"
		term_prefix = term[:2].strip().lower()

		if not term_prefix:
			return "11"
		if term_prefix[0] == "\x00":
			return "11"
		if len(term_prefix) > 1 and term_prefix[1] == "\x00":
			term_prefix = term_prefix[:1]
		# Special case for CJK dictionaries: return single character kanji/hanzi prefix
		if _is_han_char(term_prefix[0]):
			return term_prefix[0]
		# Normalize hiragana to katakana
		if _is_kana(term_prefix[0]):
			return _to_katakana(term_prefix)
		if _is_cyrillic(term_prefix[0]):
			return term_prefix
		# if either of the first 2 chars are not unicode letters, return "11"
		for c in term_prefix:
			if not unicodedata.category(c).startswith("L"):
				return "11"
		return term_prefix.ljust(2, "a")

	def fix_defi(self, defi: str) -> str:
		# @pgaskin on https://github.com/ilius/pyglossary/issues/219
		# Kobo supports images in dictionaries, but these have a lot of gotchas
		#  see https://pgaskin.net/dictutil/dicthtml/format.html
		# Basically, The best way to do it is to encode the images as a
		# base64 data URL after shrinking it and making it grayscale
		# (if it's JPG, this is as simple as only keeping the Y channel)

		# for now we just skip data entries and remove '<img' tags
		return self._img_pattern.sub("[Image: \\1]", defi)

	def normalize_headword(self, headword: str) -> str:
		# For Japanese, need to convert <a name="..." /> to katakana,
		# or else searching for hiragana-only words won't work
		# See https://github.com/pgaskin/dictutil/issues/16
		# and https://github.com/reader-dict/monolingual/issues/2750
		if any(_is_kana(c) for c in headword):
			return _to_katakana(headword)
		return headword

	def _get_terms_by_prefix(self, terms: list[str]) -> dict[str, list[str]]:
		termsByPrefix: dict[str, list[str]] = {}
		for term in terms:
			prefix = self.get_prefix(term)
			termsByPrefix.setdefault(prefix, []).append(term)
		return termsByPrefix

	def _entry_to_data(self, entry: EntryType) -> list[tuple[str, bytes]]:
		termsByPrefix = self._get_terms_by_prefix(entry.l_term)
		defi = entry.defi
		if entry.detectDefiFormat() == "m":
			defi = html.escape(defi, quote=False)
		defi = self.fix_defi(defi)
		mainHeadword = entry.l_term[0]
		rows: list[tuple[str, bytes]] = []
		for prefix, p_terms in termsByPrefix.items():
			headword, *variants = p_terms
			# title is only displayed, headword is what Kobo looks up
			title = headword
			if headword != mainHeadword:
				title = f"{mainHeadword}, {headword}"
			rows.append(
				(
					prefix,
					compress(
						dumps(
							(
								headword,
								title,
								variants,
								defi,
							),
						),
					),
				),
			)
		return rows

	def _collect_data(self) -> Generator[None, EntryType, None]:
		self._data_entry_count = 0
		self._terms = []
		# TODO: switch to SQLite, like StarDict writer
		self._data = []

		while True:
			entry = yield
			if entry is None:
				break
			if entry.isData():
				self._data_entry_count += 1
				continue
			self._terms += entry.l_term
			self._data += self._entry_to_data(entry)

	@staticmethod
	def _write_group(
		lastPrefix: str,
		htmlContents: str,
		groupCounter: int,
	) -> None:
		import gzip

		group_fname = _fixFilename(lastPrefix)
		htmlContents += "</html>"
		trace(
			log,
			f"writeGroup: {lastPrefix!r}, {group_fname!r}, count={groupCounter}",
		)
		with gzip.open(group_fname + ".html", mode="wb") as gzipFile:
			gzipFile.write(htmlContents.encode("utf-8"))

	def _format_html_entry(
		self,
		headword: str,
		title: str,
		variants: list[str],
		defi: str,
	) -> str:
		headword_entry = html.escape(self.normalize_headword(headword))
		htmlVariants = "".join(
			f'<variant name="{html.escape(v.strip().lower())}"/>' for v in variants
		)
		title_html = html.escape(title, quote=False)
		body = f"<div><b>{title_html}</b><var>{htmlVariants}</var><br/>{defi}</div>"
		return f'<w><a name="{headword_entry}" />{body}</w>\n'

	def _write_data_groups(
		self,
		data: list[tuple[str, bytes]],
		htmlHeader: str,
	) -> None:
		groupCounter = 0
		htmlContents = htmlHeader
		lastPrefix = ""
		for prefix, row in data:
			headword, title, variants, defi = loads(decompress(row))
			if lastPrefix and prefix != lastPrefix:
				self._write_group(lastPrefix, htmlContents, groupCounter)
				htmlContents = htmlHeader
				groupCounter = 0
			lastPrefix = prefix

			htmlContents += self._format_html_entry(headword, title, variants, defi)
			groupCounter += 1

		if groupCounter > 0:
			self._write_group(lastPrefix, htmlContents, groupCounter)

	def write_groups(self) -> Generator[None, EntryType, None]:
		htmlHeader = '<?xml version="1.0" encoding="utf-8"?><html>\n'

		yield from self._collect_data()
		data = self._data
		dataEntryCount = self._data_entry_count

		log.info("Kobo: sorting entries...")
		data.sort(key=itemgetter(0))

		log.info("Kobo: writing entries...")
		self._write_data_groups(data, htmlHeader)
		self._data = []
		del data

		if dataEntryCount > 0:
			log.warning(
				f"ignored {dataEntryCount} files (data entries)"
				" and replaced '<img ...' tags in definitions with placeholders",
			)

	def open(self, filename: str) -> None:
		try:
			import marisa_trie  # noqa: F401
		except ModuleNotFoundError as e:
			exc_note(e, f"Run `{pip} install marisa-trie` to install")
			raise
		self._filename = filename
		self._tmpDir = tempfile.mkdtemp(dir=cacheDir)

	def write(self) -> Generator[None, EntryType, None]:
		with indir(self._tmpDir, create=False):
			yield from self.write_groups()

	def finish(self) -> None:
		import marisa_trie

		from pyglossary.repro_zipfile import ReproducibleZipFile

		try:
			with indir(self._tmpDir, create=False):
				trie = marisa_trie.Trie(self._terms)
				trie.save(self.WORDS_FILE_NAME)

			with ReproducibleZipFile(self._filename, mode="w") as zipFile:
				with indir(self._tmpDir, create=False):
					for fname in sorted(os.listdir(".")):
						zipFile.write(fname)
		finally:
			if self._tmpDir:
				rmtree(self._tmpDir)
				self._tmpDir = ""
		self._filename = ""
