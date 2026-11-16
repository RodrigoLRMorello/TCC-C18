# Coverage environment of spring-projects/spring-security (Gradle + JaCoCo 0.8.15). Every download is pinned: the base
# image by digest, each JaCoCo jar by its SHA-256 and the source by its commit. The Gradle
# distribution (wrapper) and the dependencies of the anchor are fetched once here, through the
# project's own wrapper, so that every condition runs offline (--offline) with a read-only
# dependency cache.
FROM eclipse-temurin@sha256:95e350ad1eb738f943e141640f7e3d797e483359a3b33c3864255bfd1ad71f8a

RUN (getent group 1000 >/dev/null || groupadd --gid 1000 runner) \
    && (getent passwd 1000 >/dev/null || useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin runner)
RUN install -d -m 755 /opt/jacoco /opt/coverage /opt/gradle-home /opt/maven-home
ADD --chmod=644 \
    --checksum=sha256:fb5b0036a0899ea97edfa0fc2c7985b55f3f7c5695028163e5e60d4f3cf6075d \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.agent/0.8.15/org.jacoco.agent-0.8.15-runtime.jar \
    /opt/jacoco/jacocoagent.jar
ADD --chmod=644 \
    --checksum=sha256:d2b74b20b415163c1f53261e7c5ef4445b788327094208ff821e0c2baf9bc8f1 \
    https://repo1.maven.org/maven2/org/jacoco/org.jacoco.cli/0.8.15/org.jacoco.cli-0.8.15-nodeps.jar \
    /opt/jacoco/jacococli.jar
COPY --chmod=644 tcc.gradle /opt/coverage/tcc.gradle

# A profile can add packages, such as another JDK that a task of the build asks for as its toolchain
# (Gradle finds the JDKs under /usr/lib/jvm, and cannot download one offline).
RUN apt-get update -qq && apt-get install -y -qq openjdk-21-jdk-headless git  >/dev/null && rm -rf /var/lib/apt/lists/*

ADD --keep-git-dir=false https://github.com/spring-projects/spring-security.git#69927a0e79cbbf99075172010db725287cc450e3 /tmp/anchor
# Some dependencies are resolved only when a task runs (the Groovy and Kotlin compilers of a build),
# never by tccResolve: a profile can name tasks that run here too (testClasses), with network.
# The source comes without its Git folder, and some of those tasks (the jar manifests of
# junit-framework) ask Git for the revision: a throwaway repository is made, as in the conditions.
# A profile can also keep files those tasks build and the offline build cannot make (the JavaScript
# bundle of spring-security, built by npm): coverage.sh puts them back in the copy before Gradle runs.
RUN cd /tmp/anchor \
    && (git init -q && git add -A && git -c user.email=tcc@local -c user.name=tcc commit -qm anchor >/dev/null 2>&1 || true) \
    && GRADLE_USER_HOME=/opt/gradle-home ./gradlew --no-daemon -Dorg.gradle.unsafe.isolated-projects=false -Dorg.gradle.configuration-cache=false --continue \
        --init-script /opt/coverage/tcc.gradle  tccResolve :spring-security-javascript:npm_run_assemble testClasses \
    && if [ -n "javascript/build/dist" ]; then tar -cf /opt/coverage/prebuilt.tar javascript/build/dist; fi \
    && rm -rf /tmp/anchor \
    && chmod -R a+rX /opt/gradle-home /opt/maven-home

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
ENTRYPOINT []
