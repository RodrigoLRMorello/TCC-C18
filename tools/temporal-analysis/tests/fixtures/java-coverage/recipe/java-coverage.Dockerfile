# Environment of the Java fixture of task T07: Temurin JDK 21, the JUnit console launcher and
# JaCoCo. Every download is pinned: the base image by digest and each jar by its SHA-256. JaCoCo
# publishes only SHA-1 on Maven Central; its SHA-256 was computed from jars whose SHA-1 matched.
FROM eclipse-temurin:21-jdk-noble@sha256:4d271cd5e0624598cf563342f47281b09cb364bc13acbbd7251f49f83470018d

# A file downloaded by ADD belongs to root with mode 600, and --chmod also applies to folders ADD
# creates by itself; the folders are created first so that an unprivileged user can enter them.
RUN install -d -m 755 /opt/jacoco /opt/junit /opt/coverage
ADD --chmod=644 \
    --checksum=sha256:fb5b0036a0899ea97edfa0fc2c7985b55f3f7c5695028163e5e60d4f3cf6075d \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar \
    /opt/jacoco/jacocoagent.jar
ADD --chmod=644 \
    --checksum=sha256:d2b74b20b415163c1f53261e7c5ef4445b788327094208ff821e0c2baf9bc8f1 \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.cli/0.8.15/org.jacoco.cli-0.8.15-nodeps.jar \
    /opt/jacoco/jacococli.jar
ADD --chmod=644 \
    --checksum=sha256:e62b96ac475dbcde8599ea905d088f65d90778f86e259b856a49fa5c4ea256ec \
    https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/6.1.3/junit-platform-console-standalone-6.1.3.jar \
    /opt/junit/junit-platform-console-standalone.jar
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
