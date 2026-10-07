#!/bin/sh
# Coverage driver of the commons-csv unit: run the whole Maven test suite under the JaCoCo agent,
# offline, and write the native artifacts into the output folder.
#
#   coverage.sh <repo> <output>            baseline: every class is instrumented and reported
#   coverage.sh <repo> <output> <filter>   only the classes of the filter file, one JVM binary
#                                          class name per line
#
# The root file system is read-only: Maven writes under <repo>/target, the private /tmp and
# <output>. The dependencies come from the read-only repository of the image (/opt/m2), used as
# the tail of a writable local repository in /tmp, so Maven never needs the network.
set -eu

repo=$1
output=$2
filter=${3:-}
jacoco=/opt/jacoco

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

# Section 6.2 of the plan: the filter restricts instrumentation, not only the report.
agent="destfile=$output/jacoco.exec"
if [ -n "$filter" ]; then
    agent="$agent,includes=$(paste -sd: "$filter")"
fi
echo "jacoco agent options: $agent"

# The JaCoCo plugin of the project (profile of commons-parent) is skipped, so only this agent
# runs; the rest of the argLine that commons-parent sets for JDK 21+ is kept.
mvn -B -o -Dmaven.repo.local=/tmp/m2 -Dmaven.repo.local.tail=/opt/m2 -Djacoco.skip=true \
    "-DargLine=-javaagent:$jacoco/jacocoagent.jar=$agent -XX:+EnableDynamicAgentLoading" \
    test

# One JUnit document for the adapter: the report of every test class inside one <testsuites>.
{
    echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<testsuites>'
    for report in target/surefire-reports/TEST-*.xml; do
        sed '/^<?xml/d' "$report"
    done
    echo '</testsuites>'
} > "$output/junit/TEST-surefire.xml"

# The report reads only the class files of the filter, so that it respects the scope too.
set --
if [ -n "$filter" ]; then
    while IFS= read -r class || [ -n "$class" ]; do
        set -- "$@" --classfiles "target/classes/$(printf '%s' "$class" | tr . /).class"
    done < "$filter"
else
    set -- --classfiles target/classes
fi
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" report "$output/jacoco.exec" "$@" \
    --sourcefiles src/main/java --name commons-csv --xml "$output/jacoco.xml"
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" execinfo "$output/jacoco.exec" \
    > "$output/execinfo.txt"
