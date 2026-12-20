/* Replace calls after the host libc has declared the real fseek. */
#include <stdio.h>

int led_test_fseek(FILE* stream, long offset, int whence);
#define fseek led_test_fseek
