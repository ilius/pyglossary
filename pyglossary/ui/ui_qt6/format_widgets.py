# mypy: ignore-errors
#
# Copyright © 2026 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)

"""
Qt 6 per-plugin format option widgets.

Qt widgets for each ``Option`` subtype shown when a read/write format is
selected in the Qt 6 main window.
"""

from __future__ import annotations

import ast
import logging
from typing import TYPE_CHECKING, Any, Protocol

from pyglossary.glossary_v2 import Glossary
from pyglossary.option import IntOption
from pyglossary.utils.text_utils import escapeNTB, unescapeNTB

from .constants import PLUGIN_BY_DESC
from .qt_imports import (
	QAbstractItemView,
	QApplication,
	QCheckBox,
	QComboBox,
	QDialog,
	QDialogButtonBox,
	QHBoxLayout,
	QLabel,
	QLineEdit,
	QListWidget,
	QScrollArea,
	QSize,
	QSpinBox,
	QVBoxLayout,
	QWidget,
)

if TYPE_CHECKING:
	from pyglossary.logger import Logger
	from pyglossary.option import Option

__all__ = [
	"FormatOptionsQtDialog",
	"format_pick_dialog",
]


log: Logger = logging.getLogger("pyglossary")


def _comment_label(text: str) -> QLabel:
	label = QLabel(text)
	label.setWordWrap(True)
	label.setIndent(24)
	font = label.font()
	size = font.pointSizeF()
	if size > 2:
		font.setPointSizeF(size - 2)
	label.setFont(font)
	return label


class OptionQtType(Protocol):
	"""Option Qt Type."""

	def __init__(self, opt: Option, parent: QWidget) -> None: ...

	@property
	def value(self) -> Any: ...

	@value.setter
	def value(self, x: Any) -> None: ...

	@property
	def widget(self) -> QWidget: ...


class BoolOptionQt:
	"""Bool Option Qt."""

	def __init__(
		self,
		opt: Option,
		parent: QWidget,
	) -> None:
		self._widget = QWidget(parent)
		lay = QVBoxLayout(self._widget)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.setSpacing(2)
		self._box = QCheckBox(opt.displayName)
		lay.addWidget(self._box)
		lay.addWidget(_comment_label(opt.comment))

	@property
	def value(self) -> Any:
		return self._box.isChecked()

	@value.setter
	def value(self, x: Any) -> None:
		self._box.setChecked(bool(x))

	@property
	def widget(self) -> QWidget:
		return self._widget


class IntOptionQt:
	"""Int Option Qt."""

	def __init__(
		self,
		opt: Option,
		parent: QWidget,
	) -> None:
		assert isinstance(opt, IntOption)
		w = QWidget(parent)
		lay = QVBoxLayout(w)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.setSpacing(2)
		row = QHBoxLayout()
		minim = opt.minim if opt.minim is not None else 0
		maxim = opt.maxim if opt.maxim is not None else 1_000_000_000
		row.addWidget(QLabel(f"{opt.displayName}: "))
		self._spin = QSpinBox()
		self._spin.setRange(int(minim), int(maxim))
		self._spin.setSingleStep(opt.step)
		row.addWidget(self._spin)
		row.addStretch(1)
		lay.addLayout(row)
		lay.addWidget(_comment_label(opt.comment))
		self._widget = w

	@property
	def value(self) -> Any:
		return self._spin.value()

	@value.setter
	def value(self, x: Any) -> None:
		self._spin.setValue(int(x))

	@property
	def widget(self) -> QWidget:
		return self._widget


