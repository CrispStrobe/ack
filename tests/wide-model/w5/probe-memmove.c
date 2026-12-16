#include "../../../lang/cem/libcc.ansi/core/string/memmove.c"

unsigned char w5_target[] = { 0x11, 0x81, 0x00, 0xfe, 0x44, 0x55 };
unsigned char *volatile w5_base = w5_target;
#ifdef W5_MOVE_LEFT
unsigned char *volatile w5_dest = w5_target + 1;
unsigned char *volatile w5_src = w5_target + 2;
#else
unsigned char *volatile w5_dest = w5_target + 2;
unsigned char *volatile w5_src = w5_target + 1;
#endif
size_t volatile w5_count = 3;
extern long w5_darwin_write(int, const void *, unsigned long);

void *w5_probe(void)
{
    void *result = memmove(w5_dest, w5_src, w5_count);
    w5_darwin_write(1, w5_base, sizeof(w5_target));
    return result;
}
