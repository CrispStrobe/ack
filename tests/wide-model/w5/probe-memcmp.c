#include "../../../lang/cem/libcc.ansi/core/string/memcmp.c"

unsigned char w5_target[] = { 0, 0x81, 0x13 };
unsigned char w5_other[] = { 0, 0x02, 0x13 };
const unsigned char *volatile w5_a = w5_target;
const unsigned char *volatile w5_b = w5_other;
#ifdef W5_EQUAL_PREFIX
size_t volatile w5_count = 1;
#else
size_t volatile w5_count = 3;
#endif

int w5_probe(void)
{
#ifdef W5_REVERSE_COMPARE
    return memcmp(w5_b, w5_a, w5_count);
#else
    return memcmp(w5_a, w5_b, w5_count);
#endif
}
