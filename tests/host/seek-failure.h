/* Replace calls after the host libc has declared the real fseek. */
#include <stdio.h>

int test_fseek(FILE* stream, long offset, int whence);
#define fseek test_fseek
