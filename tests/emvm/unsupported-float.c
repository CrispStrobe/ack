/* The compact host retains its integer-only VM contract. */
volatile double value = 1.25;

int main(void)
{
    return value + 0.5 > 1.0 ? 0 : 99;
}
