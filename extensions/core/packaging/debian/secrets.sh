#!/bin/bash
# Run inside the offline Core builder. Only the .deb goes to stdout.
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1767225600
test "$(dpkg --print-architecture)" = arm64
grep -q '^13\.' /etc/debian_version
name=tuxigami-extensions-core
root=/tmp/package
lib=$root/usr/lib/tuxigami/keyring
doc=$root/usr/share/doc/$name
mkdir -p "$root"/{DEBIAN,etc/profile.d,usr/bin} "$lib" "$doc"
cc=(gcc -O2 -fstack-protector-strong -D_FORTIFY_SOURCE=3 -Wall -Wextra -Wno-unused-parameter -Werror -Wl,-z,now,-z,relro -Iprotocol)
"${cc[@]}" core/secrets/query.c -o "$lib/query"
install -m755 core/secrets/{init,configure} core/cli/tuxigami "$lib/"
install -m644 core/secrets/{openpgp,credentials}.py "$lib/"
printf '%s\n' "$VERSION" > "$lib/version"
install -m644 core/secrets/profile "$root/etc/profile.d/tuxigami-keyring.sh"
ln -s tuxigami "$lib/tuxigami-card"
for cmd in tuxigami tuxigami-askpass git-credential-tuxigami; do
    ln -s ../lib/tuxigami/keyring/tuxigami "$root/usr/bin/$cmd"
done
depends='libc6, python3, bash, util-linux'
optional=()
parts='secrets, cli'
if [[ -f core/device/device.py ]]; then
    install -m644 core/device/{device,relay,web_files}.py "$lib/"
    optional+=(device)
    parts+=', device'
fi
if [[ -f core/packaging/debian/auth.sh ]]; then
    source core/packaging/debian/auth.sh
    optional+=(auth)
    parts+=', auth'
fi
bash core/packaging/notices.sh "${optional[@]}" > "$doc/copyright"
printf '\n' >> "$doc/copyright"
cat LICENSES/glibc.txt >> "$doc/copyright"
if [[ -f core/packaging/debian/auth.sh ]]; then
    printf '\n' >> "$doc/copyright"
    cat LICENSES/Linux-PAM.txt >> "$doc/copyright"
fi
conflicts=tuxigami-keyring
if [[ -f codec.deb ]]; then
    test "$(dpkg-deb -f codec.deb Package)" = tuxigami-codec
    test "$(dpkg-deb -f codec.deb Architecture)" = arm64
    dpkg-deb -x codec.deb /tmp/git
    cp -a /tmp/git/usr/lib/tuxigami/codec "$root/usr/lib/tuxigami/"
    (cd "$root/usr/lib/tuxigami/codec" && sha256sum --status -c checksums)
    cat /tmp/git/usr/share/doc/tuxigami-codec/copyright >> "$doc/copyright"
    conflicts+=', tuxigami-codec'
    parts+=', git'
fi
test "$(wc -c < "$doc/copyright")" -le 32000
(cd "$lib" && sha256sum * > checksums)
# Keep epoch 1 for all future Core releases so 1.1 supersedes the private 1.2 trials.
cat >"$root/DEBIAN/control" <<EOF
Package: $name
Version: 1:$VERSION
Architecture: arm64
Maintainer: Tuxigami <support@tuxigami.com>
Description: Tuxigami Core extensions
Depends: $depends
Conflicts: $conflicts
Replaces: $conflicts
Provides: $conflicts
X-Tuxigami-Components: $parts
Section: utils
Priority: optional
EOF
cat >"$root/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = remove ]; then /usr/lib/tuxigami/keyring/configure disable; fi
EOF
chmod 755 "$root/DEBIAN/prerm"
dpkg-deb --root-owner-group -Zxz -z5 --build "$root" /tmp/core.deb >&2
cat /tmp/core.deb
