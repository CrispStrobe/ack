/* Minimal integer-only C fixture for the experimental ACK ATmega328P driver. */
extern void avr_putc(int c);

int main(void)
{
    avr_putc('A');
    avr_putc('V');
    avr_putc('R');
    avr_putc('\n');
    return 42;
}
