#
# Output to Apple Dictionary xml sources for Dictionary Development Kit.
#
# Copyright © 2016-2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
# Copyright © 2016 ivan tkachenko <me@ratijas.tk>
# Copyright © 2012-2015 Xiaoqiang Wang <xiaoqiangwang AT gmail DOT com>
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
Write AppleDict Dictionary Development Kit XML sources.

Emits the directory bundles with entry XML, CSS, plist metadata, and
optional extended indexes. Normalizes HTML definitions and validates output
against the Jing RELAX NG schema when enabled.
"""

from __future__ import annotations

import os
import pathlib
import pkgutil
import shutil
import sys
from os.path import basename, isdir, join
from typing import TYPE_CHECKING, Any
from xml.sax.saxutils import escape

from pyglossary.core import log, pip
from pyglossary.utils.text_utils import toStr

from ._content import prepare_content
from ._dict import (
	id_generator,
	indexes_generator,
	quote_string,
)
from ._normalize import title as normalize_title
from ._normalize import title_long as normalize_title_long

if TYPE_CHECKING:
	import io
	from collections.abc import Generator, Iterator

	from pyglossary.stubs.glossary_types import EntryType, WriterGlossaryType

__all__ = ["Writer"]

sys.setrecursionlimit(10000)


BeautifulSoup = None


def _loadBeautifulSoup() -> None:
	global BeautifulSoup
	try:
		import bs4 as BeautifulSoup
	except ImportError:
		try:
			import BeautifulSoup  # type: ignore
		except ImportError:
			return
	version: str = BeautifulSoup.__version__  # type: ignore
	if int(version.split(".", maxsplit=1)[0]) < 4:
		raise ImportError(
			"BeautifulSoup is too old, required at least version 4, "
			f"{version!r} found.\n"
			f"Please run `{pip} install lxml beautifulsoup4 html5lib`",
		)


def _abspath_or_None(path: str | None) -> str | None:
	if not path:
		return None
	return os.path.abspath(os.path.expanduser(path))


def _write_header(
	toFile: io.TextIOBase,
	front_back_matter: str | None,
) -> None:
	# write header
	toFile.write(
		'<?xml version="1.0" encoding="UTF-8"?>\n'
		'<d:dictionary xmlns="http://www.w3.org/1999/xhtml" '
		'xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng">\n',
	)

	if front_back_matter:
		with open(
			front_back_matter,
			encoding="utf-8",
		) as file:
			toFile.write(file.read())


def _setup_beautifulsoup(clean_html: bool) -> None:
	global BeautifulSoup
	if not clean_html:
		BeautifulSoup = None
		return
	if BeautifulSoup is None:
		_loadBeautifulSoup()
	if BeautifulSoup is None:
		log.warning(
			"clean_html option passed but BeautifulSoup not found. "
			"to fix this run "
			f"`{pip} install lxml beautifulsoup4 html5lib`",
		)


def _get_copyright_text(glos: WriterGlossaryType) -> str:
	copyright_ = glos.getInfo("copyright")
	if BeautifulSoup:
		# strip html tags
		copyright_ = str(
			BeautifulSoup.BeautifulSoup(
				copyright_,
				features="lxml",
			).text,
		)
	return copyright_


def _write_dictionary_xml(  # noqa: PLR0913
	toFile: io.TextIOBase,
	front_back_matter: str | None,
	myResDir: str,
	xdxf_to_html: Any,
	generate_id: Iterator[str],
	generate_indexes: Any,
) -> Generator[None, EntryType, None]:
	_write_header(toFile, front_back_matter)
	while True:
		entry = yield
		if entry is None:
			break
		_write_entry(
			toFile,
			entry,
			myResDir,
			xdxf_to_html,
			generate_id,
			generate_indexes,
		)
	toFile.write("</d:dictionary>\n")


def _write_entry(  # noqa: PLR0913
	toFile: io.TextIOBase,
	entry: EntryType,
	myResDir: str,
	xdxf_to_html: Any,
	generate_id: Iterator[str],
	generate_indexes: Any,
) -> None:
	if entry.isData():
		entry.save(myResDir)
		return

	terms = entry.l_term
	term, alts = terms[0], terms[1:]
	defi = entry.defi

	long_title = normalize_title_long(
		normalize_title(term, BeautifulSoup),
	)
	if not long_title:
		return

	id_ = next(generate_id)
	quoted_title = quote_string(long_title, BeautifulSoup)

	content_title: str | None = long_title
	if entry.defiFormat == "x":
		defi = xdxf_to_html.transformByInnerString(defi)
		content_title = None
	content = prepare_content(content_title, defi, BeautifulSoup)

	toFile.write(
		f'<d:entry id="{id_}" d:title={quoted_title}>\n'
		+ generate_indexes(long_title, alts, content, BeautifulSoup)
		+ content
		+ "\n</d:entry>\n",
	)


def _format_default_prefs(default_prefs: dict[str, Any] | None) -> str:
	"""
	:type default_prefs: dict or None

	as by 14th of Jan 2016, it is highly recommended that prefs should contain
	{"version": "1"}, otherwise Dictionary.app does not keep user changes
	between restarts.
	"""
	if not default_prefs:
		return ""
	if not isinstance(default_prefs, dict):
		raise TypeError(f"default_prefs not a dictionary: {default_prefs!r}")
	if str(default_prefs.get("version", None)) != "1":
		log.error(
			"default prefs does not contain {'version': '1'}.  prefs "
			"will not be persistent between Dictionary.app restarts.",
		)
	return "\n".join(
		f"\t\t<key>{escape(key)}</key>\n\t\t<string>{escape(str(value))}</string>"
		for key, value in sorted(default_prefs.items())
	).strip()


def _write_css(fname: str, css_file: str | None) -> None:
	with open(fname, mode="wb") as toFile:
		if css_file:
			with open(css_file, mode="rb") as fromFile:
				toFile.write(fromFile.read())
		else:
			data = pkgutil.get_data(
				__name__,
				"templates/Dictionary.css",
			)
			if data is None:
				raise RuntimeError("failed to load templates/Dictionary.css")
			toFile.write(data)


def _write_makefile(fname: str, fileNameBase: str) -> None:
	data = pkgutil.get_data(
		__name__,
		"templates/Makefile",
	)
	if data is None:
		raise RuntimeError("failed to load templates/Makefile")
	pathlib.Path(fname).write_text(
		toStr(data).format(dict_name=fileNameBase),
		encoding="utf-8",
	)


def _write_plist(  # noqa: PLR0913
	fname: str,
	fileNameBase: str,
	glos: WriterGlossaryType,
	copyright_: str,
	front_back_matter: str | None,
	xsl: str | None,
	prefs_html: str | None,
	default_prefs: dict[str, Any] | None,
) -> None:
	# if DCSDictionaryXSL provided but DCSDictionaryDefaultPrefs <dict/> not
	# present in Info.plist, Dictionary.app will crash.
	frontMatterReferenceID = (
		"<key>DCSDictionaryFrontMatterReferenceID</key>\n"
		"\t<string>front_back_matter</string>"
		if front_back_matter
		else ""
	)
	bundle_id = glos.getInfo("CFBundleIdentifier")
	if not bundle_id:
		bundle_id = fileNameBase.replace(" ", "")
	data = pkgutil.get_data(
		__name__,
		"templates/Info.plist",
	)
	if data is None:
		raise RuntimeError("failed to load templates/Info.plist")
	pathlib.Path(fname).write_text(
		toStr(data).format(
			# identifier must be unique
			CFBundleIdentifier=escape(bundle_id),
			CFBundleDisplayName=escape(glos.getInfo("name")),
			CFBundleName=escape(fileNameBase),
			DCSDictionaryCopyright=escape(copyright_),
			DCSDictionaryManufacturerName=escape(glos.author),
			DCSDictionaryXSL=escape(basename(xsl)) if xsl else "",
			DCSDictionaryDefaultPrefs=_format_default_prefs(default_prefs),
			DCSDictionaryPrefsHTML=escape(basename(prefs_html)) if prefs_html else "",
			DCSDictionaryFrontMatterReferenceID=frontMatterReferenceID,
		),
		encoding="utf-8",
	)


class Writer:
	"""Write glossary files in AppleDict format."""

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
	_xsl_path: str = ""
	_default_prefs: dict[str, Any] | None = None
	_prefs_html: str = ""
	_front_back_matter: str = ""
	_jing: bool = False
	_index_lang: str = ""

	def __init__(self, glos: WriterGlossaryType) -> None:
		self._glos = glos
		self._dirname = ""

	def finish(self) -> None:
		self._dirname = ""

	def open(self, dirname: str) -> None:
		self._dirname = dirname
		if not isdir(dirname):
			os.mkdir(dirname)

	def write(self) -> Generator[None, EntryType, None]:
		from pyglossary.xdxf.py_transform import XdxfTransformer

		glos = self._glos
		css: str | None = self._css
		xsl: str | None = self._xsl_path
		default_prefs = self._default_prefs
		prefs_html: str | None = self._prefs_html
		front_back_matter: str | None = self._front_back_matter
		jing = self._jing
		index_lang = self._index_lang

		xdxf_to_html = XdxfTransformer(encoding="utf-8")

		_setup_beautifulsoup(self._clean_html)

		dirname = self._dirname
		fileNameBase = basename(dirname).replace(".", "_")
		filePathBase = join(dirname, fileNameBase)
		# before chdir (outside indir block)
		css = _abspath_or_None(css)
		xsl = _abspath_or_None(xsl)
		prefs_html = _abspath_or_None(prefs_html)
		front_back_matter = _abspath_or_None(front_back_matter)

		generate_id = id_generator()
		generate_indexes = indexes_generator(index_lang)

		myResDir = join(dirname, "OtherResources")
		if not isdir(myResDir):
			os.mkdir(myResDir)

		with open(filePathBase + ".xml", mode="w", encoding="utf-8") as toFile:
			yield from _write_dictionary_xml(
				toFile,
				front_back_matter,
				myResDir,
				xdxf_to_html,
				generate_id,
				generate_indexes,
			)

		if xsl:
			shutil.copy(xsl, myResDir)

		if prefs_html:
			shutil.copy(prefs_html, myResDir)

		_write_css(filePathBase + ".css", css)

		_write_makefile(join(dirname, "Makefile"), fileNameBase)

		copyright_ = _get_copyright_text(glos)

		_write_plist(
			filePathBase + ".plist",
			fileNameBase,
			glos,
			copyright_,
			front_back_matter,
			xsl,
			prefs_html,
			default_prefs,
		)

		if jing:
			from .jing import run as jing_run

			jing_run(filePathBase + ".xml")
