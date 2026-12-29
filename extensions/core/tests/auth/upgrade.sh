#!/bin/bash
# Supply the legacy Keyring, codec and combined Core archives in that order.
# Use a disposable, offline container. Only the app can restore an approved PAM grant.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp "$1" "$tmp/keyring.deb"
cp "$2" "$tmp/codec.deb"
cp "$3" "$tmp/core.deb"
docker run --rm -i --pull=never --network none --platform linux/arm64 \
    -v "$tmp:/fixture:ro" tuxigami-keyring:test bash -euo pipefail <<'TEST'
test -f /.dockerenv
cd /fixture
lib=/usr/lib/tuxigami/keyring
useradd -m -s /bin/bash dev
mkdir -p /home/dev/.gnupg-tuxigami
echo sentinel >/home/dev/.gnupg-tuxigami/user-data
verify() {
    test "$(readlink -f /usr/bin/tuxigami)" = "$lib/tuxigami"
    test -x /usr/bin/git-credential-tuxigami
    test -x /usr/bin/tuxigami-askpass
    test -x "$lib/tuxigami-card"
    grep -qx sentinel /home/dev/.gnupg-tuxigami/user-data
    (cd "$lib" && sha256sum --status -c checksums)
    (cd /usr/lib/tuxigami/codec && sha256sum --status -c checksums)
}
dpkg -i keyring.deb codec.deb
verify
for mode in pam-off pam-on; do
    "$lib/configure" enable
    "$lib/configure" "$mode"
    apt-get --no-install-recommends -y install /fixture/core.deb
    test "$(dpkg-query -W -f='${db:Status-Status}' tuxigami-extensions-core)" = installed
    verify
    test ! -L /etc/sudoers.d/90-tuxigami
    test ! -e /etc/tuxigami/pam-enabled
    test ! -L /etc/kotux/init
    "$lib/configure" enable
    "$lib/configure" pam-on
    visudo -cf /etc/sudoers
    dpkg --purge tuxigami-extensions-core
    test ! -L /etc/sudoers.d/90-tuxigami
    test ! -e /etc/tuxigami/pam-enabled
    test ! -L /etc/kotux/init
    dpkg -i keyring.deb codec.deb
    verify
    echo "PASS combined upgrade from $mode without host authority, purge and legacy rollback"
done
TEST
