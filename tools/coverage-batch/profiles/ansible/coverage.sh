#!/bin/sh
# Coverage driver of ansible/ansible: run the whole test suite under coverage.py and write the native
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
# The environment ansible-test sets for unit tests (test/lib/ansible_test/_internal/util_common.py).
export PYTEST_PLUGINS=ansible_forked PAGER=/bin/cat ANSIBLE_PYTHON_MODULE_RLIMIT_NOFILE=1024
export ANSIBLE_INVENTORY_PLUGIN_EXTS='.yaml, .yml, .json, .winrm, .networking'
export ANSIBLE_FORCE_COLOR=false ANSIBLE_FORCE_HANDLERS=true ANSIBLE_HOST_PATTERN_MISMATCH=error ANSIBLE_INVENTORY=/dev/null
export ANSIBLE_DEPRECATION_WARNINGS=false ANSIBLE_HOST_KEY_CHECKING=false ANSIBLE_RETRY_FILES_ENABLED=false
export ANSIBLE_CONFIG=$repo/test/lib/ansible_test/_data/ansible.cfg ANSIBLE_LIBRARY=/dev/null ANSIBLE_DEVEL_WARNING=false
export ANSIBLE_WORKER_SHUTDOWN_POLL_COUNT=100 ANSIBLE_WORKER_SHUTDOWN_POLL_DELAY=0.1
export ANSIBLE_TEST_ANSIBLE_LIB_ROOT=$repo/lib/ansible ANSIBLE_CONTROLLER_MIN_PYTHON_VERSION=3.12
plugins=$repo/test/lib/ansible_test/_util/target/pytest/plugins
# The module tests see only ansible.module_utils (and ansible.modules), as ansible-test builds it.
mkdir -p /tmp/ctx-modules/ansible /tmp/ctx-module_utils/ansible
: > /tmp/ctx-modules/ansible/__init__.py
: > /tmp/ctx-module_utils/ansible/__init__.py
ln -s $repo/lib/ansible/module_utils /tmp/ctx-modules/ansible/module_utils
ln -s $repo/lib/ansible/modules /tmp/ctx-modules/ansible/modules
ln -s $repo/lib/ansible/module_utils /tmp/ctx-module_utils/ansible/module_utils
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
        -m pytest -q -p no:cacheprovider --junit-xml="$junit" -o addopts= -n auto -r a -c $repo/test/lib/ansible_test/_data/pytest/config/default.ini --strict-markers --rootdir $repo --confcutdir $repo "$@" || code=$?
    if [ "$code" -ne 0 ] && [ "$code" -ne 1 ]; then
        exit "$code"
    fi
    if [ "$code" -eq 1 ]; then status=1; fi
}
# The three runs of ansible-test units: controller, modules and module_utils.
export PYTHONPATH=$repo/lib:$plugins
run_pytest /tmp/junit-controller.xml test/units --ignore=test/units/modules --ignore=test/units/module_utils "$@"
export PYTHONPATH=/tmp/ctx-modules:$plugins
run_pytest /tmp/junit-modules.xml test/units/modules "$@"
export PYTHONPATH=/tmp/ctx-module_utils:$plugins
run_pytest /tmp/junit-module_utils.xml test/units/module_utils "$@"
# One JUnit document for the adapter, with the suite of each run.
python - "$output/junit/report.xml" /tmp/junit-controller.xml /tmp/junit-modules.xml /tmp/junit-module_utils.xml <<'PY'
import sys, xml.etree.ElementTree as ET
merged = ET.Element("testsuites")
for path in sys.argv[2:]:
    top = ET.parse(path).getroot()
    merged.extend(top.findall("testsuite") if top.tag == "testsuites" else [top])
ET.ElementTree(merged).write(sys.argv[1], encoding="utf-8", xml_declaration=True)
PY

# Processes that measure in parallel (a suite that forks one process per test) leave one data file
# each; they are merged into the data file before the report.
if ls "$output"/coverage.data.* >/dev/null 2>&1; then
    coverage combine --rcfile="$rcfile" -q
fi
coverage json --rcfile="$rcfile" -o "$output/coverage.json"
coverage debug data > "$output/measured.txt"
exit "$status"
