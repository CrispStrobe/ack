/* Native harness for the real C and Modula-2 exit/callback source members. */
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
static jmp_buf stopped;
static int status, values[128], count, failed;
static void capture_exit(int value) { status=value; longjmp(stopped,1); }
#define _exit capture_exit
#define exit ack_exit
#define atexit ack_atexit
#if RUNTIME == 1
#include "c-exit.c"
#include "c-atexit.c"
#define register_callback(p) (ack_atexit(p) == 0)
#define finish() ack_exit(23)
#else
#include "m2-halt.c"
#define call_registered m2_call_registered
#include "m2-epilogue.c"
#define register_callback(p) CallAtEnd(p)
#define finish() halt()
#endif
static void one(void) { values[count++]=1; }
static void two(void) { values[count++]=2; }
static void three(void) { values[count++]=3; }
static void during(void)
{
    values[count++]=4;
    if (!register_callback(two)) failed++;
}
static void stop(void) { if (!setjmp(stopped)) finish(); }
int main(void)
{
    int i;
    stop();
    if (count != 0 || status != (RUNTIME == 1 ? 23 : 0)) failed++;
    if (!register_callback(one) || !register_callback(two) || !register_callback(three)) failed++;
    stop();
    if (count!=3 || values[0]!=3 || values[1]!=2 || values[2]!=1) failed++;
    count=0;
    for (i=0;i<32;i++) if (!register_callback(one)) failed++;
    if (register_callback(two)) failed++;
    stop();
    if (count!=32) failed++;
    for (i=0;i<count;i++) if (values[i]!=1) failed++;
    count=0;
    if (!register_callback(one) || !register_callback(during)) failed++;
    stop();
    if (count!=3 || values[0]!=4 || values[1]!=2 || values[2]!=1) failed++;
    count=0;
    stop();
    if (count!=0) failed++;
    printf("Callback runtime %d: empty, order, 32-entry capacity, dynamic registration, repeated cleanup: %s\n", RUNTIME, failed ? "FAILED" : "passed");
    return failed != 0;
}
