static int signed_pair(long dividend, long divisor, long quotient, long remainder)
{
    return dividend / divisor == quotient && dividend % divisor == remainder;
}

static int unsigned_pair(unsigned long dividend, unsigned long divisor,
                         unsigned long quotient, unsigned long remainder)
{
    return dividend / divisor == quotient && dividend % divisor == remainder;
}

int main(void)
{
    if (!signed_pair(7654321L, 12345L, 620L, 421L))
        return 1;
    if (!signed_pair(-7654321L, 12345L, -620L, -421L))
        return 2;
    if (!signed_pair(7654321L, -12345L, -620L, 421L))
        return 3;
    if (!signed_pair(-7654321L, -12345L, 620L, -421L))
        return 4;
    if (!signed_pair(-2147483647L - 1L, 3L, -715827882L, -2L))
        return 5;
    if (!signed_pair(-2147483647L - 1L, -2147483647L - 1L, 1L, 0L))
        return 6;
    if (!signed_pair(-1L, 2147483647L, 0L, -1L))
        return 7;
    if (!unsigned_pair(0xffffffffUL, 1UL, 0xffffffffUL, 0UL))
        return 8;
    if (!unsigned_pair(0xffffffffUL, 0x80000000UL, 1UL, 0x7fffffffUL))
        return 9;
    if (!unsigned_pair(0x80000000UL, 0xffffffffUL, 0UL, 0x80000000UL))
        return 10;
    if (!unsigned_pair(0xffffffffUL, 65537UL, 65535UL, 0UL))
        return 11;
    if (!unsigned_pair(0UL, 0xffffffffUL, 0UL, 0UL))
        return 12;
    return 42;
}
