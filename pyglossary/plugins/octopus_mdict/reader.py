# Read Octopus MDict dictionary format, mdx(dictionary)/mdd(data)
#
# Copyright © 2013 Xiaoqiang Wang <xiaoqiangwang AT gmail DOT com>
# Copyright © 2013-2021 Saeed Rasooli <saeed.gnu@gmail.com>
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
Read Octopus MDict ``.mdx`` dictionary archives.

Opens MDict ``.mdx`` dictionary and optional ``.mdd`` resource files via the
readmdict library. Extracts keyed HTML definitions and resolves embedded media
references from companion data files.
"""

from __future__ import annotations

import gc
import os
import re
import sys
from os.path import dirname, extsep, isfile, join, splitext
from typing import TYPE_CHECKING
from urllib.parse import unquote_to_bytes

from pyglossary.core import log
from pyglossary.utils.text_utils import toStr

if TYPE_CHECKING:
	from collections.abc import Iterator

	from pyglossary.plugin_lib.readmdict import MDD, MDX
	from pyglossary.stubs.glossary_types import EntryType, ReaderGlossaryType


__all__ = ["Reader"]


class Reader:
	"""Read Octopus MDict (new) glossary files."""

	defiFormats = ["h", "m", "b"]

	useByteProgress = False
	_encoding: str = ""
	_substyle: bool = True
	_same_dir_data_files: bool = False
	_audio: bool = False

	depends = {
		"xxhash": "xxhash",
	}

	def __init__(self, glos: ReaderGlossaryType) -> None:
		self._glos = glos
		self.clear()
		self._re_internal_link = re.compile(
			r'href=(?P<q>["\'])(?:entry://|[dx]:)(?P<target>.*?)(?P=q)',
		)
		self._re_audio_link = re.compile(
			'<a (type="sound" )?([^<>]*? )?href="sound://([^<>"]+)"( .*?)?>(.*?)</a>',
		)

	def clear(self) -> None:
		self._filename = ""
		self._mdx: MDX | None = None
		self._mdd: list[MDD] = []
		self._entryCount = 0
		self._dataEntryCount = 0

		# dict of mainWord -> newline-separated alternatives
		self._linksDict: dict[str, str] = {}

	def open(self, filename: str) -> None:
		"""
		Multiple MDD files are supported with this naming schema:
		FILE.mdx
		FILE.mdd
		FILE.1.mdd
		FILE.2.mdd
		FILE.3.mdd
		"""
		from pyglossary.plugin_lib.readmdict import MDD, MDX

		self._filename = filename
		self._mdx = MDX(filename, self._encoding, self._substyle)

		filenameNoExt, _ext = splitext(self._filename)
		mddBase = filenameNoExt + extsep
		for fname in (f"{mddBase}mdd", f"{mddBase}1.mdd"):
			if isfile(fname):
				self._mdd.append(MDD(fname))
		mddN = 2
		while isfile(f"{mddBase}{mddN}.mdd"):
			self._mdd.append(MDD(f"{mddBase}{mddN}.mdd"))
			mddN += 1

		dataEntryCount = 0
		for mdd in self._mdd:
			dataEntryCount += len(mdd)
		self._dataEntryCount = dataEntryCount
		log.info(f"Found {len(self._mdd)} mdd files with {dataEntryCount} entries")

		# from pprint import pformat
		# log.debug("mdx.header = " + pformat(self._mdx.header))
		# for key, value in self._mdx.header.items():
		# 	key = key.lower()
		# 	self._glos.setInfo(key, value)
		try:
			title = toStr(self._mdx.header[b"Title"])
		except KeyError:
			pass
		else:
			title = title.strip()
			if title == "Title (No HTML code allowed)":
				# TODO: how to avoid this?
				title = ""
			if title:
				self._glos.setInfo("name", title)
		desc = toStr(self._mdx.header.get(b"Description", ""))
		if desc:
			self._glos.setInfo("description", desc)

		self.loadLinks()

	def loadLinks(self) -> None:
		from pyglossary.plugin_lib.readmdict import MDX

		mdx = self._mdx
		if mdx is None:
			raise ValueError("mdx is None")

		log.info("extracting links...")
		linksDict: dict[str, str] = {}
		term = ""
		entryCount = 0
		for b_term, b_defi in mdx.items():  # type: ignore[no-untyped-call]
			term = b_term.decode("utf-8")
			defi = b_defi.decode("utf-8").strip()
			if defi.startswith("@@@LINK="):
				if not term:
					log.warning(f"unexpected defi: {defi}")
					continue
				mainWord = defi[8:]
				if mainWord in linksDict:
					linksDict[mainWord] += "\n" + term
				else:
					linksDict[mainWord] = term
				continue
			entryCount += 1

		log.info(
			f"extracting links done, sizeof(linksDict)={sys.getsizeof(linksDict)}",
		)
		log.info(f"{entryCount = }")
		self._linksDict = linksDict
		self._entryCount = entryCount
		self._mdx = MDX(self._filename, self._encoding, self._substyle)

	@staticmethod
	def _decodeLinkTarget(target: str) -> str:
		if "%" not in target:
			return target
		try:
			return unquote_to_bytes(target).decode()
		except UnicodeDecodeError:
			return target

	def _fixInternalLink(self, match: re.Match[str]) -> str:
		quote = match.group("q")
		target = self._decodeLinkTarget(match.group("target"))
		return f"href={quote}entry://{target}{quote}"

	def fixDefi(self, defi: str) -> str:
		defi = self._re_internal_link.sub(self._fixInternalLink, defi)
		defi = defi.replace(' src="file://', ' src=".')

		if self._audio:
			# \5 is the possible elements between <a ...> and </a>
			# but anything between <audio...> and </audio> is completely
			# ignored by Aaard2 Web and browser
			# and there is no point adding it after </audio>
			# which makes it shown after audio controls

			# GoldenDict acts completely different, so must use
			# audio_goldendict=True option in StarDict writer instead.

			defi = self._re_audio_link.sub(
				r'<audio controls src="\3"></audio>',
				defi,
			)

		return defi

	def __iter__(self) -> Iterator[EntryType]:
		if self._mdx is None:
			log.error("trying to iterate on a closed MDX file")
			return

		yield from self._iterEntries()
		yield from self._iterSameDirDataEntries()
		yield from self._iterMddEntries()

	def _iterEntries(self) -> Iterator[EntryType]:
		mdx = self._mdx
		if mdx is None:
			return

		glos = self._glos
		linksDict = self._linksDict
		for b_term, b_defi in mdx.items():  # type: ignore[no-untyped-call]
			term = b_term.decode("utf-8")
			defi = b_defi.decode("utf-8").strip()
			if defi.startswith("@@@LINK="):
				continue
			defi = self.fixDefi(defi)
			terms: str | list[str] = term
			altsStr = linksDict.get(term, "")
			if altsStr:
				terms = [term] + altsStr.split("\n")
			yield glos.newEntry(terms, defi)

		self._mdx = None
		del linksDict
		self._linksDict = {}
		gc.collect()

	def _iterSameDirDataEntries(self) -> Iterator[EntryType]:
		if not self._same_dir_data_files:
			return

		dirPath = dirname(self._filename)
		for fname in os.listdir(dirPath):
			ext = splitext(fname)[1].lower()
			if ext in {".mdx", ".mdd"}:
				continue
			fpath = join(dirPath, fname)
			if not isfile(fpath):
				continue
			with open(fpath, mode="rb") as file:
				b_data = file.read()
			yield self._glos.newDataEntry(fname, b_data)

	def _iterMddEntries(self) -> Iterator[EntryType]:
		for mdd in self._mdd:
			try:
				for b_fname, b_data in mdd.items():  # type: ignore[no-untyped-call]
					fname = toStr(b_fname)
					fname = fname.replace("\\", os.sep).lstrip(os.sep)
					yield self._glos.newDataEntry(fname, b_data)
			except Exception:  # noqa: PERF203
				log.exception(f"Error reading {mdd.filename}")
		self._mdd = []

	def countResourceFiles(self) -> int:
		return 0

	def __len__(self) -> int:
		return self._entryCount + self._dataEntryCount

	def close(self) -> None:
		self.clear()
