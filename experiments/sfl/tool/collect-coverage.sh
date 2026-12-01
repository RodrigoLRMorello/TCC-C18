#!/usr/bin/env bash
# Module 1: plan B collection for one bug (stage 3a of the Python SFL plan).
#
# Run inside the bug's container, from the root of the BUGGY version, with its venv
# active (or its bin folder first in PATH) and the project's own test settings
# exported (e.g. LUIGI_CONFIG_PATH):
#
#     bash /lab/tool/collect-coverage.sh <package> <tests-path> <exclude-args-file> <out-dir>
#     bash /lab/tool/collect-coverage.sh luigi test /work/luigi-3/exclude-args.txt /work/luigi-3
#
# Writes <out-dir>/outcomes.json (pytest-json-report) and <out-dir>/coverage.json
# (coverage.py with one context per test case). Rules P6 (exclusions through
# PYTEST_ADDOPTS) and P7 (per-test contexts, production package only).
set -euo pipefail

if [ "$#" -ne 4 ]; then
    echo "usage: $0 <package> <tests-path> <exclude-args-file> <out-dir>" >&2
    exit 1
fi
package=$1
tests=$2
exclude=$3
out=$4

if [ ! -f "$exclude" ]; then
    echo "error: exclusion list not found: $exclude" >&2
    exit 1
fi
mkdir -p "$out"

# Rule P7: the same coverage settings for every bug. luigi, tornado and scrapy ship
# their own .coveragerc (omit lists, branch, parallel mode), and CharmFL's
# .coveragerc (dynamic_context = test_function) overrides --cov-context=test.
# Our own configuration file, passed explicitly, makes coverage ignore all of them.
# It only leaves out test folders inside the package (P10): tornado/test/ is measured
# otherwise, and old test files that do not parse on the bug's Python stop the report.
rcfile="$out/coveragerc-sfl"
printf '[run]\nomit = */test/*,*/tests/*\n' > "$rcfile"
if [ -f .coveragerc ]; then
    echo "note: ignoring the project's .coveragerc (rule P7)"
fi

# SFL_CLEAN_FILES (projects.json, "env"): files left by earlier runs that change this one
# (fastapi's ./test.db). The collection starts like a fresh checkout.
for name in ${SFL_CLEAN_FILES:-}; do
    if [ -f "$name" ]; then rm -f -- "$name"; fi
done

# SFL_PYTEST_OPTS (projects.json, "env"): options that every run of the project needs.
export PYTEST_ADDOPTS="${SFL_PYTEST_OPTS:-} $(tr '\n' ' ' < "$exclude")"
status=0
pytest "$tests" -q -p no:sugar -p no:cacheprovider \
    --cov="$package" --cov-config="$rcfile" --cov-context=test --cov-report= \
    --json-report --json-report-file="$out/outcomes.json" || status=$?
# pytest exits 1 when some test fails, which is expected on the buggy version.
if [ "$status" -ne 0 ] && [ "$status" -ne 1 ]; then
    echo "error: pytest exited with code $status" >&2
    exit 1
fi

coverage json --rcfile="$rcfile" --show-contexts -o "$out/coverage.json"
echo "collected: $out/outcomes.json $out/coverage.json"
