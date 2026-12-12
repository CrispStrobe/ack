/* The compact host starts main with argc = 0. Retain one loop-invariant
 * input so the cost of evaluating the expression is visible in EM. */
int main(int argc, char** argv)
{
    int i = 0;
    unsigned sum = 0;
    do {
        sum += 63 * (i + argc + 3);
        i++;
    } while (i < 50);
    return sum & 255;
}
