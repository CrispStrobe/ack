#ifndef HOST_TEST_WRITER_IO_H
#define HOST_TEST_WRITER_IO_H

#include <stdio.h>

FILE* test_writer_fopen(const char* path, const char* mode);
int test_writer_fclose(FILE* stream);

#define fopen test_writer_fopen
#define fclose test_writer_fclose

#endif
