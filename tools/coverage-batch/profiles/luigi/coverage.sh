#!/bin/sh
# Coverage driver of spotify/luigi: run the whole test suite under coverage.py and write the native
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
export LUIGI_CONFIG_PATH=$repo/test/testconfig/luigi.cfg AWS_DEFAULT_REGION=us-east-1 AWS_ACCESS_KEY_ID=accesskey AWS_SECRET_ACCESS_KEY=secretkey
# The project's CI runs on GitHub Actions; its tests marked skipOnTravisAndGithubActions (network,
# or flaky in CI by the project's own account) are skipped there, and here too.
export GITHUB_ACTIONS=true CI=true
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
# One pytest run under coverage: run_pytest <junit file> <pytest arguments...>. The suite below calls
# it once by default; a project whose own runner splits the suite (ansible-test runs its unit tests in
# three contexts) calls it once per run, always passing "$@" (the deselected tests) at the end.
# pytest exits with 1 when tests fail; the adapter decides from the JUnit totals, so a failing
# suite is reported there. Any other code (2: interrupted, 3: internal, 4: usage, 5: none) is real.
run_pytest() {
    junit=$1
    shift
    code=0
    coverage run --rcfile="$rcfile" "$scope_option" \
        -m pytest -q -p no:cacheprovider --junit-xml="$junit" -o addopts= --strict-markers --ignore-glob='**/_*' --doctest-modules -m 'not minicluster and not gcloud and not mysql and not postgres and not unixsocket and not azureblob and not dropbox' "$@" || code=$?
    if [ "$code" -ne 0 ] && [ "$code" -ne 1 ]; then
        exit "$code"
    fi
    if [ "$code" -eq 1 ]; then status=1; fi
}
run_pytest "$output/junit/report.xml" test "$@"

# Processes that measure in parallel (a suite that forks one process per test) leave one data file
# each; they are merged into the data file before the report.
if ls "$output"/coverage.data.* >/dev/null 2>&1; then
    coverage combine --rcfile="$rcfile" -q
fi
coverage json --rcfile="$rcfile" -o "$output/coverage.json"
coverage debug data > "$output/measured.txt"
exit "$status"
