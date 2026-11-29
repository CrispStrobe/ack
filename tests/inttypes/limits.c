/* Compile-only checks: the limit macros must have the promised signedness. */
#include <inttypes.h>

typedef char int8_min_negative[INT8_MIN < 0 ? 1 : -1];
typedef char int16_min_negative[INT16_MIN < 0 ? 1 : -1];
typedef char int32_min_negative[INT32_MIN < 0 ? 1 : -1];
typedef char intptr_min_exact[INTPTR_MIN == (-INTPTR_MAX - 1) ? 1 : -1];
typedef char uint8_constant_value[UINT8_C(255) == UINT8_MAX ? 1 : -1];
typedef char uint16_constant_value[UINT16_C(65535) == UINT16_MAX ? 1 : -1];
typedef char uint32_constant_value[UINT32_C(4294967295) == UINT32_MAX ? 1 : -1];
typedef char intmax_limits[INTMAX_MIN == (-INTMAX_MAX - 1) ? 1 : -1];
typedef char intmax_constant[INTMAX_C(123) == 123 ? 1 : -1];
typedef char uintmax_constant[UINTMAX_C(123) == 123 ? 1 : -1];
#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
typedef char int64_min_negative[INT64_MIN < 0 ? 1 : -1];
typedef char int64_min_exact[INT64_MIN == (-INT64_MAX - 1) ? 1 : -1];
typedef char int64_constant_value[INT64_C(9223372036854775807) == INT64_MAX ? 1 : -1];
typedef char uint64_constant_value[UINT64_C(18446744073709551615) == UINT64_MAX ? 1 : -1];
#endif
