# Coverage environment of spring-projects/spring-session (Gradle + JaCoCo 0.8.15). Every download is pinned: the base
# image by digest, each JaCoCo jar by its SHA-256 and the source by its commit. The Gradle
# distribution (wrapper) and the dependencies of the anchor are fetched once here, through the
# project's own wrapper, so that every condition runs offline (--offline) with a read-only
# dependency cache.
FROM eclipse-temurin@sha256:80f67fb3d6f76e2d817d98a4cc2a9cf05f054d4e6adc5e2144bde671d722e63f

RUN (getent group 1000 >/dev/null || groupadd --gid 1000 runner) \
    && (getent passwd 1000 >/dev/null || useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin runner)
RUN install -d -m 755 /opt/jacoco /opt/coverage /opt/gradle-home
ADD --chmod=644 \
    --checksum=sha256:fb5b0036a0899ea97edfa0fc2c7985b55f3f7c5695028163e5e60d4f3cf6075d \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar \
    /opt/jacoco/jacocoagent.jar
ADD --chmod=644 \
    --checksum=sha256:d2b74b20b415163c1f53261e7c5ef4445b788327094208ff821e0c2baf9bc8f1 \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.cli/0.8.15/org.jacoco.cli-0.8.15-nodeps.jar \
    /opt/jacoco/jacococli.jar
COPY --chmod=644 tcc.gradle /opt/coverage/tcc.gradle

RUN apt-get update -qq && apt-get install -y -qq openjdk-21-jdk-headless git >/dev/null && rm -rf /var/lib/apt/lists/*

ADD --keep-git-dir=false https://github.com/spring-projects/spring-session.git#645c5f6327cfe112633223dce44b78187c12bd67 /tmp/anchor
# Some dependencies are resolved only when a task runs (the Groovy and Kotlin compilers of a build),
# never by tccResolve: a profile can name tasks that run here too (testClasses), with network.
RUN cd /tmp/anchor \
    && GRADLE_USER_HOME=/opt/gradle-home ./gradlew --no-daemon -Dorg.gradle.unsafe.isolated-projects=false -Dorg.gradle.configuration-cache=false --continue \
        --init-script /opt/coverage/tcc.gradle --max-workers=4 tccResolve  \
    && rm -rf /tmp/anchor \
    && chmod -R a+rX /opt/gradle-home

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
ENTRYPOINT []
