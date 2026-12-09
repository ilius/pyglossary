import sys
from os.path import dirname, realpath, splitext

sys.path.insert(0, dirname(dirname(dirname(realpath(__file__)))))

import pathlib

from pyglossary.utils.apple_utils import substituteAppleCSS

for fpath in sys.argv[1:]:
	if fpath.endswith("-fixed.css"):
		continue
	fpathNoExt, _ = splitext(fpath)
	fpathNew = fpathNoExt + "-fixed.css"
	with open(fpath, "rb") as _file:
		text = _file.read()
	text = substituteAppleCSS(text)
	pathlib.Path(fpathNew).write_bytes(text)
	print("Created", fpathNew)
	print()
