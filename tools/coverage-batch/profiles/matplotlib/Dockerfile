# Coverage environment of matplotlib/matplotlib (coverage.py 7.16.1). The base image is pinned by digest, the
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

ADD --keep-git-dir=false https://github.com/matplotlib/matplotlib.git#39b27ddaafe636f06776a2044b5df05d07648dc4 /tmp/anchor
RUN cd /tmp/anchor && python -m pip install -q -U pip >/dev/null 2>&1 || true; pip install --no-cache-dir --group tests >/dev/null 2>&1 || true; pip install --no-cache-dir ".[test]" || pip install --no-cache-dir ".[tests]" || pip install --no-cache-dir ".[dev]" || pip install --no-cache-dir . || true; for f in requirements-dev.txt requirements_dev.txt requirements-test.txt test-requirements.txt requirements/test.txt requirements/dev.txt requirements/tests.txt requirements/tests-pinned.txt requirements/dev-pinned.txt; do [ -f "$f" ] && pip install --no-cache-dir -r "$f" || true; done; true ; status=$? ; cd / && rm -rf /tmp/anchor ; chmod -R a+rX /opt/venv ; exit $status

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
