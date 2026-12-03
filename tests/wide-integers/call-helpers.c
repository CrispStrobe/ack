#include "observe.h"

/* A separate translation unit keeps the caller and callee ABI observable even
 * at -O6.  Arithmetic is unsigned, including intentional wraparound.
 */
U64 wide_mix(U64 first, unsigned int tag, U64 second)
{
    U64 held = first ^ 0xfedcba9876543210ULL;
    return (held + second) ^ (U64)tag;
}

S64 wide_signed(S64 value)
{
    return value;
}
