#!/bin/sh
# Coverage driver of pytest-dev/pytest: run the whole test suite under coverage.py and write the native
# artifacts into the output folder.
#
#   coverage.sh baseline   <repo> <output> <scope>   scope = the production roots of the unit,
#                                                    measured with --source, so that a file the
#                                                    suite never imports is still analysed
#   coverage.sh restricted <repo> <output> <scope>   scope = the files of the window, measured
#                                                    with --include, which restricts the collection
#
# Never pass both: with --source the --include list is ignored and every file is measured.
# Tests listed in /opt/coverage/deselected-tests.txt (pytest node ids that fail in the isolated
# environment on the baseline) are deselected in every condition, so the suite is the same.
set -eu

mode=$1
repo=$2
output=$3
scope=$4
rcfile=/opt/coverage/coveragerc
deselected=/opt/coverage/deselected-tests.txt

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
cp /opt/coverage/generated/_version.py src/_pytest/_version.py 2>/dev/null || true
export PYTHONPATH="$repo:$repo/src"
export PYTHONDONTWRITEBYTECODE=1
export COVERAGE_FILE="$output/coverage.data"
export HOME=/tmp

set --
if [ -s "$deselected" ]; then
    while IFS= read -r test_id || [ -n "$test_id" ]; do
        set -- "$@" --deselect "$test_id"
    done < "$deselected"
    echo "deselected tests: $#"
fi

if [ "$mode" = "baseline" ]; then
    echo "effective scope: --source=$entries"
    scope_option="--source=$entries"
else
    echo "effective scope: --include=$entries"
    scope_option="--include=$entries"
fi

status=0
coverage run --rcfile="$rcfile" "$scope_option" \
    -m pytest testing/example_scripts/collect/collect_init_tests/tests testing/example_scripts/collect/package_infinite_recursion/tests testing/example_scripts/customdirectory/tests testing/freeze/tests -q -p no:cacheprovider --junit-xml="$output/junit/report.xml" -o addopts= "$@" \
    || status=$?
# pytest exits with 1 when tests fail; the adapter decides from the JUnit totals, so a failing
# suite is reported there. Any other code (2: interrupted, 3: internal, 4: usage, 5: none) is real.
if [ "$status" -ne 0 ] && [ "$status" -ne 1 ]; then
    exit "$status"
fi

coverage json --rcfile="$rcfile" -o "$output/coverage.json"
coverage debug data > "$output/measured.txt"
exit "$status"
