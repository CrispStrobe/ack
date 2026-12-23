extern void avr_putc(int c);

static const char *literal = "ROM\n";
static const int table[2] = { 0x1234, -2 };

int main(void)
{
    volatile int index = 0;
    const char *s = literal;

    if (table[index] != 0x1234)
        return 1;
    if (s[index] != 'R')
        return 2;
    for (; index < 4; index++)
        avr_putc(s[index]);
    return 42;
}
