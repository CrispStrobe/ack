#include <string.h>
#include "../../../lang/cem/libcc.ansi/core/string/strlen.c"

/* Initialized bytes retain the tail after the embedded NUL. */
char w5_target[] = { 65, 66, 67, 0, 88, 0 };
#ifdef W5_EMPTY_STRING
char *volatile w5_slot = w5_target + 3;
#else
char *volatile w5_slot = w5_target;
#endif

size_t w5_probe(void)
{
    return strlen(w5_slot);
}
