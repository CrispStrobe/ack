/* Isolate ACK libc symbols from Darwin's libc in the test image. */
#define environ w5_environ
#define getenv w5_getenv
#define _findenv w5_findenv
#define strncmp w5_strncmp
#include "../../../lang/cem/libcc.ansi/core/stdlib/environ.c"
#include "../../../lang/cem/libcc.ansi/core/stdlib/getenv.c"
#include "../../../lang/cem/libcc.ansi/core/string/strncmp.c"

static char key[] = { 'X', 0 };

int w5_probe(int argc, char **argv, char **envp)
{
    char *value;

    environ = envp;
    value = getenv(key);
    if (!value)
        return 23;
    return (unsigned char)*value;
}
