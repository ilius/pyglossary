# mypy: ignore-errors
#
# Copyright © 2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)

"""
Logging handler that forwards records to the wxWidgets log view.

Appends formatted PyGlossary log lines to the wx text control used as a
conversion console.
"""

from __future__ import annotations

import logging
import traceback

import wx

from pyglossary.ui.console_colors import console_colors, is_light_background

__all__ = ["WxLogHandler"]


def _has_light_background(text_widget: wx.TextCtrl) -> bool:
	try:
		color = text_widget.GetBackgroundColour()
	except Exception:
		return False
	if not color.IsOk():
		color = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
	if not color.IsOk():
		return False
	return is_light_background(color.Red(), color.Green(), color.Blue())


class WxLogHandler(logging.Handler):
	"""Wx Log Handler."""

	def __init__(
		self,
		text_widget: wx.TextCtrl,
		light_bg: bool | None = None,
	) -> None:
		super().__init__()
		self._tw = text_widget
		if light_bg is None:
			light_bg = _has_light_background(text_widget)
		self._colors = {
			level: wx.Colour(color) for level, color in console_colors(light_bg).items()
		}
		self._default_color = wx.Colour(0, 0, 0) if light_bg else wx.Colour(255, 255, 255)

	def emit(self, record: logging.LogRecord) -> None:
		msg = ""
		if record.getMessage():
			msg = self.format(record)
		if record.exc_info:
			type_, value, tback = record.exc_info
			tback_text = "".join(traceback.format_exception(type_, value, tback))
			msg = msg + "\n" + tback_text if msg else tback_text
		if not msg:
			return
		color = self._colors.get(record.levelname, self._default_color)
		self._tw.SetDefaultStyle(wx.TextAttr(color))
		self._tw.AppendText(msg.rstrip("\n") + "\n")
