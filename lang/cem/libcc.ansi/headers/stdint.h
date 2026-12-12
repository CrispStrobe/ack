/*
 * stdint.h - standard types
 */
/* $Id$ */

#ifndef _STDINT_H
#define _STDINT_H

/* int8_t is always a char, on all ACK platforms. */

typedef signed char     int8_t;
typedef unsigned char   uint8_t;
#define INT8_MAX        127
#define INT8_MIN        (-INT8_MAX - 1)
#define UINT8_MAX       255

/* int16_t is always a short, on all ACK platforms. */

typedef signed short    int16_t;
typedef unsigned short  uint16_t;
#define INT16_MAX       32767
#define INT16_MIN       (-INT16_MAX - 1)
#if _EM_WSIZE == 2
#define UINT16_MAX      65535U
#else
#define UINT16_MAX      65535
#endif

/* int32_t is either a int or a long. */

#if	_EM_WSIZE == 4
typedef signed int      int32_t;
typedef unsigned int    uint32_t;
#define INT32_MAX       2147483647
#define INT32_MIN       (-INT32_MAX - 1)
#define UINT32_MAX      4294967295U
#else
typedef signed long     int32_t;
typedef unsigned long   uint32_t;
#define INT32_MAX       2147483647L
#define INT32_MIN       (-INT32_MAX - 1)
#define UINT32_MAX      4294967295UL
#endif

/* We only get int64_t if longs or long longs are 8 bytes. */

#if _EM_LSIZE == 8
typedef signed long     int64_t;
typedef unsigned long   uint64_t;
#define INT64_MAX       9223372036854775807L
#define INT64_MIN       (-INT64_MAX - 1)
#define UINT64_MAX      18446744073709551615UL

typedef int64_t         intmax_t;
typedef uint64_t        uintmax_t;
#elif _EM_LLSIZE == 8
typedef signed long long    int64_t;
typedef unsigned long long  uint64_t;
#define INT64_MAX       9223372036854775807LL
#define INT64_MIN       (-INT64_MAX - 1)
#define UINT64_MAX      18446744073709551615ULL

typedef int64_t         intmax_t;
typedef uint64_t        uintmax_t;
#else
typedef int32_t         intmax_t;
typedef uint32_t        uintmax_t;
#endif

/* Pointers can be 2, 4 or 8 bytes. The 8-byte case (the wide-address
 * models: EM44 with a 64-bit address) needs a matching 8-byte integral
 * type. The frontend prefers a pointer-sized int or long and can fall
 * back to long long when that type is enabled. */

#if _EM_PSIZE == 2
typedef int16_t         intptr_t;
typedef uint16_t        uintptr_t;
typedef int16_t         ptrdiff_t;
typedef uint16_t        size_t;
typedef int16_t         ssize_t;
#define INTPTR_MAX      INT16_MAX
#define INTPTR_MIN      INT16_MIN
#define UINTPTR_MAX     UINT16_MAX
#elif _EM_PSIZE == 8
#if _EM_LSIZE == 8
typedef signed long     intptr_t;
typedef unsigned long   uintptr_t;
typedef signed long     ptrdiff_t;
typedef unsigned long   size_t;
typedef signed long     ssize_t;
#define INTPTR_MAX      INT64_MAX
#define INTPTR_MIN      INT64_MIN
#define UINTPTR_MAX     UINT64_MAX
#elif _EM_LLSIZE == 8
typedef signed long long    intptr_t;
typedef unsigned long long  uintptr_t;
typedef signed long long    ptrdiff_t;
typedef unsigned long long  size_t;
typedef signed long long    ssize_t;
#define INTPTR_MAX      INT64_MAX
#define INTPTR_MIN      INT64_MIN
#define UINTPTR_MAX     UINT64_MAX
#else
/* An 8-byte pointer without an 8-byte long or long long cannot be
 * described: the C frontend would not have a pointer arithmetic type. */
