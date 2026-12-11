typedef char check_model[(sizeof(int) == 4 && sizeof(void *) == 8) ? 1 : -1];

unsigned char w5_target[] = { 0x11, 0, 0x42, 0x53, 0x64 };
unsigned char *volatile w5_slot = w5_target;
extern long w5_darwin_write(int, const void *, unsigned long);

int w5_probe(void)
{
    w5_slot[1] = 0x81;
    w5_darwin_write(1, w5_slot, 5);
#ifdef W5_SIGNED_BYTE
    return ((signed char *)w5_slot)[1];
#else
    return w5_slot[1];
#endif
}
