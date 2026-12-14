# mypy: ignore-errors
#
# Copyright © 2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
#
# This program is a free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3, or (at your option)
# any later version.
#
# You can get a copy of GNU General Public License along this program
# But you can always get it from http://www.gnu.org/licenses/gpl.txt
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
"""
Shared Tkinter UI helper functions.

Dialog wrappers, image loading, and layout utilities used across the Tk
backend modules.
"""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any

from pyglossary.ui.base import logo

if TYPE_CHECKING:
	from collections.abc import Callable

__all__ = [
	"apply_theme",
	"centerWindow",
	"decodeGeometry",
	"encodeGeometry",
	"encodeLocation",
	"newButton",
	"newLabelWithImage",
	"newReadOnlyText",
	"set_window_icon",
	"showConfirmation",
]

log = logging.getLogger("pyglossary")


def apply_theme(style: ttk.Style, theme_name: str) -> str | None:
	"""Apply a ttk theme by name, warning on unknown names."""
	theme_name = theme_name.strip()
	if not theme_name:
		return None
	try:
		style.theme_use(theme_name)
	except tk.TclError:
		log.warning(
			"unknown Tk theme %r; available: %s",
			theme_name,
			", ".join(style.theme_names()),
		)
		return None
	return theme_name


def getThemeColors(style: ttk.Style) -> dict[str, str]:
	"""Return frame, content and selection colors for the active ttk theme."""

	def lookup(styleName: str, option: str, state: list[str] | None = None) -> str:
		return style.lookup(styleName, option, state) or ""

	frameBackground = lookup("TFrame", "background") or lookup(".", "background")
	frameForeground = lookup("TLabel", "foreground") or lookup(".", "foreground")
	contentBackground = lookup("Treeview", "background") or frameBackground
	contentForeground = lookup("Treeview", "foreground") or frameForeground
	return {
		"frameBackground": frameBackground,
		"frameForeground": frameForeground,
		"contentBackground": contentBackground,
		"contentForeground": contentForeground,
		"selectBackground": (
			lookup("Treeview", "background", ["selected"]) or contentBackground
		),
		"selectForeground": (
			lookup("Treeview", "foreground", ["selected"]) or contentForeground
		),
	}


def set_window_icon(window: tk.Toplevel) -> None:
	window.iconphoto(
		True,
		tk.PhotoImage(file=logo),
	)


def newButton(
	master: tk.Widget,
	text: str,
	command: Callable,
	**kwargs: Any,
) -> ttk.Button:
	button = ttk.Button(
		master,
		text=text,
		command=command,
		**kwargs,
	)

	def onEnter(_event: tk.Event) -> None:
		button.invoke()

	button.bind("<Return>", onEnter)
	button.bind("<KP_Enter>", onEnter)
	return button


def showConfirmation(
	msg: str,
	parent: tk.Misc | None = None,
	title: str = "",
) -> bool:
	win = tk.Toplevel(parent)
	win.title(title or "Confirm")
	win.transient(parent)
	win.resizable(False, False)

	frame = ttk.Frame(win, padding=10)
	frame.pack(fill="both", expand=True)
	ttk.Label(frame, text=msg).pack(anchor="w")

	result = False

	def close(confirmed: bool) -> None:
		nonlocal result
		result = confirmed
		win.destroy()

	buttons = ttk.Frame(frame)
	buttons.pack(fill="x", pady=(10, 0))
	ttk.Button(
		buttons,
		text="Overwrite",
		command=lambda: close(True),
	).pack(side="right")
	ttk.Button(
		buttons,
		text="Cancel",
		command=lambda: close(False),
	).pack(side="right", padx=(0, 5))

	win.protocol("WM_DELETE_WINDOW", lambda: close(False))
	win.grab_set()
	win.wait_window()
	return result


def newLabelWithImage(parent: tk.Widget, file: str = "") -> ttk.Label:
	image = tk.PhotoImage(file=file)
	label = ttk.Label(parent, image=image)
	# keep a reference:
	label.image = image
	return label


def newReadOnlyText(
	parent: tk.Widget,
	text: str = "",
	borderwidth: int = 10,
	font: tuple[str, int, str] = ("DejaVu Sans", 11, ""),
) -> tk.Text:
	height = len(text.strip().split("\n"))
	widget = tk.Text(
		parent,
		height=height,
		borderwidth=borderwidth,
		font=font,
	)
	widget.insert(1.0, text)
	widget.pack()
	style = ttk.Style(parent)

	def applyTheme(_event: tk.Event | None = None) -> None:
		colors = getThemeColors(style)
		widget.configure(
			background=colors["contentBackground"],
			foreground=colors["contentForeground"],
			selectbackground=colors["selectBackground"],
			selectforeground=colors["selectForeground"],
			insertbackground=colors["contentForeground"],
			highlightbackground=colors["contentBackground"],
		)

	applyTheme()
	# ttk widgets receive this event when the configured theme is applied
	parent.bind("<<ThemeChanged>>", applyTheme, add="+")

	# widget.bind("<Key>", lambda e: break)
	widget.configure(state=tk.DISABLED)

	return widget


def decodeGeometry(gs: str) -> tuple[int, int, int, int]:
	"""
	Example for gs: "253x252+30+684"
	returns (x, y, w, h).
	"""
	p = gs.split("+")
	w, h = p[0].split("x")
	return (int(p[1]), int(p[2]), int(w), int(h))


def encodeGeometry(x: int, y: int, w: int, h: int) -> str:
	return f"{w}x{h}+{x}+{y}"


def encodeLocation(x: int, y: int) -> str:
	return f"+{x}+{y}"


def centerWindow(win: tk.Tk) -> None:
	"""
	Centers a tkinter window
	:param win: the root or Toplevel window to center.
	"""
	win.update_idletasks()
	# A withdrawn (not yet mapped) window reports 1x1 for winfo_width/height,
	# so fall back to the requested size before centering and showing it.
	width = win.winfo_width()
	if width <= 1:
		width = win.winfo_reqwidth()
	frm_width = win.winfo_rootx() - win.winfo_x()
	win_width = width + 2 * frm_width
	height = win.winfo_height()
	if height <= 1:
		height = win.winfo_reqheight()
	titlebar_height = win.winfo_rooty() - win.winfo_y()
	win_height = height + titlebar_height + frm_width
	x = win.winfo_screenwidth() // 2 - win_width // 2
	y = win.winfo_screenheight() // 2 - win_height // 2
	win.geometry(encodeGeometry(x, y, width, height))
	win.deiconify()
