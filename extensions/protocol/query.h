// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Joonas Lehtinen
#pragma once
#include <stdint.h>

// HINT #127, AArch64 little-endian. Each tag includes a 16-bit major.
// Query: x1=tag. Success: x0=1, x1=input limit, x2=output limit, x3=flags.
// The unhandled instruction leaves x0 unchanged. Never treat that as success.
#define TX_QUERY_V1   UINT64_C(0x5458515545520001)
