typedef char check_model[(sizeof(int) == 4 && sizeof(void *) == 8) ? 1 : -1];

int w5_target = 73;
int w5_other[] = { 19, 91 };
int *volatile w5_slot = &w5_target;
int *volatile w5_other_end = &w5_other[1];

/* Packed offsets: 0, 4, 12, 16. The pointer at offset 4 is not
 * naturally aligned. Each layer changes which pointer comes first. */
int *w5_pick(int a, int *p, int b, int *q)
{
#ifdef W5_OTHER_POINTER
    return q;
#else
    return p;
#endif
}

int *w5_mixed_relay(int a, int *p, int b, int *q)
{
    return w5_pick(b, q, a, p);
}

int w5_probe(void)
{
#ifdef W5_NEGATIVE_OFFSET
    return *w5_mixed_relay(17, w5_other_end - 1, 29, w5_slot);
#else
    return *w5_mixed_relay(17, &w5_other[1], 29, w5_slot);
#endif
}
