#ifndef INT_WIDE_H
#define INT_WIDE_H

#include <stddef.h>

int em_int_wide(const char* file);
int em_int_wide_shared(int argc, char** argv);
extern int wide_shared_active;

struct proc;
/* Input from the bounded v3 reader, not a public loading entry point. */
int run_wide_shared(const unsigned char*, size_t, const unsigned char*, size_t,
    const struct proc*, size_t, size_t, int, char**);

#endif