class StrOptionQt:
	"""Str Option Qt."""

	def __init__(
		self,
		opt: Option,
		parent: QWidget,
	) -> None:
		self._opt = opt
		self._widget = QWidget(parent)
		lay = QVBoxLayout(self._widget)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.setSpacing(2)
		row = QHBoxLayout()
		row.addWidget(QLabel(f"{opt.displayName}: "))
		if opt.values:
			combo = QComboBox()
			combo.setEditable(True)
			combo.addItems(list(opt.values))
			self._edit = combo
		else:
			self._edit = QLineEdit()
		row.addWidget(self._edit, stretch=1)
		lay.addLayout(row)
		lay.addWidget(_comment_label(opt.comment))

	def _text(self) -> str:
		if isinstance(self._edit, QComboBox):
			return self._edit.currentText()
		return self._edit.text()

	@property
	def value(self) -> Any:
		return self._opt.evaluate(self._text())[0]

	@value.setter
	def value(self, x: Any) -> None:
		s = str(x)
		if isinstance(self._edit, QComboBox):
			self._edit.setCurrentText(s)
		else:
			self._edit.setText(s)

	@property
	def widget(self) -> QWidget:
		return self._widget


class FileSizeOptionQt(StrOptionQt):
	"""File Size Option Qt."""


class HtmlColorOptionQt(StrOptionQt):
	"""Html Color Option Qt."""


class MultiLineStrOptionQt:
	"""Multi Line Str Option Qt."""

	def __init__(
		self,
		opt: Option,
		parent: QWidget,
	) -> None:
		self._widget = QWidget(parent)
		lay = QVBoxLayout(self._widget)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.setSpacing(2)
		row = QHBoxLayout()
		row.addWidget(QLabel(f"{opt.displayName}: "))
		self._edit = QLineEdit()
		row.addWidget(self._edit, stretch=1)
		lay.addLayout(row)
		lay.addWidget(_comment_label(f"{opt.comment} (escaped \\n\\t)"))

	@property
	def value(self) -> Any:
		return unescapeNTB(self._edit.text())

	@value.setter
	def value(self, x: Any) -> None:
		self._edit.setText(escapeNTB(str(x)))

	@property
	def widget(self) -> QWidget:
		return self._widget


class NewlineOptionQt(MultiLineStrOptionQt):
	"""Newline Option Qt."""


class LiteralEvalOptionQt:
	"""Literal Eval Option Qt."""

	typeHint = ""

	def __init__(
		self,
		opt: Option,
		parent: QWidget,
	) -> None:
		self._widget = QWidget(parent)
		lay = QVBoxLayout(self._widget)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.setSpacing(2)
		row = QHBoxLayout()
		row.addWidget(QLabel(f"{opt.displayName}: "))
		self._edit = QLineEdit()
		row.addWidget(self._edit, stretch=1)
		lay.addLayout(row)
		comment = opt.comment
		if self.typeHint:
			comment = f"{comment} ({self.typeHint})"
		lay.addWidget(_comment_label(comment))

	@property
	def value(self) -> Any:
		return ast.literal_eval(self._edit.text())

	@value.setter
	def value(self, x: Any) -> None:
		self._edit.setText(repr(x))

	@property
	def widget(self) -> QWidget:
		return self._widget


class ListOptionQt(LiteralEvalOptionQt):
	"""List Option Qt."""

	typeHint = "Python list"


class DictOptionQt(LiteralEvalOptionQt):
	"""Dict Option Qt."""

	typeHint = "Python dict"


_OPTION_QT_MAP: dict[str, type] = {
	"BoolOption": BoolOptionQt,
	"IntOption": IntOptionQt,
	"StrOption": StrOptionQt,
	"EncodingOption": StrOptionQt,
	"FileSizeOption": FileSizeOptionQt,
	"UnicodeErrorsOption": StrOptionQt,
	"HtmlColorOption": HtmlColorOptionQt,
	"NewlineOption": NewlineOptionQt,
	"ListOption": ListOptionQt,
	"DictOption": DictOptionQt,
}


def format_pick_dialog(
	parent: QWidget,
	title: str,
	items: list[str],
	current: str,
) -> str:
	d = QDialog(parent)
	d.setWindowTitle(title)
	lay = QVBoxLayout(d)
	search = QLineEdit()
	search.setPlaceholderText("Search…")
	listw = QListWidget()
	listw.addItems(items)
	listw.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
	listw.itemDoubleClicked.connect(d.accept)

	def filter_items(text: str) -> None:
		t = text.lower().strip()
		for i in range(listw.count()):
			it = listw.item(i)
			s = it.text().lower()
			it.setHidden(bool(t and t not in s and not s.startswith(t)))

	search.textChanged.connect(filter_items)

	if current and current in items:
		idx = items.index(current)
		listw.setCurrentRow(idx)
		listw.scrollToItem(listw.item(idx))

	lay.addWidget(QLabel(title))
	lay.addWidget(search)
	lay.addWidget(listw)

	buttons = QDialogButtonBox(
		QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
	)
	buttons.accepted.connect(d.accept)
	buttons.rejected.connect(d.reject)
	lay.addWidget(buttons)
	search.setFocus()

	if d.exec() == QDialog.DialogCode.Accepted and listw.currentItem():
		return listw.currentItem().text()
	return current


