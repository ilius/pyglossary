# mypy: ignore-errors
#
# Copyright © 2025 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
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
GTK 4 main application window for PyGlossary.

Hosts file selection, format pickers, conversion actions, and embeds
``format_widgets`` option panels. Entry point for the GTK 4 UI backend.
"""

from __future__ import annotations

import logging
from os.path import basename, isfile, join, splitext
from typing import TYPE_CHECKING, Any

from gi.repository import Gdk as gdk
from gi.repository import Gio as gio
from gi.repository import Gtk as gtk
from gi.repository import Pango as pango

from pyglossary.core import homePage
from pyglossary.glossary_v2 import ConvertArgs, Error, Glossary
from pyglossary.ui.base import (
	aboutText,
	authors,
	isFlatpak,
	licenseText,
	logo,
)
from pyglossary.ui.ui_gtk4.general_options import GeneralOptionsDialog
from pyglossary.ui.ui_gtk4.info import PreConvertInfoDialog
from pyglossary.ui.version import getAboutHeader
from pyglossary.utils.os_utils import abspath2
from pyglossary.utils.text_utils import urlToPath

from .about import AboutWidget
from .console import ConvertConsole
from .file_widgets import InputFileBox, OutputFileBox
from .format_widgets import FormatOptionsDialog, InputFormatBox, OutputFormatBox
from .resize_button import ResizeButton
from .utils import (
	Dialog,
	HBox,
	VBox,
	getWorkAreaSize,
	gtk_event_iteration_loop,
	hasLightTheme,
	pack,
	showConfirmation,
)

if TYPE_CHECKING:
	from collections.abc import Callable

	from pyglossary.stubs.config_types import ConfigType
	from pyglossary.stubs.ui_types import UIType

__all__ = ["MainWindow"]


log = logging.getLogger("pyglossary")

_ = str  # later replace with translator function


# GTK 4 has removed the GtkContainer::border-width property
# (together with the rest of GtkContainer).
# Use other means to influence the spacing of your containers,
# such as the CSS margin and padding properties on child widgets,
# or the CSS border-spacing property on containers.


class ConvertStatusBox(gtk.Box):
	"""Convert Status Box."""

	def __init__(
		self,
		clearClicked: Callable,
	) -> None:
		gtk.Box.__init__(self, orientation=gtk.Orientation.HORIZONTAL, spacing=5)
		self.set_margin_top(0)
		self.set_margin_bottom(0)
		self.statusNewId = 0
		# https://gitlab.gnome.org/GNOME/gtk/-/issues/4205
		fontSize = getFontSizePixels(self)
		clearButton = gtk.Button(
			label=_("Clear"),
			# icon_name="gtk-clear",
		)
		clearButton.set_size_request(0, int(fontSize * 1.5))
		clearButton.show()
		clearButton.connect("clicked", clearClicked)
		clearButton.set_tooltip_text("Clear Console")
		pack(self, clearButton)
		####
		# pack(hbox, gtk.Label(), 1, 1)
		######
		self.verbosityLabel = gtk.Label(label=_("Verbosity:"))
		pack(self, self.verbosityLabel)
		##
		self.verbosityCombo = combo = gtk.ComboBoxText()
		for level, levelName in enumerate(log.levelNamesCap):
			combo.append_text(f"{level} - {_(levelName)}")
		combo.set_active(log.getVerbosity())
		combo.connect("changed", self.verbosityComboChanged)
		pack(self, combo)
		####
		# pack(hbox, gtk.Label(), 1, 1)
		####
		self.statusBar = gtk.Statusbar()
		pack(self, self.statusBar, 1, 1)

	def status(self, msg: str) -> None:
		self.statusBar.push(self.statusNewId % 4294967295, msg)
		self.statusNewId += 1

	def verbosityComboChanged(self, _widget: gtk.Widget | None = None) -> None:
		verbosity = self.verbosityCombo.get_active()
		# or int(self.verbosityCombo.get_active_text())
		log.setVerbosity(verbosity)


def getFontSizePixels(widget: gtk.Widget) -> int:
	# Get default font description
	pango_ctx = widget.get_pango_context()
	font_desc = pango_ctx.get_font_description()

	# Pango font size is in Pango units (1/1024 of a point)
	font_size_points = font_desc.get_size() / pango.SCALE

	# Get DPI from monitor (fallback = 96.0)
	display = widget.get_display()
	monitor = None
	try:
		monitor = display.get_primary_monitor()
	except AttributeError:
		monitors = display.get_monitors()
		if monitors and len(monitors) > 0:
			monitor = monitors[0]
	scale = monitor.get_scale_factor() if monitor else 1
	dpi = 96.0 * scale  # GTK doesn’t expose real DPI anymore — approximate

	return font_size_points * dpi / 72.0


class MainWindow(gtk.ApplicationWindow):
	# @property
	# def config(self):
	# 	return self.ui.config

	"""Main Window."""

	css = """
