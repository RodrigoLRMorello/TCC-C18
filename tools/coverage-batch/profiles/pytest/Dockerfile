# Coverage environment of pytest-dev/pytest (coverage.py 7.16.1). The base image is pinned by digest, the
# test tools by hash (requirements.txt) and the source by its commit. The dependencies of the
# project are installed once here, from the anchor, into /opt/venv; the project itself is not
# installed (the conditions import it from the repository copy through PYTHONPATH), so what the
# suite imports is exactly what the windows select.
FROM python@sha256:0d0db5b17f11b1b7d1aafa74ceadaa64ba0944b267ff6fc22008a197acd6b9ad

RUN (getent group 1000 >/dev/null || groupadd --gid 1000 runner) \
    && (getent passwd 1000 >/dev/null || useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin runner)
RUN install -d -m 755 /opt/coverage
COPY --chmod=644 requirements.txt coveragerc /opt/coverage/
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --no-deps --require-hashes -r /opt/coverage/requirements.txt
ENV PATH=/opt/venv/bin:$PATH

ADD --keep-git-dir=false https://github.com/pytest-dev/pytest.git#41d12cdbb4a35a7877768d93d8dc50a9117a8d8c /tmp/anchor
RUN cd /tmp/anchor && python -m pip install -q -U pip >/dev/null 2>&1 || true; SETUPTOOLS_SCM_PRETEND_VERSION=9.2.0.dev422+g41d12cdbb pip install --no-cache-dir '.[dev]' && mkdir -p /opt/coverage/generated && cp src/_pytest/_version.py /opt/coverage/generated/ && python -c "import coverage; assert coverage.__version__ == '7.16.1', coverage.__version__" ; status=$? ; cd / && rm -rf /tmp/anchor ; chmod -R a+rX /opt/venv ; exit $status

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
