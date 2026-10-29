FROM maven:3.9.13-eclipse-temurin-21@sha256:850d3575de1cf32ee99e6da31acd943242113ee9b7d320564784a30b2f9b0a42

USER root
ENV HOME=/tmp MAVEN_CONFIG=/opt/mutation-m2 MAVEN_OPTS=-Djava.io.tmpdir=/tmp
ENTRYPOINT []

WORKDIR /opt/commons-csv
COPY source.tar.gz /tmp/commons-csv-source.tar.gz
COPY pit-pom.xml /opt/mutation/pit-pom.xml
COPY run-pit /usr/local/bin/run-pit
RUN tar -xzf /tmp/commons-csv-source.tar.gz -C /opt/commons-csv \
    && chmod +x /usr/local/bin/run-pit \
    && mvn -B -Dmaven.repo.local=/opt/mutation-m2 test \
    && cp /opt/mutation/pit-pom.xml .mutation-pom.xml \
    && mvn -B -Dmaven.repo.local=/opt/mutation-m2 -f .mutation-pom.xml test-compile \
       org.pitest:pitest-maven:1.24.0:mutationCoverage \
       -Dpit.dryRun=true -DtargetClasses=org.apache.commons.csv.Lexer \
       -Dmutators=CONDITIONALS_BOUNDARY,NEGATE_CONDITIONALS,MATH \
       -DoutputFormats=XML \
    && chmod -R a+rX /opt/mutation-m2 /opt/mutation

USER 65532:65532
WORKDIR /workspace/repo
