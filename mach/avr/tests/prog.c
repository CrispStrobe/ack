/* Minimal fixture for the mach/avr mcg skeleton (M2 of TASK-AVR.md).
 *
 * The value 42 is the return value avr-gcc's ABI puts in r24:r25; the stub
 * stores it at SRAM 0x0100 and spins so the runner can read it back. */

int main(void)
{
    return 6 * 7;
}
