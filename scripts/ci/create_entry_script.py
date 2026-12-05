#!/usr/bin/env python3

import os
from pathlib import Path

main_script = os.getenv("MAIN_SCRIPT")
app_name = os.getenv("APPNAME")
default_ui = os.getenv("DEFAULT_UI", "tk")

if not main_script:
	raise SystemExit("Missing env var MAIN_SCRIPT")

if not app_name:
	raise SystemExit("Missing env var APPNAME")

# Nuitka names the executable after the entry script, so copy main.py to
# <app_name>.py to give the built application the intended name. Set the
# default UI through an env var instead of editing argparse_main.py, so the
# build never modifies tracked sources and users can override it at runtime.
lines = Path(main_script).read_text(encoding="utf-8").splitlines(keepends=True)
preamble = f'import os\nos.environ.setdefault("PYGLOSSARY_DEFAULT_UI", {default_ui!r})\n'
insert_at = 1 if lines and lines[0].startswith("#!") else 0
lines.insert(insert_at, preamble)
Path(f"{app_name}.py").write_text("".join(lines), encoding="utf-8")
