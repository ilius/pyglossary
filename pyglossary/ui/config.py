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
Default UI configuration schema and option metadata.

``configDefDict`` describes user-editable settings (paths, window geometry,
logging) consumed by ``UIBase`` and serialized to TOML config files.
"""

from __future__ import annotations

from pyglossary.entry_filters import EntryFilter, entryFiltersRules
from pyglossary.option import (
	BoolOption,
	IntOption,
	Option,
	StrOption,
)

__all__ = ["configDefDict"]

_entryFilterConfigDict = {
	configParam: (filterClass, default)
	for configParam, default, filterClass in entryFiltersRules
	if configParam
}


def getEntryFilterOption(name: str) -> Option:
	filterClass: type[EntryFilter]
	filterClass, default = _entryFilterConfigDict[name]
	optClass: type[Option]
	if isinstance(default, bool):
		optClass = BoolOption
	elif isinstance(default, str):
		optClass = StrOption
	else:
		raise TypeError(f"{default = }")
	return optClass(
		hasFlag=True,
		comment=filterClass.desc,
		falseComment=filterClass.falseComment,
	)


configDefDict: dict[str, Option] = {
	"log_time": BoolOption(
		hasFlag=True,
		comment="Show date and time in logs",
		falseComment="Do not show date and time in logs",
	),
	"cleanup": BoolOption(
		hasFlag=True,
		comment="Cleanup cache or temporary files after conversion",
		falseComment=("Do not cleanup cache or temporary files after conversion",),
	),
	"auto_sqlite": BoolOption(
		hasFlag=False,
		comment=(
			"Auto-enable --sqlite to limit RAM usage when sorting\n"
			"is needed. Can override with --no-sqlite"
		),
	),
	"resources": getEntryFilterOption("resources"),
	"save_info_json": BoolOption(
		hasFlag=True,
		customFlag="info",
		comment="Save .info file alongside output file(s)",
	),
	"lower": getEntryFilterOption("lower"),
	"utf8_check": getEntryFilterOption("utf8_check"),
	"rtl": getEntryFilterOption("rtl"),
	"remove_html": getEntryFilterOption("remove_html"),
	"remove_html_all": getEntryFilterOption("remove_html_all"),
	"extract_inline_html_images": getEntryFilterOption(
		"extract_inline_html_images",
	),
	"normalize_html": getEntryFilterOption("normalize_html"),
	"prevent_duplicate_terms": getEntryFilterOption("prevent_duplicate_terms"),
	"skip_term_regex": getEntryFilterOption("skip_term_regex"),
	"trim_arabic_diacritics": getEntryFilterOption("trim_arabic_diacritics"),
	"unescape_term_links": getEntryFilterOption("unescape_term_links"),
	"ui.cmd.color.enable.unix": BoolOption(
		hasFlag=False,
		comment="Enable colors in Linux/Unix command line",
	),
	"ui.cmd.color.enable.windows": BoolOption(
		hasFlag=False,
		comment="Enable colors in Windows command line",
	),
	"ui.cmd.color.critical": IntOption(
		hasFlag=False,
		comment="Color code for critical errors in command line",
		minim=0,
		maxim=256,
	),
	"ui.cmd.color.error": IntOption(
		hasFlag=False,
		comment="Color code for errors in command line",
		minim=0,
		maxim=256,
	),
	"ui.cmd.color.warning": IntOption(
		hasFlag=False,
		comment="Color code for warnings in command line",
		minim=0,
		maxim=256,
	),
	# interactive command line interface:
	"ui.cmdi.prompt.indent.str": StrOption(hasFlag=False),
	"ui.cmdi.prompt.indent.color": IntOption(
		hasFlag=False,
		minim=0,
		maxim=256,
	),
	"ui.cmdi.prompt.msg.color": IntOption(
		hasFlag=False,
		minim=0,
		maxim=256,
	),
	"ui.cmdi.msg.color": IntOption(
		hasFlag=False,
		minim=0,
		maxim=256,
	),
	# general GUI options
	"ui.auto_set_format": BoolOption(hasFlag=False),
	"ui.slint.theme": StrOption(
		hasFlag=False,
		values=[
			"",
			"fluent",
			"fluent-light",
			"fluent-dark",
			"material",
			"material-light",
			"material-dark",
			"cupertino",
			"cupertino-light",
			"cupertino-dark",
			"cosmic",
			"cosmic-light",
			"cosmic-dark",
		],
		comment="Slint UI: widget style/theme, empty means system default"
		" (applied on next launch)",
	),
	# Tkinter
	"ui.tk.theme": StrOption(
		hasFlag=False,
		comment=(
			"Tkinter: ttk theme, empty means system default"
			", see https://wiki.tcl-lang.org/page/List+of+ttk+Themes"
		),
	),
	"ui.tk.progressbar.color.fill": StrOption(
		hasFlag=False,
		comment="Tkinter: progressbar fill color",
	),
	"ui.tk.progressbar.color.background": StrOption(
		hasFlag=False,
		comment="Tkinter: progressbar background color",
	),
	"ui.tk.progressbar.color.text": StrOption(
		hasFlag=False,
		comment="Tkinter: progressbar text color",
	),
	"ui.tk.progressbar.font": StrOption(
		hasFlag=False,
		comment='Tkinter: progressbar text font. Example: "Sans", "Sans 15"',
	),
}
