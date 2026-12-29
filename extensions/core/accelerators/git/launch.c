// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Joonas Lehtinen
// Start Git with the companion's zlib, or as usual if anything has changed.
// This runs before every Git command. So it is a static program without a C
// library, because loading one takes longer than all of this.
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "contract.h"
#include "kernel-inflate.h"
#include "query.h"

#define GIT "/usr/bin/git"
#define LIBRARY "/usr/lib/tuxigami/codec/libz.so.1"

static long call(long number, long a, long b, long c, long d) {
    register long x8 __asm__("x8") = number, x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b, x2 __asm__("x2") = c, x3 __asm__("x3") = d;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3) : "memory");
    return x0;
}

static int provider(void) {
    register uint64_t status __asm__("x0") = TX_QUERY_V1, kind __asm__("x1") = TX_INFLATE_V1;
    __asm__ volatile("hint #127" : "+r"(status), "+r"(kind) :: "x2", "x3", "memory");
    return status == 1;
}

static int same(const char *a, const char *b) {
    while (*a && *a == *b) a++, b++;
    return *a == *b;
}

static const char *variable(char **env, const char *name) {
    for (; *env; env++) {
        size_t n = 0;
        while (name[n] && (*env)[n] == name[n]) n++;
        if (!name[n] && (*env)[n] == '=') return *env + n + 1;
    }
    return NULL;
}

// Identities taken when activation had just verified the full digests.
enum { FILES = 4 };
struct identity { uint64_t inode, size, seconds, nanoseconds; };
static int identify(struct identity *all) {
    static const char *const paths[FILES] = {
        GIT, "/usr/lib/git-core/git", "/usr/lib/aarch64-linux-gnu/libz.so.1", LIBRARY};
    for (int i = 0; i < FILES; i++) {
        struct stat st;
        if (call(SYS_newfstatat, AT_FDCWD, (long)paths[i], (long)&st, 0) || !S_ISREG(st.st_mode)) return 0;
        all[i] = (struct identity){st.st_ino, st.st_size, st.st_ctim.tv_sec, st.st_ctim.tv_nsec};
    }
    return 1;
}

static int marked(const char *home, int save) {
    static const char tail[] = "/.local/share/tuxigami/codec/enabled";
    char path[4096];
    size_t n = 0;
    struct identity now[FILES], then[FILES + 1];
    for (; home[n]; n++) {
        if (n == sizeof path - sizeof tail) return 0;
        path[n] = home[n];
    }
    for (size_t i = 0; i < sizeof tail; i++) path[n + i] = tail[i];
    if (!identify(now)) return 0;
    long file = call(SYS_openat, AT_FDCWD, (long)path, O_NOFOLLOW | O_CLOEXEC |
                     (save ? O_CREAT | O_EXCL | O_WRONLY : O_RDONLY), 0600);
    if (file < 0) return 0;
    long count = save ? call(SYS_write, file, (long)now, sizeof now, 0) :
                        call(SYS_read, file, (long)then, sizeof then, 0);
    int ok = call(SYS_close, file, 0, 0, 0) == 0 && count == sizeof now;
    for (int i = 0; ok && !save && i < FILES; i++)
        ok = then[i].inode == now[i].inode && then[i].size == now[i].size &&
             then[i].seconds == now[i].seconds && then[i].nanoseconds == now[i].nanoseconds;
    return ok;
}

__attribute__((used, noreturn)) static void start(long *stack) {
    long count = *stack;
    char **args = (char **)(stack + 1), **env = args + count + 1;
    int check = count == 2 && same(args[1], "--tuxigami-check");
    int save = count == 2 && same(args[1], "--tuxigami-activate");
    const char *home = variable(env, "HOME");
    long user = call(SYS_getuid, 0, 0, 0, 0);
    // The device survives withdrawal. Require app approval for both decoder paths.
    int ok = home && user && user == call(SYS_geteuid, 0, 0, 0, 0) &&
             call(SYS_getgid, 0, 0, 0, 0) == call(SYS_getegid, 0, 0, 0, 0) &&
             provider() &&
             marked(home, save);
    if (check || save) call(SYS_exit_group, !ok, 0, 0, 0);
    if (ok && count > 0 && !variable(env, "LD_LIBRARY_PATH") && !variable(env, "LD_PRELOAD") &&
        !variable(env, "LD_AUDIT")) {
        const char *loaded[count + 6];
        loaded[0] = "/lib/ld-linux-aarch64.so.1";
        loaded[1] = "--preload";
        loaded[2] = LIBRARY;
        loaded[3] = "--argv0";
        loaded[4] = args[0];
        loaded[5] = GIT;
        for (long i = 1; i <= count; i++) loaded[i + 5] = args[i];
        call(SYS_execve, (long)loaded[0], (long)loaded, (long)env, 0);
    }
    long error = call(SYS_execve, (long)GIT, (long)args, (long)env, 0);
    static const char message[] = "Cannot start " GIT "\n";
    call(SYS_write, 2, (long)message, sizeof message - 1, 0);
    call(SYS_exit_group, error == -ENOENT ? 127 : 126, 0, 0, 0);
    __builtin_unreachable();
}
__asm__(".globl _start\n_start: mov x29, xzr\nmov x30, xzr\nmov x0, sp\nb start\n");
