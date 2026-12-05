.PHONY: all uv venv deps-brew deps-python entry-script nuitka-build copy-assets dmg

APPNAME ?= PyGlossaryTk
DIST_DIR ?= dist-nuitka
MAIN_SCRIPT ?= main.py
ARCH := $(shell uname -m)
MACOS_VERSION := $(shell sw_vers -productVersion)
OS := macos-$(ARCH)-$(MACOS_VERSION)
VERSION := $(shell git describe --abbrev=1)
VERSION_WITH_HASH := $(shell git describe)

export APPNAME DIST_DIR MAIN_SCRIPT VERSION VERSION_WITH_HASH OS

all: uv venv deps-brew deps-python entry-script nuitka-build copy-assets dmg

uv:
	@command -v uv >/dev/null 2>&1 || { echo "Installing uv..."; curl -LsSf https://astral.sh/uv/install.sh | sh; }

venv:
	cd ../../.. && test -d .venv || uv venv

deps-brew:
	brew install python python-tk libffi gettext cmake ccache pkg-config icu4c lzo

deps-python:
	cd ../../.. && source .venv/bin/activate && $(CURDIR)/prepare-deps.sh

entry-script:
	cd ../../.. && python3 $(CURDIR)/../create_entry_script.py

nuitka-build:
	cd ../../.. && . .venv/bin/activate && $(CURDIR)/nuitka-build.sh

copy-assets:
	cd ../../.. && python3 $(CURDIR)/copy_assets.py

dmg:
	cd ../../.. && $(CURDIR)/make-dmg.sh $(OS)
