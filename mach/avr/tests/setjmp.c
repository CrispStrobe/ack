/* End-to-end setjmp/longjmp fixture for the AVR backend.
 *
 * setjmp() saves the caller's GTO descriptor through setjmp.c's blm
 * instruction (the .bls4 helper), and longjmp() copies it back with a
 * second blm before jumping to the saved return address.  The program
 * returns 42 only if longjmp() restores control and the value 42.
 */
#include <setjmp.h>

int main(void)
{
    jmp_buf env;
    int value;

    value = setjmp(env);
    if (value == 0)
        longjmp(env, 42);
    return value;
}
