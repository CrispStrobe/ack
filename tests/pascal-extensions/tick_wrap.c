#include <time.h>

time_t time(time_t *output)
{
    /* Cross the signed and unsigned boundaries, then hit INT_MIN exactly. */
    static const time_t samples[] = {0, 2147483, 2147484, 4294967, 4294968, 268435456};
    static unsigned int index;
    time_t sample = samples[index++];
    if (output)
        *output = sample;
    return sample;
}
