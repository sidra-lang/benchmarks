#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

/* Isolated C harness using vfork() + execvp() + wait4() so child ru_maxrss
 * has ZERO parent-process RSS floor.
 * Prints: "<wall_ms> <rss_bytes> <exit_code>\n"
 */
int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: measure <stdout_file> <cmd> [args...]\n");
        return 2;
    }
    const char *out_path = argv[1];
    char **child_argv = &argv[2];

    int fd = open(out_path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd < 0) {
        perror("open");
        return 2;
    }

    struct timespec t0, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);

    pid_t pid = vfork();
    if (pid == 0) {
        dup2(fd, STDOUT_FILENO);
        close(fd);
        execvp(child_argv[0], child_argv);
        _exit(127);
    }
    if (pid < 0) {
        perror("vfork");
        close(fd);
        return 2;
    }
    close(fd);

    int status = 0;
    struct rusage ru;
    memset(&ru, 0, sizeof(ru));
    while (wait4(pid, &status, 0, &ru) < 0) {
        if (errno != EINTR) {
            perror("wait4");
            return 2;
        }
    }
    clock_gettime(CLOCK_MONOTONIC, &t1);

    double ms = (double)(t1.tv_sec - t0.tv_sec) * 1000.0 +
                (double)(t1.tv_nsec - t0.tv_nsec) / 1e6;
    int rc = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
#ifdef __APPLE__
    long long rss_bytes = (long long)ru.ru_maxrss;
#else
    long long rss_bytes = (long long)ru.ru_maxrss * 1024LL;
#endif
    printf("%.6f %lld %d\n", ms, rss_bytes, rc);
    return 0;
}
