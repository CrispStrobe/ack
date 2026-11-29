/* Check the BSD-style err/warn family. */

#include <err.h>
#include <errno.h>

int main(void)
{
    errno = 2; /* ENOENT */
    warn("warn-test");
    warnx("warnx-test");
    errx(7, "errx-test");
    return 0;
}
