# Environment of the commons-csv unit: Maven 3.9.16 on Temurin JDK 21.0.12 and JaCoCo 0.8.15.
# Every download is pinned: the base image by digest, each JaCoCo jar by its SHA-256 (the same
# jars as the Java fixture of task T07) and the source of the anchor by its commit. The Maven
# dependencies are resolved once here, by running the suite of the anchor, so that every
# condition runs offline (-o) on top of this read-only repository.
FROM maven@sha256:99e61abcff91a9b1333463bd8451fb18495d6eba9250ac66a338b518f8278320

# A file downloaded by ADD belongs to root with mode 600, and --chmod also applies to folders ADD
# creates by itself; the folders are created first so that an unprivileged user can enter them.
RUN install -d -m 755 /opt/jacoco /opt/coverage /opt/m2
ADD --chmod=644 \
    --checksum=sha256:fb5b0036a0899ea97edfa0fc2c7985b55f3f7c5695028163e5e60d4f3cf6075d \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar \
    /opt/jacoco/jacocoagent.jar
ADD --chmod=644 \
    --checksum=sha256:d2b74b20b415163c1f53261e7c5ef4445b788327094208ff821e0c2baf9bc8f1 \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.cli/0.8.15/org.jacoco.cli-0.8.15-nodeps.jar \
    /opt/jacoco/jacococli.jar

# The anchor, only to fill the Maven repository with what its build and its suite need; the
# same options as the driver, so that the same plugins are resolved. The source is removed.
ADD --keep-git-dir=false \
    https://github.com/apache/commons-csv.git#26f2e869625ba102f5b6386d9799817e523637f7 /tmp/anchor
RUN cd /tmp/anchor \
    && mvn -B -Dmaven.repo.local=/opt/m2 -Djacoco.skip=true \
        "-DargLine=-javaagent:/opt/jacoco/jacocoagent.jar=destfile=/tmp/prefetch.exec -XX:+EnableDynamicAgentLoading" \
        test \
    && rm -rf /tmp/anchor /tmp/prefetch.exec \
    && chmod -R a+rX /opt/m2

COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
# The entrypoint of the base image copies settings into /root/.m2, which a read-only root file
# system and an unprivileged user cannot do; the driver needs nothing from it.
ENTRYPOINT []
