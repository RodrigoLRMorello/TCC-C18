# JaCoCo Java fixture

This fixture fixes Maven 3.9.13, Java 21, and JaCoCo 0.8.16 for T07. Its
Docker recipe warms the Maven repository while the image is built; the runtime
command uses that cache with `--offline`, a non-privileged user, and the common
OCI executor's disabled network.

`Selected.java` contains an inner class and a partially covered branch.
`Unselected.java` is the source that must disappear from the restricted report.
The XML files are deterministic report-shape fixtures for offline parser and
normalizer tests. They are not capability evidence. The
`JacocoOciIntegrationTests` test must complete on a Linux Docker daemon before
the recipe, filter binding, and native report can be treated as validated.
