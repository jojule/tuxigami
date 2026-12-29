/* Tuxigami addition to inflate.c.
 * Git runs parts of its own work as further commands, such as index-pack
 * during a clone. Start those with this library too. Hooks, editors, pagers
 * and ssh start as usual. This runs between fork and exec, so it may only use
 * the stack and system calls. */
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

#define TX_LIBRARY "/usr/lib/tuxigami/codec/libz.so.1"

int execve(const char *path, char *const argv[], char *const envp[]) {
    static const char core[] = "/usr/lib/git-core/", loader[] = "/lib/ld-linux-aarch64.so.1";
    if (!strncmp(path, core, sizeof core - 1) && argv[0]) {
        const char *name = path + sizeof core - 1;
        if (!strcmp(name, "git") || !strcmp(name, "git-remote-http") || !strcmp(name, "git-remote-https")) {
            size_t n = 1;
            while (argv[n]) n++;
            if (n < 4096) {
                const char *args[n + 6];
                args[0] = loader; args[1] = "--preload"; args[2] = TX_LIBRARY;
                args[3] = "--argv0"; args[4] = argv[0]; args[5] = path;
                memcpy(args + 6, argv + 1, n * sizeof *args);
                syscall(SYS_execve, loader, args, envp);
            }
        }
    }
    return syscall(SYS_execve, path, argv, envp);
}
