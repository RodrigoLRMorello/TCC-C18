# Coverage environment of nvbn/thefuck (coverage.py 7.16.1). The base image is pinned by digest, the
# test tools by hash (requirements.txt) and the source by its commit. The dependencies of the
# project are installed once here, from the anchor, into /opt/venv; the project itself is not
# installed (the conditions import it from the repository copy through PYTHONPATH), so what the
# suite imports is exactly what the windows select.
FROM python@sha256:8f6593e62e991b818dc28750c0c67c340046a70ab5cf79df52116005ec9cbf56

RUN (getent group 1000 >/dev/null || groupadd --gid 1000 runner) \
    && (getent passwd 1000 >/dev/null || useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin runner)
RUN install -d -m 755 /opt/coverage
COPY --chmod=644 requirements.txt coveragerc /opt/coverage/
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --no-deps --require-hashes -r /opt/coverage/requirements.txt
ENV PATH=/opt/venv/bin:$PATH

ADD --keep-git-dir=false https://github.com/nvbn/thefuck.git#c7e7e1d884d3bb241ea6448f72a989434c2a35ec /tmp/anchor
RUN cd /tmp/anchor && pip install --no-cache-dir 'pytest<9' psutil colorama six decorator pyte pytest-mock mock pexpect pytest-benchmark ; status=$? ; cd / && rm -rf /tmp/anchor ; chmod -R a+rX /opt/venv ; exit $status

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
