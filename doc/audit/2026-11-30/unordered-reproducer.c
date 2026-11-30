#include <stdio.h>
static volatile double zero = 0.0;
int main(void)
{
    double value = zero / zero;
    int eq = value == value;
    int ne = value != value;
    int lt = value < 0.0;
    int le = value <= 0.0;
    int gt = value > 0.0;
    int ge = value >= 0.0;
    printf("eq=%d ne=%d lt=%d le=%d gt=%d ge=%d\n", eq, ne, lt, le, gt, ge);
    return eq || !ne || lt || le || gt || ge;
}
