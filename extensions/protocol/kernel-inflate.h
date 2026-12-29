// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Joonas Lehtinen
#pragma once
#include <stdint.h>
#include <sys/ioctl.h>

// Kotux decodes one complete zlib stream per call and verifies its checksum.
// src and dst must not overlap. Bytes after the stream belong to the caller.
// After any error dst can hold partial output. Decode the stream again then.
#define KERNEL_INFLATE_PATH "/dev/kotux-inflate"
#define KERNEL_INFLATE_MAX (32u << 20)
struct kernel_inflate {
    uint64_t src, dst;
    uint32_t length, capacity, consumed, produced, adler, flags;
};
_Static_assert(sizeof(struct kernel_inflate) == 40, "kernel inflate");
#define KERNEL_INFLATE _IOWR('K', 0xe1, struct kernel_inflate)
