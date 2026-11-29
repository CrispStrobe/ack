/* Check ACK's four-function err/warn subset. */

#include <err.h>
#include <errno.h>
#include <stddef.h>

int main(int argc, char **argv)
{
    if (argc != 2)
        return 98;

    errno = ENOENT;
    switch (argv[1][0])
    {
        case 'w':
            warn("warn %s %d", "test", 42);
            warnx("warnx %s %d", "test", 43);
            errno = ENOENT;
            warn(NULL);
            warnx(NULL);
            errno = ENOENT;
            warn("");
            warnx("");
            return 0;
        case 'e': err(7, "err %s %d", "test", 44); break;
        case 'x': errx(7, "errx %s %d", "test", 45); break;
        case '0': err(0, "zero err"); break;
        case '1': errx(0, "zero errx"); break;
        case 'n': err(7, NULL); break;
        case 'm': errx(7, NULL); break;
        case 's': err(7, ""); break;
        case 't': errx(7, ""); break;
        default: return 97;
    }
    /* Returning from err/errx, including status 0, is always a failure. */
    return 99;
}
