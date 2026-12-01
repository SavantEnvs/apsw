# syntax=docker/dockerfile:1.7
#
# Commit image for apsw (rogerbinns/apsw): a CPython C extension wrapping SQLite. build.sh
# compiles the extension from THIS checkout (src/apsw.c unity build + the SQLite amalgamation,
# and src/unicode.c) twice: once with ASan+UBSan+SanCov for the Atheris harnesses, once with
# normal flags for the functional oracle (mayhem/test.sh).
#
# Build (from the repo root):
#   DOCKER_BUILDKIT=1 docker build -f mayhem/Dockerfile --build-arg COMMIT=$(git rev-parse HEAD) -t apsw-commit:test .

FROM ghcr.io/savantenvs/base:20261023

ARG COMMIT
ARG REPO_URL
ARG SOURCE_DATE_EPOCH
ARG SANITIZER_FLAGS
ARG COVERAGE_FLAGS=
ARG MAYHEM_JOBS=

USER root
# Python headers + setuptools (offline build of the extension) from apt (pinned via
# SOURCE_DATE_EPOCH by the base); Atheris (prebuilt cp313 wheel) pinned by version.
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-dev python3-setuptools \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --break-system-packages atheris==3.1.0

# The SQLite amalgamation apsw 3.54.1.0 builds against (what `setup.py fetch --sqlite` would
# download; sha256 from upstream's own `checksums` file). Cached read-only so build.sh runs offline.
RUN set -eux; d=/opt/toolchains/deps/sqlite-3.54.1; mkdir -p "$d/src"; \
    curl -fsSL https://sqlite.org/2026/sqlite-autoconf-3540100.tar.gz -o /tmp/sqlite.tgz; \
    echo "926ef8d3eab93fbf6e06011901273eec076b25594a4e1cdadd50c987f4f6d64e  /tmp/sqlite.tgz" | sha256sum -c -; \
    tar -xzf /tmp/sqlite.tgz -C "$d/src" --strip-components=1; rm /tmp/sqlite.tgz; \
    chmod -R a+rX,a-w "$d"

USER mayhem
WORKDIR /mayhem
COPY --chown=2000:2000 . /mayhem

RUN if [ -x /opt/mayhem/ccache/prefill ]; then /opt/mayhem/ccache/prefill bash mayhem/build.sh; \
    else bash mayhem/build.sh; fi

RUN if [ -f mayhem/test.sh ]; then bash mayhem/test.sh; else echo "no mayhem/test.sh"; fi

LABEL org.opencontainers.image.source="${REPO_URL}" \
      org.opencontainers.image.revision="${COMMIT}" \
      rlenv.tier="commit" \
      rlenv.source_date_epoch="${SOURCE_DATE_EPOCH}" \
      rlenv.user="mayhem"

USER mayhem
WORKDIR /mayhem
