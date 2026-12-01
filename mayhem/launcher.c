/* launcher.c: the ELF Mayhem runs for an Atheris harness (Mayhem targets must be ELF).
 *
 * It execs `python3 <PY_SCRIPT> <args...>` with:
 *   LD_PRELOAD = Atheris' asan_with_fuzzer.so (ASan+UBSan runtime + libFuzzer, must come
 *                first) + mayhem's lsan_off.so, then any LD_PRELOAD already set;
 *   PYTHONPATH = PY_PATH (the sanitized in-tree build of apsw) for the fuzz targets, or the
 *                normal build for the test runner (PRELOAD empty).
 * The Python process is then the libFuzzer target (Atheris drives libFuzzer in-process).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#ifndef PY_SCRIPT
#error PY_SCRIPT required
#endif
#ifndef PY_PATH
#error PY_PATH required
#endif
#ifndef PRELOAD
#define PRELOAD ""
#endif

int main(int argc, char **argv) {
    const char *pre = PRELOAD;
    if (pre[0]) {
        const char *old = getenv("LD_PRELOAD");
        size_t n = strlen(pre) + (old ? strlen(old) : 0) + 2;
        char *v = malloc(n);
        if (!v) return 1;
        snprintf(v, n, "%s%s%s", pre, (old && old[0]) ? ":" : "", (old && old[0]) ? old : "");
        setenv("LD_PRELOAD", v, 1);
    }
    setenv("PYTHONPATH", PY_PATH, 1);
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);
    char **nv = malloc((size_t)(argc + 3) * sizeof(char *));
    if (!nv) return 1;
    nv[0] = (char *)"python3";
    nv[1] = (char *)"-s";
    nv[2] = (char *)PY_SCRIPT;
    for (int i = 1; i < argc; i++) nv[i + 2] = argv[i];
    nv[argc + 2] = NULL;
    execvp("python3", nv);
    perror("execvp python3");
    return 127;
}
