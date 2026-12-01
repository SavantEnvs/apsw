#!/usr/bin/env bash
#
# apsw/mayhem/build.sh: builds the apsw extension modules from this checkout, offline and
# re-runnably (setuptools' build_ext only recompiles what changed).
#
#   build/fuzz/    apsw package with apsw.__init__ (src/apsw.c + SQLite amalgamation) and
#                  apsw._unicode (src/unicode.c) compiled with $SANITIZER_FLAGS (ASan+UBSan,
#                  halting) + SanCov (-fsanitize=fuzzer-no-link) + DWARF-3: what the Atheris
#                  harnesses (mayhem/fuzz_*.py) import.
#   build/normal/  the same package with the project's normal flags: what mayhem/test.sh runs
#                  upstream's own suite (python -m apsw.tests) against.
#   /mayhem/<target>   ELF launchers (mayhem/launcher.c) that exec python3 on a harness with the
#                  ASan+libFuzzer runtime from Atheris preloaded; apsw-tests runs the suite.
#
# SQLite comes from /opt/toolchains/deps/sqlite-<ver>/src (fetched + checksummed by the
# Dockerfile) and is copied to ./sqlite3 (gitignored), where setup.py expects it.
set -euo pipefail
[ -n "${SOURCE_DATE_EPOCH:-}" ] || unset SOURCE_DATE_EPOCH

SRC="${SRC:-/mayhem}"
cd "$SRC"
: "${CC:=clang}"
: "${MAYHEM_JOBS:=$(nproc)}"
SANITIZER_FLAGS="${SANITIZER_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -g}"
: "${DEBUG_FLAGS:=-g -gdwarf-3}"
SQLITE_DEPS=/opt/toolchains/deps/sqlite-3.54.1/src

if [ ! -f sqlite3/sqlite3.c ]; then
  rm -rf sqlite3
  cp -a "$SQLITE_DEPS" sqlite3
  chmod -R u+w sqlite3
fi

build_variant() {
  local out="$1" cflags="$2"
  echo "=== building apsw into $out (CFLAGS=$cflags) ==="
  env CC="$CC" LDSHARED="$CC -shared" CFLAGS="$cflags" LDFLAGS="" \
    python3 setup.py -q build_py -d "$out" \
      build_ext -b "$out" -t "build/tmp-$(basename "$out")" -j "$MAYHEM_JOBS" \
      --enable-all-extensions --omit icu
}

# Normal build first (test oracle).
build_variant build/normal "-O1"
# Sanitized + SanCov build (fuzz targets). fuzzer-no-link: coverage callbacks are resolved
# at run time from Atheris' libFuzzer (asan_with_fuzzer.so, preloaded by the launcher).
build_variant build/fuzz "$SANITIZER_FLAGS -fsanitize=fuzzer-no-link $DEBUG_FLAGS -O1"

# The preloaded runtime: clang's own ASan(+UBSan) runtime merged with libFuzzer (no main), the
# same recipe as Atheris' asan_with_fuzzer.so, but from THIS toolchain. Atheris' prebuilt copy
# comes from an older clang and lacks handlers clang 19 emits (__ubsan_handle_function_type_
# mismatch_abort, __sanitizer_internal_memcpy, ...), so the extension would not even import.
# asan_preinit.o is dropped (.preinit_array is not allowed in a DSO; LD_PRELOAD does its job).
RT_DIR="$("$CC" -print-resource-dir)/lib/linux"
rm -rf build/rt && mkdir -p build/rt/asan build/rt/fuzzer
(cd build/rt/asan && ar x "$RT_DIR/libclang_rt.asan-x86_64.a" && rm -f asan_preinit.cpp.o)
(cd build/rt/fuzzer && ar x "$RT_DIR/libclang_rt.fuzzer_no_main-x86_64.a")
"$CC" -shared -o build/asan_with_fuzzer.so build/rt/asan/*.o build/rt/fuzzer/*.o -lstdc++ -ldl -lpthread -lm -lrt
rm -rf build/rt
ASAN_RT="$SRC/build/asan_with_fuzzer.so"

"$CC" -shared -fPIC $DEBUG_FLAGS -o build/lsan_off.so mayhem/lsan_off.c

launcher() {
  local out="$1" script="$2" pypath="$3" preload="$4"
  "$CC" $DEBUG_FLAGS -O1 -DPY_SCRIPT="\"$script\"" -DPY_PATH="\"$pypath\"" -DPRELOAD="\"$preload\"" \
    -o "/mayhem/$out" mayhem/launcher.c
}

PRE="$ASAN_RT:$SRC/build/lsan_off.so"
for t in jsonb unicode changeset fts5-tokenizer fts5query sql deserialize shell; do
  launcher "fuzz-$t" "$SRC/mayhem/fuzz_${t//-/_}.py" "$SRC/build/fuzz" "$PRE"
done
launcher apsw-tests "$SRC/mayhem/run_tests.py" "$SRC/build/normal" ""

echo "build.sh complete"
ls -la /mayhem/fuzz-* /mayhem/apsw-tests
