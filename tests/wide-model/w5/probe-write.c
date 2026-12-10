typedef char check_model[(sizeof(int) == 4 && sizeof(long) == 8 &&
                         sizeof(void *) == 8) ? 1 : -1];

/* Explicit bytes avoid depending on string literal lowering at the NUL. */
char w5_target[] = { 'A', 'C', 'K', 0, 'W', '5', '\n', '?' };
char *volatile w5_slot = w5_target;
unsigned long volatile w5_count = 7;

extern long w5_darwin_write(int fd, const void *buffer, unsigned long count);

long w5_probe(void)
{
    return w5_darwin_write(1, w5_slot, w5_count);
}