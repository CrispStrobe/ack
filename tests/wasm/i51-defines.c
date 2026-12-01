/* Each value is supplied as its own native/API -D argument, never prepended to
 * this source. VALUE has two settings so a discarded define changes the image. */
#ifndef EMPTY
#error EMPTY must be defined, even with an empty value
#endif
#if ENABLED != 1 || NOVAL != 1 || UNDEFINED != 1
#error Bare defines must retain the native default value
#endif
#if EXPRESSION != 7
#error A spaced expression must remain one argument
#endif
#define STRING_INNER(x) #x
#define STRING(x) STRING_INNER(x)
volatile int selected = VALUE;
static char label[] = LABEL;
static char disabled[] = STRING(OFF);
static char empty[] = STRING(EMPTY);

int main(void)
{
    if (selected != VALUE || ZERO != 0 || EXPRESSION != 7)
        return 91;
    if (label[0] != 'A' || label[1] != 'C' || label[2] != 'K' || label[3] != 0)
        return 91;
    if (disabled[0] != 'f' || disabled[1] != 'a' || disabled[2] != 'l' ||
        disabled[3] != 's' || disabled[4] != 'e' || disabled[5] != 0 || empty[0] != 0)
        return 91;
    return 0;
}
