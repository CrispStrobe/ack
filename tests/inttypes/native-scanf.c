/* Exercise the production entry points with the host FILE and varargs ABI.
 * Include host declarations before renaming, so the test does not replace
 * libc symbols or duplicate the production input callbacks.
 */
#include <stdarg.h>
#include <stdio.h>

#define sscanf ack_test_scan
#define vfscanf ack_test_vfscan
#define fscanf ack_test_fscan
#include "../../lang/cem/libcc.ansi/core/scanf/sscanf.c"
#include "../../lang/cem/libcc.ansi/core/scanf/vfscanf.c"
#include "../../lang/cem/libcc.ansi/core/scanf/fscanf.c"
