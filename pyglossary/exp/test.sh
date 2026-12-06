#!/usr/bin/env bash
set -e

rootDir=$(dirname $(dirname $(dirname "$0")))
rootDirAbs=$(realpath "$rootDir")

cd "$rootDirAbs"
if [ -z "$TEST_VERBOSE" ] ; then
	python -m unittest discover -s pyglossary/exp -p 'test.py' -t .
	exit 0
fi
for F in pyglossary/exp/*/test.py; do
	echo "$F"
	F="${F%.py}"
	python -m unittest "${F//\//.}"
done
