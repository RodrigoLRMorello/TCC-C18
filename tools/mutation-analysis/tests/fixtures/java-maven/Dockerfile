FROM temporal-analysis-commons-csv-coverage:20260923-r1

USER root
ENV HOME=/tmp MAVEN_CONFIG=/opt/mutation-m2 MAVEN_OPTS=-Djava.io.tmpdir=/tmp
COPY . /opt/mutation-fixture
WORKDIR /opt/mutation-fixture
RUN mvn -B -Dmaven.repo.local=/opt/mutation-m2 test \
    org.pitest:pitest-maven:1.24.0:mutationCoverage \
    '-DtargetClasses=a.Foo,a.Foo$Inner' \
    -Dmutators=CONDITIONALS_BOUNDARY,NEGATE_CONDITIONALS,MATH \
    -Dpit.dryRun=true -DoutputFormats=XML \
    && chmod -R a+rX /opt/mutation-m2
USER 65532:65532
WORKDIR /workspace/repo
