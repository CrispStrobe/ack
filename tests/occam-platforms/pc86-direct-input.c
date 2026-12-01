#include <stdio.h>
#include <unistd.h>

/* Exercises BIOS AH=0 through the existing C read, independently of the
 * new Occam status wrapper. The host supplies Q only after seeing W. */
int main(void)
{
    unsigned char ch;
    putchar('W');
    fflush(stdout);
    if (read(0, &ch, 1) != 1 || ch != 'Q') {
        puts("REJECT");
        return 91;
    }
    puts("CINPUT");
    return 0;
}
