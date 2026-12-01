/* Interrupt frames must not overwrite the suspended C startup arguments.
 * This uses the real Timer 0 vector, requested once through its pending bit.
 * Taking each argument's address keeps its independently checked canary in
 * the EM stack instead of the register allocator's idata pool. */
#include <stdlib.h>
#include "part.h"

#ifndef ISR_BYTES
#define ISR_BYTES 24
#endif
#ifndef INTERRUPT
#define INTERRUPT 1
#endif
#ifndef EXPECT_ARGC
#define EXPECT_ARGC 0
#endif

volatile unsigned int delivered;
volatile unsigned int checksum;
char **saved_argv;
char **saved_envp;

void isr_timer0(void)
{
    volatile unsigned char bytes[ISR_BYTES];
    unsigned int i;
    for (i = 0; i < ISR_BYTES; i++)
        bytes[i] = (unsigned char)(0x80 + i);
    for (i = 0; i < ISR_BYTES; i++)
        checksum += bytes[i];
    delivered = 1;
}

int main(int argc, char **argv, char **envp)
{
    unsigned int wait;
    saved_argv = argv;
    saved_envp = envp;
    CLRB(EA);
    CLRB(TR0);
    CLRB(TF0);
    SETB(ET0);
    if (INTERRUPT)
    {
        SETB(TF0);
        SETB(EA);
        for (wait = 0; !delivered && wait < 1000; wait++)
            ;
        CLRB(EA);
        if (!delivered)
            exit(71);
        if (checksum != ISR_BYTES * 128 + ISR_BYTES * (ISR_BYTES - 1) / 2)
            exit(72);
    }
    if (*(volatile int *)&argc != EXPECT_ARGC)
        exit(73);
    if (*(char ** volatile *)&argv != saved_argv)
        exit(74);
    if (*(char ** volatile *)&envp != saved_envp)
        exit(75);
    return 0;
}
