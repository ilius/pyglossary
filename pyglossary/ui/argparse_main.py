"""
Primary CLI argument definitions for PyGlossary.

Registers global flags (input/output paths, formats, sort keys, logging) and
builds a ``ConfigType`` instance from parsed ``argparse`` results.
"""

from __future__ import annotations

import argparse
import os
from typing import TYPE_CHECKING, Any

from .base import UIBase
from .config import configDefDict
from .option_ui import registerConfigOption

if TYPE_CHECKING:
	import logging

	from pyglossary.stubs.config_types import ConfigType

__all__ = ["UIAction", "configFromArgs", "defineFlags", "validateFlags"]


class UIAction(argparse.Action):
	"""Store the selected UI and record every UI flag passed on the command line."""

	def __init__(
		self,
		option_strings: str | list[str],
		dest: str,
		nargs: int | None = None,
		const: Any = None,
		**kwargs: Any,
	) -> None:
		if isinstance(option_strings, str):
			option_strings = [option_strings]
		super().__init__(
			option_strings=option_strings,
			dest=dest,
			nargs=nargs,
			const=const,
			**kwargs,
		)

	def __call__(
		self,
		_parser: argparse.ArgumentParser,
		namespace: argparse.Namespace,
		values: Any,
		option_string: str | None = None,
	) -> None:
		uiFlags = getattr(namespace, "uiFlags", None)
		if uiFlags is None:
			uiFlags = []
			namespace.uiFlags = uiFlags
		option = option_string or self.option_strings[0]
		if self.nargs == 0:
			uiFlags.append(option)
			setattr(namespace, self.dest, self.const)
			return
		uiFlags.append(f"{option}={values}")
		setattr(namespace, self.dest, values)


def defineFlags(parser: argparse.ArgumentParser, config: ConfigType) -> None:
	osType = "windows" if os.sep == "\\" else "unix"
	colorConf = f"ui.cmd.color.enable.{osType}"
	defaultHasColor = config.get(colorConf, True) and not os.getenv("NO_COLOR")
	parser.add_argument(
		"-v",
		"--verbosity",
		action="store",
		dest="verbosity",
		type=int,
		choices=(0, 1, 2, 3, 4, 5),
		required=False,
		default=int(os.getenv("VERBOSITY", "3")),
	)

	parser.add_argument(
		"--version",
		action="store_true",
	)
	parser.add_argument(
		"-h",
		"--help",
		dest="help",
		action="store_true",
	)
	parser.add_argument(
		"-u",
		"--ui",
		dest="ui_type",
		action=UIAction,
		default=os.getenv("PYGLOSSARY_DEFAULT_UI", "auto"),
		choices=(
			"cmd",
			"gtk",
			"gtk3",
			"gtk4",
			"qt",
			"qt6",
			"wx",
			"tk",
			"tk_wizard",
			"web",
			"slint",
			"auto",
			"none",
		),
	)
	parser.add_argument(
		"--cmd",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="cmd",
		default=None,
		help="use command-line user interface",
	)
	parser.add_argument(
		"--gtk",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="gtk",
		default=None,
		help="use Gtk-based user interface",
	)
	parser.add_argument(
		"--gtk3",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="gtk3",
		default=None,
		help="use Gtk3-based user interface",
	)
	parser.add_argument(
		"--gtk4",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="gtk4",
		default=None,
		help="use Gtk4-based user interface",
	)
	parser.add_argument(
		"--qt",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="qt",
		default=None,
		help="use Qt 6 wizard user interface (same as --ui=qt)",
	)
	parser.add_argument(
		"--qt6",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="qt6",
		default=None,
		help="use Qt 6 wizard user interface (same as --ui=qt6)",
	)
	parser.add_argument(
		"--wx",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="wx",
		default=None,
		help="use wxPython wizard user interface (same as --ui=wx)",
	)
	parser.add_argument(
		"--tk",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="tk",
		default=None,
		help="use Tkinter-based user interface",
	)
	parser.add_argument(
		"--tkw",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="tk_wizard",
		default=None,
		help="use Tkinter-based user interface",
	)
	parser.add_argument(
		"--web",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="web",
		default=None,
		help="use web browser interface",
	)
	parser.add_argument(
		"--slint",
		dest="ui_type",
		action=UIAction,
		nargs=0,
		const="slint",
		default=None,
		help="use Slint-based user interface",
	)
	parser.add_argument(
		"--interactive",
		"--inter",
		dest="interactive",
		action="store_true",
		default=None,
		help="switch to interactive command line interface",
	)
	parser.add_argument(
		"--no-interactive",
		"--no-inter",
		dest="no_interactive",
		action="store_true",
		default=None,
		help=(
			"do not automatically switch to interactive command line"
			" interface, for scripts"
		),
	)

	parser.add_argument(
		"-r",
		"--read-options",
		dest="readOptions",
		default="",
	)
	parser.add_argument(
		"-w",
		"--write-options",
		dest="writeOptions",
		default="",
	)

	parser.add_argument(
		"--json-read-options",
		dest="jsonReadOptions",
		default=None,
	)
	parser.add_argument(
		"--json-write-options",
		dest="jsonWriteOptions",
		default=None,
	)

	parser.add_argument(
		"--read-format",
		dest="inputFormat",
	)
	parser.add_argument(
		"--write-format",
		dest="outputFormat",
		action="store",
	)

	parser.add_argument(
		"--direct",
		dest="direct",
		action="store_true",
		default=None,
		help="if possible, convert directly without loading into memory",
	)
	parser.add_argument(
		"--indirect",
		dest="direct",
		action="store_false",
		default=None,
		help=(
			"disable `direct` mode,"
			" load full data into memory or temporary storage before writing"
		),
	)
	parser.add_argument(
		"--sqlite",
		dest="sqlite",
		action="store_true",
		default=None,
		help=(
			"use SQLite as middle storage instead of RAM when sorting,"
			" for very large glossaries"
		),
	)
	parser.add_argument(
		"--no-sqlite",
		dest="sqlite",
		action="store_false",
		default=None,
		help="do not use SQLite mode",
	)

	parser.add_argument(
		"--no-progress-bar",
		dest="progressbar",
		action="store_false",
		default=None,
	)
	parser.add_argument(
		"--no-color",
		dest="noColor",
		action="store_true",
		default=not defaultHasColor,
	)

	parser.add_argument(
		"--sort",
		dest="sort",
		action="store_true",
		default=None,
	)
	parser.add_argument(
		"--no-sort",
		dest="sort",
		action="store_false",
		default=None,
	)
	parser.add_argument(
		"--sort-key",
		action="store",
		dest="sortKeyName",
		default=None,
		help="name of sort key",
	)
	parser.add_argument(
		"--sort-encoding",
		action="store",
		dest="sortEncoding",
		default=None,
		help="encoding of sort (default utf-8)",
	)

	# _______________________________

	# to add new info flags, also update infoOverrideSpec in main.py
	parser.add_argument(
		"--source-lang",
		action="store",
		dest="sourceLang",
		default=None,
		help="source/query language",
	)
	parser.add_argument(
		"--target-lang",
		action="store",
		dest="targetLang",
		default=None,
		help="target/definition language",
	)
	parser.add_argument(
		"--name",
		action="store",
		dest="name",
		default=None,
		help="glossary name/title",
	)
	parser.add_argument(
		"--license",
		action="store",
		dest="license",
		default=None,
		help="glossary license",
	)
	parser.add_argument(
		"--copyright",
		action="store",
		dest="copyright",
		default=None,
		help="glossary's copyright message",
	)

	# _______________________________

	parser.add_argument(
		"--md-to-html",
		dest="markdownToHtml",
		action="store_true",
		default=None,
		help="convert markdown definitions (defiFormat=m) to HTML",
	)

	parser.add_argument(
		"inputFilename",
		action="store",
		default="",
		nargs="?",
	)
	parser.add_argument(
		"outputFilename",
		action="store",
		default="",
		nargs="?",
	)

	# _______________________________

	for key, option in configDefDict.items():
		registerConfigOption(parser, key, option)


