/* Compact console profile: actual UART channels, explicit unsupported services.
 * No source metadata is available from the i51 backend's LIN/FIL instructions. */
#include <errno.h>
#include <stddef.h>
#include <unistd.h>
#include "ocm_chan.h"

typedef char channel_layout_check[
    sizeof(chan) == sizeof(int) + sizeof(long) ? 1 : -1];
typedef char channel_value_offset_check[
    offsetof(chan, c.val) == sizeof(int) ? 1 : -1];

int chandes[] = { 0, 0, sizeof(int) + sizeof(long) };
int worddes[] = { 0, 0, sizeof(long) };
int bytedes[] = { 0, 0, 1 };
long any;
chan file[OCM_FILE_COUNT];

void initfile(void)
{
    unsigned int i;
    for (i = 0; i < OCM_FILE_COUNT; i++) {
        file[i].type = C_T_FILE;
        file[i].f.index = i;
        file[i].f.flgs = C_F_INUSE;
    }
}

void catch(int sig, char *source, int line)
{
    (void)source;
    (void)line;
    switch (sig) {
    case 0: case 1: case 6: case 8:
        write(2, "TRAP\n", 5);
        _exit(0xe0 + sig);
    }
}

void b_open(char *mode, char *name, long *index)
{
    (void)mode;
    (void)name;
    *index = -ENODEV;
}

void b_close(long index)
{
    if (index < 0 || index >= OCM_FILE_COUNT || !(file[(unsigned)index].f.flgs & C_F_INUSE)) {
        write(2, "CLOSE\n", 6);
        _exit(72);
    }
    file[(unsigned)index].f.flgs = 0;
}

void b_exit(long status)
{
    _exit((int)status);
}
