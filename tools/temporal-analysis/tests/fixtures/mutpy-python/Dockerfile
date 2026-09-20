FROM python:3.11.14-slim-bookworm

RUN python -m pip install --no-cache-dir \
        coverage==7.13.4 \
        MutPy==0.6.1 \
        pycares==4.11.0 \
        pycurl==7.47.0 \
        pytest==8.3.5 \
        twisted==26.4.0 && \
       groupadd --gid 65532 temporal && \
       useradd --uid 65532 --gid 65532 --no-create-home --shell /usr/sbin/nologin temporal

COPY --chmod=0555 temporal_analysis/mutpy_native.py /opt/temporal-analysis/mutpy_native.py
COPY --chmod=0555 tests/fixtures/mutpy-python/qualification_probe.py /opt/temporal-analysis/qualification_probe.py

ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=UTC

USER 65532:65532
WORKDIR /workspace
