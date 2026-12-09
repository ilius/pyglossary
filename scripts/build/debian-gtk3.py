#!/usr/bin/env python3
"""
Build the PyGlossary GTK 3 ``.deb`` package locally on Debian-based Linux.

Example:
	python scripts/build/debian-gtk3.py

The resulting package is written to ``dist/`` by default.

"""

from __future__ import annotations

from debian_common import main

if __name__ == "__main__":
	raise SystemExit(main("gtk3"))
