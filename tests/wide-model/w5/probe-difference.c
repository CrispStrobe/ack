struct item { int words[3]; };
typedef char check_model[(sizeof(long) == 8 && sizeof(void *) == 8
                          && sizeof(struct item) == 12) ? 1 : -1];

struct item w5_target[4] = {{{1}}, {{2}}, {{3}}, {{4}}};
struct item *volatile w5_first = &w5_target[0];
struct item *volatile w5_last = &w5_target[3];

long w5_distance(struct item *left, struct item *right)
{
    return left - right;
}

long w5_probe(void)
{
#ifdef W5_REVERSE_DIFFERENCE
    return w5_distance(w5_first, w5_last);
#else
    return w5_distance(w5_last, w5_first);
#endif
}
