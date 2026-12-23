/* Objects in the frame and behind pointers at every offset around 63, the last
 * one that ldd and std reach, as byte, int and long; and at offsets below the
 * pointer.  Returns 42, or the number of the check that failed. */

typedef unsigned char byte;

volatile int zero = 0;
byte global[200];

#define BYTE(p, k) (*(volatile byte*)((p) + (k)))
#define INT(p, k) (*(volatile int*)((p) + (k)))
#define LONG(p, k) (*(volatile long*)((p) + (k)))

int sum(byte* p, int n)
{
    int s = 0;

    while (n--)
        s = s * 3 + *p++;
    return s;
}

/* The same accesses, with offsets that are not constants. */
int slow(byte* p, int n, int what)
{
    int k;

    for (k = zero; k < n; k++)
    {
        if (what == 1 && BYTE(p, k) != (byte)(k + 1)) return k + 1;
        if (what == 2) BYTE(p, k) = k + 1;
        if (what == 3) BYTE(p, k) = 0;
    }
    return 0;
}

#define TEST(k) \
    if (BYTE(p, k) != (byte)(k + 1)) return 1; \
    if (INT(p, k) != ((k + 1) & 255) + ((k + 2) << 8)) return 2; \
    if (LONG(p, k) != ((k + 1) & 255) + ((long)(k + 2) << 8) \
        + ((long)(k + 3) << 16) + ((long)(k + 4) << 24)) return 3; \
    INT(p, k) = 0x55aa; \
    if (BYTE(p, k) != 0xaa || BYTE(p, k + 1) != 0x55) return 4; \
    if (BYTE(p, k + 2) != (byte)(k + 3)) return 5; \
    LONG(p, k) = 0x01020304L + k; \
    if (LONG(p, k) != 0x01020304L + k) return 6; \
    if (BYTE(p, k + 4) != (byte)(k + 5)) return 7; \
    BYTE(p, k) = k + 1; BYTE(p, k + 1) = k + 2; \
    BYTE(p, k + 2) = k + 3; BYTE(p, k + 3) = k + 4;

int local(void)
{
    byte p[200];

    slow(p, 200, 2);
    TEST(0)
    TEST(1)
    TEST(2)
    TEST(3)
    TEST(54)
    TEST(55)
    TEST(56)
    TEST(57)
    TEST(58)
    TEST(59)
    TEST(60)
    TEST(61)
    TEST(62)
    TEST(63)
    TEST(64)
    TEST(65)
    TEST(66)
    TEST(67)
    TEST(68)
    TEST(69)
    TEST(70)
    TEST(71)
    TEST(126)
    TEST(127)
    TEST(128)
    TEST(190)
    return slow(p, 200, 1) ? 8 : 0;
}

int pointer(register byte* p)
{
    TEST(0)
    TEST(1)
    TEST(2)
    TEST(3)
    TEST(54)
    TEST(55)
    TEST(56)
    TEST(57)
    TEST(58)
    TEST(59)
    TEST(60)
    TEST(61)
    TEST(62)
    TEST(63)
    TEST(64)
    TEST(65)
    TEST(66)
    TEST(67)
    TEST(68)
    TEST(69)
    TEST(70)
    TEST(71)
    TEST(126)
    TEST(127)
    TEST(128)
    TEST(190)
    return slow(p, 200, 1) ? 8 : 0;
}

int below(register byte* q)
{
#define p (q - 100)
    TEST(0) TEST(35) TEST(36) TEST(37) TEST(38) TEST(96) TEST(97) TEST(98)
    TEST(99)
#undef p
    return 0;
}

/* Scalars on both sides of the limit, and parameters beyond it. */
long mixed(int a, long b, byte c)
{
    volatile int v0;
    volatile long v1;
    volatile byte v2;
    volatile int v3;
    volatile long v4;
    volatile byte v5;
    volatile int v6;
    volatile long v7;
    volatile byte v8;
    volatile int v9;
    volatile long v10;
    volatile byte v11;
    volatile int v12;
    volatile long v13;
    volatile byte v14;
    volatile int v15;
    volatile long v16;
    volatile byte v17;
    volatile int v18;
    volatile long v19;
    volatile byte v20;
    volatile int v21;
    volatile long v22;
    volatile byte v23;
    volatile int v24;
    volatile long v25;
    volatile byte v26;
    volatile int v27;
    volatile long v28;
    volatile byte v29;
    volatile int v30;
    volatile long v31;
    volatile byte v32;
    volatile int v33;
    volatile long v34;
    volatile byte v35;
    volatile int v36;
    volatile long v37;
    volatile byte v38;
    long s = 0;

    v0 = a + 0;
    v1 = a + 1;
    v2 = a + 2;
    v3 = a + 3;
    v4 = a + 4;
    v5 = a + 5;
    v6 = a + 6;
    v7 = a + 7;
    v8 = a + 8;
    v9 = a + 9;
    v10 = a + 10;
    v11 = a + 11;
    v12 = a + 12;
    v13 = a + 13;
    v14 = a + 14;
    v15 = a + 15;
    v16 = a + 16;
    v17 = a + 17;
    v18 = a + 18;
    v19 = a + 19;
    v20 = a + 20;
    v21 = a + 21;
    v22 = a + 22;
    v23 = a + 23;
    v24 = a + 24;
    v25 = a + 25;
    v26 = a + 26;
    v27 = a + 27;
    v28 = a + 28;
    v29 = a + 29;
    v30 = a + 30;
    v31 = a + 31;
    v32 = a + 32;
    v33 = a + 33;
    v34 = a + 34;
    v35 = a + 35;
    v36 = a + 36;
    v37 = a + 37;
    v38 = a + 38;
    c++;
    b += a;
    s = s * 2 + v0;
    s = s * 2 + v1;
    s = s * 2 + v2;
    s = s * 2 + v3;
    s = s * 2 + v4;
    s = s * 2 + v5;
    s = s * 2 + v6;
    s = s * 2 + v7;
    s = s * 2 + v8;
    s = s * 2 + v9;
    s = s * 2 + v10;
    s = s * 2 + v11;
    s = s * 2 + v12;
    s = s * 2 + v13;
    s = s * 2 + v14;
    s = s * 2 + v15;
    s = s * 2 + v16;
    s = s * 2 + v17;
    s = s * 2 + v18;
    s = s * 2 + v19;
    s = s * 2 + v20;
    s = s * 2 + v21;
    s = s * 2 + v22;
    s = s * 2 + v23;
    s = s * 2 + v24;
    s = s * 2 + v25;
    s = s * 2 + v26;
    s = s * 2 + v27;
    s = s * 2 + v28;
    s = s * 2 + v29;
    s = s * 2 + v30;
    s = s * 2 + v31;
    s = s * 2 + v32;
    s = s * 2 + v33;
    s = s * 2 + v34;
    s = s * 2 + v35;
    s = s * 2 + v36;
    s = s * 2 + v37;
    s = s * 2 + v38;
    return s + b * 3 + c;
}

int main(void)
{
    int r;
    long s = 0;

    if ((r = local()) != 0) return r;
    slow(global, 200, 2);
    if ((r = pointer(global)) != 0) return 10 + r;
    if ((r = below(global + 100)) != 0) return 20 + r;
    for (r = zero; r < 39; r++)
        s = s * 2 + 5 + r;
    if (mixed(5, 100000L, 200) != s + 300015L + 201) return 30;
    return 42;
}
