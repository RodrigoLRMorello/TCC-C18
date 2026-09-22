# Environment of the Python fixture of task T10: Python 3.12, coverage.py and pytest. Every
# download is pinned: the base image by digest and every wheel by its SHA-256, resolved with
# pip download inside this same image, so pip can install with --require-hashes.
FROM python:3.12-slim@sha256:2f17fc044b579bab302c2e8054d3a686e2cb9a83de48e70534b94cd8ebbe06a9

# COPY --chmod also applies to the folders it creates, so the folder is created first with a
# mode an unprivileged user can enter.
RUN install -d -m 755 /opt/coverage
COPY --chmod=644 requirements.txt coveragerc /opt/coverage/
RUN pip install --no-cache-dir --no-deps --require-hashes \
    --root-user-action=ignore -r /opt/coverage/requirements.txt
COPY --chmod=755 coverage.sh /opt/coverage/coverage.sh
