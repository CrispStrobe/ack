#include <stdio.h>
#include "include/value.h"

int main(void)
{
    int value = transform(5);
    printf("multiple files: %d\n", value);
    return value != 22;
}
