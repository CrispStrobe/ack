/* Arguments of several sizes with int and long results, calls inside argument
 * lists, structures, variable arguments, function pointers and recursion, and
 * code that repeats around calls.  Returns 42, or the number of the check that
 * failed. */

#include <stdarg.h>

volatile int zero = 0;
int trace;

struct small { char a; int b; };
struct large { int a[9]; long b; };

int none(void) { trace++; return 7; }
long lnone(void) { trace += 2; return 700000L; }
int i1(int a0) { return (int)a0 * 1; }
int i2(int a0, int a1) { return (int)a0 * 1 + (int)a1 * 2; }
int i3(int a0, int a1, int a2) { return (int)a0 * 1 + (int)a1 * 2 + (int)a2 * 3; }
int i4(int a0, int a1, int a2, int a3) { return (int)a0 * 1 + (int)a1 * 2 + (int)a2 * 3 + (int)a3 * 4; }
int i5(int a0, int a1, int a2, int a3, int a4) { return (int)a0 * 1 + (int)a1 * 2 + (int)a2 * 3 + (int)a3 * 4 + (int)a4 * 5; }
int i8(int a0, int a1, int a2, int a3, int a4, int a5, int a6, int a7) { return (int)a0 * 1 + (int)a1 * 2 + (int)a2 * 3 + (int)a3 * 4 + (int)a4 * 5 + (int)a5 * 6 + (int)a6 * 7 + (int)a7 * 8; }
int i12(int a0, int a1, int a2, int a3, int a4, int a5, int a6, int a7, int a8, int a9, int a10, int a11) { return (int)a0 * 1 + (int)a1 * 2 + (int)a2 * 3 + (int)a3 * 4 + (int)a4 * 5 + (int)a5 * 6 + (int)a6 * 7 + (int)a7 * 8 + (int)a8 * 9 + (int)a9 * 10 + (int)a10 * 11 + (int)a11 * 12; }
long l1(int a0) { return (long)a0 * 1; }
long l2(int a0, int a1) { return (long)a0 * 1 + (long)a1 * 2; }
long l3(int a0, int a1, int a2) { return (long)a0 * 1 + (long)a1 * 2 + (long)a2 * 3; }
long l4(int a0, int a1, int a2, int a3) { return (long)a0 * 1 + (long)a1 * 2 + (long)a2 * 3 + (long)a3 * 4; }
long l5(int a0, int a1, int a2, int a3, int a4) { return (long)a0 * 1 + (long)a1 * 2 + (long)a2 * 3 + (long)a3 * 4 + (long)a4 * 5; }
long l8(int a0, int a1, int a2, int a3, int a4, int a5, int a6, int a7) { return (long)a0 * 1 + (long)a1 * 2 + (long)a2 * 3 + (long)a3 * 4 + (long)a4 * 5 + (long)a5 * 6 + (long)a6 * 7 + (long)a7 * 8; }
long l12(int a0, int a1, int a2, int a3, int a4, int a5, int a6, int a7, int a8, int a9, int a10, int a11) { return (long)a0 * 1 + (long)a1 * 2 + (long)a2 * 3 + (long)a3 * 4 + (long)a4 * 5 + (long)a5 * 6 + (long)a6 * 7 + (long)a7 * 8 + (long)a8 * 9 + (long)a9 * 10 + (long)a10 * 11 + (long)a11 * 12; }

long wide(long a, int b, long c, char d) { return a - b * 2 + c * 3 - d; }

int variadic(int n, ...)
{
    va_list ap;
    int s = 0;

    va_start(ap, n);
    while (n--)
    {
        s = s * 2 + va_arg(ap, int);
        s += (int)(va_arg(ap, long) >> 8);
    }
    va_end(ap);
    return s;
}

int take(struct small s, int x, struct large l, int y)
{
    int i, r = s.a + s.b * x;

    for (i = 0; i < 9; i++)
        r += l.a[i] * (i + y);
    l.a[0] = 1000;
    return r + (int)(l.b >> 4);
}

struct large make(int x)
{
    struct large l;
    int i;

    for (i = 0; i < 9; i++)
        l.a[i] = x + i;
    l.b = x * 1000L;
    return l;
}

long fact(int n) { return n < 2 ? 1L : n * fact(n - 1); }
int ack(int m, int n)
{
    return m == 0 ? n + 1 : n == 0 ? ack(m - 1, 1) : ack(m - 1, ack(m, n - 1));
}

int (*table[3])(int, int) = { i2, ack, i2 };

int box[4];
void put(int* a, int* b, int* c, int* d) { *a += *b; *c -= *d; *d ^= *a; }

