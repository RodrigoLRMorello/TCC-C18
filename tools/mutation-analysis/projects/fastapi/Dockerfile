FROM python:3.11.17-slim@sha256:b7a9e5f6a93d6d4a31f129bbd4bdee69efccb6ded0fb230d78aafaf37af98377

ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PYTHONPATH=/workspace/repo/docs_src
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && dpkg-query -W > /opt/system-packages.txt

WORKDIR /opt/fastapi-input
COPY source.tar.gz /tmp/source.tar.gz
COPY requirements.lock upstream-requirements.txt /opt/inputs/
RUN tar -xzf /tmp/source.tar.gz --strip-components=1 \
    && python -m pip install --no-cache-dir -r /opt/inputs/requirements.lock \
    && python -m pip install --no-cache-dir --no-deps --no-build-isolation . \
    && python -m pip check \
    && python -c "import pathlib, site; pathlib.Path(site.getsitepackages()[0], 'fastapi-source.pth').write_text(\"import sys; sys.path.insert(0, '/workspace/repo')\\n\", encoding='utf-8')"
RUN python -m pip freeze --all > /opt/environment-freeze.txt
USER 65532:65532
WORKDIR /workspace/repo
