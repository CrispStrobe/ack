#include <stdio.h>
#include <unistd.h>
#include "libsys.h"

int rename(const char* oldpath, const char* newpath)
{
    return _syscall(__NR_rename, (quad) oldpath, (quad) newpath, 0);
}
