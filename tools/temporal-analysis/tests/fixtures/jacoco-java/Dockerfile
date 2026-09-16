FROM maven:3.9.13-eclipse-temurin-21-noble

COPY pom.xml /opt/jacoco-fixture/pom.xml
COPY src /opt/jacoco-fixture/src
COPY jacoco-settings-full.xml /opt/jacoco-fixture/jacoco-settings-full.xml

RUN mkdir -p /opt/temporal-analysis-m2 /home/temporal \
    && mvn --file /opt/jacoco-fixture/pom.xml --batch-mode \
      -Dmaven.repo.local=/opt/temporal-analysis-m2 \
      --settings /opt/jacoco-fixture/jacoco-settings-full.xml \
      -Djacoco.output.directory=/tmp/jacoco-fixture-report \
      -Dpit.skip=true \
      test org.codehaus.mojo:exec-maven-plugin:3.5.0:help \
      org.pitest:pitest-maven:mutationCoverage jacoco:report \
    && chmod -R a+rX /opt/temporal-analysis-m2 \
    && chown -R 65532:65532 /home/temporal

ENV HOME=/workspace/repo
ENV MAVEN_CONFIG=/workspace/repo/.m2
ENV MAVEN_OPTS=-Djava.io.tmpdir=/workspace/repo/.temporal-tmp
