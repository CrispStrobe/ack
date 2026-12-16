typedef char check_model[(sizeof(short) == 2 && sizeof(int) == 4
                          && sizeof(void *) == 8) ? 1 : -1];

unsigned short w5_target[] = { 0x2211, 0, 0x6655 };
unsigned short *volatile w5_slot = w5_target;
extern long w5_darwin_write(int, const void *, unsigned long);

int w5_probe(void)
{
    w5_slot[1] = 0x8102;
    w5_darwin_write(1, w5_slot, sizeof(w5_target));
#ifdef W5_SIGNED_HALFWORD
    return ((signed short *)w5_slot)[1];
#else
    return w5_slot[1];
#endif
}
