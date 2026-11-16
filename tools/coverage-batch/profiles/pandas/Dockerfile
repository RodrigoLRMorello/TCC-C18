# Coverage environment of pandas-dev/pandas (coverage.py 7.16.1). The base image is pinned by digest, the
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

ADD --keep-git-dir=false https://github.com/pandas-dev/pandas.git#ecdb4258a39cdfc8ba70ce1aa3edda1615b1defc /tmp/anchor
RUN cd /tmp/anchor && python -m pip install -q -U pip >/dev/null 2>&1 || true; pip install --no-cache-dir uv && uv pip install --python /opt/venv/bin/python --no-cache --exclude-newer 2026-10-27T00:00:00Z '.[test]' 'python-dateutil<3' 'tzdata>=2023.3' && (pip uninstall -y -q uv || true) && pip list 2>/dev/null | grep -i -E '^(coverage|pytest|pytest-xdist|numpy|python-dateutil|tzdata|pandas) ' && python -c "import coverage, pytest, xdist; assert coverage.__version__ == '7.16.1', coverage.__version__" && cd /opt/venv/lib/python3.12/site-packages && find pandas \( -name '*.so' -o -name '_version_meson.py' \) > /tmp/so-list.txt && tar -cf /opt/coverage/generated-compiled.tar -T /tmp/so-list.txt && cd /tmp/anchor ; status=$? ; cd / && rm -rf /tmp/anchor ; chmod -R a+rX /opt/venv ; exit $status

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
