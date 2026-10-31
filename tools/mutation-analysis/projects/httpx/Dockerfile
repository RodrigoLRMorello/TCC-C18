FROM python:3.11.17-slim@sha256:b7a9e5f6a93d6d4a31f129bbd4bdee69efccb6ded0fb230d78aafaf37af98377

ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /opt/httpx-input
COPY source.tar.gz /tmp/httpx-source.tar.gz
COPY requirements.lock /opt/inputs/requirements.lock
RUN tar -xzf /tmp/httpx-source.tar.gz -C /opt/httpx-input \
    && python -m pip install --no-cache-dir -r /opt/inputs/requirements.lock \
    && python -m pip install --no-cache-dir --no-deps -e '.[brotli,cli,http2,socks,zstd]' \
    && python -m pip check \
    && python -c "import pathlib, site; pathlib.Path(site.getsitepackages()[0], 'httpx-source.pth').write_text(\"import sys; sys.path.insert(0, '/workspace/repo')\\n\", encoding='utf-8')"

COPY upstream-httpcore-1119.json apply-httpcore-cleanup.py check-cleanup-regression.py /opt/httpcore-diagnostic/
COPY regression/ /opt/httpcore-diagnostic/regression/
RUN python /opt/httpcore-diagnostic/check-cleanup-regression.py original \
    && python /opt/httpcore-diagnostic/apply-httpcore-cleanup.py \
    && python /opt/httpcore-diagnostic/check-cleanup-regression.py patched \
    && python -m pip check \
    && python -m pip freeze --all > /opt/environment-freeze.txt

WORKDIR /workspace/repo
USER 65532:65532
