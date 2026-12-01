/* Disable LeakSanitizer (SPEC §6.2 item 15). Python leaks by design at interpreter exit and
 * between libFuzzer iterations; ASan + UBSan stay fully active. Built as a shared object that
 * the launcher LD_PRELOADs right after the ASan runtime, so the runtime's weak reference to
 * __lsan_is_turned_off resolves here. */
int __lsan_is_turned_off(void) { return 1; }
