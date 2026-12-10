/* No runtime headers beyond the ones under test, or libc calls. */
#include <stddef.h>
#include <stdint.h>
#include <limits.h>

#if EXPECT_LP64 == 1
#define MODEL_BYTES 8
#define MODEL_LONG_MAX 9223372036854775807L
#define MODEL_ULONG_MAX 18446744073709551615UL
#elif EXPECT_LP64 == 0
#define MODEL_BYTES 4
#define MODEL_LONG_MAX 2147483647L
#define MODEL_ULONG_MAX 4294967295UL
#else
#error bad model expectation
#endif

#define CHECK(name, expr) typedef char check_##name[(expr) ? 1 : -1]
CHECK(int_width, sizeof(int) == 4);
CHECK(long_width, sizeof(long) == MODEL_BYTES);
CHECK(pointer_width, sizeof(void *) == MODEL_BYTES);
CHECK(size_t_width, sizeof(size_t) == MODEL_BYTES);
CHECK(sizeof_result_width, sizeof(sizeof(int)) == sizeof(size_t));
CHECK(sizeof_result_unsigned, sizeof(int) - (sizeof(int) + 1) > 0);
CHECK(ptrdiff_t_width, sizeof(ptrdiff_t) == MODEL_BYTES);
CHECK(intptr_t_width, sizeof(intptr_t) == MODEL_BYTES);
CHECK(size_t_unsigned, (size_t)-1 > 0);
CHECK(ptrdiff_t_signed, (ptrdiff_t)-1 < 0);
CHECK(intptr_t_signed, (intptr_t)-1 < 0);
CHECK(int_max, INT_MAX == 2147483647);
CHECK(long_max, LONG_MAX == MODEL_LONG_MAX && sizeof(LONG_MAX) == sizeof(long));
CHECK(long_min, LONG_MIN == -MODEL_LONG_MAX - 1L);
CHECK(ulong_max, ULONG_MAX == MODEL_ULONG_MAX);
CHECK(size_max, SIZE_MAX == MODEL_ULONG_MAX && SIZE_MAX == (size_t)-1);
CHECK(ptrdiff_max, PTRDIFF_MAX == MODEL_LONG_MAX);
CHECK(intptr_max, INTPTR_MAX == MODEL_LONG_MAX);

int main(void)
{
    return sizeof(int) + sizeof(long) + sizeof(void *) + sizeof(size_t)
           + sizeof(ptrdiff_t) + sizeof(intptr_t);
}
