/* Exercise callback semantics through the real target C ABI. KIND=2 invokes
 * Modula-2's foreign Epilogue runtime without pulling the M2 console module. */
#include <stdlib.h>
#include <unistd.h>
#if KIND == 1
#define reg(p) (atexit(p) == 0)
#define finish() exit(0)
#else
extern int CallAtEnd(void (*p)(void));
extern void _cleanup(void);
#define reg(p) CallAtEnd(p)
#define finish() _cleanup()
#endif
#if CASE != 0
static void one(void) { write(1,"1",1); }
static void two(void) { write(1,"2",1); }
static void three(void) { write(1,"3",1); }
static void tick(void) { write(1,"x",1); }
static void during(void)
{
    write(1,"3",1);
    if (!reg(two)) _exit(1);
}
#endif
int main(void)
{
#if CASE == 1
    if (!reg(one) || !reg(two) || !reg(three)) _exit(2);
#elif CASE == 2
    int i;
    for (i=0;i<32;i++) if (!reg(tick)) _exit(3);
    if (reg(tick)) _exit(4);
#elif CASE == 3
    if (!reg(one) || !reg(during)) _exit(5);
#endif
    finish();
    return 0;
}
