#!/bin/sh
# Coverage driver of spring-projects/spring-boot (Gradle): run the whole test suite under the JaCoCo agent, offline,
# and write the native artifacts into the output folder.
#
#   coverage.sh <repo> <output>            baseline: every class of the production folders
#   coverage.sh <repo> <output> <filter>   only the classes of the filter file, one JVM binary
#                                          class name per line
#
# The init script (tcc.gradle) puts the agent in every Test task and excludes the deselected test
# classes. Gradle writes under <repo>/build and <repo>/.gradle, the private /tmp and <output>.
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
# The Gradle user home lives in the copy of the repository: Gradle loads its native libraries from
# a folder that allows execution (/tmp in the container does not), and the output folder is not
# used because the artifacts must not hold it. The folder is removed when the driver ends; a
# process of the build still writing there makes rm fail, and under set -e that failure replaced
# the exit code of the driver (spring-boot ended with 1 instead of 3), so it is ignored.
export GRADLE_USER_HOME="$repo/.tcc-gradle-home"
trap 'rm -rf "$GRADLE_USER_HOME" || true' EXIT
export GRADLE_RO_DEP_CACHE=/opt/gradle-home/caches
mkdir -p "$GRADLE_USER_HOME/wrapper" "$output/junit" "$output/exec"
if [ ! -d "$GRADLE_USER_HOME/wrapper/dists" ]; then
    cp -r /opt/gradle-home/wrapper/. "$GRADLE_USER_HOME/wrapper/"
fi
cd "$repo"
# Files the image built with network that the offline build cannot make (see the Dockerfile).
if [ -f /opt/coverage/prebuilt.tar ]; then
    tar -xf /opt/coverage/prebuilt.tar
fi

export TCC_JACOCO_AGENT="$jacoco/jacocoagent.jar"
export TCC_JACOCO_OUT="$output"
export TCC_DESELECTED="$deselected"
export TCC_TMPDIR="$GRADLE_USER_HOME/tmp"
mkdir -p "$TCC_TMPDIR"
# The classes of a window go to the init script as a file: joined into one environment string,
# they passed the 128 KiB the kernel accepts for one (279 KB in the full window of spring-security),
# and every command of the driver failed with "Argument list too long".
export TCC_JACOCO_INCLUDES_FILE=""
if [ -n "$filter" ]; then
    TCC_JACOCO_INCLUDES_FILE=$filter
    echo "jacoco agent includes: the $(grep -c . "$filter") classes of the filter"
else
    echo "jacoco agent includes: (every class)"
fi
echo "deselected test classes: $(grep -c . "$deselected" 2>/dev/null || echo 0)"

# The copy of the repository is exported without its Git folder, and some build tasks (the jar
# manifests of junit-framework) ask Git for the revision: a throwaway repository is made in the copy.
if [ ! -d "$repo/.git" ]; then
    git init -q && git add -A && git -c user.email=tcc@local -c user.name=tcc commit -qm anchor >/dev/null 2>&1 || true
fi
status=0
# The error output of Gradle is kept to read below why each failed task failed, and passed on after.
gradle_errors=/tmp/gradle-stderr.log
./gradlew --no-daemon -Dorg.gradle.unsafe.isolated-projects=false -Dorg.gradle.configuration-cache=false --offline --continue --init-script /opt/coverage/tcc.gradle -x :buildSrc:test -x :smoke-test:spring-boot-smoke-test-ant:antRun test \
    2> "$gradle_errors" || status=$?
cat "$gradle_errors" >&2
# Gradle exits with 1 when tests fail; the adapter decides from the JUnit totals, so a failing suite
# is reported there. Any other code is a real failure of the build.
if [ "$status" -ne 0 ] && [ "$status" -ne 1 ]; then
    exit "$status"
fi
# Gradle also exits with 1 when a task fails for any other reason, and with --continue the other
# projects still run. A test task that cannot start leaves neither test results nor execution data,
# so the measurement would silently miss its project: in spring-session, the JaCoCo agent of the
# project's own plugin could not be resolved offline, and the tests of three modules never ran. Only
# two causes are accepted: failing tests, and no tests at all when every test class of a project is
# deselected. Any other failed task (a test task that did not start, a compilation) is a failure.
awk '/^Execution failed for task / {
         task = $0
         if ((getline cause) > 0 && cause !~ /^> (There were failing tests|No tests found for given includes)/) {
             print task " " cause
         }
     }' "$gradle_errors" > /tmp/gradle-failed-tasks.txt
