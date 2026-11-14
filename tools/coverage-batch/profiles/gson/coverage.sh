#!/bin/sh
# Coverage driver of google/gson: run the whole Maven test suite under the JaCoCo agent, offline,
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
# A pom may set <argLine> in its own configuration (for example the surefire plugin of jsoup), which
# overrides -DargLine and would leave the agent out. Every <argLine> that does not already use a
# property is made to include ${argLine}, which carries our agent and keeps the project options.
# The rewrite is idempotent, so the baseline and the windows of the same copy get the same poms.
# Only one property carries the agent: Maven joins every -D argument into one environment string,
# which the kernel refuses past 128 KB, and the full window's agent option is already about 107 KB.
find . -name pom.xml -not -path '*/target/*' -exec perl -pi -e 's/<argLine>(?!\$\{argLine\})/<argLine>\${argLine} /g' {} +
agent_option="-javaagent:$jacoco/jacocoagent.jar=$agent -XX:+EnableDynamicAgentLoading"
# Poms that read ${surefireArgLine} get it from the JaCoCo plugin of the project, which is skipped
# here: when no pom defines it, it is defined empty so the reference does not reach the JVM literally.
surefire_option=""
if ! grep -rqs "<surefireArgLine>" --include=pom.xml .; then
    surefire_option="-DsurefireArgLine="
fi
# The same Maven user home as the prefetch (empty unless the profile moves it into the image).
export MAVEN_OPTS="${MAVEN_OPTS:-} "
status=0
mvn -B -o -Dmaven.repo.local=/tmp/m2 -Dmaven.repo.local.tail=/opt/m2 -Djacoco.skip=true \
    -pl '!metrics,!test-graal-native-image,!test-jpms,!test-shrinker' $exclude_option $surefire_option \
    "-DargLine=$agent_option" \
    test || status=$?
# Maven exits with 1 when tests fail; the adapter decides from the JUnit totals, so a failing suite
# is reported there and the reports are still written. Any other code is a real failure of the build.
if [ "$status" -ne 0 ] && [ "$status" -ne 1 ]; then
    exit "$status"
fi

# One JUnit document for the adapter: the report of every test class of every module.
{
    echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<testsuites>'
    find . -path '*/target/surefire-reports/TEST-*.xml' | LC_ALL=C sort | while read -r report; do
        sed '/^<?xml/d' "$report"
    done
    echo '</testsuites>'
} > "$output/junit/TEST-surefire.xml"

# The report reads only production classes that trace to a file of the repository. Classes the build
# generates from templates or annotation processors (target/generated-sources) have no tracked
# source file, and the pilot maps every class to one, so they are left out of the report. When a
# filter is given, the report reads only the class files of the filter, so it respects the scope too.
# The module of a production root is the folder before /src/main/ (src/main/java, or a multi-release
# src/main/java11), or the parent folder of a root outside that layout (guava/src belongs to guava).
module_of() {
    case "$1" in
        src/main/*) echo "" ;;
        */src/main/*) echo "${1%%/src/main/*}" ;;
        */*) echo "${1%/*}" ;;
        *) echo "" ;;
    esac
}
production_modules=""
for root in extras/src/main/java gson/src/main/java proto/src/main/java; do production_modules="$production_modules[$(module_of "$root")]"; done
classdirs=""
for dir in $(find . -type d -path '*/target/classes' | LC_ALL=C sort); do
    rel=${dir#./}
    case "$rel" in target/classes) module="" ;; *) module=${rel%/target/classes} ;; esac
    case "$production_modules" in *"[$module]"*) classdirs="$classdirs $dir" ;; esac
done
sources=""
for root in extras/src/main/java gson/src/main/java proto/src/main/java; do sources="$sources --sourcefiles $root"; done
find . -path '*/target/generated-sources/*' -name '*.java' \
    | sed -e 's#.*/target/generated-sources/[^/]*/##' -e 's#\.java$##' \
    | sed -e 's#[.$]#\\&#g' | LC_ALL=C sort -u > /tmp/generated.txt
: > /tmp/generated-patterns.txt
while IFS= read -r name || [ -n "$name" ]; do
    printf '/%s\\.class$\n/%s\\$[^/]*\\.class$\n' "$name" "$name" >> /tmp/generated-patterns.txt
done < /tmp/generated.txt
echo "generated classes left out of the report: $(wc -l < /tmp/generated.txt)"
# The class files of the report are staged in one folder (no argument list limit, and the JaCoCo
# command line does not read argument files).
rm -rf /tmp/report-classes && mkdir -p /tmp/report-classes
: > /tmp/report-list.txt
if [ -n "$filter" ]; then
    while IFS= read -r class || [ -n "$class" ]; do
        path="$(printf '%s' "$class" | tr . /).class"
        for dir in $classdirs; do
            if [ -f "$dir/$path" ]; then printf '%s\n' "$dir/$path" >> /tmp/report-list.txt; fi
            # Multi-release classes (for example the Java 11 sources of jsoup) are compiled under
            # META-INF/versions/<n>; the baseline report reads them there, so the window must too.
            for release in "$dir"/META-INF/versions/*/"$path"; do
                if [ -f "$release" ]; then printf '%s\n' "$release" >> /tmp/report-list.txt; fi
            done
        done
    done < "$filter"
else
    for dir in $classdirs; do
        find "$dir" -name '*.class' >> /tmp/report-list.txt
    done
    if [ -s /tmp/generated-patterns.txt ]; then
        grep -Evf /tmp/generated-patterns.txt /tmp/report-list.txt > /tmp/report-list.kept || true
        mv /tmp/report-list.kept /tmp/report-list.txt
    fi
fi
# "<dir>/<class path>" becomes "<class path>" in the staging folder.
for dir in $classdirs; do
    grep -F "$dir/" /tmp/report-list.txt | sed "s#^$dir/##" | (cd "$dir" && tar -T - -cf -) | tar -x -C /tmp/report-classes
done
echo "classes in the report: $(find /tmp/report-classes -name '*.class' | wc -l)"
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" report "$output/jacoco.exec" --classfiles /tmp/report-classes \
    $sources --name gson --xml "$output/jacoco.xml"
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" execinfo "$output/jacoco.exec" \
    > "$output/execinfo.txt"
