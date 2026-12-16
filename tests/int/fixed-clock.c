/* The guest wall-clock request reads the same UTC instant each time. */
#include <stdio.h>
#include <sys/types.h>
#include <sys/timeb.h>
#include <time.h>

extern void ftime(struct timeb *value);

int main(void)
{
    struct timeb first, second;
    time_t seconds;

    ftime(&first);
    seconds = time((time_t *)0);
    ftime(&second);
    if (seconds != first.time || second.time != first.time ||
        second.millitm != first.millitm || first.timezone || second.timezone ||
        first.dstflag || second.dstflag)
        return 2;
    printf("%lu.%03u\n", (unsigned long)seconds, (unsigned)first.millitm);
    return 0;
}
