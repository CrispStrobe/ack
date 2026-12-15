#include <stdio.h>
#include <string.h>

static volatile int signed_word = -2;
static volatile unsigned int unsigned_word = 0xfffffffeU;
static volatile long long signed_wide = -4294967298LL;
static volatile unsigned long long unsigned_wide = 0x12345678fffffffeULL;

int main(void)
{
    char output[32];
    long long parsed = 0;

    if ((long long)signed_word != -2LL ||
        (unsigned long long)signed_word != 18446744073709551614ULL)
        return 1;
    if ((unsigned long long)unsigned_word != 4294967294ULL ||
        (long long)unsigned_word != 4294967294LL)
        return 2;
    if ((int)signed_wide != -2 || (unsigned int)signed_wide != 0xfffffffeU ||
        (unsigned int)unsigned_wide != 0xfffffffeU)
        return 3;

    sprintf(output, "%llu", 18446744073709551615ULL);
    if (strcmp(output, "18446744073709551615") != 0)
        return 4;
    sprintf(output, "%llx", 0x123456789abcdef0ULL);
    if (strcmp(output, "123456789abcdef0") != 0)
        return 5;
    if (sscanf("0x123456789abcdef0", "%lli", &parsed) != 1 ||
        parsed != 0x123456789abcdef0LL)
        return 6;

    puts("exact64 integer stdio ok");
    return 0;
}
