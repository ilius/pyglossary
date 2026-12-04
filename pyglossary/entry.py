"""
Glossary entry and binary data entry types.

Defines ``Entry`` (term + definition, with alternate terms and definition formats) and
``DataEntry`` (embedded binary resources such as images or audio). Both extend
``BaseEntry`` and are the objects plugins and ``Glossary`` exchange during
read/write.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import warnings
from os.path import dirname, getsize
from typing import TYPE_CHECKING

from .entry_base import BaseEntry
from .utils.iter_utils import unique_everseen
from .utils.text_utils import joinByBar

if TYPE_CHECKING:
	from collections.abc import Callable
	from typing import Any

	from .entry_base import MultiStr
	from .stubs.glossary_types import RawEntryType


__all__ = ["DataEntry", "Entry"]

log = logging.getLogger("pyglossary")


# aka Resource
class DataEntry(BaseEntry):  # noqa: PLR0904
	"""Binary resource entry attached to a glossary."""

	__slots__ = [
		"_byteProgress",
		"_data",
		"_fname",
		"_tmpPath",
	]

	@classmethod
	def isData(cls) -> bool:
		return True

	@property
	def tmpPath(self) -> str | None:
		return self._tmpPath

	def __init__(
		self,
		fname: str,
		data: bytes | None = None,
		tmpPath: str | None = None,
		byteProgress: tuple[int, int] | None = None,
	) -> None:
		if data is not None and tmpPath:
			os.makedirs(dirname(tmpPath), mode=0o755, exist_ok=True)
			with open(tmpPath, "wb") as toFile:
				toFile.write(data)
			data = b""

		self._fname = fname
		self._data = data  # bytes instance
		self._tmpPath = tmpPath
		self._byteProgress = byteProgress  # tuple[int, int] | None

	def getFileName(self) -> str:
		return self._fname

	@property
	def data(self) -> bytes:
		if self._tmpPath:
			with open(self._tmpPath, "rb") as file:
				return file.read()
		else:
			return self._data if self._data is not None else b""

	def size(self) -> int:
		if self._tmpPath:
			return getsize(self._tmpPath)
		return len(self._data or b"")

	def save(self, directory: str) -> str:
		fname = self._fname
		# Refuse absolute paths, `..` traversal, and any path that resolves
		# outside the target directory (covers symlink + drive-letter cases
		# in addition to literal `..`).

		base = os.path.realpath(directory)
		# Reject suspicious filenames before joining.
		if os.path.isabs(fname) or fname.startswith(("/", "\\")):
			log.error(f"DataEntry.save: refusing absolute filename {fname!r}")
			return ""
		fpath = os.path.realpath(os.path.join(base, fname))
		if not (fpath == base or fpath.startswith(base + os.sep)):
			log.error(f"DataEntry.save: refusing path outside directory: {fname!r}")
			return ""
		fdir = dirname(fpath)
		try:
			os.makedirs(fdir, mode=0o755, exist_ok=True)
			if self._tmpPath:
				log.debug(f"DataEntry: moving {self._tmpPath} to {fpath}")
				shutil.move(self._tmpPath, fpath)
				self._tmpPath = fpath
			else:
				with open(fpath, "wb") as toFile:
					toFile.write(self._data or b"")  # NESTED 4
		except FileNotFoundError as e:
			log.error(f"error in DataEntry.save: {e}")
		except Exception:
			log.exception(f"error while saving {fpath}")
			return ""
		return fpath

	@property
	def s_term(self) -> str:
		return self._fname

	@property
	def l_term(self) -> list[str]:
		return [self._fname]

	@property
	def lb_term(self) -> list[bytes]:
		return [self._fname.encode("utf-8")]

	@property
	def b_term_nul(self) -> bytes:
		return self._fname.encode("utf-8")

	@property
	def defi(self) -> str:
		return f"File: {self._fname}"

	def byteProgress(self) -> tuple[int, int] | None:
		return self._byteProgress

	@property
	def defiFormat(self) -> str:
		return "b"

	@defiFormat.setter
	def defiFormat(self, defiFormat: str) -> None:
		pass

	def detectDefiFormat(self, default: str = "") -> str:  # noqa: ARG002, PLR6301
		return "b"

	def addAlt(self, alt: str) -> None:
		pass

	def editFuncTerm(self, func: Callable[[str], str]) -> None:
		pass

	def editFuncDefi(self, func: Callable[[str], str]) -> None:
		pass

	def strip(self) -> None:
		pass

	def replaceInWord(self, source: str, target: str) -> None:
		pass

	def replaceInDefi(self, source: str, target: str) -> None:
		pass

	def replace(self, source: str, target: str) -> None:
		pass

	def removeEmptyAndDuplicateAltTerms(self) -> None:
		pass

	def stripFullHtml(self) -> str | None:
		pass


# Too many public methods (21 > 20)
class Entry(BaseEntry):  # noqa: PLR0904
	"""A single glossary entry with term(s) and definition."""

	xdxfPattern = re.compile("^<k>[^<>]*</k>", re.DOTALL | re.IGNORECASE)
	htmlPattern = re.compile(
		".*(?:"
		+ "|".join(  # noqa: FLY002
			[
				r"<font[ >]",
				r"<br\s*/?\s*>",
				r"<i[ >]",
				r"<b[ >]",
				r"<p[ >]",
				r"<hr\s*/?\s*>",
				r"<a ",  # or r"<a [^<>]*href="
				r"<div[ >]",
				r"<span[ >]",
				r"<img[ >]",
				r"<svg[ >]",
				r"<table[ >]",
				r"<sup[ >]",
				r"<u[ >]",
				r"<ul[ >]",
				r"<ol[ >]",
				r"<li[ >]",
				r"<h[1-6][ >]",
				r"<audio[ >]",
			],
		)
		+ "|&[a-z]{2,8};|&#x?[0-9]{2,5};)",
		re.DOTALL | re.IGNORECASE,
	)

	__slots__ = [
		"_byteProgress",
		"_defi",
		"_defiFormat",
		"_word",
	]

	@classmethod
	def isData(cls) -> bool:
		return False

	@staticmethod
	def getRawEntrySortKey(
		key: Callable[[list[str]], Any],
	) -> Callable[[RawEntryType], Any]:
		def newKey(x: RawEntryType) -> Any:
			# x is rawEntry, so x[2:] is list[bytes]: list of terms in bytes
			return key([b.decode("utf-8") for b in x[2:]])

		return newKey

	def __init__(
		self,
		term: MultiStr | None = None,
		defi: str = "",
		defiFormat: str = "m",
		byteProgress: tuple[int, int] | None = None,
		word: MultiStr | None = None,
	) -> None:
		"""
		Create a new Entry.

		term: string or a list of strings (including alternate terms)
		defi: string or a list of strings (including alternate definitions)
		defiFormat (optional): definition format:
			"m": plain text
			"h": html
			"x": xdxf.
		"""
		if word is not None:
			if term is not None:
				raise ValueError("both term and word arguments passed")
			warnings.warn(
				"word argument is deprecated, use term argument",
				category=DeprecationWarning,
				stacklevel=3,
			)
			term = word

		# memory optimization:
		if isinstance(term, list | tuple):
			if len(term) == 1:
				term = term[0]
		elif not isinstance(term, str):
			raise TypeError(f"invalid term type {type(term)}")

		if isinstance(defi, list):
			if len(defi) == 1:
				defi = defi[0]
		elif not isinstance(defi, str):
			raise TypeError(f"invalid defi type {type(defi)}")

		if defiFormat not in {"m", "h", "x"}:
			raise ValueError(f"invalid defiFormat {defiFormat!r}")

		self._term = term
		self._defi = defi
		self._defiFormat = defiFormat
		self._byteProgress = byteProgress  # tuple[int, int] | None

	def getFileName(self) -> str:  # noqa: PLR6301
		return ""

	def __repr__(self) -> str:
		return f"Entry({self._term!r}, {self._defi!r}, defiFormat={self._defiFormat!r})"

	@property
	def s_term(self) -> str:
		"""Returns string of term, and all the alternate terms separated by "|"."""
		if isinstance(self._term, str):
			return self._term
		return joinByBar(self._term)

	@property
	def l_term(self) -> list[str]:
		"""Returns list of the term and all the alternate terms."""
		if isinstance(self._term, str):
			return [self._term]
		return self._term

	@property
	def lb_term(self) -> list[bytes]:
		"""Returns list of the term and all the alternate terms."""
		if isinstance(self._term, str):
			return [self._term.encode("utf-8")]
		return [term.encode("utf-8") for term in self._term]

	@property
	def b_term_nul(self) -> bytes:
		"""Returns UTF-8 terms joined by NUL bytes, for use as a byte key."""
		if isinstance(self._term, str):
			return self._term.encode("utf-8")
		return b"\x00".join(term.encode("utf-8") for term in self._term)

	@property
	def defi(self) -> str:
		"""Returns string of definition."""
		return self._defi

	@property
	def defiFormat(self) -> str:
		"""
		Returns definition format.

		Values:
			"m": plain text
			"h": html
			"x": xdxf.
		"""
		# TODO: type: Literal["m", "h", "x"]
		return self._defiFormat

	@defiFormat.setter
	def defiFormat(self, defiFormat: str) -> None:
		"""
		Set definition format.

		defiFormat:
			"m": plain text
			"h": html
			"x": xdxf.
		"""
		self._defiFormat = defiFormat

	def detectDefiFormat(self, default: str = "") -> str:
		if self._defiFormat == "h":
			return "h"
		if self._defiFormat == "x":
			return "x"
		if self._defiFormat == "m":
			if Entry.xdxfPattern.match(self.defi):
				self._defiFormat = "x"
				return "x"
			if Entry.htmlPattern.match(self.defi):
				self._defiFormat = "h"
				return "h"
			return "m"
		log.error(f"invalid defiFormat={self._defiFormat}, using {default!r}")
		return default

	def byteProgress(self) -> tuple[int, int] | None:
		return self._byteProgress

	def addAlt(self, alt: str) -> None:
		l_term = self.l_term
		l_term.append(alt)
		self._term = l_term

	def editFuncTerm(self, func: Callable[[str], str]) -> None:
		"""
		Run function `func` on all the terms.

		`func` must accept only one string as argument
		and return the modified string.
		"""
		if isinstance(self._term, str):
			self._term = func(self._term)
			return

		self._term = [func(st) for st in self._term]

	def editFuncDefi(self, func: Callable[[str], str]) -> None:
		"""
		Run function `func` on all the definitions.

		`func` must accept only one string as argument
		and return the modified string.
		"""
		self._defi = func(self._defi)

	@classmethod
	def _stripTrailingBR(cls, s: str) -> str:
		while s.endswith(("<BR>", "<br>")):
			s = s[:-4]
		return s

	def strip(self) -> None:
		"""Strip whitespaces from all terms and definitions."""
		self.editFuncTerm(str.strip)
		self.editFuncDefi(str.strip)
		self.editFuncDefi(self._stripTrailingBR)

	def replaceInWord(self, source: str, target: str) -> None:
		"""Replace string `source` with `target` in all terms."""
		if isinstance(self._term, str):
			self._term = self._term.replace(source, target)
			return

		self._term = [st.replace(source, target) for st in self._term]

	def replaceInDefi(self, source: str, target: str) -> None:
		"""Replace string `source` with `target` in all definitions."""
		self._defi = self._defi.replace(source, target)

	def replace(self, source: str, target: str) -> None:
		"""Replace string `source` with `target` in all terms and definitions."""
		self.replaceInWord(source, target)
		self.replaceInDefi(source, target)

	def removeEmptyAndDuplicateAltTerms(self) -> None:
		l_term = self.l_term
		if len(l_term) == 1:
			return
		l_term = [term for term in l_term if term]
		l_term = list(unique_everseen(l_term))
		self._term = l_term

	def stripFullHtml(self) -> str | None:
		"""Remove <html><head><body> tags and returns error."""
		defi = self._defi
		if not defi.startswith("<"):
			return None
		if defi.startswith("<!DOCTYPE html>"):
			defi = defi[len("<!DOCTYPE html>") :].strip()
			if not defi.startswith("<html"):
				return "Has <!DOCTYPE html> but no <html>"
		elif not defi.startswith("<html>"):
			return None
		i = defi.find("<body")
		if i == -1:
			return "<body not found"
		defi = defi[i + 5 :]
		i = defi.find(">")
		if i == -1:
			return "'>' after <body not found"
		defi = defi[i + 1 :]
		i = defi.find("</body")
		if i == -1:
			return "</body close not found"
		defi = defi[:i]
		self._defi = defi
		return None
