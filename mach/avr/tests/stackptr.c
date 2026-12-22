/* longjmp loads EM's stack pointer, the address of the top byte, into the
 * AVR's SP, which is one lower, and jumps to a saved code address, which ijmp
 * needs as a word address. The caller's locals and later calls with large
 * arguments show whether the stack is right afterwards. Returns 42, or the
 * number of the failed check. */

#include <setjmp.h>

struct block
{
    int word[9];
};

static jmp_buf env;
static struct block source;

static int sum(int before, struct block b, int after)
{
    int total = before + after;
    int i;

    for (i = 0; i < 9; i++)
        total += b.word[i];
    return total;
}

static int leave(int value, int check)
{
    if (value == 0)
        longjmp(env, 9);
    return value + check;
}

int main(void)
{
    volatile int low = 0x1111;
    volatile int high = 0x2222;
    int i;
    int value;

    for (i = 0; i < 9; i++)
        source.word[i] = i * 300;
    if (sum(1000, source, 2000) != 13800)
        return 1;

    value = setjmp(env);
    value = leave(value, 100);
    if (value != 109)
        return 2;
    if (low != 0x1111 || high != 0x2222)
        return 3;
    if (sum(1000, source, 2000) != 13800)
        return 4;
    return 42;
}
