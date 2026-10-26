#!/bin/sh
# Coverage driver of apache/commons-csv: run the whole Maven test suite under the JaCoCo agent, offline,
# and write the native artifacts into the output folder.
#
#   coverage.sh <repo> <output>            baseline: every class is instrumented and reported
#   coverage.sh <repo> <output> <filter>   only the classes of the filter file, one JVM binary
#                                          class name per line
#
# Test classes listed in /opt/coverage/deselected-tests.txt (the ones that fail in the isolated
# environment on the baseline) are excluded in every condition, so the suite is the same.
set -eu

repo=$1
output=$2
filter=${3:-}
jacoco=/opt/jacoco
deselected=/opt/coverage/deselected-tests.txt

if [ -n "$filter" ] && [ ! -s "$filter" ]; then
    echo "the filter file is empty" >&2
    exit 2
fi
if [ -n "$filter" ] && grep -q "$(printf '\r')" "$filter"; then
    echo "the filter file must separate class names with LF only" >&2
    exit 2
fi

export HOME=/tmp
mkdir -p "$output/junit"
cd "$repo"

agent="destfile=$output/jacoco.exec"
if [ -n "$filter" ]; then
    agent="$agent,includes=$(paste -sd: "$filter")"
fi
echo "jacoco agent options: $agent"

exclude_option=""
if [ -s "$deselected" ]; then
    # One test class per line (fully qualified, nested classes by their outer class).
    sed -e 's/[#$].*//' -e 's#\.#/#g' -e 's#^#**/#' -e 's#$#.java#' "$deselected" | sort -u > /tmp/excludes.txt
    exclude_option="-Dsurefire.excludesFile=/tmp/excludes.txt"
    echo "deselected test classes: $(wc -l < /tmp/excludes.txt)"
fi

# The JaCoCo plugin of the project is skipped, so only this agent runs.
mvn -B -o -Dmaven.repo.local=/tmp/m2 -Dmaven.repo.local.tail=/opt/m2 -Djacoco.skip=true \
     $exclude_option \
    "-DargLine=-javaagent:$jacoco/jacocoagent.jar=$agent -XX:+EnableDynamicAgentLoading" \
    test

# One JUnit document for the adapter: the report of every test class of every module.
{
    echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<testsuites>'
    find . -path '*/target/surefire-reports/TEST-*.xml' | LC_ALL=C sort | while read -r report; do
        sed '/^<?xml/d' "$report"
    done
    echo '</testsuites>'
} > "$output/junit/TEST-surefire.xml"

# The report reads only the class files of the filter, so that it respects the scope too.
classdirs=$(find . -type d -path '*/target/classes' | LC_ALL=C sort)
sources=""
for root in src/main/java; do sources="$sources --sourcefiles $root"; done
set --
if [ -n "$filter" ]; then
    while IFS= read -r class || [ -n "$class" ]; do
        path="$(printf '%s' "$class" | tr . /).class"
        for dir in $classdirs; do
            if [ -f "$dir/$path" ]; then set -- "$@" --classfiles "$dir/$path"; fi
        done
    done < "$filter"
else
    for dir in $classdirs; do set -- "$@" --classfiles "$dir"; done
fi
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" report "$output/jacoco.exec" "$@" \
    $sources --name commons-csv --xml "$output/jacoco.xml"
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" execinfo "$output/jacoco.exec" \
    > "$output/execinfo.txt"
