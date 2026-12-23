/* C names that are AVR instructions, registers, assembler functions or
 * startup symbols. */
int r1 = 5;
int sbi[3] = { 1, 2, 3 };

int add(int a, int b) { return a + b; }
int sub(int a, int b) { return a - b; }
int push(int a) { return add(a, r1); }
int call(int (*sleep)(int)) { return sleep(7); }
int lo8(int a) { return a & 0xff; }
int start(void) { return sbi[2]; }

void swap(int *a, int *b)
{
    int com = *a;

    *a = *b;
    *b = com;
}

int main(void)
{
    int in = 30;
    int out = 4;

    swap(&in, &out);
    if (in != 4 || out != 30)
        return 1;
    if (call(push) != 12 || lo8(0x1234) != 0x34)
        return 2;
    if (start() != 3)
        return 3;
    return add(sub(out, in), 16);
}
