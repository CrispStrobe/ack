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

static volatile U64 pointer_numerator;
static volatile U64 pointer_denominator = 9223372036854775807ULL;
static volatile U64 pointer_sinks[4];

/* Four live pointers exercise the complete m68020 address-register variable
 * set, including a2.  The 2^63-1 divisor selects divrem8's normalized path.
 * This caught its use of a2 to save d7, corrupting a caller's live pointer.
 */
void wide_live_pointers(void)
{
    volatile U64* p0 = &pointer_sinks[0];
    volatile U64* p1 = &pointer_sinks[1];
    volatile U64* p2 = &pointer_sinks[2];
    volatile U64* p3 = &pointer_sinks[3];
    int i;
    for (i = 0; i != 3; i++)
    {
        pointer_numerator = 17 + i;
        *p0 = pointer_numerator / pointer_denominator;
        *p1 = pointer_numerator % pointer_denominator;
        *p2 = pointer_numerator / pointer_denominator;
        *p3 = pointer_numerator % pointer_denominator;
    }
    emit_u("call.pointer0", *p0);
    emit_u("call.pointer1", *p1);
    emit_u("call.pointer2", *p2);
    emit_u("call.pointer3", *p3);
}
