#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
version=${1:?Pass the package version}
[[ $version =~ ^[0-9]+[.][0-9]+[.][0-9]+-[0-9]+$ ]]
tmp=$(mktemp -d .local/test.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
cp ".local/packages/tuxigami-extensions-core_${version}_arm64.deb" "$tmp/core.deb"
files=(core/tests/secrets core/secrets core/cli core/tests/cli)
if [[ -d core/device ]]; then files+=(core/device core/tests/device); fi
if [[ -d core/tests/auth ]]; then files+=(core/tests/auth); fi
COPYFILE_DISABLE=1 tar --no-xattrs -cf - "${files[@]}" -C "$tmp" core.deb |
    docker run --rm --pull=never --network none --platform linux/arm64 -i -e VERSION="$version" \
    tuxigami-keyring:test bash -ec 'cd /tmp; tar xf -; bash core/tests/secrets/guest.sh'
