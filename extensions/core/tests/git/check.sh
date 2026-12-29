#!/bin/bash
# Build the companion, then compare Git with and without it in an offline
# Debian container. A stand-in replaces the kernel's decoder there.
set -euo pipefail
archive=${1:?Pass zlib-1.3.1.tar.gz}
archive=$(cd "$(dirname "$archive")" && pwd)/$(basename "$archive")
cd "$(dirname "$0")/../../.."
export COPYFILE_DISABLE=1 EXTENSIONS_BUILDER=${EXTENSIONS_BUILDER:-tuxigami-keyring:builder}
mkdir -p .local
log=$(mktemp .local/git-build.XXXXXXXX)
trap 'rm -f "$log" .local/packages/tuxigami-codec_0.0.0-1_arm64.deb' EXIT
${PYTHON:-python3} -B core/packaging/debian/git.py "$archive" --version 0.0.0-1 >"$log" 2>&1 || { cat "$log" >&2; exit 1; }
if grep warning: "$log" >&2; then exit 1; fi
tar --no-xattrs -cf - core/tests/git protocol/{kernel-inflate,inflate,query}.h core/accelerators/git/launch.c \
    -C .local/packages tuxigami-codec_0.0.0-1_arm64.deb -C "$(dirname "$archive")" zlib-1.3.1.tar.gz |
    docker run --rm --network=none --pull=never --platform=linux/arm64 -i \
        tuxigami-keyring:test bash -ec 'mkdir /work; cd /work; tar xf -; bash core/tests/git/prepare.sh'
