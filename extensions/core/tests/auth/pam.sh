#!/bin/bash
set -euo pipefail
test -f /.dockerenv
lib=/usr/lib/tuxigami/keyring
test ! -e /etc/sudoers.d/90-tuxigami
"$lib/configure" pam-on
visudo -cf /etc/sudoers
test -f /etc/tuxigami/pam-enabled
test "$(readlink /etc/sudoers.d/90-tuxigami)" = "$lib/sudoers"
"$lib/configure" pam-off
test ! -e /etc/sudoers.d/90-tuxigami
test ! -e /etc/tuxigami/pam-enabled

# Command permission never installs the interactive login supervisor.
sha256sum /etc/pam.d/{chsh,chfn,common-auth,sudo} >/tmp/pam.before
echo '# custom' >>/etc/pam.d/chfn
if "$lib/configure" pam-commands; then exit 1; fi
test ! -e /etc/sudoers.d/90-tuxigami
! grep -q pam_tuxigami /etc/pam.d/chsh
sed -i '$d' /etc/pam.d/chfn
"$lib/configure" pam-commands
"$lib/configure" pam-commands
test ! -e /etc/tuxigami/pam-enabled
visudo -c
for file in /etc/pam.d/{chsh,chfn}; do
    test "$(grep -c pam_tuxigami "$file")" = 1
done
"$lib/configure" pam-off
sha256sum -c /tmp/pam.before
test ! -e /etc/sudoers.d/90-tuxigami
"$lib/configure" pam-commands
"$lib/configure" disable
sha256sum -c /tmp/pam.before
"$lib/configure" enable
echo 'PASS separate command approval, conflict, repeat activation, removal and recovery'
