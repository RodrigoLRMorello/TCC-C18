FROM maven:3.9.13-eclipse-temurin-21@sha256:850d3575de1cf32ee99e6da31acd943242113ee9b7d320564784a30b2f9b0a42

USER root
ENV HOME=/tmp MAVEN_CONFIG=/opt/mutation-m2 MAVEN_OPTS=-Djava.io.tmpdir=/tmp
ENTRYPOINT []
WORKDIR /opt/commons-text
COPY source.tar.gz /tmp/source.tar.gz
COPY pit-pom.xml /opt/mutation/pit-pom.xml
COPY disable-memory-test.patch disable-network-tests.patch original-tests.sha256 adapted-tests.sha256 prepare-tests /opt/mutation/
COPY run-maven /usr/local/bin/run-maven
COPY run-pit /usr/local/bin/run-pit
RUN tar -xzf /tmp/source.tar.gz --strip-components=1 \
    && chmod +x /opt/mutation/prepare-tests /usr/local/bin/run-maven /usr/local/bin/run-pit \
    && run-maven -B -Dmaven.repo.local=/opt/mutation-m2 test \
    && cp /opt/mutation/pit-pom.xml .mutation-pom.xml \
    && run-maven -B -Dmaven.repo.local=/opt/mutation-m2 -f .mutation-pom.xml test-compile \
       org.pitest:pitest-maven:1.24.0:mutationCoverage \
       -Dpit.dryRun=true \
       -DtargetClasses=org.apache.commons.text.StringSubstitutor \
       -DtargetTests=org.apache.commons.text.StringSubstitutorTest -DoutputFormats=XML \
    && chmod -R a+rX /opt/mutation-m2 /opt/mutation

USER 65532:65532
WORKDIR /workspace/repo
