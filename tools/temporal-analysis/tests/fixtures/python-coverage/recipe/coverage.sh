#!/bin/sh
# Coverage driver of the Python fixture (task T10): run the whole test suite under coverage.py
# and write the native artifacts into the output folder.
#
#   coverage.sh baseline   <repo> <output> <scope>   scope = the production roots of the unit,
#                                                    one per line, measured with --source, so
#                                                    that a file the suite never imports is
#                                                    still analysed and reported
#   coverage.sh restricted <repo> <output> <scope>   scope = the files of the window, one repo
#                                                    relative path per line, measured with
#                                                    --include, which restricts the collection
#
# Never pass both: with --source the --include list is ignored and every file of the source
# tree is measured, which would silently defeat the filter.
#
# The configuration of coverage.py is frozen in the image, so the repository cannot change the
# exclusions or the branch setting. The root file system is read-only: everything is written
# under <output>.
set -eu

mode=$1
repo=$2
output=$3
scope=$4
rcfile=/opt/coverage/coveragerc

if [ "$mode" != "baseline" ] && [ "$mode" != "restricted" ]; then
    echo "the first argument must be baseline or restricted" >&2
    exit 2
fi
if [ ! -s "$scope" ]; then
    echo "the scope file is empty" >&2
    exit 2
fi
if grep -q "$(printf '\r')" "$scope"; then
    echo "the scope file must separate its entries with LF only" >&2
    exit 2
fi
if grep -q '[*?[]' "$scope"; then
    echo "the scope file must not use the pattern characters of coverage.py" >&2
    exit 2
fi

entries=$(tr '\n' ',' < "$scope" | sed 's/,*$//')
mkdir -p "$output/junit"
cd "$repo"
# The package of the fixture lives under src/; the suite is run from the repository root.
export PYTHONPATH="$repo/src"
export PYTHONDONTWRITEBYTECODE=1
export COVERAGE_FILE="$output/coverage.data"
# pytest captures output through unlinked temporary files, which only work on the private /tmp
# the executor mounts; a bind mount of the host cannot hold them.

if [ "$mode" = "baseline" ]; then
    echo "effective scope: --source=$entries"
    coverage run --rcfile="$rcfile" --source="$entries" \
        -m pytest tests -q -p no:cacheprovider --junit-xml="$output/junit/report.xml"
else
    echo "effective scope: --include=$entries"
    coverage run --rcfile="$rcfile" --include="$entries" \
        -m pytest tests -q -p no:cacheprovider --junit-xml="$output/junit/report.xml"
fi

coverage json --rcfile="$rcfile" -o "$output/coverage.json"
# The measured files prove what the collection reached, before any report level filter.
coverage debug data > "$output/measured.txt"