if [ -s /tmp/gradle-failed-tasks.txt ]; then
    echo "tasks that failed for a reason other than failing tests:" >&2
    cat /tmp/gradle-failed-tasks.txt >&2
    exit 3
fi

# One JUnit document for the adapter: the report of every test class of every project.
{
    echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<testsuites>'
    find . -path '*/build/test-results/test/*.xml' | LC_ALL=C sort | while read -r report; do
        sed '/^<?xml/d' "$report"
    done
    echo '</testsuites>'
} > "$output/junit/TEST-gradle.xml"

if ! ls "$output"/exec/*.exec >/dev/null 2>&1; then
    echo "no execution data was written: no test task ran" >&2
    exit 1
fi
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" merge "$output"/exec/*.exec \
    --destfile "$output/jacoco.exec"

# The report reads the classes of the production folders, and only the classes of the filter when
# one is given, so that it respects the scope too. Staged in one folder, with the package layout.
# Classes the build generates from templates or annotation processors (build/generated*) have no
# tracked source file, and the pilot maps every class to one, so the baseline leaves them out, as the
# Maven driver does (the JRE enum of junit-framework, from a jte template). The same goes for the
# tracked sources of other source sets that a build compiles with its main classes, outside the
# production roots (the copies of the Android JSON library in src/json-shade/java of spring-boot):
# the scope is the production roots. A file with the name of a tracked file of a production root is
# not left out.
: > /tmp/generated-classes.txt
find . -path ./.tcc-gradle-home -prune -o -path '*/src/*/java/*' ! -path '*/build/*/src/*' \
    ! -path '*/src/main/java/*' ! -path '*/src/test/java/*' -name '*.java' -print > /tmp/other-sources.txt
find . -path ./.tcc-gradle-home -prune -o -path '*/build/generated*' -name '*.java' -print \
    | cat - /tmp/other-sources.txt | LC_ALL=C sort \
    | while IFS= read -r file; do
        package=$(sed -n 's/^[[:space:]]*package[[:space:]]*\([A-Za-z0-9_.]*\)[[:space:]]*;.*/\1/p' "$file" | head -n 1)
        relative="$(printf '%s' "$package" | tr . /)${package:+/}$(basename "$file" .java)"
        tracked=no
        for root in build-plugin/spring-boot-antlib/src/main/java build-plugin/spring-boot-gradle-plugin/src/main/java build-plugin/spring-boot-maven-plugin/src/main/java buildpack/spring-boot-buildpack-platform/src/main/java cli/spring-boot-cli/src/main/java configuration-metadata/spring-boot-configuration-metadata-changelog-generator/src/main/java configuration-metadata/spring-boot-configuration-metadata/src/main/java configuration-metadata/spring-boot-configuration-processor/src/main/java core/spring-boot-autoconfigure-processor/src/main/java core/spring-boot-autoconfigure/src/main/java core/spring-boot-docker-compose/src/main/java core/spring-boot-properties-migrator/src/main/java core/spring-boot-test-autoconfigure/src/main/java core/spring-boot-test/src/main/java core/spring-boot-testcontainers/src/main/java core/spring-boot/src/main/java loader/spring-boot-jarmode-tools/src/main/java loader/spring-boot-loader-tools/src/main/java loader/spring-boot-loader/src/main/java module/spring-boot-activemq/src/main/java module/spring-boot-actuator-autoconfigure/src/main/java module/spring-boot-actuator/src/main/java module/spring-boot-amqp-rabbitmq/src/main/java module/spring-boot-amqp/src/main/java module/spring-boot-artemis/src/main/java module/spring-boot-batch-data-mongodb/src/main/java module/spring-boot-batch-jdbc/src/main/java module/spring-boot-batch/src/main/java module/spring-boot-cache-test/src/main/java module/spring-boot-cache/src/main/java module/spring-boot-cassandra/src/main/java module/spring-boot-cloudfoundry/src/main/java module/spring-boot-couchbase/src/main/java module/spring-boot-data-cassandra-test/src/main/java module/spring-boot-data-cassandra/src/main/java module/spring-boot-data-commons/src/main/java module/spring-boot-data-couchbase-test/src/main/java module/spring-boot-data-couchbase/src/main/java module/spring-boot-data-elasticsearch-test/src/main/java module/spring-boot-data-elasticsearch/src/main/java module/spring-boot-data-jdbc-test/src/main/java module/spring-boot-data-jdbc/src/main/java module/spring-boot-data-jpa-test/src/main/java module/spring-boot-data-jpa/src/main/java module/spring-boot-data-ldap-test/src/main/java module/spring-boot-data-ldap/src/main/java module/spring-boot-data-mongodb-test/src/main/java module/spring-boot-data-mongodb/src/main/java module/spring-boot-data-neo4j-test/src/main/java module/spring-boot-data-neo4j/src/main/java module/spring-boot-data-r2dbc-test/src/main/java module/spring-boot-data-r2dbc/src/main/java module/spring-boot-data-redis-test/src/main/java module/spring-boot-data-redis/src/main/java module/spring-boot-data-rest/src/main/java module/spring-boot-devtools/src/main/java module/spring-boot-elasticsearch/src/main/java module/spring-boot-flyway/src/main/java module/spring-boot-freemarker/src/main/java module/spring-boot-graphql-test/src/main/java module/spring-boot-graphql/src/main/java module/spring-boot-groovy-templates/src/main/java module/spring-boot-grpc-client/src/main/java module/spring-boot-grpc-server/src/main/java module/spring-boot-grpc-test/src/main/java module/spring-boot-gson/src/main/java module/spring-boot-h2console/src/main/java module/spring-boot-hateoas/src/main/java module/spring-boot-hazelcast/src/main/java module/spring-boot-health/src/main/java module/spring-boot-hibernate/src/main/java module/spring-boot-http-client/src/main/java module/spring-boot-http-codec/src/main/java module/spring-boot-http-converter/src/main/java module/spring-boot-jackson/src/main/java module/spring-boot-jackson2/src/main/java module/spring-boot-jdbc-test/src/main/java module/spring-boot-jdbc/src/main/java module/spring-boot-jersey/src/main/java module/spring-boot-jetty/src/main/java module/spring-boot-jms/src/main/java module/spring-boot-jooq-test/src/main/java module/spring-boot-jooq/src/main/java module/spring-boot-jpa-test/src/main/java module/spring-boot-jpa/src/main/java module/spring-boot-jsonb/src/main/java module/spring-boot-kafka/src/main/java module/spring-boot-kotlinx-serialization-json/src/main/java module/spring-boot-ldap/src/main/java module/spring-boot-liquibase/src/main/java module/spring-boot-mail/src/main/java module/spring-boot-micrometer-metrics-test/src/main/java module/spring-boot-micrometer-metrics/src/main/java module/spring-boot-micrometer-observation/src/main/java module/spring-boot-micrometer-tracing-brave/src/main/java module/spring-boot-micrometer-tracing-opentelemetry/src/main/java module/spring-boot-micrometer-tracing-test/src/main/java module/spring-boot-micrometer-tracing/src/main/java module/spring-boot-mongodb/src/main/java module/spring-boot-mustache/src/main/java module/spring-boot-neo4j/src/main/java module/spring-boot-netty/src/main/java module/spring-boot-opentelemetry/src/main/java module/spring-boot-persistence/src/main/java module/spring-boot-pulsar/src/main/java module/spring-boot-quartz/src/main/java module/spring-boot-r2dbc/src/main/java module/spring-boot-rabbitmq/src/main/java module/spring-boot-reactor-netty/src/main/java module/spring-boot-reactor/src/main/java module/spring-boot-restclient-test/src/main/java module/spring-boot-restclient/src/main/java module/spring-boot-resttestclient/src/main/java module/spring-boot-rsocket-test/src/main/java module/spring-boot-rsocket/src/main/java module/spring-boot-security-oauth2-authorization-server/src/main/java module/spring-boot-security-oauth2-client/src/main/java module/spring-boot-security-oauth2-resource-server/src/main/java module/spring-boot-security-saml2/src/main/java module/spring-boot-security-test/src/main/java module/spring-boot-security/src/main/java module/spring-boot-sendgrid/src/main/java module/spring-boot-servlet/src/main/java module/spring-boot-session-data-redis/src/main/java module/spring-boot-session-jdbc/src/main/java module/spring-boot-session/src/main/java module/spring-boot-sql/src/main/java module/spring-boot-thymeleaf/src/main/java module/spring-boot-tomcat/src/main/java module/spring-boot-transaction/src/main/java module/spring-boot-validation/src/main/java module/spring-boot-web-server-test/src/main/java module/spring-boot-web-server/src/main/java module/spring-boot-webclient-test/src/main/java module/spring-boot-webclient/src/main/java module/spring-boot-webflux-test/src/main/java module/spring-boot-webflux/src/main/java module/spring-boot-webmvc-test/src/main/java module/spring-boot-webmvc/src/main/java module/spring-boot-webservices-test/src/main/java module/spring-boot-webservices/src/main/java module/spring-boot-websocket/src/main/java module/spring-boot-webtestclient/src/main/java module/spring-boot-zipkin/src/main/java; do
            if [ -f "$root/$relative.java" ]; then tracked=yes; fi
        done
        if [ "$tracked" = no ]; then printf '%s\n' "$relative" >> /tmp/generated-classes.txt; fi
    done