/* Equal sequences before calls, with results that are used after them. */
int repeated(int x)
{
    int s = x;

    box[0] = 3; box[1] = x; box[2] = 9; put(&box[0], &box[1], &box[2], &box[3]);
    s += box[3];
    box[0] = 3; box[1] = x; box[2] = 9; put(&box[0], &box[1], &box[2], &box[3]);
    s += box[3] * 3;
    box[0] = 3; box[1] = x; box[2] = 9; put(&box[0], &box[1], &box[2], &box[3]);
    s ^= box[3];
    box[0] = 3; box[1] = x; box[2] = 9; put(&box[0], &box[1], &box[2], &box[3]);
    return s + box[2];
}

int repeated_model(int x)
{
    int s = x, b0, b2, b3 = 0, i;

    for (i = zero; i < 4; i++)
    {
        b0 = 3 + x;
        b2 = 9 - b3;
        b3 ^= b0;
        if (i == 0) s += b3;
        if (i == 1) s += b3 * 3;
        if (i == 2) s ^= b3;
    }
    return s + b2;
}

/* So much is live at the compare of a long with 63 that no register is free. */
int limit = 32767;
signed char flags[2];

int pressure(unsigned char a, unsigned char b, unsigned c, unsigned long d,
    unsigned long e)
{
    unsigned long f = a >= b ? 1L : d;
    unsigned int g = -65 & 127;
    int h = -256;
    register int r = c * c;
    int i;

    if ((e & f) < 63UL)
    {
        if (-63 + limit <= flags[h & 1])
        {
            for (i = 1; i > 0; i--)
                ;
        }
    }
    return (2 ^ r) / ((~g & 63) | 1);
}

/* The result belongs in the register of the second operand. */
int reversed(register int x, register int y, int n)
{
    while (n--)
        y = x - y;
    return y;
}

int main(void)
{
    struct small s;
    struct large l;
    int o = zero + 1;
    long v;

    if (i1(o + 0) != 1) return 51;
    if (i2(o + 0, o + 3) != 9) return 52;
    if (i3(o + 0, o + 3, o + 6) != 30) return 53;
    if (i4(o + 0, o + 3, o + 6, o + 9) != 70) return 54;
    if (i5(o + 0, o + 3, o + 6, o + 9, o + 12) != 135) return 55;
    if (i8(o + 0, o + 3, o + 6, o + 9, o + 12, o + 15, o + 18, o + 21) != 540) return 58;
    if (i12(o + 0, o + 3, o + 6, o + 9, o + 12, o + 15, o + 18, o + 21, o + 24, o + 27, o + 30, o + 33) != 1794) return 62;
    if (l1(o + 0) != 1) return 71;
    if (l2(o + 0, o + 3) != 9) return 72;
    if (l3(o + 0, o + 3, o + 6) != 30) return 73;
    if (l4(o + 0, o + 3, o + 6, o + 9) != 70) return 74;
    if (l5(o + 0, o + 3, o + 6, o + 9, o + 12) != 135) return 75;
    if (l8(o + 0, o + 3, o + 6, o + 9, o + 12, o + 15, o + 18, o + 21) != 540) return 78;
    if (l12(o + 0, o + 3, o + 6, o + 9, o + 12, o + 15, o + 18, o + 21, o + 24, o + 27, o + 30, o + 33) != 1794) return 82;

    if (i3(none(), i2(none(), o), i3(o, none(), i1(none()))) != 7 + 2 * 9 + 3 * 36)
        return 1;
    if (trace != 4) return 2;
    v = l3(i2(1, 2), (int)(lnone() / 100000L), i1(o)) + lnone();
    if (v != 5 + 14 + 3 + 700000L) return 3;
    if (wide(100000L, i2(o, o), lnone(), 5) != 100000L - 6 + 2100000L - 5) return 4;
    if (variadic(3, 1, 256L, 2, 512L, 3, 768L) != ((1 + 1) * 2 + 2 + 2) * 2 + 3 + 3) return 5;
    if (variadic(0) != 0) return 6;
    s.a = -3;
    s.b = 11;
    l = make(5);
    v = 0;
    { int i; for (i = 0; i < 9; i++) v += (5 + i) * (i + 2); }
    if (take(s, i1(4), l, 2) != -3 + 44 + (int)v + (int)(5000L >> 4)) return 7;
    if (l.a[0] != 5) return 8;
    if (fact(10) != 3628800L) return 9;
    if ((*table[o])(2, 3) != 9 || (*table[o + 1])(2, 3) != 8) return 10;
    v = repeated_model(17);
    if (repeated(17) != (int)v) return 11;
    if (pressure(1, 2, 100, 0x01020304L, 0x10L) != 10002) return 12;
    if (pressure(3, 2, 101, 0x51020304L, 0xffffL) != 10203) return 13;
    if (reversed(2000, 9, 3) != 1991 || reversed(2000, 9, 4) != 9) return 14;
    return 42;
}
