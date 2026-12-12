#include <stdlib.h>

int main(int argc, char **argv)
{
    char *value;
    if (argc != 2)
        return 30;
    value = getenv("X");
    if (argv[1][0] == '-') {
        if (value)
            return 31;
    }
    else if (!value || value[0] != argv[1][0])
        return 32;
    else if (value[0] && value[1] != 0)
        return 33;
    if (getenv("ACK_MISSING"))
        return 34;
    return 0;
}
