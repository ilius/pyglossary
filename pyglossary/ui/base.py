# mypy: ignore-errors
#
# Copyright © 2025 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
# This file is part of PyGlossary project, https://github.com/ilius/pyglossary
#
# This program is a free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3, or (at your option)
# any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program. Or on Debian systems, from /usr/share/common-licenses/GPL
# If not, see <http://www.gnu.org/licenses/gpl.txt>.

"""
Base class and shared resources for PyGlossary UI backends.

``UIBase`` loads user configuration from TOML, exposes about/license text
helpers, and defines common hooks used by GTK, Qt, Tk, wx, Slint, web, and
command-line interfaces.
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
import re
from os.path import exists, isfile, join
from typing import Any

from pyglossary.core import (
	appResDir,
	confFile,
	dataDir,
	rootConfFile,
)

from .config import configDefDict

__all__ = [
	"UIBase",
	"aboutText",
	"authors",
	"fread",
	"isFlatpak",
	"licenseText",
	"logo",
]


def fread(path: str) -> str:
	with open(path, encoding="utf-8") as fp:
		return fp.read()


log = logging.getLogger("pyglossary")
isFlatpak = exists("/.flatpak-info") or os.getenv(
	"PYGLOSSARY_FLATPAK",
	"",
).lower() in ("1", "true", "yes")
logo = join(appResDir, "pyglossary.png")
aboutText = fread(join(dataDir, "about"))
licenseText = fread(join(dataDir, "_license-dialog"))
authors = fread(join(dataDir, "AUTHORS")).split("\n")

summary = (
	"A tool for converting dictionary files aka glossaries with"
	" various formats for different dictionary applications"
)

_bareKeyRe = re.compile(r"^[A-Za-z0-9_-]+$")


def _flattenConfig(
	data: dict[str, Any],
	prefix: str = "",
) -> dict[str, Any]:
	flat: dict[str, Any] = {}
	for key, value in data.items():
		fullKey = f"{prefix}.{key}" if prefix else key
		if isinstance(value, dict):
			flat.update(_flattenConfig(value, fullKey))
		else:
			flat[fullKey] = value
	return flat


def _tomlKey(key: str) -> str:
	if _bareKeyRe.match(key):
		return key
	return json.dumps(key)


def _tomlValue(value: Any) -> str:
	if isinstance(value, bool):
		return "true" if value else "false"
	if isinstance(value, int):
		return str(value)
	if isinstance(value, str):
		return json.dumps(value, ensure_ascii=False)
	raise TypeError(f"invalid config value type: {value!r}")


def _configTomlLines(config: dict[str, Any]) -> list[str]:
	rootLines: list[str] = []
	tables: dict[tuple[str, ...], list[str]] = {}
	for key, value in config.items():
		parts = key.split(".")
		line = f"{_tomlKey(parts[-1])} = {_tomlValue(value)}"
		if len(parts) == 1:
			rootLines.append(line)
		else:
			tables.setdefault(tuple(parts[:-1]), []).append(line)

	lines = list(rootLines)
	for table in sorted(tables):
		if lines:
			lines.append("")
		lines.append("[" + ".".join(map(_tomlKey, table)) + "]")
		lines.extend(tables[table])
	return lines


class UIBase:
	"""UI Base."""

	conflictingParams = [
		("sqlite", "direct"),
		("remove_html", "remove_html_all"),
	]

	def __init__(self, **_kwargs: Any) -> None:
		self.config = {}

	def progressInit(self, title: str) -> None:
		pass

	def progress(self, ratio: float, text: str = "") -> None:
		pass

	def progressEnd(self) -> None:
		self.progress(1.0)

	def loadConfig(
		self,
		user: bool = True,
		**options: Any,
	) -> None:
		import tomllib

		with open(rootConfFile, mode="rb") as file:
			data = _flattenConfig(tomllib.load(file))
		if user and isfile(confFile):
			try:
				with open(confFile, mode="rb") as file_:
					userData = _flattenConfig(tomllib.load(file_))
			except Exception:
				log.exception(
					f"error while loading user config file {confFile!r}",
				)
			else:
				data.update(userData)

		for key in configDefDict:
			try:
				self.config[key] = data.pop(key)
			except KeyError:  # noqa: PERF203
				pass
		for key in data:
			log.warning(
				f"unknown config key {key!r}, you may edit {confFile}"
				" file and remove this key",
			)

		for key, value in options.items():
			if key in configDefDict:
				self.config[key] = value

		log.setTimeEnable(self.config["log_time"])

		log.debug(f"loaded config: {self.config}")

	def saveConfig(self) -> None:
		config = {}
		for key, option in configDefDict.items():
			if key not in self.config:
				log.warning(f"saveConfig: missing key {key!r}")
				continue
			value = self.config[key]
			if not option.validate(value):
				log.error(f"saveConfig: invalid {key}={value!r}")
				continue
			config[key] = value
		lines = _configTomlLines(config)
		pathlib.Path(confFile).write_text("\n".join(lines) + "\n", encoding="utf-8")
		log.info(f"saved {confFile!r}")
