#!/usr/bin/env bash

source .venv/bin/activate

# Architecture-specific flags
if [ "$(uname -m)" = "arm64" ]; then
  ARCH_FLAGS="--target-arch=arm64"
else
  ARCH_FLAGS="--target-arch=x86_64"
fi

# Ensure library paths are set for nuitka - use properly formatted paths
export DYLD_LIBRARY_PATH="${PREFIX_ICU4C}/lib:${PREFIX_LIBFFI}/lib:${PREFIX_LZO}/lib:${BREW_PREFIX}/lib"
export LDFLAGS="-L${PREFIX_LIBFFI}/lib -L${PREFIX_ICU4C}/lib -L${PREFIX_LZO}/lib -L${BREW_PREFIX}/lib"
export CPPFLAGS="-I${PREFIX_ICU4C}/include -I${PREFIX_LIBFFI}/include -I${PREFIX_LZO}/include"
export PKG_CONFIG_PATH="${BREW_PREFIX}/lib/pkgconfig:${PREFIX_ICU4C}/lib/pkgconfig:${PREFIX_LZO}/lib/pkgconfig:${PREFIX_LIBFFI}/lib/pkgconfig"
export CC=clang
export CXX=clang++

echo "Env vars:"
echo "LDFLAGS: $LDFLAGS"
echo "CPPFLAGS: $CPPFLAGS"
echo "DYLD_LIBRARY_PATH: $DYLD_LIBRARY_PATH"

if [ "${DEFAULT_UI:-tk}" = "wx" ]; then
	NUITKA_UI_OPTS=(
		--include-package=wx
		--include-module=wx._xml
		--include-package=objc
		--nofollow-import-to=pyglossary.ui.ui_tk
		--nofollow-import-to=pyglossary.ui.ui_tk_wizard
	)
elif [ "${DEFAULT_UI:-tk}" = "slint" ]; then
	NUITKA_UI_OPTS=(
		--include-package=slint
		--include-package-data=slint
		--nofollow-import-to=pyglossary.ui.ui_tk
		--nofollow-import-to=pyglossary.ui.ui_tk_wizard
		--nofollow-import-to=pyglossary.ui.ui_wx
	)
elif [ "${DEFAULT_UI:-tk}" = "qt" ] || [ "${DEFAULT_UI:-tk}" = "qt6" ]; then
	NUITKA_UI_OPTS=(
		--enable-plugin=pyside6
		--nofollow-import-to=pyglossary.ui.ui_tk
		--nofollow-import-to=pyglossary.ui.ui_tk_wizard
		--nofollow-import-to=pyglossary.ui.ui_wx
		--nofollow-import-to=pyglossary.ui.ui_slint
	)
else
	NUITKA_UI_OPTS=(
		--enable-plugin=tk-inter
		--include-module=tkinter
	)
fi

if [ "${DEFAULT_UI:-tk}" = "qt" ] || [ "${DEFAULT_UI:-tk}" = "qt6" ]; then
	NUITKA_QT_EXCLUDE=()
else
	NUITKA_QT_EXCLUDE=(--nofollow-import-to=pyglossary.ui.ui_qt6)
fi

python -m nuitka \
  --standalone \
  --assume-yes-for-downloads \
  --follow-imports \
  --python-flag=no_docstrings,no_asserts \
  --lto=yes \
  --no-pyi-file \
  --macos-create-app-bundle \
  --macos-app-icon=res/pyglossary.icns \
  --macos-signed-app-name="$APPNAME" \
  --macos-app-name="$APPNAME" \
  --macos-app-mode=gui \
  "${NUITKA_UI_OPTS[@]}" \
  --include-package=pyglossary \
  --nofollow-import-to=pyglossary.ui.ui_gtk \
  --nofollow-import-to=pyglossary.ui.ui_gtk4 \
  "${NUITKA_QT_EXCLUDE[@]}" \
  --nofollow-import-to=gi \
  --nofollow-import-to=gtk \
  --nofollow-import-to=pyqt4 \
  --nofollow-import-to=pyqt5 \
  --nofollow-import-to=pyqt6 \
  --nofollow-import-to=tests \
  --nofollow-import-to=*.tests \
  --noinclude-pytest-mode=nofollow \
  --noinclude-setuptools-mode=nofollow \
  --plugin-disable=pyqt5 \
  --include-module=pymorphy3 \
  --include-module=lxml \
  --include-module=polib \
  --include-module=bs4 \
  --include-module=html5lib \
  --include-module=icu \
  --include-module=colorize_pinyin \
  --include-package-data=pyglossary \
  --noinclude-data-files='pyglossary/*.cover*' \
  --include-data-files=about=about \
  --include-module=_json \
  --include-module=_bisect \
  --include-data-files=_license-dialog=_license-dialog \
  --include-data-dir=res=. \
  --include-data-files=_license-dialog=license-dialog \
  --nofollow-import-to=unittest \
  --output-dir="$DIST_DIR" \
  --output-filename=$APPNAME \
  $APPNAME.py
