#ifndef EM_INT_HOST_H
#define EM_INT_HOST_H

/* One complete interpreter invocation per process or Wasm module instance. */
int em_int_main(int argc, char* argv[]);

/* The guest timeb stores seconds in a signed 32-bit field. */
#define EM_FIXED_CLOCK_MAX_MS 2147483647999ULL
extern long long em_fixed_clock_ms; /* -1 uses the host clock */

#endif
