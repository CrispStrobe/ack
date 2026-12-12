/* Compile-only LLP64 checks. The cross-target oracle uses no SDK headers. */
#ifdef WINDOWS_ORACLE
#define CHAR_BIT __CHAR_BIT__
typedef __SIZE_TYPE__ size_t;
typedef __PTRDIFF_TYPE__ ptrdiff_t;
typedef __INTPTR_TYPE__ intptr_t;
typedef __UINTPTR_TYPE__ uintptr_t;
#define offsetof(type, member) __builtin_offsetof(type, member)
#else
#include <stddef.h>
#include <stdint.h>
#include <limits.h>
#endif

#define CHECK(name, condition) typedef char check_##name[(condition) ? 1 : -1]
CHECK(byte_bits, CHAR_BIT == 8);
CHECK(int_width, sizeof(int) == 4);
CHECK(long_width, sizeof(long) == 4);
CHECK(pointer_width, sizeof(void *) == 8);
CHECK(long_long_width, sizeof(long long) == 8);
CHECK(size_t_width, sizeof(size_t) == 8);
CHECK(ptrdiff_t_width, sizeof(ptrdiff_t) == 8);
CHECK(intptr_t_width, sizeof(intptr_t) == 8);
CHECK(uintptr_t_width, sizeof(uintptr_t) == 8);
CHECK(size_t_unsigned, (size_t)-1 > 0);
CHECK(ptrdiff_t_signed, (ptrdiff_t)-1 < 0);
CHECK(intptr_t_signed, (intptr_t)-1 < 0);
CHECK(uintptr_t_unsigned, (uintptr_t)-1 > 0);
CHECK(pointer_difference_width, sizeof((int *)0 - (int *)0) == sizeof(ptrdiff_t));
CHECK(sizeof_result_width, sizeof(sizeof(int)) == sizeof(size_t));
CHECK(sizeof_expression_result_width, sizeof(sizeof 0) == sizeof(size_t));
CHECK(sizeof_result_unsigned, sizeof(int) - (sizeof(int) + 1) > 0);

#ifndef WINDOWS_ORACLE
CHECK(int_max, INT_MAX == 2147483647 && UINT_MAX == 4294967295U);
CHECK(long_limits, LONG_MAX == 2147483647L && LONG_MIN == (-2147483647L - 1L)
    && ULONG_MAX == 4294967295UL && sizeof(LONG_MAX) == 4);
CHECK(llong_limits, LLONG_MAX == 9223372036854775807LL
    && LLONG_MIN == (-9223372036854775807LL - 1LL)
    && ULLONG_MAX == 18446744073709551615ULL && sizeof(LLONG_MAX) == 8);
CHECK(size_t_max, SIZE_MAX == 18446744073709551615ULL && sizeof(SIZE_MAX) == 8);
CHECK(ptrdiff_limits, PTRDIFF_MAX == LLONG_MAX && PTRDIFF_MIN == LLONG_MIN);
CHECK(intptr_limits, INTPTR_MAX == LLONG_MAX && INTPTR_MIN == LLONG_MIN
    && UINTPTR_MAX == ULLONG_MAX);
CHECK(int64_width, sizeof(int64_t) == 8 && sizeof(uint64_t) == 8);
CHECK(int64_suffix, sizeof(INT64_C(1)) == 8 && sizeof(UINT64_C(1)) == 8);
#endif

int *add_index(int *base, int index) { return base + index; }
int *subtract_index(int *base, long index) { return base - index; }
int *add_positive(int *base) { return base + 0x40000001; }
int *add_negative(int *base) { return base + -0x40000001; }
ptrdiff_t distance(int *left, int *right) { return left - right; }
intptr_t pointer_bits(void *p) { return (intptr_t)p; }
void *from_bits(intptr_t n) { return (void *)n; }
struct layout { char a; int *p; };
#ifdef WINDOWS_ORACLE
CHECK(member_offset, offsetof(struct layout, p) == 8);
#endif
size_t member_offset(void) { return offsetof(struct layout, p); }
