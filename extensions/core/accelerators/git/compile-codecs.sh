#!/bin/bash
# Run in the offline ARM64 builder with the verified inputs staged in /build.
set -euo pipefail
cd /build
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1767225600
export CFLAGS="-O3 -fPIC -fno-ident -ffile-prefix-map=/build=. -Wall"
if [[ ${DIAGNOSTICS:-0} == 1 ]]; then CFLAGS+=" -DTX_TEST_COUNTER"; fi
mkdir -p /out
(
    cd zlib-1.3.1
    ./configure --shared
    make -j4 libz.so.1.3.1
    cp libz.so.1.3.1 /out/libz.so.1
    strip --strip-unneeded /out/libz.so.1
    cp LICENSE /out/zlib-license
)
if [[ -d zlib-ng-2.3.3 ]]; then
    cd zlib-ng-2.3.3
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON \
        -DWITH_GTEST=OFF -DZLIB_ENABLE_TESTS=OFF -DZLIBNG_ENABLE_TESTS=OFF
    cmake --build build -j4
    cp -L build/libz-ng.so.2 /out/libz-ng.so.2
    strip --strip-unneeded /out/libz-ng.so.2
    cp LICENSE.md /out/zlib-ng-license
fi
