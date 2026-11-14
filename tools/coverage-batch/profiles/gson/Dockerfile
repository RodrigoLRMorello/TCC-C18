# Coverage environment of google/gson (Maven + JaCoCo 0.8.15). Every download is pinned: the base
# image by digest, each JaCoCo jar by its SHA-256 and the source by its commit. The Maven
# dependencies are resolved once here by running the suite of the anchor, so that every condition
# runs offline (-o) on top of this read-only repository.
FROM maven@sha256:99e61abcff91a9b1333463bd8451fb18495d6eba9250ac66a338b518f8278320

RUN install -d -m 755 /opt/jacoco /opt/coverage /opt/m2 /opt/maven-home
RUN (getent group 1000 >/dev/null || groupadd --gid 1000 runner) \
    && (getent passwd 1000 >/dev/null || useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin runner)
ADD --chmod=644 \
    --checksum=sha256:fb5b0036a0899ea97edfa0fc2c7985b55f3f7c5695028163e5e60d4f3cf6075d \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar \
    /opt/jacoco/jacocoagent.jar
ADD --chmod=644 \
    --checksum=sha256:d2b74b20b415163c1f53261e7c5ef4445b788327094208ff821e0c2baf9bc8f1 \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.cli/0.8.15/org.jacoco.cli-0.8.15-nodeps.jar \
    /opt/jacoco/jacococli.jar

ADD --keep-git-dir=false https://github.com/google/gson.git#57731049da3e415be3d5d34db1ca3b80f3c73810 /tmp/anchor
# MAVEN_OPTS may move the Maven user home into the image (-Duser.home=/opt/maven-home), so that what a
# build installs there during the prefetch, such as the JDKs of a toolchains plugin, is there offline.
RUN cd /tmp/anchor \
    && MAVEN_OPTS="${MAVEN_OPTS:-} " mvn -B -Dmaven.repo.local=/opt/m2 -Djacoco.skip=true -pl '!metrics,!test-graal-native-image,!test-jpms,!test-shrinker' \
        "-DargLine=-javaagent:/opt/jacoco/jacocoagent.jar=destfile=/tmp/prefetch.exec -XX:+EnableDynamicAgentLoading" \
        -Dmaven.test.failure.ignore=true test || true \
    && rm -rf /tmp/anchor /tmp/prefetch.exec \
    && chmod -R a+rX /opt/m2 /opt/maven-home

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
ENTRYPOINT []
