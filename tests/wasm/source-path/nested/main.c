#include <stdio.h>
#include "identity.h"

int main(void)
{
    printf("source=%s\nheader=%s\n", __FILE__, header_source_path);
    return 0;
}
