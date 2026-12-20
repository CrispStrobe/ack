#ifndef ASTRIP_TEST_IO_H
#define ASTRIP_TEST_IO_H

#include <stdio.h>

FILE* test_astrip_fopen(const char* path, const char* mode);
int test_astrip_fflush(FILE* stream);
int test_astrip_fclose(FILE* stream);

#define fopen test_astrip_fopen
#define fflush test_astrip_fflush
#define fclose test_astrip_fclose

#endif