def validateFlags(args: argparse.Namespace, log: logging.Logger) -> bool:
	from pyglossary.sort_keys import lookupSortKey, namedSortKeyList

	uiFlags = getattr(args, "uiFlags", None)
	if uiFlags and len(uiFlags) > 1:
		log.critical(f"Conflicting UI flags: {' and '.join(uiFlags)}")
		return False

	for param1, param2 in UIBase.conflictingParams:
		if getattr(args, param1) and getattr(args, param2):
			log.critical(
				"Conflicting flags: "
				f"--{param1.replace('_', '-')} and "
				f"--{param2.replace('_', '-')}",
			)
			return False

	if not args.sort:
		if args.sortKeyName:
			log.critical("Passed --sort-key without --sort")
			return False
		if args.sortEncoding:
			log.critical("Passed --sort-encoding without --sort")
			return False

	if args.sortKeyName and not lookupSortKey(args.sortKeyName):
		valuesStr = ", ".join(sk.name for sk in namedSortKeyList)
		log.critical(
			f"Invalid sortKeyName={args.sortKeyName!r}. Supported values:\n{valuesStr}",
		)
		return False

	if args.markdownToHtml:
		try:
			import mistune  # noqa: F401
		except ModuleNotFoundError:
			log.critical("Run `pip install mistune` to use --md-to-html")
			return False

	return True


def configFromArgs(
	args: argparse.Namespace,
	log: logging.Logger,
) -> dict[str, Any]:
	result: dict[str, Any] = {}
	for key, option in configDefDict.items():
		if not option.hasFlag:
			continue
		value = getattr(args, key, None)
		if value is None:
			continue
		log.debug(f"config: {key} = {value}")
		if not option.validate(value):
			log.error(f"invalid config value: {key} = {value!r}")
			continue
		result[key] = value
	return result
