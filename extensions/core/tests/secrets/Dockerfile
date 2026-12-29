# Debian 13.8, ARM64. Recheck the runtime objects before changing these pins.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS builder
# Only the dated archives may have expired Release metadata. Keep Debian
# signature and package hash checks, and fail on a partial index refresh.
RUN set -eu; test "$(dpkg --print-architecture)" = arm64; \
    sed -i -E 's|deb.debian.org/(debian(-security)?)|snapshot.debian.org/archive/\1/20261222T200000Z|; /Types: deb/a Check-Valid-Until: no' /etc/apt/sources.list.d/debian.sources; \
    apt-get --error-on=any update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        gcc=4:14.2.0-1 gcc-14=14.2.0-19 binutils=2.44-3 libc6-dev=2.41-12+deb13u6 \
        libpam0g-dev=1.7.0-5 dpkg-dev=1.22.22; \
    dpkg-query -W -f='${binary:Package}=${Version}\n' | LC_ALL=C sort >/tmp/builder.lock; \
    echo '618ddce77b63a4bcbbeecfb76502105cf0e264bf053b83526b5ae61f5310d621  /tmp/builder.lock' | sha256sum -c -; \
    rm -rf /var/lib/apt/lists/* /tmp/builder.lock
FROM builder AS test
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    sudo python3 python3-cryptography gpg gpg-agent openssh-client openssh-server git \
    && rm -rf /var/lib/apt/lists/*