check {
	min-width: 1.25em;
	min-height: 1.25em;
}

progressbar, progressbar progress, progressbar trough
{min-height: 0.4em; padding: 0; margin: 0;}

.margin_03 {
	margin-top: 0.5em;
	margin-right: 0.5em;
	margin-bottom: 0.5em;
	margin-left: 0.5em;
}

.margin_05 {
	margin-top: 0.5em;
	margin-right: 0.5em;
	margin-bottom: 0.5em;
	margin-left: 0.5em;
}

.margin_10 {
	margin-top: 1em;
	margin-right: 1em;
	margin-bottom: 1em;
	margin-left: 1em;
}
	"""

	def status(self, msg: str) -> None:
		self.statusBox.status(msg)

	def __init__(
		self,
		ui: UIType,
		app: gtk.Application,
		progressBar: gtk.ProgressBar | None,
		**kwargs: Any,
	) -> None:
		self.app = app
		self.ui = ui
		#####
		gtk.ApplicationWindow.__init__(self, application=app, **kwargs)
		#####
		self.lightTheme = hasLightTheme(self)
		# this may not be needed in most themes,
		# but just to be sure the colors are not messed up
		if self.lightTheme:
			self.css += "textview.console text {background-color: rgb(255, 255, 255);}"
		else:
			self.css += "textview.console text {background-color: rgb(0, 0, 0);}"
		#####
		self.set_title("PyGlossary (Gtk4)")
		self.progressBar = progressBar
		#####
		self.vbox = VBox()
		self.set_child(self.vbox)
		#####
		screenWidth, screenHeight = getWorkAreaSize(self)
		winSize = min(800, screenWidth - 50, screenHeight - 50)
		self.set_default_size(winSize, winSize)
		#####
		ckey = gtk.EventControllerKey()
		ckey.connect("key-pressed", self.onKeyPress)
		self.add_controller(ckey)
		####
		self.connect("close-request", self.onCloseRequest)
		####
		self.readOptions = {}
		self.writeOptions = {}
		self.infoOverride: dict[str, str] = {}
		self.generalOptionsdialog: Dialog | None = None
		self.outputFolder = ""
		self._settingOutputEntry = False
		####
		self.pages = []
		self.convertOptions = {}
		#####
		self.styleProvider = gtk.CssProvider()
		gtk.StyleContext.add_provider_for_display(
			gdk.Display.get_default(),
			self.styleProvider,
			gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
		)
		self.styleProvider.load_from_data(self.css)
		#####
		self.assert_quit = False  # FIXME: not used
		# ____________________ Tab 1 - Convert ____________________ #
		labelSizeGroup = gtk.SizeGroup(mode=gtk.SizeGroupMode.HORIZONTAL)
		buttonSizeGroup = gtk.SizeGroup(mode=gtk.SizeGroupMode.HORIZONTAL)
		self.inOutBoxes: list[gtk.Box] = []
		####
		page = VBox(spacing=5)
		page.label = _("Convert")
		page.icon = ""  # "*.png"
		self.pages.append(page)
		######
		self.inputFileBox = InputFileBox(
			entryChanged=self.inputFileEntryChanged,
			labelSizeGroup=labelSizeGroup,
			buttonSizeGroup=buttonSizeGroup,
		)
		self.inOutBoxes.append(self.inputFileBox)
		pack(page, self.inputFileBox)
		###
		self.inputFormatBox = InputFormatBox(
			self.app,
			parent=self,
			labelSizeGroup=labelSizeGroup,
		)
		self.inOutBoxes.append(self.inputFormatBox)
		pack(page, self.inputFormatBox)
		#####
		hbox = HBox()
		hbox.get_style_context().add_class("margin_03")
		pack(page, hbox)
		#####
		self.outputFileBox = OutputFileBox(
			entryChanged=self.outputFileEntryChanged,
			labelSizeGroup=labelSizeGroup,
			buttonSizeGroup=buttonSizeGroup,
			setFilePathFunc=self.setOutputFolder if isFlatpak else None,
			folderOnly=isFlatpak,
		)
		self.inOutBoxes.append(self.outputFileBox)
		pack(page, self.outputFileBox)
		###
		self.outputFormatBox = OutputFormatBox(
			self.app,
			parent=self,
			labelSizeGroup=labelSizeGroup,
			onChange=self.onOutputFormatChange,
		)
		self.inOutBoxes.append(self.outputFormatBox)
		pack(page, self.outputFormatBox)
		#####
		hbox = HBox(spacing=10)
		hbox.get_style_context().add_class("margin_03")
		pack(hbox, gtk.Label(), expand=True)
		##
		action = gio.SimpleAction.new("readOptions", None)
		action.connect("activate", self.readOptionsClicked)
		app.add_action(action)
		##
		action = gio.SimpleAction.new("writeOptions", None)
		action.connect("activate", self.writeOptionsClicked)
		app.add_action(action)
		##
		action = gio.SimpleAction.new("generalOptions", None)
		action.connect("activate", self.generalOptionsClicked)
		app.add_action(action)
		##
		action = gio.SimpleAction.new("infoMetadata", None)
		action.connect("activate", self.infoMetadataClicked)
		app.add_action(action)
		##
		fontSize = getFontSizePixels(self)
		##
		button = gtk.MenuButton(label=" Options")
		button.set_size_request(0, int(fontSize * 1.8))
		menu = gio.Menu()
		menu.append("Read Options", "app.readOptions")
		menu.append("Write Options", "app.writeOptions")
		menu.append("General Options", "app.generalOptions")
		menu.append("Info / Metadata", "app.infoMetadata")
		button.set_menu_model(menu)
		pack(hbox, button)
		##
		button = self.convertButton = gtk.Button()
		button.set_size_request(0, int(fontSize * 1.8))
		button.set_label("    Convert    ")
		button.connect("clicked", self.convertClicked)
		pack(hbox, button)
		##
		self.inOutBoxes.append(hbox)
		pack(page, hbox)
		#####
		bottomBox = VBox(spacing=0)
		self.convertConsole = ConvertConsole(
			self,
			lightTheme=self.lightTheme,
		)
		log.addHandler(self.convertConsole.handler)
		pack(bottomBox, self.convertConsole, expand=True)
		######
		self.progressTitle = ""
		if progressBar:
			pack(bottomBox, progressBar)
		######
		self.statusBox = ConvertStatusBox(
			clearClicked=self.consoleClearButtonClicked,
		)
		pack(bottomBox, self.statusBox)
		self.resizeButton = ResizeButton(self)
		pack(self.statusBox, self.resizeButton)
		pack(page, bottomBox, expand=True)
		# ____________________________________ ____________________ #
		self.pages.append(self.makeAboutWidget())
		pack(self.vbox, self.setupNotebook(self.pages), 1, 1)
		######
		self.vbox.show()
		self.status("Select input file")

	def readOptionsClicked(self, _action: gtk.Action, _param: Any) -> None:
		formatName = self.inputFormatBox.getActive()
		if not formatName:
			log.error("Read Options: input format is not selected")
			return
		if not Glossary.formatsReadOptions[formatName]:
			log.warning(f"Read Options: there is none for {formatName}")
			return
		dialog = FormatOptionsDialog(
			app=self.app,
			formatName=formatName,
			kind="r",
			values=self.readOptions,
			transient_for=self,
		)
		dialog.set_title("Read Options for " + formatName)
		dialog.connect("response", self.readOptionsResponse)
		dialog.present()

	def writeOptionsClicked(self, _action: gtk.Action, _param: Any) -> None:
		formatName = self.outputFormatBox.getActive()
		if not formatName:
			log.error("Write Options: output format is not selected")
			return
		if not Glossary.formatsWriteOptions[formatName]:
			log.warning(f"Write Options: there is none for {formatName}")
			return
		dialog = FormatOptionsDialog(
			app=self.app,
			formatName=formatName,
			kind="w",
			values=self.writeOptions,
			transient_for=self,
		)
		dialog.set_title("Write Options for " + formatName)
		dialog.connect("response", self.writeOptionsResponse)
		dialog.present()

	def readOptionsResponse(
		self,
		dialog: FormatOptionsDialog,
		response_id: gtk.ResponseType,
	) -> None:
		if response_id == gtk.ResponseType.OK:
			self.readOptions = dialog.getOptionsValues()
		dialog.destroy()

	def writeOptionsResponse(
		self,
		dialog: FormatOptionsDialog,
		response_id: gtk.ResponseType,
	) -> None:
		if response_id == gtk.ResponseType.OK:
			self.writeOptions = dialog.getOptionsValues()
		dialog.destroy()

	def generalOptionsClicked(self, _action: gtk.Action, _param: Any) -> None:
		if self.generalOptionsdialog is None:
			self.generalOptionsdialog = GeneralOptionsDialog(self)
		self.generalOptionsdialog.present()

	def infoMetadataClicked(self, _action: gtk.Action, _param: Any) -> None:
		dialog = PreConvertInfoDialog(self, self.infoOverride)
		dialog.present()

	def makeAboutWidget(self) -> gtk.Widget:
		about = AboutWidget(
			logo=logo,
			header=getAboutHeader(
				"GTK",
				f"{gtk.get_major_version()}.{gtk.get_minor_version()}.{gtk.get_micro_version()}",
			),
			# about=summary,
			about=f'{aboutText}\n<a href="{homePage}">{homePage}</a>',
			authors="\n".join(authors),
			license_text=licenseText,
		)
		about.label = _("About")
		about.icon = ""  # "dialog-information-22.png"
		return about

	def setupNotebook(self, pages: list[gtk.Widget]) -> gtk.Notebook:
		notebook = gtk.Notebook()
		####
		for page in pages:
			tabWidget = gtk.Label(label=page.label, use_underline=True)
			# if vbox.icon:
			# 	tabWidget = VBox(spacing=3)
			# 	pack(tabWidget, imageFromFile(vbox.icon))
			# 	pack(tabWidget, label)
			# 	tabWidget.show()
			notebook.append_page(page, tabWidget)
			try:
				notebook.set_tab_reorderable(page, True)
			except AttributeError:
				pass
		return notebook

	def run(  # noqa: PLR0913
		self,
		inputFilename: str = "",
		outputFilename: str = "",
		inputFormat: str = "",
		outputFormat: str = "",
		config: ConfigType | None = None,
		readOptions: dict[str, Any] | None = None,
		writeOptions: dict[str, Any] | None = None,
		convertOptions: dict[str, Any] | None = None,
		glossarySetAttrs: dict[str, Any] | None = None,
	) -> None:
		self.config = config or {}

		if inputFilename:
			self.inputFileBox.set_text(abspath2(inputFilename))
		if outputFilename:
			self.outputFolder = ""
			self._setOutputEntry(abspath2(outputFilename))

		if inputFormat and inputFormat not in Glossary.readFormats:
			log.error(f"invalid {inputFormat=}")
			inputFormat = ""

		if outputFormat and outputFormat not in Glossary.writeFormats:
			log.error(f"invalid {outputFormat=}")
			outputFormat = ""

		if inputFormat:
			self.inputFormatBox.setActive(inputFormat)
		if outputFormat:
			self.outputFormatBox.setActive(outputFormat)

		if readOptions:
			self.readOptions = readOptions
		if writeOptions:
			self.writeOptions = writeOptions

		if convertOptions:
			log.debug(f"Using {convertOptions=}")
			self.infoOverride = convertOptions.pop("infoOverride", None) or {}

		self.convertOptions = convertOptions

		self._glossarySetAttrs = glossarySetAttrs or {}
		self.present()

	def exitApp(self) -> None:
		self.destroy()
		# unlike Gtk3, no need for sys.exit or gtk.main_quit (which does not exist)

	def onCloseRequest(self, _widget: gtk.Widget) -> None:
		self.exitApp()

	def onKeyPress(
		self,
		_ckey: gtk.EventControllerKey,
		keyval: int,
		_keycode: int,
		_state: gdk.ModifierType,
	) -> None:
		if keyval == gdk.KEY_Escape:
			self.exitApp()

	def onButtonPress(
		self,
		gesture: gtk.GestureClick,
		_n_press: int,
		_x: int,
		_y: int,
	) -> None:
		print(f"MainWindow.onButtonPress: {gesture}")

	def consoleClearButtonClicked(self, _widget: gtk.Widget = None) -> None:
		self.convertConsole.set_text("")

	def setInOutBoxesSensivive(self, sensitive: bool) -> None:
		for hbox in self.inOutBoxes:
			hbox.set_sensitive(sensitive)

	def convertClicked(self, _widget: gtk.Widget | None = None) -> None:
		inPath = self.inputFileBox.get_text()
		if not inPath:
			log.critical("Input file path is empty!")
			return
		inFormat = self.inputFormatBox.getActive()

		outFormat = self.outputFormatBox.getActive()
		if self.outputFolder:
			outPath = self._resolveOutputPath(outFormat)
			if not outPath:
				return
		else:
			outPath = self.outputFileBox.get_text()
			if not outPath:
				log.critical("Output file path is empty!")
				return

		if isfile(outPath):
			showConfirmation(
				f"Output file already exists:\n{outPath}\n\nOverwrite it?",
				onConfirm=lambda: self._convert(
					inPath,
					outPath,
					inFormat,
					outFormat,
				),
				parent=self,
				title="Overwrite Output File?",
			)
			return

		self._convert(inPath, outPath, inFormat, outFormat)

	def _convert(
		self,
		inPath: str,
		outPath: str,
		inFormat: str,
		outFormat: str,
	) -> None:
		self.status("Converting...")
		self.setInOutBoxesSensivive(False)
		gtk_event_iteration_loop()

		self.progressTitle = "Converting"
		readOptions = self.readOptions
		writeOptions = self.writeOptions
		glos = Glossary(ui=self.ui)
		glos.config = self.config
		glos.progressbar = self.progressBar is not None

		for attr, value in self._glossarySetAttrs.items():
			setattr(glos, attr, value)

		log.debug(f"readOptions: {readOptions}")
		log.debug(f"writeOptions: {writeOptions}")
		log.debug(f"convertOptions: {self.convertOptions}")
		log.debug(f"config: {self.config}")

		try:
			glos.convert(
				ConvertArgs(
					inPath,
					inputFormat=inFormat,
					outputFilename=outPath,
					outputFormat=outFormat,
					readOptions=readOptions,
					writeOptions=writeOptions,
					infoOverride=self.infoOverride or None,
					**self.convertOptions,
				),
			)
			self.status("Convert finished")

		except Error as e:
			log.critical(str(e))
			glos.cleanup()

		finally:
			self.setInOutBoxesSensivive(True)
			self.assert_quit = False
			self.progressTitle = ""

	def onOutputFormatChange(self) -> None:
		if self.outputFolder:
			self._updateOutputPath()

	def _setOutputEntry(self, path: str) -> None:
		self._settingOutputEntry = True
		try:
			self.outputFileBox.set_text(path)
		finally:
			self._settingOutputEntry = False

	def _outputPathFromFolder(self, outFormat: str = "") -> str:
		folder = self.outputFolder
		if not folder:
			return ""
		if not outFormat:
			outFormat = self.outputFormatBox.getActive()
		if not outFormat:
			return ""
		plugin = Glossary.plugins.get(outFormat)
		ext = ""
		if plugin is not None:
			ext = plugin.extensionCreate or getattr(
				plugin.module,
				"extensionCreate",
				"",
			)
			ext = ext.rstrip("/")
			if not ext:
				ext = plugin.ext
		if ext and ext[0] not in {".", "-"}:
			ext = "." + ext
		inPath = self.inputFileBox.get_text()
		stem = splitext(basename(inPath))[0] if inPath else ""
		if not stem:
			stem = "glossary"
		return join(folder, stem + ext)

	def _updateOutputPath(self, outFormat: str = "") -> str:
		path = self._outputPathFromFolder(outFormat)
		if path:
			self._setOutputEntry(path)
			self.status('Press "Convert"')
		return path

	def setOutputFolder(self, folder: str) -> None:
		self.outputFolder = folder
		if not self._updateOutputPath():
			self._setOutputEntry(folder)
			self.status("Select output format")

	def _resolveOutputPath(self, outFormat: str) -> str:
		if not outFormat:
			log.critical("Output format is not selected!")
			return ""
		return self._updateOutputPath(outFormat)

	def inputFileEntryChanged(self, entry: gtk.Entry) -> None:
		inPath = entry.get_text()
		inFormat = self.inputFormatBox.getActive()
		if inPath.startswith("file://"):
			inPath = urlToPath(inPath)
			entry.set_text(inPath)

		if self.config["ui.auto_set_format"] and not inFormat:
			try:
				inputArgs = Glossary.detectInputFormat(inPath)
			except Error:
				pass
			else:
				self.inputFormatBox.setActive(inputArgs.formatName)

		if not isfile(inPath):
			return

		if self.outputFolder:
			self._updateOutputPath()

		self.status("Select output folder" if isFlatpak else "Select output file")

	def outputFileEntryChanged(self, entry: gtk.Entry) -> None:
		outPath = entry.get_text()
		outFormat = self.outputFormatBox.getActive()
		if not outPath:
			return
		if self.outputFolder and not self._settingOutputEntry:
			self.outputFolder = ""
		if outPath.startswith("file://"):
			outPath = urlToPath(outPath)
			entry.set_text(outPath)

		if self.config["ui.auto_set_format"] and not outFormat:
			try:
				outputArgs = Glossary.detectOutputFormat(
					filename=outPath,
					inputFilename=self.inputFileBox.get_text(),
				)
			except Error:
				pass
			else:
				outFormat = outputArgs.formatName
				self.outputFormatBox.setActive(outFormat)

		if outFormat:
			self.status('Press "Convert"')
		else:
			self.status("Select output format")
