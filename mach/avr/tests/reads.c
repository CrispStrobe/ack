/* run.sh compiles this with one READ after another and counts the loads: a
 * statement that only reads a volatile object must read it, and once. */

#define SPSR (*(volatile unsigned char*)0x4e)
#define TCNT1 (*(volatile unsigned int*)0x84)

struct registers
{
    unsigned char other[8]; /* offsets that no parameter has */
    volatile unsigned char data;
    volatile unsigned int flag : 3;
};

extern volatile long wide;

int statement(volatile unsigned char* p, struct registers* r)
{
    READ;
    return 3;
}