class FormatOptionsQtDialog(QDialog):
	"""Format Options Qt Dialog."""

	kind_formats_options = {
		"Read": Glossary.formatsReadOptions,
		"Write": Glossary.formatsWriteOptions,
	}

	def __init__(
		self,
		format_desc: str,
		kind: str,
		values: dict[str, Any],
		parent: QWidget | None,
	) -> None:
		super().__init__(parent)
		format_name = PLUGIN_BY_DESC[format_desc].name
		self._values_ref = values
		self.format = format_name
		self.kind = kind
		self._widgets: dict[str, OptionQtType] = {}
		self.setWindowTitle(f"{format_desc} {kind} Options")
		self.resize(560, 360)

		scroll = QScrollArea()
		scroll.setWidgetResizable(True)
		holder = QWidget()
		v = QVBoxLayout(holder)
		self.options_map = self.kind_formats_options[kind][format_name]
		options_prop = Glossary.plugins[format_name].optionsProp
		for opt_name, default in self.options_map.items():
			prop = options_prop[opt_name]
			wclass = _OPTION_QT_MAP.get(prop.__class__.__name__)
			if not wclass:
				log.warning(f"No Qt widget class for option class {prop.__class__}")
				continue
			w = wclass(prop, holder)  # type: ignore[arg-type]
			try:
				w.value = values.get(opt_name, default)
			except (TypeError, ValueError):
				w.value = default
			v.addWidget(w.widget)
			self._widgets[opt_name] = w
		v.addStretch()

		widget = QWidget()
		w_layout = QVBoxLayout(widget)
		w_layout.addWidget(scroll)
		scroll.setWidget(holder)
		buttons = QDialogButtonBox(
			QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
		)
		buttons.accepted.connect(self._ok)
		buttons.rejected.connect(self.reject)
		w_layout.addWidget(buttons)
		outer = QVBoxLayout(self)
		outer.addWidget(widget)

		self._fit_to_options(holder.sizeHint(), holder, scroll)

	def _fit_to_options(
		self,
		content_size: QSize,
		holder: QWidget,
		scroll: QScrollArea,
	) -> None:
		screen = self.screen() or QApplication.primaryScreen()
		area = screen.availableGeometry()
		max_width = max(area.width() - 100, 320)
		max_height = max(area.height() - 100, 240)
		width = min(max(560, content_size.width() + 40), max_width)

		outer_lay = self.layout()
		inner_lay = scroll.parentWidget().layout()
		outer_m = outer_lay.contentsMargins()
		inner_m = inner_lay.contentsMargins()
		frame = scroll.frameWidth()
		viewport_w = max(
			width
			- outer_m.left()
			- outer_m.right()
			- inner_m.left()
			- inner_m.right()
			- 2 * frame,
			1,
		)
		if holder.hasHeightForWidth():
			content_h = holder.heightForWidth(viewport_w)
		else:
			content_h = holder.sizeHint().height()
		buttons = self.findChild(QDialogButtonBox)
		buttons_h = buttons.sizeHint().height() if buttons else 0
		chrome_h = (
			outer_m.top()
			+ outer_m.bottom()
			+ inner_m.top()
			+ inner_m.bottom()
			+ 2 * frame
			+ inner_lay.spacing()
			+ buttons_h
		)
		height = min(max(360, content_h + chrome_h + 2), max_height)
		self.resize(width, height)

	def _ok(self) -> None:
		for opt_name, widget in self._widgets.items():
			self._values_ref[opt_name] = widget.value
		self.accept()
