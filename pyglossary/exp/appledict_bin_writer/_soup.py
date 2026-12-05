#
# Copyright © 2016-2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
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
"""BeautifulSoup loading and setup for the AppleDict binary writer."""

from __future__ import annotations

from typing import Any

from pyglossary.core import log, pip

__all__ = ["BeautifulSoup", "setup_beautifulsoup"]

BeautifulSoup: Any = None


def _load_beautifulsoup() -> None:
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


def setup_beautifulsoup(clean_html: bool) -> None:
	global BeautifulSoup
	if not clean_html:
		BeautifulSoup = None
		return
	if BeautifulSoup is None:
		_load_beautifulsoup()
	if BeautifulSoup is None:
		log.warning(
			"clean_html option passed but BeautifulSoup not found. "
			"to fix this run "
			f"`{pip} install lxml beautifulsoup4 html5lib`",
		)
