# Root part in the container: install the package and the stand-in device.
set -euo pipefail
cd /work
tar xzf zlib-1.3.1.tar.gz
(cd zlib-1.3.1 && CFLAGS='-O2 -fPIC' ./configure --static && make -s -j4 libz.a) >/dev/null
flags=(-O2 -Wall -Wextra -Werror -Iprotocol -Izlib-1.3.1)
gcc "${flags[@]}" -shared -fPIC core/tests/git/device.c -Wl,--exclude-libs,ALL zlib-1.3.1/libz.a -ldl -o /usr/local/lib/device.so
gcc "${flags[@]}" core/tests/git/states.c -l:libz.so.1 -o states
dpkg -i tuxigami-codec_0.0.0-1_arm64.deb >/dev/null
# Docker has no host query. Keep the actual launcher for the denial check
# and build a separate stand-in for the positive decoder tests.
cp protocol/inflate.h contract.h
sed 's/return status == 1;/return 1;/' core/accelerators/git/launch.c > standin.c
gcc -Iprotocol -O2 -static -nostdlib -ffreestanding -fno-stack-protector -fno-pie -no-pie standin.c -o standin
echo /usr/local/lib/device.so >/etc/ld.so.preload
install -m666 /dev/null /dev/kotux-inflate # The launcher looks for it
useradd -m tester
chmod 755 /work
exec runuser -u tester -- env -i HOME=/home/tester PATH=/usr/bin:/bin bash core/tests/git/compare.sh
