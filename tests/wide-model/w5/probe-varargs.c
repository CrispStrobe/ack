#include <stdarg.h>

typedef char check_model[(sizeof(int) == 4 && sizeof(void *) == 8
                          && sizeof(va_list) == 8) ? 1 : -1];

int w5_target = 61;
int w5_other = 7;
int *volatile w5_first = &w5_target;
int *volatile w5_second = &w5_other;

int w5_collect(int tag, ...)
{
    va_list args;
    int *first, *second;
    int middle, tail;

    va_start(args, tag);
    first = va_arg(args, int *);
    middle = va_arg(args, int);
    second = va_arg(args, int *);
    tail = va_arg(args, int);
    va_end(args);

    if (tag != 13 || middle != 19 || tail != 23)
        return 95;
    return *first - *second;
}

int w5_probe(void)
{
#if defined(W5_WRONG_SENTINEL)
    return w5_collect(13, w5_first, 19, w5_second, 24);
#elif defined(W5_REVERSE_ARGS)
    return w5_collect(13, w5_second, 19, w5_first, 23);
#else
    return w5_collect(13, w5_first, 19, w5_second, 23);
#endif
}
