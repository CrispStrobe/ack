#include <errno.h>
#include <stdlib.h>

extern double ack_darwin_strtod(const char*, char**, int*);

double strtod(const char* input, char** end)
{
    int range;
    double result = ack_darwin_strtod(input, end, &range);
    if (range)
        errno = ERANGE;
    return result;
}
