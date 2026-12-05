#!/usr/bin/env bash

source .venv/bin/activate

# Export vars
export PKG_CONFIG_PATH="${BREW_PREFIX}/lib/pkgconfig:${PREFIX_ICU4C}/lib/pkgconfig:${PREFIX_LZO}/lib/pkgconfig:${PREFIX_LIBFFI}/lib/pkgconfig"
export LDFLAGS="-L${PREFIX_LIBFFI}/lib -L${PREFIX_ICU4C}/lib -L${PREFIX_LZO}/lib -L${BREW_PREFIX}/lib"
export CPPFLAGS="-I${PREFIX_ICU4C}/include -I${PREFIX_LIBFFI}/include -I${PREFIX_LZO}/include"
export DYLD_LIBRARY_PATH="${PREFIX_ICU4C}/lib:${PREFIX_LIBFFI}/lib:${PREFIX_LZO}/lib:${BREW_PREFIX}/lib"
export CC=clang
export CXX=clang++

# NUITKA
uv pip install -U nuitka

# DEPENDENCIES THAT NEED COMPILATION

########### Install PyICU with static deps ##############
STATIC_DEPS=true uv pip install --no-binary PyICU PyICU

########### Install python-lzo with static deps ##############
### ALSO SEE: https://github.com/Nuitka/Nuitka/issues/2580#issuecomment-1895611093
STATIC_DEPS=true uv pip install --no-binary python-lzo python-lzo

uv pip install -r requirements.txt

if [ "${DEFAULT_UI:-tk}" = "wx" ]; then
	uv pip install wxPython "pyobjc-framework-Cocoa>=11"
elif [ "${DEFAULT_UI:-tk}" = "slint" ]; then
	slintVer="${SLINT_VERSION:-1.18.1b1}"
	uv pip install --pre "slint==${slintVer}"
elif [ "${DEFAULT_UI:-tk}" = "qt" ] || [ "${DEFAULT_UI:-tk}" = "qt6" ]; then
	uv pip install PySide6 "pyobjc-framework-Cocoa>=11"
else
	# Tk wizard: drag-and-drop from Finder (see pyglossary/ui/ui_tk_wizard.py)
	uv pip install tkinterdnd2
fi
