/* Replace calls after the host libc has declared the real fseek. */
#include <stdio.h>

void test_fail_seek_at(long offset);
int test_fseek(FILE* stream, long offset, int whence);
#define fseek test_fseek
