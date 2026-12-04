#include <stdio.h>
int main(void){volatile unsigned long long x=0x0123456789abcdefULL; volatile int n=1; printf("%016llx %016llx\n",x>>1,x>>n);return 0;}
