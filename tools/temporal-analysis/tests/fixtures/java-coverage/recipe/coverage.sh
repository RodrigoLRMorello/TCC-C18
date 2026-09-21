#!/bin/sh
# Coverage driver of the Java fixture (task T07): compile the repository, run the whole test
# suite under the JaCoCo agent and write the native artifacts into the output folder.
#
#   coverage.sh <repo> <output>            baseline: every class is instrumented and reported
#   coverage.sh <repo> <output> <filter>   only the classes of the filter file, one JVM binary
#                                          class name per line
#
# The root file system is read-only: everything is written under <repo>/target or <output>.
set -eu

repo=$1
output=$2
filter=${3:-}
jacoco=/opt/jacoco
junit=/opt/junit/junit-platform-console-standalone.jar
build="$repo/target"

if [ -n "$filter" ] && [ ! -s "$filter" ]; then
    echo "the filter file is empty" >&2
    exit 2
fi
if [ -n "$filter" ] && grep -q "$(printf '\r')" "$filter"; then
    echo "the filter file must separate class names with LF only" >&2
    exit 2
fi

mkdir -p "$build/classes" "$build/test-classes" "$output/tmp"
cd "$repo"
find src/main/java -name '*.java' | LC_ALL=C sort > "$build/main-sources.txt"
find src/test/java -name '*.java' | LC_ALL=C sort > "$build/test-sources.txt"
javac -g -encoding UTF-8 -d "$build/classes" @"$build/main-sources.txt"
javac -g -encoding UTF-8 -d "$build/test-classes" -cp "$build/classes:$junit" \
    @"$build/test-sources.txt"

# Section 6.2 of the plan: the filter restricts instrumentation, not only the report.
agent="destfile=$output/jacoco.exec"
if [ -n "$filter" ]; then
    agent="$agent,includes=$(paste -sd: "$filter")"
fi
echo "jacoco agent options: $agent"

java -XX:-UsePerfData -Djava.io.tmpdir="$output/tmp" "-javaagent:$jacoco/jacocoagent.jar=$agent" \
    -jar "$junit" execute --class-path "$build/classes:$build/test-classes" \
    --scan-class-path --fail-if-no-tests --disable-banner --details=tree \
    --reports-dir "$output/junit"

# The report reads only the class files of the filter, so that it respects the scope too.
set --
if [ -n "$filter" ]; then
    while IFS= read -r class || [ -n "$class" ]; do
        set -- "$@" --classfiles "$build/classes/$(printf '%s' "$class" | tr . /).class"
    done < "$filter"
else
    set -- --classfiles "$build/classes"
fi
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" report "$output/jacoco.exec" "$@" \
    --sourcefiles src/main/java --name fixture --xml "$output/jacoco.xml"
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" execinfo "$output/jacoco.exec" \
    > "$output/execinfo.txt"
