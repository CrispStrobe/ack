/* Minimal integer-only C fixture for the experimental ACK ATmega328P driver.
 * The initialized global must arrive in .data (via boot's endrom copy) and
 * the zero-initialized global must be cleared in .bss; any mismatch fails
 * with a distinct return word before the UART bytes are emitted. */
extern void avr_putc(int c);

int probe_word = 0x1234;
int probe_bss;

int main(void)
{
    if (probe_word != 0x1234)
        return 1;
    if (probe_bss != 0)
        return 2;
    probe_bss = 0x5678;
    if (probe_bss != 0x5678)
        return 3;
    avr_putc('A');
    avr_putc('V');
    avr_putc('R');
    avr_putc('\n');
    return 42;
}