LC_ALL=C sort -u -o /tmp/generated-classes.txt /tmp/generated-classes.txt
echo "generated classes left out of the report: $(wc -l < /tmp/generated-classes.txt)"
stage=/tmp/report-classes
rm -rf "$stage" && mkdir -p "$stage"
find . -type d -path '*/build/classes/java/main' | LC_ALL=C sort > /tmp/report-dirs.txt
while IFS= read -r dir; do
    # Only the modules whose source folder is a production root: build logic (buildSrc) and the
    # other folders outside the roots are not part of the unit, so their classes stay out.
    rel=${dir#./}
    case "$rel" in build/classes/java/main) module="" ;; *) module=${rel%/build/classes/java/main} ;; esac
    if [ -n "$module" ]; then root="$module/src/main/java"; else root="src/main/java"; fi
    case " build-plugin/spring-boot-antlib/src/main/java build-plugin/spring-boot-gradle-plugin/src/main/java build-plugin/spring-boot-maven-plugin/src/main/java buildpack/spring-boot-buildpack-platform/src/main/java cli/spring-boot-cli/src/main/java configuration-metadata/spring-boot-configuration-metadata-changelog-generator/src/main/java configuration-metadata/spring-boot-configuration-metadata/src/main/java configuration-metadata/spring-boot-configuration-processor/src/main/java core/spring-boot-autoconfigure-processor/src/main/java core/spring-boot-autoconfigure/src/main/java core/spring-boot-docker-compose/src/main/java core/spring-boot-properties-migrator/src/main/java core/spring-boot-test-autoconfigure/src/main/java core/spring-boot-test/src/main/java core/spring-boot-testcontainers/src/main/java core/spring-boot/src/main/java loader/spring-boot-jarmode-tools/src/main/java loader/spring-boot-loader-tools/src/main/java loader/spring-boot-loader/src/main/java module/spring-boot-activemq/src/main/java module/spring-boot-actuator-autoconfigure/src/main/java module/spring-boot-actuator/src/main/java module/spring-boot-amqp-rabbitmq/src/main/java module/spring-boot-amqp/src/main/java module/spring-boot-artemis/src/main/java module/spring-boot-batch-data-mongodb/src/main/java module/spring-boot-batch-jdbc/src/main/java module/spring-boot-batch/src/main/java module/spring-boot-cache-test/src/main/java module/spring-boot-cache/src/main/java module/spring-boot-cassandra/src/main/java module/spring-boot-cloudfoundry/src/main/java module/spring-boot-couchbase/src/main/java module/spring-boot-data-cassandra-test/src/main/java module/spring-boot-data-cassandra/src/main/java module/spring-boot-data-commons/src/main/java module/spring-boot-data-couchbase-test/src/main/java module/spring-boot-data-couchbase/src/main/java module/spring-boot-data-elasticsearch-test/src/main/java module/spring-boot-data-elasticsearch/src/main/java module/spring-boot-data-jdbc-test/src/main/java module/spring-boot-data-jdbc/src/main/java module/spring-boot-data-jpa-test/src/main/java module/spring-boot-data-jpa/src/main/java module/spring-boot-data-ldap-test/src/main/java module/spring-boot-data-ldap/src/main/java module/spring-boot-data-mongodb-test/src/main/java module/spring-boot-data-mongodb/src/main/java module/spring-boot-data-neo4j-test/src/main/java module/spring-boot-data-neo4j/src/main/java module/spring-boot-data-r2dbc-test/src/main/java module/spring-boot-data-r2dbc/src/main/java module/spring-boot-data-redis-test/src/main/java module/spring-boot-data-redis/src/main/java module/spring-boot-data-rest/src/main/java module/spring-boot-devtools/src/main/java module/spring-boot-elasticsearch/src/main/java module/spring-boot-flyway/src/main/java module/spring-boot-freemarker/src/main/java module/spring-boot-graphql-test/src/main/java module/spring-boot-graphql/src/main/java module/spring-boot-groovy-templates/src/main/java module/spring-boot-grpc-client/src/main/java module/spring-boot-grpc-server/src/main/java module/spring-boot-grpc-test/src/main/java module/spring-boot-gson/src/main/java module/spring-boot-h2console/src/main/java module/spring-boot-hateoas/src/main/java module/spring-boot-hazelcast/src/main/java module/spring-boot-health/src/main/java module/spring-boot-hibernate/src/main/java module/spring-boot-http-client/src/main/java module/spring-boot-http-codec/src/main/java module/spring-boot-http-converter/src/main/java module/spring-boot-jackson/src/main/java module/spring-boot-jackson2/src/main/java module/spring-boot-jdbc-test/src/main/java module/spring-boot-jdbc/src/main/java module/spring-boot-jersey/src/main/java module/spring-boot-jetty/src/main/java module/spring-boot-jms/src/main/java module/spring-boot-jooq-test/src/main/java module/spring-boot-jooq/src/main/java module/spring-boot-jpa-test/src/main/java module/spring-boot-jpa/src/main/java module/spring-boot-jsonb/src/main/java module/spring-boot-kafka/src/main/java module/spring-boot-kotlinx-serialization-json/src/main/java module/spring-boot-ldap/src/main/java module/spring-boot-liquibase/src/main/java module/spring-boot-mail/src/main/java module/spring-boot-micrometer-metrics-test/src/main/java module/spring-boot-micrometer-metrics/src/main/java module/spring-boot-micrometer-observation/src/main/java module/spring-boot-micrometer-tracing-brave/src/main/java module/spring-boot-micrometer-tracing-opentelemetry/src/main/java module/spring-boot-micrometer-tracing-test/src/main/java module/spring-boot-micrometer-tracing/src/main/java module/spring-boot-mongodb/src/main/java module/spring-boot-mustache/src/main/java module/spring-boot-neo4j/src/main/java module/spring-boot-netty/src/main/java module/spring-boot-opentelemetry/src/main/java module/spring-boot-persistence/src/main/java module/spring-boot-pulsar/src/main/java module/spring-boot-quartz/src/main/java module/spring-boot-r2dbc/src/main/java module/spring-boot-rabbitmq/src/main/java module/spring-boot-reactor-netty/src/main/java module/spring-boot-reactor/src/main/java module/spring-boot-restclient-test/src/main/java module/spring-boot-restclient/src/main/java module/spring-boot-resttestclient/src/main/java module/spring-boot-rsocket-test/src/main/java module/spring-boot-rsocket/src/main/java module/spring-boot-security-oauth2-authorization-server/src/main/java module/spring-boot-security-oauth2-client/src/main/java module/spring-boot-security-oauth2-resource-server/src/main/java module/spring-boot-security-saml2/src/main/java module/spring-boot-security-test/src/main/java module/spring-boot-security/src/main/java module/spring-boot-sendgrid/src/main/java module/spring-boot-servlet/src/main/java module/spring-boot-session-data-redis/src/main/java module/spring-boot-session-jdbc/src/main/java module/spring-boot-session/src/main/java module/spring-boot-sql/src/main/java module/spring-boot-thymeleaf/src/main/java module/spring-boot-tomcat/src/main/java module/spring-boot-transaction/src/main/java module/spring-boot-validation/src/main/java module/spring-boot-web-server-test/src/main/java module/spring-boot-web-server/src/main/java module/spring-boot-webclient-test/src/main/java module/spring-boot-webclient/src/main/java module/spring-boot-webflux-test/src/main/java module/spring-boot-webflux/src/main/java module/spring-boot-webmvc-test/src/main/java module/spring-boot-webmvc/src/main/java module/spring-boot-webservices-test/src/main/java module/spring-boot-webservices/src/main/java module/spring-boot-websocket/src/main/java module/spring-boot-webtestclient/src/main/java module/spring-boot-zipkin/src/main/java " in *" $root "*) ;; *) continue ;; esac
    (cd "$dir" && find . -name '*.class' -printf '%P\n') > /tmp/report-rel.txt
    if [ -n "$filter" ]; then
        # The binary name of each class file (nested classes keep their $ part), kept when listed.
        awk 'NR==FNR { wanted[$0]=1; next }
             { name=$0; sub(/\.class$/, "", name); gsub(/\//, ".", name); if (name in wanted) print }' \
            "$filter" /tmp/report-rel.txt > /tmp/report-keep.txt
    else
        # A class file is left out when its top-level class (the name before any $) is generated.
        awk 'FILENAME == ARGV[1] { generated[$0]=1; next }
             { name=$0; sub(/\.class$/, "", name); sub(/\$.*/, "", name); if (!(name in generated)) print }' \
            /tmp/generated-classes.txt /tmp/report-rel.txt > /tmp/report-keep.txt
    fi
    if [ -s /tmp/report-keep.txt ]; then
        (cd "$dir" && tar -cf - -T /tmp/report-keep.txt) | tar -xf - -C "$stage"
    fi
done < /tmp/report-dirs.txt
echo "classes in the report: $(find "$stage" -name '*.class' | wc -l)"

sources=""
for root in build-plugin/spring-boot-antlib/src/main/java build-plugin/spring-boot-gradle-plugin/src/main/java build-plugin/spring-boot-maven-plugin/src/main/java buildpack/spring-boot-buildpack-platform/src/main/java cli/spring-boot-cli/src/main/java configuration-metadata/spring-boot-configuration-metadata-changelog-generator/src/main/java configuration-metadata/spring-boot-configuration-metadata/src/main/java configuration-metadata/spring-boot-configuration-processor/src/main/java core/spring-boot-autoconfigure-processor/src/main/java core/spring-boot-autoconfigure/src/main/java core/spring-boot-docker-compose/src/main/java core/spring-boot-properties-migrator/src/main/java core/spring-boot-test-autoconfigure/src/main/java core/spring-boot-test/src/main/java core/spring-boot-testcontainers/src/main/java core/spring-boot/src/main/java loader/spring-boot-jarmode-tools/src/main/java loader/spring-boot-loader-tools/src/main/java loader/spring-boot-loader/src/main/java module/spring-boot-activemq/src/main/java module/spring-boot-actuator-autoconfigure/src/main/java module/spring-boot-actuator/src/main/java module/spring-boot-amqp-rabbitmq/src/main/java module/spring-boot-amqp/src/main/java module/spring-boot-artemis/src/main/java module/spring-boot-batch-data-mongodb/src/main/java module/spring-boot-batch-jdbc/src/main/java module/spring-boot-batch/src/main/java module/spring-boot-cache-test/src/main/java module/spring-boot-cache/src/main/java module/spring-boot-cassandra/src/main/java module/spring-boot-cloudfoundry/src/main/java module/spring-boot-couchbase/src/main/java module/spring-boot-data-cassandra-test/src/main/java module/spring-boot-data-cassandra/src/main/java module/spring-boot-data-commons/src/main/java module/spring-boot-data-couchbase-test/src/main/java module/spring-boot-data-couchbase/src/main/java module/spring-boot-data-elasticsearch-test/src/main/java module/spring-boot-data-elasticsearch/src/main/java module/spring-boot-data-jdbc-test/src/main/java module/spring-boot-data-jdbc/src/main/java module/spring-boot-data-jpa-test/src/main/java module/spring-boot-data-jpa/src/main/java module/spring-boot-data-ldap-test/src/main/java module/spring-boot-data-ldap/src/main/java module/spring-boot-data-mongodb-test/src/main/java module/spring-boot-data-mongodb/src/main/java module/spring-boot-data-neo4j-test/src/main/java module/spring-boot-data-neo4j/src/main/java module/spring-boot-data-r2dbc-test/src/main/java module/spring-boot-data-r2dbc/src/main/java module/spring-boot-data-redis-test/src/main/java module/spring-boot-data-redis/src/main/java module/spring-boot-data-rest/src/main/java module/spring-boot-devtools/src/main/java module/spring-boot-elasticsearch/src/main/java module/spring-boot-flyway/src/main/java module/spring-boot-freemarker/src/main/java module/spring-boot-graphql-test/src/main/java module/spring-boot-graphql/src/main/java module/spring-boot-groovy-templates/src/main/java module/spring-boot-grpc-client/src/main/java module/spring-boot-grpc-server/src/main/java module/spring-boot-grpc-test/src/main/java module/spring-boot-gson/src/main/java module/spring-boot-h2console/src/main/java module/spring-boot-hateoas/src/main/java module/spring-boot-hazelcast/src/main/java module/spring-boot-health/src/main/java module/spring-boot-hibernate/src/main/java module/spring-boot-http-client/src/main/java module/spring-boot-http-codec/src/main/java module/spring-boot-http-converter/src/main/java module/spring-boot-jackson/src/main/java module/spring-boot-jackson2/src/main/java module/spring-boot-jdbc-test/src/main/java module/spring-boot-jdbc/src/main/java module/spring-boot-jersey/src/main/java module/spring-boot-jetty/src/main/java module/spring-boot-jms/src/main/java module/spring-boot-jooq-test/src/main/java module/spring-boot-jooq/src/main/java module/spring-boot-jpa-test/src/main/java module/spring-boot-jpa/src/main/java module/spring-boot-jsonb/src/main/java module/spring-boot-kafka/src/main/java module/spring-boot-kotlinx-serialization-json/src/main/java module/spring-boot-ldap/src/main/java module/spring-boot-liquibase/src/main/java module/spring-boot-mail/src/main/java module/spring-boot-micrometer-metrics-test/src/main/java module/spring-boot-micrometer-metrics/src/main/java module/spring-boot-micrometer-observation/src/main/java module/spring-boot-micrometer-tracing-brave/src/main/java module/spring-boot-micrometer-tracing-opentelemetry/src/main/java module/spring-boot-micrometer-tracing-test/src/main/java module/spring-boot-micrometer-tracing/src/main/java module/spring-boot-mongodb/src/main/java module/spring-boot-mustache/src/main/java module/spring-boot-neo4j/src/main/java module/spring-boot-netty/src/main/java module/spring-boot-opentelemetry/src/main/java module/spring-boot-persistence/src/main/java module/spring-boot-pulsar/src/main/java module/spring-boot-quartz/src/main/java module/spring-boot-r2dbc/src/main/java module/spring-boot-rabbitmq/src/main/java module/spring-boot-reactor-netty/src/main/java module/spring-boot-reactor/src/main/java module/spring-boot-restclient-test/src/main/java module/spring-boot-restclient/src/main/java module/spring-boot-resttestclient/src/main/java module/spring-boot-rsocket-test/src/main/java module/spring-boot-rsocket/src/main/java module/spring-boot-security-oauth2-authorization-server/src/main/java module/spring-boot-security-oauth2-client/src/main/java module/spring-boot-security-oauth2-resource-server/src/main/java module/spring-boot-security-saml2/src/main/java module/spring-boot-security-test/src/main/java module/spring-boot-security/src/main/java module/spring-boot-sendgrid/src/main/java module/spring-boot-servlet/src/main/java module/spring-boot-session-data-redis/src/main/java module/spring-boot-session-jdbc/src/main/java module/spring-boot-session/src/main/java module/spring-boot-sql/src/main/java module/spring-boot-thymeleaf/src/main/java module/spring-boot-tomcat/src/main/java module/spring-boot-transaction/src/main/java module/spring-boot-validation/src/main/java module/spring-boot-web-server-test/src/main/java module/spring-boot-web-server/src/main/java module/spring-boot-webclient-test/src/main/java module/spring-boot-webclient/src/main/java module/spring-boot-webflux-test/src/main/java module/spring-boot-webflux/src/main/java module/spring-boot-webmvc-test/src/main/java module/spring-boot-webmvc/src/main/java module/spring-boot-webservices-test/src/main/java module/spring-boot-webservices/src/main/java module/spring-boot-websocket/src/main/java module/spring-boot-webtestclient/src/main/java module/spring-boot-zipkin/src/main/java; do
    if [ -d "$root" ]; then sources="$sources --sourcefiles $root"; fi
done
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" report "$output/jacoco.exec" \
    --classfiles "$stage" $sources --name spring-boot --xml "$output/jacoco.xml"
java -XX:-UsePerfData -jar "$jacoco/jacococli.jar" execinfo "$output/jacoco.exec" \
    > "$output/execinfo.txt"
