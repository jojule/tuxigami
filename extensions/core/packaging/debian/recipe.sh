# Sourced by the shared offline Debian builder.
depends='git, zlib1g, libc6'
launch_flags=(-static -nostdlib -ffreestanding -fno-stack-protector -fno-pie -no-pie)
bash compile-codecs.sh
install -m644 /out/libz.so.1 "$lib/"
cp /out/zlib-license "$doc/copyright"
echo 'Tuxigami changed inflate.c to pass complete streams to a native decoder and to start further Git commands with this library.' >> "$doc/copyright"
