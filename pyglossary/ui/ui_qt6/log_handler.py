# mypy: ignore-errors
#
# Copyright © 2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)

"""
Logging handler that forwards records to the Qt 6 log view.

Formats PyGlossary log records and appends them to the Qt text widget used as a
conversion console.
"""

from __future__ import annotations

import html
import logging
import traceback
from typing import TYPE_CHECKING

from pyglossary.ui.console_colors import console_colors, is_light_background

if TYPE_CHECKING:
	from .qt_imports import QPlainTextEdit

__all__ = ["QtLogHandler"]


def _has_light_background(text_widget: QPlainTextEdit) -> bool:
	try:
		color = text_widget.palette().base().color()
	except Exception:
		return False
	return is_light_background(color.red(), color.green(), color.blue())


class QtLogHandler(logging.Handler):
	"""Qt Log Handler."""

	def __init__(
		self,
		text_widget: QPlainTextEdit,
		light_bg: bool | None = None,
	) -> None:
		super().__init__()
		self._tw = text_widget
		if light_bg is None:
			light_bg = _has_light_background(text_widget)
		self._colors = console_colors(light_bg)
		self._default_color = "#000000" if light_bg else "#ffffff"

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
		escaped = html.escape(msg.rstrip("\n")).replace("\n", "<br/>")
		self._tw.appendHtml(f'<span style="color:{color}">{escaped}</span>')
