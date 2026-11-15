# Coverage environment of pydantic/pydantic (coverage.py 7.16.1). The base image is pinned by digest, the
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

ADD --keep-git-dir=false https://github.com/pydantic/pydantic.git#8459f597aac7f86bf44338b7a140010f9471368f /tmp/anchor
RUN cd /tmp/anchor && python -m pip install -q -U pip >/dev/null 2>&1 || true; pip install --no-cache-dir uv && uv export --frozen --all-packages --group testing-extra --all-extras --no-emit-workspace --no-hashes --python 3.12 -o /tmp/locked.txt && grep -v -E '^(coverage|pytest-cov)==' /tmp/locked.txt > /tmp/locked-kept.txt && pip install --no-cache-dir --no-deps -r /tmp/locked-kept.txt && curl -sSf https://sh.rustup.rs | sh -s -- -y -q --profile minimal --default-toolchain stable && PATH=$HOME/.cargo/bin:$PATH rustc --version && PATH=$HOME/.cargo/bin:$PATH MATURIN_PEP517_ARGS='--profile dev' CARGO_BUILD_JOBS=4 pip install --no-cache-dir --no-deps ./pydantic-core && pip install --no-cache-dir --no-deps . && rm -rf $HOME/.cargo $HOME/.rustup && pip uninstall -y -q uv && python -c "import coverage; assert coverage.__version__ == '7.16.1', coverage.__version__" ; status=$? ; cd / && rm -rf /tmp/anchor ; chmod -R a+rX /opt/venv ; exit $status

COPY --chmod=644 deselected-tests.txt /opt/coverage/deselected-tests.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
