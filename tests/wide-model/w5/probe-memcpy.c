#include "../../../lang/cem/libcc.ansi/core/string/memcpy.c"

unsigned char w5_target[] = { 0x11, 0x22, 0x33, 0x44, 0x55 };
unsigned char w5_source[] = { 0x81, 0, 0xfe, 0x99 };
unsigned char *volatile w5_dest = w5_target + 1;
unsigned char *volatile w5_src = w5_source;
#ifdef W5_EMPTY_COPY
size_t volatile w5_count = 0;
#else
size_t volatile w5_count = 3;
#endif
extern long w5_darwin_write(int, const void *, unsigned long);

void *w5_probe(void)
{
    void *result = memcpy(w5_dest, w5_src, w5_count);
    w5_darwin_write(1, w5_dest - 1, 5);
    return result;
}
