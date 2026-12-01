#ifndef EM_INT_HOST_H
#define EM_INT_HOST_H

/* One complete interpreter invocation per process or Wasm module instance. */
int em_int_main(int argc, char* argv[]);

#endif
