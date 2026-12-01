FROM temporal-analysis-commons-csv-coverage:20260923-r1

USER root
ENV HOME=/tmp MAVEN_OPTS=-Djava.io.tmpdir=/tmp GRADLE_USER_HOME=/opt/mutation-gradle-cache
ARG GRADLE_VERSION=8.14.3
RUN curl -fsSL --retry 3 https://downloads.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip -o /tmp/gradle.zip \
    && curl -fsSL --retry 3 https://downloads.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip.sha256 -o /tmp/gradle.sha256 \
    && printf '%s  /tmp/gradle.zip\n' "$(cat /tmp/gradle.sha256)" | sha256sum -c - \
    && cd /opt && jar xf /tmp/gradle.zip \
    && chmod +x /opt/gradle-${GRADLE_VERSION}/bin/gradle \
    && ln -s /opt/gradle-${GRADLE_VERSION}/bin/gradle /usr/local/bin/gradle
COPY . /opt/mutation-fixture
WORKDIR /opt/mutation-fixture
RUN gradle --no-daemon test pitest -PmutationFixturePrepare=true \
    && chmod -R a+rX /opt/mutation-gradle-cache
RUN cp run-gradle /usr/local/bin/mutation-gradle \
    && chmod 755 /usr/local/bin/mutation-gradle
USER 65532:65532
WORKDIR /workspace/repo
