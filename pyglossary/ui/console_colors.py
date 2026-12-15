# mypy: ignore-errors
#
# Copyright © 2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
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
Pick foreground colors for the GUI conversion consoles.

The Qt and wx backends share this helper so log text stays readable on both
dark and light desktop themes.
"""

from __future__ import annotations

from typing import Final

from pyglossary.ui.terminal_theme import relative_luminance_srgb

__all__ = [
	"console_colors",
	"is_light_background",
]

_LIGHT_BG_LUM_THRESHOLD: Final = 0.52

_DARK_CONSOLE_COLORS: Final = {
	"CRITICAL": "#ff6666",
	"ERROR": "#ff6666",
	"WARNING": "#ffee66",
	"INFO": "#66cc66",
	"DEBUG": "#cccccc",
	"TRACE": "#cccccc",
}

_LIGHT_CONSOLE_COLORS: Final = {
	"CRITICAL": "#cc0000",
	"ERROR": "#cc0000",
	"WARNING": "#b35c00",
	"INFO": "#000000",
	"DEBUG": "#000000",
	"TRACE": "#000000",
}


def is_light_background(r: int, g: int, b: int) -> bool:
	"""Return True if the 8-bit sRGB background color is light."""
	return relative_luminance_srgb(r, g, b) >= _LIGHT_BG_LUM_THRESHOLD


def console_colors(light_bg: bool) -> dict[str, str]:
	"""Return console log colors for a dark or light background."""
	colors = _LIGHT_CONSOLE_COLORS if light_bg else _DARK_CONSOLE_COLORS
	return dict(colors)
