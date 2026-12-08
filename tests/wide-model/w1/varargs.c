/* ACK's <stdarg.h>, not the host compiler's va_list. */
#include <stdarg.h>

typedef char w1_word_width[sizeof(int) == 4 ? 1 : -1];
typedef char w1_pointer_width[sizeof(char *) == 8 ? 1 : -1];

char w1_vararg_bytes[] = "wide";

int w1_mixed(char *expected, ...)
{
    va_list ap;
    int before, after;
    char *pointer;

    va_start(ap, expected);
    before = va_arg(ap, int);
    pointer = va_arg(ap, char *);
    after = va_arg(ap, int);
    va_end(ap);
    return (before != 123) + (pointer != expected) + (after != 456);
}

int main(void)
{
    return w1_mixed(w1_vararg_bytes, 123, w1_vararg_bytes, 456);
}
