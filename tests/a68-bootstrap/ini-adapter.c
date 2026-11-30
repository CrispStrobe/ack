/* Probe-only adapter for the historical CPEM Pascal startup contract.
 * This is not an Algol 68 runtime or a substitute for one.
 */
#include <stdlib.h>
#include "pc.h"

void _c68ini(char *args, char *globals, int *old, char *mainlb)
{
    int n = old[0], i;
    struct file **files = malloc(n * sizeof(*files));

    if (!files)
        exit(70);
    for (i = 0; i < n; ++i)
        files[i] = old[i + 1] == -1 ? (struct file *)0
            : (struct file *)(globals + old[i + 1]);
    /* Pascal owns these external-file descriptors until process exit. */
    _ini(args, n, files, mainlb);
}
