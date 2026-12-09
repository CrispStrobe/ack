/* Native MinGW reference only; ACK's LLP64 checks run separately. */
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#ifndef EXPECT_LONG_BYTES
#define EXPECT_LONG_BYTES 4
#endif

_Static_assert(sizeof(int) == 4 && INT_MAX == 2147483647, "32-bit int");
_Static_assert(sizeof(long) == EXPECT_LONG_BYTES, "LLP64 long width");
_Static_assert(LONG_MAX == 2147483647L, "32-bit long range");
_Static_assert(sizeof(long long) == 8, "64-bit long long");
_Static_assert(sizeof(void *) == 8, "64-bit pointer");
_Static_assert(sizeof(size_t) == 8 && (size_t)-1 > 0, "64-bit unsigned size_t");
_Static_assert(sizeof(ptrdiff_t) == 8 && (ptrdiff_t)-1 < 0, "64-bit signed ptrdiff_t");
_Static_assert(sizeof(intptr_t) == 8 && (intptr_t)-1 < 0, "64-bit signed intptr_t");

int main(void)
{
    return printf("int=%zu long=%zu llong=%zu ptr=%zu size_t=%zu ptrdiff_t=%zu intptr_t=%zu\n",
                  sizeof(int), sizeof(long), sizeof(long long), sizeof(void *),
                  sizeof(size_t), sizeof(ptrdiff_t), sizeof(intptr_t)) < 0;
}
