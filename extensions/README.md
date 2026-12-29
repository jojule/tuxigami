# Tuxigami Core 1.1 for Debian 13 ARM64

Open Machine → Extensions in Tuxigami to install, update, disable or remove Core on this disk. Restart Linux after installation to start the agent. Use `tuxigami --help` to see the available commands.

Core 1:1.1.0-9 includes the commands, device connections, Secrets, optional approval for sudo and account changes and Git decompression. Installing Core leaves command approval off. Terminal protection is separate. See [authentication](core/auth/README.md). The [Git compatibility file](core/accelerators/git/compatibility.json) identifies the supported Git and zlib files. Keep Debian up to date. A change to either file can require an extension update to enable acceleration.

After updating Core, halt and restart Linux to load the new agent. In Settings you can link an existing OpenPGP public certificate to the approved YubiKey slots for this disk. SSH now supports RSA-2048 authentication slots with RSA-SHA2-256 or RSA-SHA2-512. See [Secrets and YubiKey setup](core/secrets/README.md).

## Rebuilding

Run these commands from `extensions/` with Python 3.12 and Docker on ARM64. Set `INPUTS` to the absolute directory containing the [zlib archive](core/accelerators/git/README.md). The build checks its digest. Use a clean source tree. Download [zlib 1.3.1](https://zlib.net/fossils/zlib-1.3.1.tar.gz) into that directory. Its SHA-256 is `9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23`.

The [Dockerfile](core/tests/secrets/Dockerfile) fixes the base by digest and uses the Debian and Debian Security snapshots at `20261222T200000Z`. It checks the complete installed package list against a SHA-256 digest. Only snapshot metadata age checking is skipped for those historical indexes. Debian signature verification remains on. The compiler and packaging steps run offline. Use the builder for this reproduction only.

```sh
export EXTENSIONS_BUILDER=tuxigami-core:1.1.0-9-builder
docker build --pull --no-cache --platform linux/arm64 -t "$EXTENSIONS_BUILDER" --target builder - < core/tests/secrets/Dockerfile
python3 -B core/packaging/debian/git.py "$INPUTS/zlib-1.3.1.tar.gz" --version 1.1.0-9
bash tools/debian/core.sh 1.1.0-9 .local/packages/tuxigami-codec_1.1.0-9_arm64.deb
echo '7ff85fa1fa02216d98a7b400d61f4be1a7d40d9eab346403c4da8710865611ee  .local/packages/tuxigami-extensions-core_1.1.0-9_arm64.deb' | shasum -a 256 -c -
```

Distribute Core alone. The intermediate codec package supplies files for Core. The Debian control file and catalog include the epoch. Filenames and build commands omit it.

[MIT](LICENSE) covers original extension work. Preserve each dependency’s license, credits and change notices. Read the installed notices in `/usr/share/doc/tuxigami-extensions-core/copyright`. Git, system libraries and the kernel come from their respective distributions.

Core 9 updates the [glibc](LICENSES/glibc.txt) and [Linux-PAM](LICENSES/Linux-PAM.txt) notices. Debian supplies the shared libraries. The full LGPL 2.1 is available offline on Debian 13 in `/usr/share/common-licenses/LGPL-2.1`.
