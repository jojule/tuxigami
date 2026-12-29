#!/bin/bash
# Build Core from a selected snapshot. Only pass a codec built from the matching Git topic.
set -euo pipefail
version=${1:?Pass a numeric package version including revision}
[[ $version =~ ^[0-9]+[.][0-9]+[.][0-9]+-[0-9]+$ ]] || exit 2
cd "$(dirname "$0")/../.."
mkdir -p .local/packages
out=.local/packages/tuxigami-extensions-core_${version}_arm64.deb
tmp=$(mktemp -d .local/core.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
files=(LICENSE LICENSES/Kotux-supervisor.txt LICENSES/glibc.txt core/packaging/notices.sh protocol/{query,keyring}.h core/cli/{tuxigami,LICENSE,NOTICE} core/secrets/{credentials.py,init,configure,query.c,profile,openpgp.py,NOTICE,LICENSE} core/packaging/debian/secrets.sh)
if [[ -d core/device ]]; then
    files+=(core/device/{device.py,relay.py,web_files.py,NOTICE,LICENSE})
fi
if [[ -f core/packaging/debian/auth.sh ]]; then
    files+=(LICENSES/Linux-PAM.txt core/auth/{pam.c,pam.conf,login.c,sudoers,NOTICE,LICENSE} core/packaging/debian/auth.sh)
fi
if [[ -n ${2:-} ]]; then cp "$2" "$tmp/codec.deb"; files+=(-C "$tmp" codec.deb); fi
COPYFILE_DISABLE=1 tar --no-xattrs -cf - "${files[@]}" |
    docker run --rm --pull=never --network none --platform linux/arm64 -i -e VERSION="$version" \
    "${EXTENSIONS_BUILDER:-tuxigami-keyring:builder}" bash -ec 'mkdir /build; cd /build; tar xf -; bash core/packaging/debian/secrets.sh' >"$tmp/core.deb"
mv "$tmp/core.deb" "$out"
shasum -a 256 "$out"
