# Git decompression · Debian 13 ARM64

Git unpacks objects in almost every command. This companion starts the unmodified Debian Git with a private zlib. It passes complete zlib streams to a native decoder and does everything else itself.

| Decoder | Streams it takes | Used when |
| --- | --- | --- |
| [Kernel device](../../../protocol/kernel-inflate.h) `/dev/kotux-inflate` | Complete, room for 33 bytes to 32 MiB | Kotux has the device |
| [App's hint](../../../protocol/inflate.h) | Complete, a single block, up to 64 KiB of input and 256 KiB of output | Kotux has no device, the app has the decoder |
| zlib in the guest | All | Neither exists, or the decoder declined |

The result is the same in all three cases. After an error from the kernel, zlib decodes the stream again from the start and overwrites any partial output.

## How it works

- [launch.c](launch.c) runs in place of `git`. It checks that Git, the system's zlib and this library have not changed since activation, and that the app still permits acceleration. Then it starts Git through the dynamic loader with `--preload`. Otherwise it starts Git as usual. It is a static program without a C library, because it runs before every command.
- [kernel.inc](kernel.inc) comes first in `inflate()`. It only takes a fresh zlib stream with a normal flush mode, and leaves the state that zlib has after the last byte. Git passes most objects of a pack this way. Each open file of the device decodes one stream at a time, so up to eight threads get one each.
- [inflate.inc](inflate.inc) is the older path to the app's decoder, after zlib has read the header and the tables of the last block.
- [children.inc](children.inc) covers the commands that Git starts for its own work, such as `index-pack` during a clone. The library replaces `execve()` and starts `git` and `git-remote-http(s)` from `/usr/lib/git-core` with itself preloaded. Hooks, editors, pagers and ssh start as usual, and no variable is set.

Not covered are streams that arrive in pieces, such as large objects while a clone receives them, and loose objects, whose header Git reads first. SHA-1, which Git also computes for each object it writes, is unaffected.

The number of table entries from `inflateCodesUsed()` is the only visible difference in zlib's state. The kernel doesn't report it and Git doesn't use it. The kernel path is only for zlib 1.3.1. The adapter for zlib-ng still uses the app's decoder.

## Build

Run from the exported source root with Python 3.12+ and an offline ARM64 Debian 13 builder containing GCC, make, binutils, dpkg-dev and xz. Set `EXTENSIONS_BUILDER` to the local image tag. Supply the [zlib archive](https://zlib.net/fossils/zlib-1.3.1.tar.gz). The patcher checks its digest.

```sh
python3 core/packaging/debian/git.py /path/to/zlib-1.3.1.tar.gz --version 1.1.0-9
```

This writes the legacy `tuxigami-codec` package to `.local/packages/`. It keeps the dependency on Git for comparison. Core detects Git optionally. Preserve the zlib notice and mark modifications. The two compatibility digests cover stock Git and zlib in that order.

## Test

```sh
bash core/tests/git/check.sh /path/to/zlib-1.3.1.tar.gz
```

This builds the package and installs it in the offline container `tuxigami-keyring:test`, which needs Git, GCC and Python. A [stand-in](../../tests/git/device.c) replaces the kernel's decoder there. The test compares the stream states after 2,704 calls with those of Debian's zlib, and the results of 16 kinds of Git commands with those of stock Git. It repeats everything without the device and with a device that fails always, every 2nd or every 7th time after scribbling on the output. It also requires that the device decoded enough streams, in the child processes too. Finally it checks that the launcher starts plain Git when something has changed.

The stand-in is not the kernel's decoder. Test that one in a guest with `tests/inflate.py` from the Kotux repository, which compares it with Python's zlib.