#error "8-byte pointers require _EM_LSIZE == 8 or _EM_LLSIZE == 8"
#endif
#else
typedef int32_t         intptr_t;
typedef uint32_t        uintptr_t;
typedef int32_t         ptrdiff_t;
typedef uint32_t        size_t;
typedef int32_t         ssize_t;
#define INTPTR_MAX      INT32_MAX
#define INTPTR_MIN      INT32_MIN
#define UINTPTR_MAX     UINT32_MAX
#endif

/* Greatest-width limits follow the type selected above. */
#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define INTMAX_MAX      INT64_MAX
#define INTMAX_MIN      INT64_MIN
#define UINTMAX_MAX     UINT64_MAX
#else
#define INTMAX_MAX      INT32_MAX
#define INTMAX_MIN      INT32_MIN
#define UINTMAX_MAX     UINT32_MAX
#endif

/* Integer constants have the promoted type of the corresponding least type. */
#define INT8_C(value)   value
#define UINT8_C(value)  value
#define INT16_C(value)  value
#if _EM_WSIZE == 2
#define UINT16_C(value) value ## U
#else
#define UINT16_C(value) value
#endif
#if _EM_WSIZE == 4
#define INT32_C(value)  value
#define UINT32_C(value) value ## U
#else
#define INT32_C(value)  value ## L
#define UINT32_C(value) value ## UL
#endif
#if _EM_LSIZE == 8
#define INT64_C(value)  value ## L
#define UINT64_C(value) value ## UL
#elif _EM_LLSIZE == 8
#define INT64_C(value)  value ## LL
#define UINT64_C(value) value ## ULL
#endif
#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define INTMAX_C(value)  INT64_C(value)
#define UINTMAX_C(value) UINT64_C(value)
#else
#define INTMAX_C(value)  INT32_C(value)
#define UINTMAX_C(value) UINT32_C(value)
#endif

/* Least and fast types.  Mapping fast types to the exact-width type is
 * permitted; "fast" only has to be at least as wide as requested. */

typedef int8_t   int_least8_t;
typedef uint8_t  uint_least8_t;
typedef int16_t  int_least16_t;
typedef uint16_t uint_least16_t;
typedef int32_t  int_least32_t;
typedef uint32_t uint_least32_t;

typedef int8_t   int_fast8_t;
typedef uint8_t  uint_fast8_t;
typedef int16_t  int_fast16_t;
typedef uint16_t uint_fast16_t;
typedef int32_t  int_fast32_t;
typedef uint32_t uint_fast32_t;

#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
typedef int64_t  int_least64_t;
typedef uint64_t uint_least64_t;
typedef int64_t  int_fast64_t;
typedef uint64_t uint_fast64_t;
#endif

#define INT_LEAST8_MAX   INT8_MAX
#define INT_LEAST8_MIN   INT8_MIN
#define UINT_LEAST8_MAX  UINT8_MAX
#define INT_LEAST16_MAX  INT16_MAX
#define INT_LEAST16_MIN  INT16_MIN
#define UINT_LEAST16_MAX UINT16_MAX
#define INT_LEAST32_MAX  INT32_MAX
#define INT_LEAST32_MIN  INT32_MIN
#define UINT_LEAST32_MAX UINT32_MAX

#define INT_FAST8_MAX    INT8_MAX
#define INT_FAST8_MIN    INT8_MIN
#define UINT_FAST8_MAX   UINT8_MAX
#define INT_FAST16_MAX   INT16_MAX
#define INT_FAST16_MIN   INT16_MIN
#define UINT_FAST16_MAX  UINT16_MAX
#define INT_FAST32_MAX   INT32_MAX
#define INT_FAST32_MIN   INT32_MIN
#define UINT_FAST32_MAX  UINT32_MAX

#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define INT_LEAST64_MAX  INT64_MAX
#define INT_LEAST64_MIN  INT64_MIN
#define UINT_LEAST64_MAX UINT64_MAX
#define INT_FAST64_MAX   INT64_MAX
#define INT_FAST64_MIN   INT64_MIN
#define UINT_FAST64_MAX  UINT64_MAX
#endif

/* Now those have been defined, these are always the same. */

#define PTRDIFF_MAX     INTPTR_MAX
#define PTRDIFF_MIN     INTPTR_MIN
#define SIZE_MAX        UINTPTR_MAX

#endif
