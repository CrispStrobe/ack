/* Compile-only regression: MIPS needs explicit double<->float patterns. */

double d;
float f;

int main(void)
{
    d = 1.0;
    f = (float)d;
    d = (double)f;
    return d == 1.0 ? 0 : 1;
}
