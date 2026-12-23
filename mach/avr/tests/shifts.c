/* All variable and some constant shift counts for int and long, against shifts
 * that are made one bit at a time by adding and halving.  Returns 42, or the
 * number of the check that failed. */

volatile int zero = 0;
long lvalues[4] = { 0x12345678L, -0x12345678L, 1L, -0x7fffffffL };
int ivalues[4] = { 0x1234, -0x1234, 1, -0x7fff };

long shl4(long v, int n) { while (n--) v += v; return v; }

long sar4(long v, int n) { while (n--) v = (v - (v & 1)) / 2; return v; }
unsigned long shr4(unsigned long v, int n) { while (n--) v /= 2; return v; }
int shl2(int v, int n) { while (n--) v += v; return v; }
int sar2(int v, int n) { while (n--) v = (v - (v & 1)) / 2; return v; }
unsigned shr2(unsigned v, int n) { while (n--) v /= 2; return v; }

/* The count is an int: a value above it on the stack must stay there. */
int nested(long v, int n, int a, int b)
{
    return a + (int)(v >> n) * (b + (int)(v >> (n + zero)));
}

#define LONG(n) \
    if ((v << n) != shl4(v, n) || (v >> n) != sar4(v, n) \
        || ((unsigned long)v >> n) != shr4((unsigned long)v, n)) return 100 + n;
#define INT(n) \
    if ((w << n) != shl2(w, n) || (w >> n) != sar2(w, n) \
        || ((unsigned)w >> n) != shr2((unsigned)w, n)) return 200 + n;

int longs(long v)
{
    int n;

    for (n = zero; n < 32; n++)
        if ((v << n) != shl4(v, n) || (v >> n) != sar4(v, n)
            || ((unsigned long)v >> n) != shr4((unsigned long)v, n))
            return n + 1;
    LONG(1) LONG(2) LONG(7) LONG(8) LONG(9) LONG(10) LONG(15) LONG(16)
    LONG(18) LONG(19) LONG(23) LONG(24) LONG(25) LONG(30) LONG(31)
    return 0;
}

int ints(int w)
{
    int n;

    for (n = zero; n < 16; n++)
        if ((w << n) != shl2(w, n) || (w >> n) != sar2(w, n)
            || ((unsigned)w >> n) != shr2((unsigned)w, n))
            return n + 50;
    INT(1) INT(3) INT(4) INT(6) INT(7) INT(8) INT(9) INT(12) INT(13)
    INT(14) INT(15)
    return 0;
}

int main(void)
{
    int i, r;

    if (nested(0x00050000L, 16, 3, 7) != 3 + 5 * (7 + 5))
        return 99;
    for (i = 0; i < 4; i++)
    {
        if ((r = longs(lvalues[i])) != 0 || (r = ints(ivalues[i])) != 0)
            return r;
    }
    return 42;
}
