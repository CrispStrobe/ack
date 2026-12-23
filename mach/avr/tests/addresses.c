/* Addresses of locals, addresses made from other addresses, and calls whose
 * arguments look like a result.  Returns 42. */

struct pair
{
    int x;
    long y;
};

int table[4] = { 1000, 2001, 3002, 4003 };
int* third = table + 2;
char bytes[4] = { 1, 2, 3, 4 };
int limit;
int seen;

/* Loads both bytes of the result through an address in the result's pair. */
int through_local(int x)
{
    int* p = &x;

    return *p;
}

struct pair make(int a)
{
    struct pair r;

    r.x = a;
    r.y = 0x00050006L;
    return r;
}

int derived(int* p)
{
    int* q = p + 2;

    if (q == &limit)
        return 0;
    return *q + *p;
}

/* Only the end of the array is an address; the elements between are unset. */
int back(int* end)
{
    return end[-4] * 100 + end[-1];
}

int past_end(int x)
{
    int a[4];

    a[0] = x;
    a[3] = 7;
    return back(a + 4);
}

int ext(int a, int b)
{
    return a * 3 + b;
}

/* An array that is numbered from 6. */
int based(int n, int m, int k)
{
    int i, t = 0, u = n * m, v = m * k, w = n * k;
    int b[6];
    int* p = b - 6;

    for (i = 6; i < 12; i++)
        p[i] = ext(i * n, m) + u;
    for (i = 6; i < 12; i++)
        t = t * k + b[i - 6] + ext(v, w) + p[i];
    return t + u + v + w;
}

/* The same offset, written in two ways. */
int same_offset(char* p)
{
    int a = p[-1];

    p[65535u] = 9;
    return a * 10 + p[-1];
}

void note(int a, int b)
{
    seen = a * 256 + b;
}

/* Has no result on one path.  Its caller does not use it. */
int sometimes(int n)
{
    if (n)
        return 5;
    note(3, 4);
}

int main(void)
{
    struct pair q;

    if (through_local(0x1234) != 0x1234)
        return 1;
    q = make(300);
    if (q.x != 300 || q.y != 0x00050006L)
        return 2;
    if (derived(table) != 4002)
        return 3;
    if (past_end(5) != 507)
        return 4;
    if (based(3, 4, 5) != 0x152b)
        return 5;
    if (same_offset(bytes + 2) != 29)
        return 6;
    if (*third != 3002)
        return 7;
    sometimes(0);
    if (seen != 0x0304)
        return 8;
    return 42;
}
