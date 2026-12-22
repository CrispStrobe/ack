/* run.sh counts the memory accesses in this code: volatile objects keep all of
 * theirs, also locals, and the others need not. */

extern volatile unsigned char port;

void keep(void)
{
    volatile unsigned char local;

    local = 1;
    local = 2;
    port = 3;
    port = 3;
}

unsigned char drop(void)
{
    unsigned char local;

    local = 1;
    local = port;
    local += 2;
    return local + local;
}
