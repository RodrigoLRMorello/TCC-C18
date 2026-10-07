# Environment of the tornado unit (task T10 pattern): Python 3.12 and coverage.py. Every
# download is pinned: the base image by digest and every wheel by its SHA-256, resolved with
# pip download inside this same image, so pip can install with --require-hashes.
FROM python:3.12-slim@sha256:2f17fc044b579bab302c2e8054d3a686e2cb9a83de48e70534b94cd8ebbe06a9

# COPY --chmod also applies to the folders it creates, so the folder is created first with a
# mode an unprivileged user can enter.
# The unprivileged user the executor runs as (1000:1000) needs a passwd entry: a test of the suite
# asks getpass.getuser(), which fails for a uid without a name.
RUN groupadd --gid 1000 runner && useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin runner
RUN install -d -m 755 /opt/coverage
COPY --chmod=644 requirements.txt coveragerc /opt/coverage/
RUN pip install --no-cache-dir --no-deps --require-hashes \
    --root-user-action=ignore -r /opt/coverage/requirements.txt
COPY --chmod=755 coverage.sh tornado_junit.py /opt/coverage/
