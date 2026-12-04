# -*- coding: utf-8 -*-
#
# Copyright © 2008-2025 Saeed Rasooli <saeed.gnu@gmail.com> (ilius)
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

from __future__ import annotations

from gi.repository import Gdk as gdk
from gi.repository import Gtk as gtk

from .utils import imageFromFile

__all__ = ["ResizeButton"]


class ResizeButton(gtk.Box):
	def __init__(
		self,
		win: gtk.Window,
		edge: gdk.SurfaceEdge = gdk.SurfaceEdge.SOUTH_EAST,
	) -> None:
		gtk.Box.__init__(self)
		self.win = win
		self.edge = edge
		image = imageFromFile("resize.png")
		image.set_pixel_size(32)
		self.append(image)

		gesture = gtk.GestureClick.new()
		gesture.connect("pressed", self.onPressed)
		self.add_controller(gesture)

	def onPressed(
		self,
		gesture: gtk.GestureClick,
		_n_press: int,
		_x: float,
		_y: float,
	) -> None:
		win = self.win
		if not win.get_resizable():
			return
		if win.is_maximized() or win.is_fullscreen():
			return
		surface = (
			win.get_native().get_surface() if win.get_native() else win.get_surface()
		)
		if not isinstance(surface, gdk.Toplevel):
			return
		device = gesture.get_current_event_device()
		if device is None:
			return
		button = gesture.get_current_button()
		timestamp = gesture.get_current_event_time()
		ok, sx, sy, _mask = surface.get_device_position(device)
		if not ok:
			sx, sy = 0.0, 0.0
		surface.begin_resize(self.edge, device, button, sx, sy, timestamp)
