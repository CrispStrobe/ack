#include <stdint.h>
#include <stdio.h>
#include <limits.h>
typedef int32_t arith32;
static int rejected(arith32 lb, arith32 ub) {
#ifdef FIXED
    return ub < lb || (uint32_t)ub - (uint32_t)lb >= UINT32_C(65536);
#else
    return ub < lb || ub - lb >= 65536;
#endif
}
int main(void) {
    static const arith32 values[][2] = {
        {-2147483647, 2147483647}, {INT32_MIN, INT32_MAX},
        {-32767, 32767}, {0, 65535}, {0, 65536},
        {INT32_MAX-65535, INT32_MAX}, {2, 1}
    };
    const int expected[] = {1, 1, 0, 0, 1, 0, 1};
    unsigned i;
    printf("sizeof(arith32)=%zu\n", sizeof(arith32));
    for (i=0; i<sizeof(values)/sizeof(values[0]); ++i) {
       volatile arith32 lb=values[i][0], ub=values[i][1];
       const int actual = rejected(lb,ub);
       printf("%d..%d => %d (expected %d)\n",lb,ub,actual,expected[i]);
       if (actual != expected[i]) return 2;
    }
    return 0;
}
